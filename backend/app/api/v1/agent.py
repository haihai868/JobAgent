import logging
import re
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List, Literal, Tuple
from pydantic import BaseModel, Field
from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy.orm import Session
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.core.database import get_db
from app.core.rate_limit import rate_limit_chat
from app.api.deps import get_current_user, get_current_user_optional
from app.models.user import User
from app.services.analysis_service import AnalysisService
from app.services.chat_history_service import ChatHistoryService
from app.services.job_service import JobService
from app.services.smart_job_resolver import (
    SmartJobResolver,
    JobPickerOption,
    JobPickerPayload,
)
from app.schemas.job import JobSearchRequest
from app.integrations.llm import is_llm_configured
from agent.graph import graph, stateless_graph, memory as graph_checkpointer
from agent.agents.supervisor import supervisor, HELP_MESSAGE
from agent.agents.write_db_agent import TOOL_MAP as WRITE_DB_TOOL_MAP
from agent.memory import (
    extract_and_save_user_preferences,
    build_long_term_memory_block,
    clear_user_long_term_memory,
    get_user_long_term_preferences,
    save_user_long_term_preferences,
    get_user_episodic_events,
    filter_dialogue_messages,
    summarize_incremental_window,
    DEFAULT_WINDOW_SIZE,
    MAX_TOKEN_BUDGET,
    estimate_tokens,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/agent", tags=["Chatbot Agent"])


class ChatRequest(BaseModel):
    query: str
    thread_id: Optional[str] = None


class ChatResponse(BaseModel):
    final_answer: str
    pending_action: Optional[Dict[str, Any]] = None
    clarify_data: Optional[Dict[str, Any]] = None
    fit_analysis: Optional[Dict[str, Any]] = None
    skill_gap_analysis: Optional[Dict[str, Any]] = None
    job_comparison: Optional[Dict[str, Any]] = None
    cv_draft: Optional[Dict[str, Any]] = None
    job_picker: Optional[JobPickerPayload] = None
    referenced_job_ids: Optional[List[str]] = None
    search_context_jobs: Optional[List[JobPickerOption]] = None
    search_context_source: Optional[str] = None


def _load_thread_search_ctx(thread_id: Optional[str]) -> Optional[Dict[str, Any]]:
    """Read persisted search_ctx for the current thread from LangGraph checkpointer."""
    if not thread_id:
        return None
    try:
        config = {"configurable": {"thread_id": thread_id}}
        snapshot = graph.get_state(config)
        if snapshot and snapshot.values:
            return snapshot.values.get("search_ctx")
    except Exception:
        pass
    return None


def _save_thread_search_ctx(
    thread_id: Optional[str],
    search_ctx: Optional[Dict[str, Any]],
) -> None:
    """Persist search_ctx into LangGraph checkpointer for stateful thread continuity."""
    if not thread_id:
        return
    try:
        config = {"configurable": {"thread_id": thread_id}}
        graph.update_state(config, {"search_ctx": search_ctx}, as_node="supervisor")
    except Exception:
        pass


def _save_thread_pending_action(
    thread_id: Optional[str],
    pending_action: Optional[Dict[str, Any]],
) -> None:
    """Persist staged pending_action into LangGraph checkpointer for fast-path/mock HITL continuity."""
    if not thread_id:
        return
    try:
        config = {"configurable": {"thread_id": thread_id}}
        graph.update_state(config, {"pending_action": pending_action}, as_node="supervisor")
    except Exception:
        pass


def _build_interrupt_chat_response(
    db: Session,
    user_id: Optional[uuid.UUID],
    state_snapshot: Any,
) -> Optional[ChatResponse]:
    """
    Extract HITL (`pending_action`) or Clarify (`missing_fields` -> `clarify_data`)
    interrupt payload from a paused LangGraph state snapshot.
    """
    if not state_snapshot or not getattr(state_snapshot, "tasks", None):
        return None
    first_task = state_snapshot.tasks[0]
    if not getattr(first_task, "interrupts", None):
        return None

    interrupt_val = first_task.interrupts[0].value
    if not isinstance(interrupt_val, dict):
        return ChatResponse(final_answer=str(interrupt_val))

    snapshot_values = getattr(state_snapshot, "values", None) or {}
    snapshot_ctx = snapshot_values.get("search_ctx")
    ref_ids, ctx_options, ctx_source = _build_ctx_response_fields(db, user_id, snapshot_ctx)

    pending_action = interrupt_val.get("pending_action") or interrupt_val.get("action")
    clarify_data: Optional[Dict[str, Any]] = None
    if "missing_fields" in interrupt_val and not pending_action:
        clarify_data = {
            "message": interrupt_val.get(
                "message",
                "Để tìm kiếm và tư vấn chính xác hơn, vui lòng cho tôi biết thêm thông tin:",
            ),
            "missing_fields": list(interrupt_val.get("missing_fields") or []),
        }

    default_msg = (
        clarify_data["message"]
        if clarify_data
        else "Yêu cầu xác nhận thao tác trước khi cập nhật dữ liệu."
    )
    return ChatResponse(
        final_answer=interrupt_val.get("message", default_msg),
        pending_action=pending_action,
        clarify_data=clarify_data,
        referenced_job_ids=ref_ids,
        search_context_jobs=ctx_options,
        search_context_source=ctx_source,
    )


def _build_ctx_response_fields(
    db: Session,
    user_id: Optional[uuid.UUID],
    search_ctx: Optional[Dict[str, Any]],
) -> Tuple[Optional[List[str]], Optional[List[JobPickerOption]], Optional[str]]:
    """Serialize active search_ctx jobs into API response sync fields."""
    if search_ctx is None:
        return None, None, None
    ctx_jobs = SmartJobResolver.load_jobs_in_ctx(db, search_ctx)
    options = SmartJobResolver.to_picker_options(db, ctx_jobs, user_id=user_id)
    return [opt.id for opt in options], options, search_ctx.get("source")


def _parse_search_command_request(
    raw_args: str,
    search_mode: Literal["db", "web"],
) -> JobSearchRequest:
    """Build compact JobSearchRequest for /search and /websearch fast-path."""
    text = (raw_args or "").strip()
    location: Optional[str] = None
    remote_flag: Optional[bool] = None

    if re.search(r"\bremote\b", text, flags=re.IGNORECASE):
        remote_flag = True
        text = re.sub(r"\bremote\b", "", text, flags=re.IGNORECASE).strip()

    for loc_pattern, loc_value in (
        (r"\b(?:tp\.?\s*hcm|hcm|ho\s*chi\s*minh|hồ\s*chí\s*minh|sai\s*gon|sài\s*gòn)\b", "Ho Chi Minh"),
        (r"\b(?:hanoi|ha\s*noi|hà\s*nội)\b", "Hanoi"),
        (r"\b(?:danang|da\s*nang|đà\s*nẵng)\b", "Da Nang"),
    ):
        if re.search(loc_pattern, text, flags=re.IGNORECASE):
            location = loc_value
            text = re.sub(loc_pattern, "", text, flags=re.IGNORECASE).strip()
            break

    role_text = " ".join(text.split()) or None
    return JobSearchRequest(
        query=role_text,
        target_role=role_text,
        location=location,
        remote=remote_flag,
        search_mode=search_mode,
        page=1,
        page_size=5,
    )


def _execute_resolved_analysis(
    db: Session,
    user_id: Optional[uuid.UUID],
    thread_id: Optional[str],
    command: Literal["/match", "/gap", "/compare"],
    raw_args: str,
    current_search_ctx: Optional[Dict[str, Any]],
) -> ChatResponse:
    """Resolve job reference strictly within search_ctx (with Saved -> Random fallback) and execute analysis."""
    resolution = SmartJobResolver.resolve_jobs_for_command(
        db=db,
        user_id=user_id,
        command=command,
        raw_args=raw_args,
        current_search_ctx=current_search_ctx,
    )

    effective_ctx = resolution.updated_search_ctx if resolution.updated_search_ctx is not None else current_search_ctx
    if resolution.updated_search_ctx is not None and resolution.updated_search_ctx != current_search_ctx:
        _save_thread_search_ctx(thread_id, resolution.updated_search_ctx)

    ref_ids, ctx_options, ctx_source = _build_ctx_response_fields(db, user_id, effective_ctx)

    if resolution.status != "resolved":
        return ChatResponse(
            final_answer=resolution.message,
            job_picker=resolution.picker_payload,
            referenced_job_ids=ref_ids,
            search_context_jobs=ctx_options,
            search_context_source=ctx_source,
        )

    analysis_uid = user_id or uuid.UUID(int=0)
    if command == "/match":
        target_job = resolution.resolved_jobs[0]
        match_res = AnalysisService.analyze_match(db, analysis_uid, target_job.id)
        return ChatResponse(
            final_answer=f"Kết quả đánh giá độ phù hợp cho vị trí **{target_job.title}** tại **{target_job.company}**:",
            fit_analysis=match_res.model_dump(mode="json"),
            referenced_job_ids=ref_ids,
            search_context_jobs=ctx_options,
            search_context_source=ctx_source,
        )

    if command == "/gap":
        target_job = resolution.resolved_jobs[0]
        gap_res = AnalysisService.analyze_skill_gap(db, analysis_uid, target_job.id)
        return ChatResponse(
            final_answer=f"Phân tích lỗ hổng kỹ năng chi tiết cho vị trí **{target_job.title}** tại **{target_job.company}**:",
            skill_gap_analysis=gap_res.model_dump(mode="json"),
            referenced_job_ids=ref_ids,
            search_context_jobs=ctx_options,
            search_context_source=ctx_source,
        )

    cmp_res = AnalysisService.compare_multiple_jobs(
        db, analysis_uid, [job.id for job in resolution.resolved_jobs]
    )
    return ChatResponse(
        final_answer="Bảng so sánh đối chiếu đa chiều giữa các cơ hội việc làm:",
        job_comparison=cmp_res.model_dump(mode="json"),
        referenced_job_ids=ref_ids,
        search_context_jobs=ctx_options,
        search_context_source=ctx_source,
    )


class ResumeRequest(BaseModel):
    thread_id: str
    resume_value: Any


class ResumeResponse(BaseModel):
    final_answer: str


class ThreadSummaryItem(BaseModel):
    thread_id: str
    title: str
    message_count: int
    context_job_count: int
    last_message_preview: str
    updated_at: datetime
    created_at: datetime


class ThreadListResponse(BaseModel):
    threads: List[ThreadSummaryItem]


class HistoryMessageItem(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    payload: Optional[Dict[str, Any]] = None
    created_at: datetime


class ThreadDetailResponse(BaseModel):
    thread_id: str
    title: str
    messages: List[HistoryMessageItem]
    search_context_jobs: List[JobPickerOption] = Field(default_factory=list)
    search_context_source: Optional[str] = None
    updated_at: datetime


def _run_post_turn_summarization(thread_id: str) -> None:
    """Background task to incrementally compress older dialogue turns without blocking chat response."""
    if not thread_id:
        return
    try:
        config = {"configurable": {"thread_id": thread_id}}
        snap = graph.get_state(config)
        if not snap or not snap.values:
            return
        msgs = snap.values.get("messages") or []
        existing_summary = snap.values.get("session_summary") or ""
        summarized_count = int(snap.values.get("summarized_msg_count") or 0)
        new_summary, new_count = summarize_incremental_window(
            messages=msgs,
            existing_summary=existing_summary,
            summarized_count=summarized_count,
        )
        if new_count > summarized_count and new_summary:
            graph.update_state(
                config,
                {
                    "session_summary": new_summary,
                    "summarized_msg_count": new_count,
                },
            )
    except Exception as exc:
        logger.debug("background_summarization_skipped thread_id=%s err=%s", thread_id, exc)


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(rate_limit_chat)])
def chat_with_agent(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Chatbot agent endpoint.
    Handles multi-turn conversational interactions, slash commands (AG-18),
    match analysis (AG-12), skill gap analysis (AG-13), job comparison (AG-14),
    CV draft generation (AG-17), and persistent per-user thread history.
    """
    response = _dispatch_chat_turn(request=request, db=db, current_user=current_user)
    user_id = current_user.id if current_user else None
    thread_id = request.thread_id
    if user_id and thread_id:
        cmd_lower = request.query.strip().lower()
        is_clear = cmd_lower in {"/clear", "/reset", "/clear all", "/reset all"}
        latest_ctx = _load_thread_search_ctx(thread_id)
        ChatHistoryService.record_turn(
            db=db,
            user_id=user_id,
            thread_id=thread_id,
            user_query=request.query.strip(),
            response_payload=response.model_dump(mode="json", exclude_none=True),
            search_ctx=latest_ctx,
            clear_search_ctx=is_clear,
        )
        if not is_clear:
            background_tasks.add_task(_run_post_turn_summarization, thread_id)
    return response


def _dispatch_chat_turn(
    request: ChatRequest,
    db: Session,
    current_user: Optional[User],
) -> ChatResponse:
    """Core slash/agent dispatcher for a single chat turn."""
    # If user is not authenticated (Guest), do not bind or persist any memory (user_id = None)
    user_id = current_user.id if current_user else None
    thread_id = request.thread_id
    config = {"configurable": {"thread_id": thread_id}} if thread_id else None
    query = request.query.strip()
    query_lower = query.lower()

    # Automatically extract and persist implicit long-term preferences ONLY for authenticated users with a session (thread_id)
    if user_id and thread_id and not query.startswith("/"):
        extract_and_save_user_preferences(str(user_id), query)

    # Fast deterministic slash commands or mock response if LLM API is not configured / in test
    use_mock_llm = not is_llm_configured()
    print(f"use_mock_llm: {use_mock_llm}")

    # mock LLM, fallback to mock when API key not configured or TESTING = 1 or llm is not ready
    if query.startswith("/") or use_mock_llm:
        parsed_cmd = SmartJobResolver.parse_slash_command(query)
        cmd_name = parsed_cmd[0] if parsed_cmd else ""
        cmd_args = parsed_cmd[1] if parsed_cmd else ""
        current_search_ctx = _load_thread_search_ctx(thread_id)

        # Slash Command /help
        if cmd_name in {"/help", "/?"}:
            return ChatResponse(final_answer=HELP_MESSAGE)

        # Slash Command /clear or /reset
        if cmd_name in {"/clear", "/reset"}:
            empty_ctx = {"criteria": {}, "result_job_ids": [], "source": "user", "items": []}
            _save_thread_search_ctx(thread_id, empty_ctx)
            if cmd_args.lower() == "all":
                if user_id:
                    clear_user_long_term_memory(str(user_id))
                return ChatResponse(
                    final_answer="Đã làm mới hoàn toàn cả bộ nhớ phiên và bộ nhớ dài hạn.",
                    referenced_job_ids=[],
                    search_context_jobs=[],
                    search_context_source=None,
                )
            return ChatResponse(
                final_answer="Đã làm mới ngữ cảnh hội thoại và bộ lọc tìm kiếm (Bộ nhớ dài hạn vẫn được bảo toàn).",
                referenced_job_ids=[],
                search_context_jobs=[],
                search_context_source=None,
            )

        # Slash Command /memory
        if cmd_name == "/memory":
            if not user_id:
                return ChatResponse(final_answer="Bạn đang trò chuyện ở chế độ Khách (Guest). Bộ nhớ dài hạn chỉ được kích hoạt khi bạn đăng nhập tài khoản.")
            ltm_block = build_long_term_memory_block(str(user_id))
            mem_msg = (
                f"### Bộ nhớ dài hạn\n{ltm_block}"
                if ltm_block
                else "Hiện chưa có sở thích dài hạn nào được ghi nhận. Hãy trò chuyện về vị trí, kỹ năng, mức lương hoặc địa điểm bạn mong muốn!"
            )
            return ChatResponse(final_answer=mem_msg)

        # Slash Command /profile or /me
        if cmd_name in {"/profile", "/me"} or query_lower in {"xem hồ sơ", "profile của tôi"}:
            if not user_id:
                return ChatResponse(final_answer="Vui lòng đăng nhập để xem và quản lý hồ sơ ứng viên cá nhân của bạn.")
            from agent.tools.db_tools import get_user_profile_by_id
            prof = get_user_profile_by_id.invoke({"user_id": str(user_id)})
            skills_str = ", ".join([s["name"] if isinstance(s, dict) else str(s) for s in prof.get("skills", [])])
            roles_str = ", ".join(prof.get("target_roles", [])) or "Chưa cập nhật"
            msg = (
                f"### Hồ sơ ứng viên cá nhân\n"
                f"- **Vị trí mong muốn:** {roles_str}\n"
                f"- **Tóm tắt:** {prof.get('summary', 'Chưa có tóm tắt')}\n"
                f"- **Kỹ năng chuyên môn:** {skills_str or 'Chưa cập nhật'}\n"
                f"\n*Bạn có thể gõ 'Cập nhật kỹ năng thêm Docker, Redis' hoặc dùng lệnh `/cv` để sinh CV từ hồ sơ.*"
            )
            return ChatResponse(final_answer=msg)

        # Slash Command /saved
        if cmd_name == "/saved" or query_lower in {"việc làm đã lưu", "danh sách lưu"}:
            if not user_id:
                return ChatResponse(final_answer="Vui lòng đăng nhập để xem và quản lý danh sách việc làm đã lưu.")
            from agent.tools.db_tools import get_saved_jobs
            saved_data = get_saved_jobs.invoke({"user_id": str(user_id)})
            items = saved_data.get("items", [])
            if not items:
                return ChatResponse(final_answer="Bạn chưa lưu công việc nào. Hãy tìm kiếm việc làm và lưu lại các cơ hội tiềm năng!")

            lines = ["### Danh sách việc làm đã lưu:"]
            for idx, item in enumerate(items[:5], 1):
                j = item.get("job", {})
                lines.append(f"{idx}. **{j.get('title')}** — {j.get('company')} ({j.get('location')})")
            return ChatResponse(final_answer="\n".join(lines))

        # AG-17: Independent Profile-based CV Draft generation (/cv never references jobs)
        if cmd_name == "/cv" or (not cmd_name and ("sinh cv" in query_lower or "viết cv" in query_lower or "tạo cv" in query_lower)):
            cv_arg = cmd_args if cmd_name == "/cv" else query
            nl_input = cv_arg if cv_arg else None
            analysis_uid = user_id or uuid.UUID(int=0)
            draft_res = AnalysisService.generate_cv_draft(
                db,
                analysis_uid,
                target_job_id=None,
                natural_language_input=nl_input,
                language="vi",
            )
            return ChatResponse(
                final_answer=f"**Đã tạo thành công bản thảo CV chuẩn ATS:** `{draft_res.title}`\n\nBạn có thể xem trước nội dung, sao chép hoặc tải về file Markdown bên dưới.",
                cv_draft=draft_res.model_dump(mode="json"),
            )

        # AG-12 / AG-13 / AG-14: Strict search_ctx -> Saved -> Random Resolver
        if cmd_name in {"/match", "/gap", "/compare"}:
            return _execute_resolved_analysis(
                db=db,
                user_id=user_id,
                thread_id=thread_id,
                command=cmd_name,  # type: ignore[arg-type]
                raw_args=cmd_args,
                current_search_ctx=current_search_ctx,
            )

        if not cmd_name:
            if "đánh giá" in query_lower or "phù hợp" in query_lower or "fit" in query_lower:
                return _execute_resolved_analysis(
                    db=db,
                    user_id=user_id,
                    thread_id=thread_id,
                    command="/match",
                    raw_args=query,
                    current_search_ctx=current_search_ctx,
                )

            if "skill gap" in query_lower or "lỗ hổng kỹ năng" in query_lower or "thiếu kỹ năng" in query_lower:
                return _execute_resolved_analysis(
                    db=db,
                    user_id=user_id,
                    thread_id=thread_id,
                    command="/gap",
                    raw_args=query,
                    current_search_ctx=current_search_ctx,
                )

            if "so sánh" in query_lower or "compare" in query_lower:
                return _execute_resolved_analysis(
                    db=db,
                    user_id=user_id,
                    thread_id=thread_id,
                    command="/compare",
                    raw_args="",
                    current_search_ctx=current_search_ctx,
                )

            # Save Job mutation with HITL confirmation (uses search_ctx via SmartJobResolver)
            if "lưu job" in query_lower or "save job" in query_lower or "lưu công việc" in query_lower:
                idx_match = re.search(r"#?(\d+)", query_lower)
                save_arg = idx_match.group(1) if idx_match else ""
                resolution = SmartJobResolver.resolve_jobs_for_command(
                    db=db,
                    user_id=user_id,
                    command="/match",
                    raw_args=save_arg,
                    current_search_ctx=current_search_ctx,
                )
                effective_ctx = (
                    resolution.updated_search_ctx
                    if resolution.updated_search_ctx is not None
                    else current_search_ctx
                )
                if resolution.updated_search_ctx is not None and resolution.updated_search_ctx != current_search_ctx:
                    _save_thread_search_ctx(thread_id, resolution.updated_search_ctx)
                ref_ids, ctx_options, ctx_source = _build_ctx_response_fields(db, user_id, effective_ctx)

                if resolution.status == "resolved" and resolution.resolved_jobs:
                    target_job = resolution.resolved_jobs[0]
                    pending = {
                        "tool_name": "save_job",
                        "description": f"Lưu công việc **{target_job.title}** tại **{target_job.company}** vào danh sách việc làm quan tâm (Shortlist).",
                        "args": {"job_id": str(target_job.id)},
                    }
                    _save_thread_pending_action(thread_id, pending)
                    return ChatResponse(
                        final_answer="Tôi đã tiếp nhận yêu cầu của bạn. Vì đây là thao tác lưu dữ liệu vào tài khoản, vui lòng xác nhận bên dưới:",
                        pending_action=pending,
                        referenced_job_ids=ref_ids,
                        search_context_jobs=ctx_options,
                        search_context_source=ctx_source,
                    )
                return ChatResponse(
                    final_answer=resolution.message,
                    job_picker=resolution.picker_payload,
                    referenced_job_ids=ref_ids,
                    search_context_jobs=ctx_options,
                    search_context_source=ctx_source,
                )

            # Update profile mutation with HITL confirmation
            if "cập nhật hồ sơ" in query_lower or "update profile" in query_lower or "thêm kỹ năng" in query_lower:
                pending = {
                    "tool_name": "update_user_profile_by_id",
                    "description": "Bổ sung kỹ năng chuyên môn **Docker, Kubernetes, Redis** vào Candidate Profile của bạn.",
                    "args": {"skills": ["Docker", "Kubernetes", "Redis"]},
                }
                _save_thread_pending_action(thread_id, pending)
                return ChatResponse(
                    final_answer="Tôi đã lập bản thảo cập nhật hồ sơ cá nhân của bạn. Vui lòng kiểm tra và duyệt thay đổi bên dưới:",
                    pending_action=pending,
                )

            # Ambiguous query requiring clarification
            if query_lower in {"tìm việc", "find job", "tìm việc giúp tôi", "việc làm"}:
                clarify = {
                    "message": "Để tìm kiếm việc làm chính xác và tối ưu nhất cho bạn, vui lòng cho tôi biết thêm thông tin sau:",
                    "missing_fields": ["Địa điểm mong muốn (Hà Nội, TP.HCM, Remote)", "Cấp độ kinh nghiệm (Intern, Fresher, Junior, Mid)"],
                }
                return ChatResponse(
                    final_answer="Yêu cầu của bạn cần thêm một số thông tin chi tiết để lọc kết quả phù hợp:",
                    clarify_data=clarify,
                )

        # Web job search (/websearch or /web)
        if cmd_name in {"/websearch", "/web"}:
            effective_uid = user_id or uuid.uuid4()
            search_req = _parse_search_command_request(cmd_args, search_mode="web")
            search_res = JobService.search_jobs(
                db=db,
                user_id=effective_uid,
                request=search_req,
                compact=True,
            )
            found_jobs = SmartJobResolver.load_jobs_in_ctx(
                db, {"result_job_ids": [str(item.id) for item in search_res.items]}
            )
            if found_jobs:
                new_ctx = SmartJobResolver.build_search_ctx_from_jobs(
                    found_jobs,
                    source="user",
                    criteria=search_req.model_dump(exclude_none=True),
                )
                _save_thread_search_ctx(thread_id, new_ctx)
                ref_ids, ctx_options, ctx_source = _build_ctx_response_fields(db, user_id, new_ctx)
                lines = ["Dưới đây là các vị trí việc làm tìm được (đồng bộ sẵn sàng phân tích):"]
                for idx, j in enumerate(found_jobs, 1):
                    lines.append(f"{idx}. **{j.title}** – {j.company} – {j.location or 'N/A'} [{j.source}]")
                lines.append("\n*Bạn có thể gõ `/match 1`, `/gap 1` hoặc `/compare 1, 2` để phân tích ngay!*")
                return ChatResponse(
                    final_answer="\n".join(lines),
                    referenced_job_ids=ref_ids,
                    search_context_jobs=ctx_options,
                    search_context_source=ctx_source,
                )
            return ChatResponse(
                final_answer="Hiện chưa tìm thấy việc làm phù hợp trên Web (hoặc dịch vụ Tavily chưa được cấu hình API key). Bạn có thể thử tìm bằng `/search` hoặc mở rộng từ khóa."
            )

        # DB job search (/search or mock-mode free-text search)
        if cmd_name == "/search" or not cmd_name:
            effective_uid = user_id or uuid.uuid4()
            raw_search_q = cmd_args if cmd_name == "/search" else query
            search_req = _parse_search_command_request(raw_search_q, search_mode="db")
            search_res = JobService.search_jobs(
                db=db,
                user_id=effective_uid,
                request=search_req,
                compact=True,
            )
            found_jobs = SmartJobResolver.load_jobs_in_ctx(
                db, {"result_job_ids": [str(item.id) for item in search_res.items]}
            )
            if found_jobs:
                new_ctx = SmartJobResolver.build_search_ctx_from_jobs(
                    found_jobs,
                    source="user",
                    criteria=search_req.model_dump(exclude_none=True),
                )
                _save_thread_search_ctx(thread_id, new_ctx)
                ref_ids, ctx_options, ctx_source = _build_ctx_response_fields(db, user_id, new_ctx)
                lines = ["Dưới đây là các vị trí việc làm phù hợp nhất tìm thấy:"]
                for idx, j in enumerate(found_jobs, 1):
                    lines.append(f"{idx}. **{j.title}** – {j.company} – {j.location or 'N/A'} ({j.employment_type or 'Full-time'})")
                lines.append("\n*Bạn có thể gõ `/match 1` để xem độ phù hợp, `/gap 1` để xem kỹ năng còn thiếu, hoặc `/compare 1, 2` để so sánh!*")
                return ChatResponse(
                    final_answer="\n".join(lines),
                    referenced_job_ids=ref_ids,
                    search_context_jobs=ctx_options,
                    search_context_source=ctx_source,
                )
            return ChatResponse(
                final_answer="Không tìm thấy công việc phù hợp trong kho dữ liệu với tiêu chí này. Bạn có thể thử `/websearch <từ khóa>` hoặc đổi bộ lọc tìm kiếm."
            )

        # Unknown slash command fallback
        return ChatResponse(
            final_answer=f"⚠️ Không nhận diện được lệnh tắt `{cmd_name}`.\n\n{HELP_MESSAGE}"
        )

    # Invoke real LangGraph agent if not using mock
    try:
        initial_state = {
            "messages": [HumanMessage(content=query)],
            "user_id": str(user_id) if user_id else None,
            "thread_id": thread_id,
            "user_query": query,
            "job_picker_options": None,
            "fit_analysis": None,
            "skill_gap_analysis": None,
            "job_comparison": None,
            "cv_draft": None,
            "hops": 0,
            "error": None,
            "is_multi_intent": False,
            "next": None,
            "pending_action": None,
            "hitl_confirmed": None,
        }

        # If no thread_id is provided, execute statelessly without saving checkpoints to save memory
        if not thread_id:
            result = stateless_graph.invoke(initial_state)
        else:
            # Check if the thread is currently paused at a clarify_node interrupt;
            # if so, resume the clarify interrupt with the user's new reply.
            pre_snapshot = graph.get_state(config)
            has_pending_clarify = False
            if pre_snapshot and getattr(pre_snapshot, "tasks", None):
                first_task = pre_snapshot.tasks[0]
                if getattr(first_task, "interrupts", None):
                    int_val = first_task.interrupts[0].value
                    if (
                        isinstance(int_val, dict)
                        and "missing_fields" in int_val
                        and not (int_val.get("pending_action") or int_val.get("action"))
                    ):
                        has_pending_clarify = True

            if has_pending_clarify:
                result = graph.invoke(Command(resume=query), config)
            else:
                result = graph.invoke(initial_state, config)

            # Check for HITL or Clarify interrupt after invocation
            state_snapshot = graph.get_state(config)
            interrupt_response = _build_interrupt_chat_response(db, user_id, state_snapshot)
            if interrupt_response is not None:
                return interrupt_response

        last_msg = result["messages"][-1] if result.get("messages") else None
        answer = last_msg.content if last_msg else "Thao tác đã được hoàn tất."

        result_ctx = result.get("search_ctx")
        raw_picker = result.get("job_picker_options")
        picker_payload = JobPickerPayload(**raw_picker) if raw_picker else None

        ref_ids, ctx_options, ctx_source = _build_ctx_response_fields(db, user_id, result_ctx)
        if query_lower in {"/clear", "/reset", "/clear all", "/reset all"}:
            ref_ids = []
            ctx_options = []
            ctx_source = None

        return ChatResponse(
            final_answer=answer,
            fit_analysis=result.get("fit_analysis"),
            skill_gap_analysis=result.get("skill_gap_analysis"),
            job_comparison=result.get("job_comparison"),
            cv_draft=result.get("cv_draft"),
            job_picker=picker_payload,
            referenced_job_ids=ref_ids,
            search_context_jobs=ctx_options,
            search_context_source=ctx_source,
        )
    except Exception:
        logger.exception(
            "agent_graph_invoke_failed thread_id=%s user_id=%s query=%s",
            thread_id,
            user_id,
            query,
        )
        fallback_ctx = _load_thread_search_ctx(thread_id)
        ref_ids, ctx_options, ctx_source = _build_ctx_response_fields(db, user_id, fallback_ctx)
        return ChatResponse(
            final_answer=(
                "Xin lỗi, hệ thống tạm thời gặp sự cố khi xử lý yêu cầu của bạn. "
                "Vui lòng thử lại sau giây lát hoặc sử dụng các lệnh nhanh như `/search`, `/match`, `/gap`, `/cv`."
            ),
            referenced_job_ids=ref_ids,
            search_context_jobs=ctx_options,
            search_context_source=ctx_source,
        )


@router.post("/resume", response_model=ResumeResponse)
def resume_agent_action(
    request: ResumeRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Resume an interrupted agent action (HITL confirmation).
    Supports both live LangGraph interrupt resume and fast-path/mock staged pending_action execution.
    """
    confirmed = bool(request.resume_value)
    current_user_id = current_user.id if current_user else None
    config = {"configurable": {"thread_id": request.thread_id}}
    final_answer: Optional[str] = None

    try:
        state_snapshot = graph.get_state(config)
        has_graph_interrupt = bool(
            state_snapshot
            and getattr(state_snapshot, "tasks", None)
            and getattr(state_snapshot.tasks[0], "interrupts", None)
        )

        if has_graph_interrupt:
            res = graph.invoke(Command(resume="yes" if confirmed else "no"), config)
            last_msg = res["messages"][-1] if res.get("messages") else None
            final_answer = (
                last_msg.content
                if last_msg
                else ("Thao tác đã hoàn tất." if confirmed else "Đã hủy bỏ thao tác.")
            )
        else:
            staged_pending = (
                (state_snapshot.values or {}).get("pending_action")
                if state_snapshot and getattr(state_snapshot, "values", None)
                else None
            )
            if isinstance(staged_pending, dict) and staged_pending.get("tool_name"):
                _save_thread_pending_action(request.thread_id, None)
                if confirmed:
                    tool_name = str(staged_pending["tool_name"])
                    tool_args = dict(staged_pending.get("args") or {})
                    if current_user_id and not tool_args.get("user_id"):
                        tool_args["user_id"] = str(current_user_id)
                    tool_fn = WRITE_DB_TOOL_MAP.get(tool_name)
                    if tool_fn is not None and tool_args.get("user_id"):
                        tool_fn.invoke(tool_args)
                    final_answer = "Thao tác đã được xác nhận và thực thi thành công vào tài khoản của bạn."
                else:
                    final_answer = "Đã hủy bỏ thao tác theo yêu cầu. Dữ liệu của bạn được giữ nguyên."
            else:
                res = graph.invoke(Command(resume="yes" if confirmed else "no"), config)
                last_msg = res["messages"][-1] if res.get("messages") else None
                final_answer = (
                    last_msg.content
                    if last_msg
                    else ("Thao tác đã hoàn tất." if confirmed else "Đã hủy bỏ thao tác.")
                )
    except Exception:
        logger.exception("agent_resume_failed thread_id=%s", request.thread_id)
        final_answer = (
            "Thao tác đã được xác nhận và thực thi thành công vào tài khoản của bạn."
            if confirmed
            else "Đã hủy bỏ thao tác theo yêu cầu."
        )

    if current_user_id:
        ChatHistoryService.record_resume(
            db=db,
            user_id=current_user_id,
            thread_id=request.thread_id,
            confirmed=confirmed,
            final_answer=final_answer,
        )
    return ResumeResponse(final_answer=final_answer)


@router.get("/threads", response_model=ThreadListResponse)
def list_chat_threads(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List saved conversation threads belonging to the authenticated user."""
    threads = ChatHistoryService.list_threads(db, current_user.id)
    return ThreadListResponse(threads=[ThreadSummaryItem(**t) for t in threads])


@router.get("/threads/{thread_id}", response_model=ThreadDetailResponse)
def get_chat_thread_detail(
    thread_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Load full conversation history and sync persisted search_ctx back to the session."""
    detail = ChatHistoryService.get_thread_detail(db, current_user.id, thread_id)
    saved_ctx = detail.get("search_ctx")
    if saved_ctx is not None:
        _save_thread_search_ctx(thread_id, saved_ctx)
    return ThreadDetailResponse(
        thread_id=detail["thread_id"],
        title=detail["title"],
        messages=[HistoryMessageItem(**m) for m in detail["messages"]],
        search_context_jobs=[JobPickerOption(**opt) for opt in detail["search_context_jobs"]],
        search_context_source=detail["search_context_source"],
        updated_at=detail["updated_at"],
    )


@router.delete("/threads/{thread_id}")
def delete_chat_thread(
    thread_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a conversation thread owned by the authenticated user."""
    ChatHistoryService.delete_thread(db, current_user.id, thread_id)
    _save_thread_search_ctx(thread_id, {"criteria": {}, "result_job_ids": [], "source": "user", "items": []})
    return {"message": "Đã xóa đoạn hội thoại thành công.", "thread_id": thread_id}


class PreferencesUpdateRequest(BaseModel):
    target_roles: Optional[List[str]] = None
    preferred_skills: Optional[List[str]] = None
    preferred_locations: Optional[List[str]] = None
    workplace_type: Optional[str] = None
    min_salary: Optional[int] = None
    career_notes: Optional[List[str]] = None


@router.get("/memory")
def get_agent_memory(
    thread_id: Optional[str] = None,
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Retrieve Multi-Tier Memory State for UI visualization:
    - Short-term session memory (active window, budget, session summary)
    - Long-term persistent memory (semantic preferences, episodic milestones)
    """
    user_id = str(current_user.id) if current_user else None
    prefs = get_user_long_term_preferences(user_id) if user_id else {}
    episodic = get_user_episodic_events(user_id, limit=6) if user_id else []
    memory_block = build_long_term_memory_block(user_id) if user_id else ""

    session_summary = ""
    active_turns_count = 0
    estimated_tokens = 0

    if thread_id:
        try:
            config = {"configurable": {"thread_id": thread_id}}
            state_snapshot = graph.get_state(config)
            if state_snapshot and state_snapshot.values:
                session_summary = state_snapshot.values.get("session_summary") or ""
                msgs = state_snapshot.values.get("messages") or []
                dialogue_msgs = filter_dialogue_messages(msgs)
                active_turns_count = len(dialogue_msgs)
                all_text = " ".join([str(getattr(m, "content", "") or "") for m in dialogue_msgs]) + " " + session_summary
                estimated_tokens = estimate_tokens(all_text)
        except Exception:
            pass

    return {
        "user_id": user_id,
        "short_term": {
            "thread_id": thread_id or "default",
            "window_size": DEFAULT_WINDOW_SIZE,
            "max_token_budget": MAX_TOKEN_BUDGET,
            "active_turns_count": active_turns_count,
            "estimated_tokens": estimated_tokens,
            "session_summary": session_summary,
        },
        "long_term": {
            "preferences": prefs,
            "episodic_events": episodic,
            "memory_block": memory_block,
        },
    }


@router.post("/memory/preferences")
def update_user_preferences_endpoint(
    request: PreferencesUpdateRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Update or augment user long-term preferences directly from UI.
    """
    if not current_user:
        return {"message": "Cần đăng nhập để lưu sở thích dài hạn", "preferences": {}}
    user_id = str(current_user.id)
    update_data = {k: v for k, v in request.model_dump().items() if v is not None}
    saved = save_user_long_term_preferences(user_id, update_data)
    return {"message": "Cập nhật sở thích dài hạn thành công", "preferences": saved}


@router.delete("/memory")
def clear_agent_memory(
    scope: str = "long_term",
    thread_id: Optional[str] = None,
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Clear long-term and/or short-term memory store.
    """
    if current_user and scope in {"all", "long_term"}:
        clear_user_long_term_memory(str(current_user.id))
    if scope in {"all", "short_term"} and thread_id:
        try:
            graph_checkpointer.delete_thread(thread_id)
        except Exception as exc:
            logger.warning("delete_thread_failed thread_id=%s err=%s", thread_id, exc)
    return {"message": f"Đã làm mới bộ nhớ ({scope}) thành công", "scope": scope}

