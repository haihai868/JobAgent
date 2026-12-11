import asyncio
import json
import logging
import re
import threading
import time
import uuid
from typing import Any, AsyncIterator, Callable, Dict, List, Literal, Optional, Tuple
from fastapi import BackgroundTasks, Request
from sqlalchemy.orm import Session
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command

from agent.checkpoint_adapter import get_checkpoint_adapter
from agent.graph import graph, stateless_graph, memory as default_checkpointer
from agent.agents.supervisor import HELP_MESSAGE
from agent.agents.write_db_agent import (
    TOOL_MAP as WRITE_DB_TOOL_MAP,
    _parse_confirmation,
    _format_hitl_execution_reply,
)
from agent.memory import (
    DEFAULT_WINDOW_SIZE,
    MAX_TOKEN_BUDGET,
    build_long_term_memory_block,
    clear_user_long_term_memory,
    estimate_tokens,
    extract_and_save_user_preferences,
    filter_dialogue_messages,
    get_user_episodic_events,
    get_user_long_term_preferences,
    save_user_long_term_preferences,
    summarize_incremental_window,
)
from app.core import database as db_module
from app.core.database import use_db_session
from app.core.exceptions import BadRequestError, ForbiddenError, InternalServerError, UnauthorizedError
from app.core.stream_progress import stream_progress_context
from app.core.text_utils import extract_skill_names, extract_text_content
from app.integrations.llm import get_active_llm_info, is_llm_configured
from app.models.ai_log import AIExecutionStatus, AIRouteType
from app.models.chat_history import ConversationThread
from app.models.user import User
from app.schemas.agent import (
    ChatRequest,
    ChatResponse,
    HistoryMessageItem,
    PreferencesUpdateRequest,
    ResumeRequest,
    ResumeResponse,
    ThreadDetailResponse,
)
from app.schemas.job import JobSearchRequest
from app.services.ai_telemetry_service import (
    AITelemetryCallback,
    AITelemetryService,
    classify_ai_exception,
    telemetry_callback_context,
)
from app.services.analysis_service import AnalysisService
from app.services.chat_history_service import ChatHistoryService
from app.services.job_service import JobService
from app.services.smart_job_resolver import JobPickerOption, JobPickerPayload, SmartJobResolver

logger = logging.getLogger(__name__)

_THREAD_SUMMARIZATION_LOCKS: Dict[str, threading.Lock] = {}
_THREAD_LOCKS_GUARD = threading.Lock()
_SKILL_PREFIX_PATTERN = re.compile(
    r"(?:thêm\s+kỹ\s+năng|bổ\s+sung\s+kỹ\s+năng|cập\s+nhật\s+(?:hồ\s+sơ|kỹ\s+năng)|update\s+profile|add\s+skills?|skills?)\s*[:\-]?\s*(.+)$",
    flags=re.IGNORECASE,
)


def _get_thread_lock(thread_id: str) -> threading.Lock:
    with _THREAD_LOCKS_GUARD:
        lock = _THREAD_SUMMARIZATION_LOCKS.get(thread_id)
        if lock is None:
            lock = threading.Lock()
            _THREAD_SUMMARIZATION_LOCKS[thread_id] = lock
        return lock


def _same_user_id(raw_uid: Any, user_id: uuid.UUID) -> bool:
    if not raw_uid:
        return False
    try:
        return uuid.UUID(str(raw_uid).strip()) == user_id
    except (ValueError, TypeError):
        return False


def assert_thread_access(
    db: Session,
    thread_id: Optional[str],
    current_user: Optional[User],
) -> None:
    """
    Verify authenticated ownership of `thread_id` against ConversationThread and LangGraph checkpoints.
    Raises UnauthorizedError (401) when unauthenticated, ForbiddenError (403) when owned by another user.
    """
    if not thread_id or not str(thread_id).strip():
        return

    if not current_user:
        raise UnauthorizedError(
            "Vui lòng đăng nhập để truy cập phiên hội thoại này.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    tid = str(thread_id).strip()
    thread_row = (
        db.query(ConversationThread)
        .filter(ConversationThread.thread_id == tid)
        .first()
    )
    if thread_row is not None:
        if thread_row.user_id != current_user.id:
            raise ForbiddenError("Bạn không có quyền truy cập phiên hội thoại này.")
        return

    vals = get_checkpoint_adapter().get_state_values(tid)
    if vals:
        if not _same_user_id(vals.get("user_id"), current_user.id):
            raise ForbiddenError("Bạn không có quyền truy cập phiên hội thoại này.")


class AgentChatService:
    """Application service orchestrating Chatbot AI turns, HITL resume, thread sync, and memory."""

    @staticmethod
    def _load_thread_search_ctx(
        thread_id: Optional[str],
        graph_runner: Any = None,
    ) -> Optional[Dict[str, Any]]:
        """Read persisted search_ctx for the current thread from LangGraph checkpointer."""
        if not thread_id:
            return None
        try:
            runner = graph_runner or graph
            snapshot = runner.get_state({"configurable": {"thread_id": thread_id}})
            if snapshot and snapshot.values:
                return snapshot.values.get("search_ctx")
        except Exception as exc:
            logger.debug("load_thread_search_ctx_skipped thread_id=%s err=%s", thread_id, exc)
        return None

    @staticmethod
    def _update_thread_state(
        thread_id: Optional[str],
        updates: Dict[str, Any],
        user_id: Optional[uuid.UUID] = None,
        graph_runner: Any = None,
    ) -> None:
        """Persist state updates into LangGraph checkpointer under a consistent node tag."""
        if not thread_id:
            return
        try:
            runner = graph_runner or graph
            payload = dict(updates)
            if user_id is not None:
                payload["user_id"] = str(user_id)
            runner.update_state(
                {"configurable": {"thread_id": thread_id}},
                payload,
                as_node="supervisor",
            )
        except Exception as exc:
            logger.debug("update_thread_state_skipped thread_id=%s err=%s", thread_id, exc)

    @staticmethod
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

    @classmethod
    def _build_interrupt_chat_response(
        cls,
        db: Session,
        user_id: Optional[uuid.UUID],
        state_snapshot: Any,
    ) -> Optional[ChatResponse]:
        """Extract HITL or Clarify interrupt payload from a paused LangGraph state snapshot."""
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
        ref_ids, ctx_options, ctx_source = cls._build_ctx_response_fields(db, user_id, snapshot_ctx)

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

    @staticmethod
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

    @staticmethod
    def _extract_skills_from_query(query: str) -> List[str]:
        """Extract explicit skill names from natural-language profile update prompts."""
        match = _SKILL_PREFIX_PATTERN.search((query or "").strip())
        if not match:
            return []
        raw_tail = re.sub(r"^(?:thêm|những|các|mới|như|gồm|với)\s+", "", match.group(1).strip(), flags=re.IGNORECASE)
        parts = re.split(r"[,;/]|\s+(?:và|and)\s+", raw_tail, flags=re.IGNORECASE)
        skills: List[str] = []
        seen: set[str] = set()
        for part in parts:
            cleaned = part.strip(" .!?\"'")
            if not cleaned or len(cleaned) > 40:
                continue
            key = cleaned.lower()
            if key in {"hồ sơ", "profile", "kỹ năng", "skill", "skills"} or key in seen:
                continue
            seen.add(key)
            skills.append(cleaned)
        return skills

    @classmethod
    def _execute_resolved_analysis(
        cls,
        db: Session,
        user_id: Optional[uuid.UUID],
        thread_id: Optional[str],
        command: Literal["/match", "/gap", "/compare"],
        raw_args: str,
        current_search_ctx: Optional[Dict[str, Any]],
        graph_runner: Any = None,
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
        if user_id and resolution.updated_search_ctx is not None and resolution.updated_search_ctx != current_search_ctx:
            cls._update_thread_state(
                thread_id,
                {"search_ctx": resolution.updated_search_ctx},
                user_id=user_id,
                graph_runner=graph_runner,
            )

        ref_ids, ctx_options, ctx_source = cls._build_ctx_response_fields(db, user_id, effective_ctx)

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

    @classmethod
    def _run_search_fast_path(
        cls,
        db: Session,
        user_id: Optional[uuid.UUID],
        thread_id: Optional[str],
        raw_query: str,
        search_mode: Literal["db", "web"],
        graph_runner: Any = None,
    ) -> ChatResponse:
        """Execute unified DB or Web job search and sync thread search_ctx."""
        effective_uid = user_id or uuid.uuid4()
        search_req = cls._parse_search_command_request(raw_query, search_mode=search_mode)
        search_res = JobService.search_jobs(
            db=db,
            user_id=effective_uid,
            request=search_req,
            compact=True,
        )
        found_jobs = SmartJobResolver.load_jobs_in_ctx(
            db, {"result_job_ids": [str(item.id) for item in search_res.items]}
        )
        if not found_jobs:
            if search_mode == "web":
                return ChatResponse(
                    final_answer="Hiện chưa tìm thấy việc làm phù hợp trên Web (hoặc dịch vụ Tavily chưa được cấu hình API key). Bạn có thể thử tìm bằng `/search` hoặc mở rộng từ khóa."
                )
            return ChatResponse(
                final_answer="Không tìm thấy công việc phù hợp trong kho dữ liệu với tiêu chí này. Bạn có thể thử `/websearch <từ khóa>` hoặc đổi bộ lọc tìm kiếm."
            )

        new_ctx = SmartJobResolver.build_search_ctx_from_jobs(
            found_jobs,
            source="user",
            criteria=search_req.model_dump(exclude_none=True),
        )
        if user_id and thread_id:
            cls._update_thread_state(thread_id, {"search_ctx": new_ctx}, user_id=user_id, graph_runner=graph_runner)

        ref_ids, ctx_options, ctx_source = cls._build_ctx_response_fields(db, user_id, new_ctx)
        if search_mode == "web":
            lines = ["Dưới đây là các vị trí việc làm tìm được (đồng bộ sẵn sàng phân tích):"]
            for idx, j in enumerate(found_jobs, 1):
                sal = j.salary_range or "Thỏa thuận"
                lines.append(f"{idx}. **{j.title}** – {j.company} – {j.location or 'N/A'} – {sal} [{j.source}]")
            lines.append("\n*Bạn có thể gõ `/match 1`, `/gap 1` hoặc `/compare 1, 2` để phân tích ngay!*")
        else:
            lines = ["Dưới đây là các vị trí việc làm phù hợp nhất tìm thấy:"]
            for idx, j in enumerate(found_jobs, 1):
                sal = j.salary_range or "Thỏa thuận"
                lines.append(f"{idx}. **{j.title}** – {j.company} – {j.location or 'N/A'} – {sal} ({j.employment_type or 'Full-time'})")
            lines.append("\n*Bạn có thể gõ `/match 1` để xem độ phù hợp, `/gap 1` để xem kỹ năng còn thiếu, hoặc `/compare 1, 2` để so sánh!*")

        return ChatResponse(
            final_answer="\n".join(lines),
            referenced_job_ids=ref_ids,
            search_context_jobs=ctx_options,
            search_context_source=ctx_source,
        )

    @classmethod
    def _handle_slash_or_mock_turn(
        cls,
        db: Session,
        user_id: Optional[uuid.UUID],
        thread_id: Optional[str],
        query: str,
        graph_runner: Any = None,
    ) -> ChatResponse:
        """Handle deterministic slash commands and fallback intents when LLM is unavailable."""
        query_lower = query.lower()
        parsed_cmd = SmartJobResolver.parse_slash_command(query)
        cmd_name = parsed_cmd[0] if parsed_cmd else ""
        cmd_args = parsed_cmd[1] if parsed_cmd else ""
        current_search_ctx = cls._load_thread_search_ctx(thread_id, graph_runner=graph_runner)

        if cmd_name in {"/help", "/?"}:
            return ChatResponse(final_answer=HELP_MESSAGE)

        if cmd_name in {"/clear", "/reset"}:
            empty_ctx = {"criteria": {}, "result_job_ids": [], "source": "user", "items": []}
            if user_id and thread_id:
                with _get_thread_lock(thread_id):
                    cls._update_thread_state(
                        thread_id,
                        {
                            "search_ctx": empty_ctx,
                            "session_summary": None,
                            "summarized_msg_count": 0,
                            "pending_action": None,
                        },
                        user_id=user_id,
                        graph_runner=graph_runner,
                    )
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

        if cmd_name in {"/profile", "/me"} or query_lower in {"xem hồ sơ", "profile của tôi"}:
            if not user_id:
                return ChatResponse(final_answer="Vui lòng đăng nhập để xem và quản lý hồ sơ ứng viên cá nhân của bạn.")
            from agent.tools.db_tools import get_user_profile_by_id
            prof = get_user_profile_by_id.invoke({"user_id": str(user_id)})
            skills_str = ", ".join(extract_skill_names(prof.get("skills", [])))
            roles_str = ", ".join(prof.get("target_roles", [])) or "Chưa cập nhật"
            msg = (
                f"### Hồ sơ ứng viên cá nhân\n"
                f"- **Vị trí mong muốn:** {roles_str}\n"
                f"- **Tóm tắt:** {prof.get('summary', 'Chưa có tóm tắt')}\n"
                f"- **Kỹ năng chuyên môn:** {skills_str or 'Chưa cập nhật'}\n"
                f"\n*Bạn có thể gõ 'Cập nhật kỹ năng thêm Go, Terraform' hoặc dùng lệnh `/cv` để sinh CV từ hồ sơ.*"
            )
            return ChatResponse(final_answer=msg)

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

        if cmd_name == "/cv" or (not cmd_name and any(k in query_lower for k in ("sinh cv", "viết cv", "tạo cv"))):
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

        if cmd_name in {"/match", "/gap", "/compare"}:
            return cls._execute_resolved_analysis(
                db=db,
                user_id=user_id,
                thread_id=thread_id,
                command=cmd_name,  # type: ignore[arg-type]
                raw_args=cmd_args,
                current_search_ctx=current_search_ctx,
                graph_runner=graph_runner,
            )

        if not cmd_name:
            if any(k in query_lower for k in ("đánh giá", "phù hợp", "fit")):
                return cls._execute_resolved_analysis(
                    db=db,
                    user_id=user_id,
                    thread_id=thread_id,
                    command="/match",
                    raw_args=query,
                    current_search_ctx=current_search_ctx,
                    graph_runner=graph_runner,
                )

            if any(k in query_lower for k in ("skill gap", "lỗ hổng kỹ năng", "thiếu kỹ năng")):
                return cls._execute_resolved_analysis(
                    db=db,
                    user_id=user_id,
                    thread_id=thread_id,
                    command="/gap",
                    raw_args=query,
                    current_search_ctx=current_search_ctx,
                    graph_runner=graph_runner,
                )

            if "so sánh" in query_lower or "compare" in query_lower:
                return cls._execute_resolved_analysis(
                    db=db,
                    user_id=user_id,
                    thread_id=thread_id,
                    command="/compare",
                    raw_args="",
                    current_search_ctx=current_search_ctx,
                    graph_runner=graph_runner,
                )

            if any(k in query_lower for k in ("lưu job", "save job", "lưu công việc")):
                if not user_id:
                    return ChatResponse(
                        final_answer="Vui lòng đăng nhập để lưu việc làm vào tài khoản cá nhân của bạn."
                    )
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
                    cls._update_thread_state(
                        thread_id,
                        {"search_ctx": resolution.updated_search_ctx},
                        user_id=user_id,
                        graph_runner=graph_runner,
                    )
                ref_ids, ctx_options, ctx_source = cls._build_ctx_response_fields(db, user_id, effective_ctx)

                if resolution.status == "resolved" and resolution.resolved_jobs:
                    target_job = resolution.resolved_jobs[0]
                    pending = {
                        "tool_name": "save_job",
                        "description": f"Lưu công việc **{target_job.title}** tại **{target_job.company}** vào danh sách việc làm quan tâm (Shortlist).",
                        "args": {"job_id": str(target_job.id)},
                    }
                    cls._update_thread_state(
                        thread_id,
                        {"pending_action": pending},
                        user_id=user_id,
                        graph_runner=graph_runner,
                    )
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

            if any(k in query_lower for k in ("cập nhật hồ sơ", "update profile", "thêm kỹ năng", "bổ sung kỹ năng")):
                if not user_id:
                    return ChatResponse(
                        final_answer="Vui lòng đăng nhập để cập nhật hồ sơ ứng viên cá nhân của bạn."
                    )
                extracted_skills = cls._extract_skills_from_query(query)
                if not extracted_skills:
                    return ChatResponse(
                        final_answer="Vui lòng cho biết cụ thể kỹ năng bạn muốn bổ sung vào hồ sơ (ví dụ: `Thêm kỹ năng Python, SQL`).",
                        clarify_data={
                            "message": "Vui lòng nhập danh sách kỹ năng cụ thể cần bổ sung vào Candidate Profile:",
                            "missing_fields": ["Danh sách kỹ năng muốn thêm (vd: Python, SQL, FastAPI)"],
                        },
                    )
                skills_label = ", ".join(extracted_skills)
                pending = {
                    "tool_name": "update_user_profile_by_id",
                    "description": f"Bổ sung kỹ năng chuyên môn **{skills_label}** vào Candidate Profile của bạn.",
                    "args": {"skills": extracted_skills},
                }
                cls._update_thread_state(
                    thread_id,
                    {"pending_action": pending},
                    user_id=user_id,
                    graph_runner=graph_runner,
                )
                return ChatResponse(
                    final_answer="Tôi đã lập bản thảo cập nhật hồ sơ cá nhân của bạn. Vui lòng kiểm tra và duyệt thay đổi bên dưới:",
                    pending_action=pending,
                )

            if query_lower in {"tìm việc", "find job", "tìm việc giúp tôi", "việc làm"}:
                clarify = {
                    "message": "Để tìm kiếm việc làm chính xác và tối ưu nhất cho bạn, vui lòng cho tôi biết thêm thông tin sau:",
                    "missing_fields": [
                        "Địa điểm mong muốn (Hà Nội, TP.HCM, Remote)",
                        "Cấp độ kinh nghiệm (Intern, Fresher, Junior, Mid)",
                    ],
                }
                return ChatResponse(
                    final_answer="Yêu cầu của bạn cần thêm một số thông tin chi tiết để lọc kết quả phù hợp:",
                    clarify_data=clarify,
                )

        if cmd_name in {"/websearch", "/web"}:
            return cls._run_search_fast_path(
                db=db,
                user_id=user_id,
                thread_id=thread_id,
                raw_query=cmd_args,
                search_mode="web",
                graph_runner=graph_runner,
            )

        if cmd_name == "/search" or not cmd_name:
            raw_search_q = cmd_args if cmd_name == "/search" else query
            return cls._run_search_fast_path(
                db=db,
                user_id=user_id,
                thread_id=thread_id,
                raw_query=raw_search_q,
                search_mode="db",
                graph_runner=graph_runner,
            )

        return ChatResponse(
            final_answer=f"⚠️ Không nhận diện được lệnh tắt `{cmd_name}`.\n\n{HELP_MESSAGE}"
        )

    @staticmethod
    def _extract_command_or_intent(query: str) -> str:
        cleaned = (query or "").strip()
        if cleaned.startswith("/"):
            return cleaned.split()[0].lower()[:64]
        return "natural_chat"

    @staticmethod
    def _extract_pending_tool_name(state_snapshot: Any) -> Optional[str]:
        if not state_snapshot:
            return None
        tasks = getattr(state_snapshot, "tasks", None) or []
        if tasks and getattr(tasks[0], "interrupts", None):
            val = tasks[0].interrupts[0].value
            if isinstance(val, dict):
                pa = val.get("pending_action") or val.get("action")
                if isinstance(pa, dict) and pa.get("tool_name"):
                    return str(pa["tool_name"])[:64]
                if val.get("tool_name"):
                    return str(val["tool_name"])[:64]
        vals = getattr(state_snapshot, "values", None) or {}
        if isinstance(vals, dict):
            staged = vals.get("pending_action")
            if isinstance(staged, dict) and staged.get("tool_name"):
                return str(staged["tool_name"])[:64]
        return None

    @classmethod
    def dispatch_chat_turn(
        cls,
        db: Session,
        request: ChatRequest,
        current_user: Optional[User],
        *,
        llm_configured: Optional[bool] = None,
        graph_runner: Any = None,
        stateless_runner: Any = None,
        telemetry_cb: Optional[AITelemetryCallback] = None,
        telemetry_meta: Optional[Dict[str, Any]] = None,
    ) -> ChatResponse:
        """Execute a single chat turn via deterministic slash/mock handler or LangGraph."""
        meta = telemetry_meta if telemetry_meta is not None else {}
        user_id = current_user.id if current_user else None
        thread_id = (
            request.thread_id.strip()
            if (user_id and request.thread_id and request.thread_id.strip())
            else None
        )
        config: Optional[Dict[str, Any]] = {"configurable": {"thread_id": thread_id}} if (user_id and thread_id) else None
        invoke_config: Optional[Dict[str, Any]] = dict(config) if config else {}
        if telemetry_cb is not None:
            invoke_config["callbacks"] = [telemetry_cb]
        query = request.query.strip()
        query_lower = query.lower()

        if user_id and thread_id and not query.startswith("/"):
            extract_and_save_user_preferences(str(user_id), query)

        llm_ready = is_llm_configured() if llm_configured is None else llm_configured
        meta["llm_ready"] = bool(llm_ready)
        if query.startswith("/") or not llm_ready:
            meta["route_type"] = (
                AIRouteType.SLASH.value
                if query.startswith("/")
                else (AIRouteType.GRAPH_STATEFUL.value if (user_id and thread_id) else AIRouteType.GRAPH_STATELESS.value)
            )
            return cls._handle_slash_or_mock_turn(
                db=db,
                user_id=user_id,
                thread_id=thread_id,
                query=query,
                graph_runner=graph_runner,
            )

        runner = graph_runner or graph
        stateless = stateless_runner or stateless_graph
        meta["route_type"] = (
            AIRouteType.GRAPH_STATELESS.value if (not user_id or not thread_id) else AIRouteType.GRAPH_STATEFUL.value
        )
        prev_msg_count = 0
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

            if not user_id or not thread_id:
                result = stateless.invoke(initial_state, invoke_config) if invoke_config else stateless.invoke(initial_state)
                if isinstance(result, dict) and result.get("__interrupt__"):
                    interrupts = result["__interrupt__"]
                    first_int = interrupts[0] if isinstance(interrupts, (list, tuple)) and interrupts else interrupts
                    val = getattr(first_int, "value", first_int)
                    clarify_msg = (
                        str(val.get("message") or "").strip()
                        if isinstance(val, dict)
                        else str(val or "").strip()
                    ) or "Bạn vui lòng cung cấp thêm tiêu chí tìm kiếm (vị trí, kỹ năng hoặc địa điểm) để tôi hỗ trợ chính xác hơn."
                    return ChatResponse(final_answer=clarify_msg)
            else:
                pre_snapshot = runner.get_state(config)
                if pre_snapshot and getattr(pre_snapshot, "values", None):
                    prev_msg_count = len(pre_snapshot.values.get("messages") or [])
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
                    result = runner.invoke(Command(resume=query), invoke_config)
                else:
                    result = runner.invoke(initial_state, invoke_config)

                if telemetry_cb is not None:
                    telemetry_cb.ingest_graph_result_if_needed(result, prev_msg_count=prev_msg_count)

                state_snapshot = runner.get_state(config)
                interrupt_response = cls._build_interrupt_chat_response(db, user_id, state_snapshot)
                if interrupt_response is not None:
                    return interrupt_response

            if telemetry_cb is not None:
                telemetry_cb.ingest_graph_result_if_needed(result, prev_msg_count=prev_msg_count)

            last_msg = result["messages"][-1] if result.get("messages") else None
            answer = last_msg.content if last_msg else "Thao tác đã được hoàn tất."

            result_ctx = result.get("search_ctx")
            raw_picker = result.get("job_picker_options")
            picker_payload = JobPickerPayload(**raw_picker) if raw_picker else None

            ref_ids, ctx_options, ctx_source = cls._build_ctx_response_fields(db, user_id, result_ctx)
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
        except Exception as exc:
            meta["error"] = exc
            logger.exception(
                "agent_graph_invoke_failed thread_id=%s user_id=%s query=%s",
                thread_id,
                user_id,
                query,
            )
            fallback_ctx = cls._load_thread_search_ctx(thread_id, graph_runner=runner)
            ref_ids, ctx_options, ctx_source = cls._build_ctx_response_fields(db, user_id, fallback_ctx)
            return ChatResponse(
                final_answer=(
                    "Xin lỗi, hệ thống tạm thời gặp sự cố khi xử lý yêu cầu của bạn. "
                    "Vui lòng thử lại sau giây lát hoặc sử dụng các lệnh nhanh như `/search`, `/match`, `/gap`, `/cv`."
                ),
                referenced_job_ids=ref_ids,
                search_context_jobs=ctx_options,
                search_context_source=ctx_source,
            )

    @staticmethod
    def run_post_turn_summarization(thread_id: str, graph_runner: Any = None) -> None:
        """Background task to incrementally compress older dialogue turns under a per-thread lock."""
        if not thread_id:
            return
        try:
            runner = graph_runner or graph
            with _get_thread_lock(thread_id):
                config = {"configurable": {"thread_id": thread_id}}
                snap = runner.get_state(config)
                if not snap or not snap.values:
                    return
                msgs = snap.values.get("messages") or []
                if not msgs:
                    return
                existing_summary = snap.values.get("session_summary") or ""
                summarized_count = int(snap.values.get("summarized_msg_count") or 0)
                new_summary, new_count = summarize_incremental_window(
                    messages=msgs,
                    existing_summary=existing_summary,
                    summarized_count=summarized_count,
                )
                if new_count > summarized_count and new_summary:
                    runner.update_state(
                        config,
                        {
                            "session_summary": new_summary,
                            "summarized_msg_count": new_count,
                        },
                    )
        except Exception as exc:
            logger.debug("background_summarization_skipped thread_id=%s err=%s", thread_id, exc)

    @classmethod
    def _record_turn_telemetry(
        cls,
        *,
        query: str,
        user_id: uuid.UUID,
        thread_id: Optional[str],
        request_id: Optional[str],
        started_at: float,
        telemetry_cb: AITelemetryCallback,
        telemetry_meta: Dict[str, Any],
        response: Optional[ChatResponse] = None,
        ttft_ms: Optional[int] = None,
        cancelled: bool = False,
    ) -> Tuple[Optional[uuid.UUID], str]:
        """Compute final execution status/provider metadata and persist AIAgentLog."""
        latency_ms = max(1, int((time.perf_counter() - started_at) * 1000))
        route_type = telemetry_meta.get("route_type") or (
            AIRouteType.SLASH.value
            if query.strip().startswith("/")
            else (AIRouteType.GRAPH_STATEFUL.value if (user_id and thread_id) else AIRouteType.GRAPH_STATELESS.value)
        )
        active_provider, active_model = get_active_llm_info()
        llm_ready = bool(telemetry_meta.get("llm_ready"))
        if telemetry_cb.llm_call_count > 0:
            logged_provider = active_provider
            logged_model = telemetry_cb.detected_model or active_model
        elif route_type == AIRouteType.SLASH.value or not llm_ready:
            logged_provider = "deterministic"
            logged_model = None
        else:
            logged_provider = active_provider
            logged_model = telemetry_cb.detected_model or active_model

        captured_err = telemetry_meta.get("error") or telemetry_cb.last_error
        err_type: Optional[str] = None
        err_msg: Optional[str] = None
        hitl_tool_name: Optional[str] = None
        hitl_decision: Optional[str] = None

        if cancelled:
            exec_status = AIExecutionStatus.CANCELLED.value
            if telemetry_meta.get("hitl_tool_name"):
                hitl_tool_name = str(telemetry_meta["hitl_tool_name"])[:64]
        elif captured_err is not None:
            exec_status = AIExecutionStatus.ERROR.value
            err_type, err_msg = classify_ai_exception(captured_err)
        elif response is not None and response.pending_action:
            exec_status = AIExecutionStatus.INTERRUPTED.value
            if isinstance(response.pending_action, dict) and response.pending_action.get("tool_name"):
                hitl_tool_name = str(response.pending_action["tool_name"])[:64]
            hitl_decision = "PENDING"
        elif response is not None and response.clarify_data:
            exec_status = AIExecutionStatus.INTERRUPTED.value
        else:
            exec_status = AIExecutionStatus.SUCCESS.value

        in_tok, out_tok, tot_tok = telemetry_cb.snapshot_tokens()
        log_id = AITelemetryService.record_log(
            route_type=route_type,
            latency_ms=latency_ms,
            ttft_ms=ttft_ms,
            status=exec_status,
            request_id=request_id,
            thread_id=thread_id,
            user_id=user_id,
            command_or_intent=cls._extract_command_or_intent(query),
            llm_provider=logged_provider,
            llm_model=logged_model,
            tool_calls=list(telemetry_cb.tool_calls),
            input_tokens=in_tok,
            output_tokens=out_tok,
            total_tokens=tot_tok,
            error_type=err_type,
            error_message=err_msg,
            hitl_tool_name=hitl_tool_name,
            hitl_decision=hitl_decision,
            langsmith_run_id=telemetry_cb.root_run_id,
        )
        return log_id, exec_status

    @staticmethod
    def _extract_streamable_token_text(
        msg_chunk: Any,
        metadata: Any,
        *,
        is_multi_intent_active: bool = False,
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Filter LangGraph `messages` chunks strictly so internal supervisor routing JSON,
        tool-call args, and Tier-2 structured outputs never leak into SSE `token` events.
        Returns `(token_text, source_node)` or `(None, None)`.
        """
        if not isinstance(msg_chunk, AIMessage):
            return None, None
        if getattr(msg_chunk, "tool_call_chunks", None) or getattr(msg_chunk, "tool_calls", None):
            return None, None

        meta = metadata if isinstance(metadata, dict) else {}
        tags = set(meta.get("tags") or [])
        if "internal_structured" in tags or "ls_structured_output_format" in meta:
            return None, None

        node = str(meta.get("langgraph_node") or "")
        if node not in {"responder", "job_search", "analysis"}:
            return None, None
        if node == "analysis" and "final_answer" not in tags:
            return None, None
        if node == "job_search" and is_multi_intent_active:
            return None, None

        text = extract_text_content(getattr(msg_chunk, "content", ""))
        if not text:
            return None, None
        return text, node

    @classmethod
    def prepare_stream_turn(
        cls,
        db: Session,
        request: ChatRequest,
        current_user: Optional[User],
    ) -> Tuple[uuid.UUID, Optional[str]]:
        """Validate authentication and thread ownership before opening an SSE StreamingResponse."""
        if current_user is None:
            raise UnauthorizedError("Vui lòng đăng nhập để sử dụng Chatbot AI.")
        effective_thread_id = (
            request.thread_id.strip()
            if (request.thread_id and request.thread_id.strip())
            else None
        )
        if effective_thread_id:
            assert_thread_access(db, effective_thread_id, current_user)
        return current_user.id, effective_thread_id

    @classmethod
    async def stream_chat_events(
        cls,
        *,
        request: ChatRequest,
        user_id: uuid.UUID,
        effective_thread_id: Optional[str],
        http_request: Request,
        request_id: Optional[str] = None,
        llm_configured: Optional[bool] = None,
        graph_runner: Any = None,
        stateless_runner: Any = None,
        history_service: Any = None,
        session_factory: Optional[Callable[[], Session]] = None,
    ) -> AsyncIterator[str]:
        """
        Execute a Chatbot AI turn in a background worker thread and stream SSE frames
        (`status`, `token`, `final_result`, `error`, `done`, plus 15s keep-alive comments).
        """
        loop = asyncio.get_running_loop()
        event_queue: asyncio.Queue[Optional[Tuple[str, Dict[str, Any]]]] = asyncio.Queue()
        cancel_event = threading.Event()
        emit_lock = threading.Lock()
        started_at = time.perf_counter()
        first_event_ms_box: List[Optional[int]] = [None]
        last_status_stage_box: List[Optional[str]] = [None]

        def _push_event(ev_name: str, payload: Dict[str, Any]) -> None:
            with emit_lock:
                if cancel_event.is_set() and ev_name != "done":
                    return
                if ev_name in {"status", "token", "final_result"} and first_event_ms_box[0] is None:
                    first_event_ms_box[0] = max(1, int((time.perf_counter() - started_at) * 1000))
                loop.call_soon_threadsafe(event_queue.put_nowait, (ev_name, payload))

        def _emit_status(stage: str, message: str) -> None:
            with emit_lock:
                if cancel_event.is_set() or last_status_stage_box[0] == stage:
                    return
                last_status_stage_box[0] = stage
            _push_event("status", {"stage": stage, "message": message})

        def _worker() -> None:
            factory = session_factory or db_module.SessionLocal
            stream_db: Optional[Session] = None
            telemetry_cb = AITelemetryCallback()
            telemetry_meta: Dict[str, Any] = {}
            response: Optional[ChatResponse] = None

            query = request.query.strip()
            query_lower = query.lower()
            runner = graph_runner or graph
            stateless = stateless_runner or stateless_graph

            try:
                stream_db = factory()
                with use_db_session(stream_db), telemetry_callback_context(telemetry_cb):
                    llm_ready = is_llm_configured() if llm_configured is None else llm_configured
                    telemetry_meta["llm_ready"] = bool(llm_ready)

                    if query.startswith("/") or not llm_ready:
                        telemetry_meta["route_type"] = (
                            AIRouteType.SLASH.value
                            if query.startswith("/")
                            else (
                                AIRouteType.GRAPH_STATEFUL.value
                                if effective_thread_id
                                else AIRouteType.GRAPH_STATELESS.value
                            )
                        )
                        progress_ctx = stream_progress_context(_emit_status if llm_ready else None)
                        with progress_ctx:
                            response = cls._handle_slash_or_mock_turn(
                                db=stream_db,
                                user_id=user_id,
                                thread_id=effective_thread_id,
                                query=query,
                                graph_runner=runner,
                            )
                    else:
                        if effective_thread_id:
                            extract_and_save_user_preferences(str(user_id), query)

                        telemetry_meta["route_type"] = (
                            AIRouteType.GRAPH_STATEFUL.value
                            if effective_thread_id
                            else AIRouteType.GRAPH_STATELESS.value
                        )
                        config: Optional[Dict[str, Any]] = (
                            {"configurable": {"thread_id": effective_thread_id}} if effective_thread_id else None
                        )
                        invoke_config: Dict[str, Any] = dict(config) if config else {}
                        invoke_config["callbacks"] = [telemetry_cb]

                        initial_state: Dict[str, Any] = {
                            "messages": [HumanMessage(content=query)],
                            "user_id": str(user_id),
                            "thread_id": effective_thread_id,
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

                        active_runner = runner if effective_thread_id else stateless
                        graph_input: Any = initial_state
                        prev_msg_count = 0

                        if effective_thread_id and config is not None:
                            pre_snapshot = runner.get_state(config)
                            if pre_snapshot and getattr(pre_snapshot, "values", None):
                                prev_msg_count = len(pre_snapshot.values.get("messages") or [])
                            if pre_snapshot and getattr(pre_snapshot, "tasks", None):
                                first_task = pre_snapshot.tasks[0]
                                if getattr(first_task, "interrupts", None):
                                    int_val = first_task.interrupts[0].value
                                    if (
                                        isinstance(int_val, dict)
                                        and "missing_fields" in int_val
                                        and not (int_val.get("pending_action") or int_val.get("action"))
                                    ):
                                        graph_input = Command(resume=query)

                        with stream_progress_context(_emit_status):
                            _emit_status("routing", "Đang phân tích yêu cầu...")

                            accumulated_state: Dict[str, Any] = dict(initial_state)
                            accumulated_state["messages"] = list(initial_state["messages"])
                            is_multi_intent_active = False
                            streamed_tokens: List[str] = []
                            has_streamed_final = False
                            used_fallback_invoke = False

                            if hasattr(active_runner, "stream"):
                                try:
                                    stream_iter = active_runner.stream(
                                        graph_input,
                                        invoke_config,
                                        stream_mode=["updates", "messages"],
                                    )
                                    for item in stream_iter:
                                        if cancel_event.is_set():
                                            break
                                        if not (isinstance(item, tuple) and len(item) == 2):
                                            continue
                                        mode, payload = item

                                        if mode == "messages":
                                            if isinstance(payload, tuple) and len(payload) == 2:
                                                msg_chunk, meta = payload
                                            else:
                                                msg_chunk, meta = payload, {}
                                            tok, src_node = cls._extract_streamable_token_text(
                                                msg_chunk,
                                                meta,
                                                is_multi_intent_active=is_multi_intent_active,
                                            )
                                            if tok and not (src_node != "responder" and has_streamed_final):
                                                streamed_tokens.append(tok)
                                                _push_event("token", {"content": tok})
                                                if src_node == "responder":
                                                    has_streamed_final = True

                                        elif mode == "updates" and isinstance(payload, dict):
                                            if "__interrupt__" in payload:
                                                accumulated_state["__interrupt__"] = payload["__interrupt__"]
                                                continue
                                            for node_name, node_upd in payload.items():
                                                if not isinstance(node_upd, dict):
                                                    continue
                                                for k, v in node_upd.items():
                                                    if k == "messages" and isinstance(v, list):
                                                        accumulated_state["messages"].extend(v)
                                                    else:
                                                        accumulated_state[k] = v

                                                if node_name == "supervisor":
                                                    is_multi_intent_active = bool(
                                                        node_upd.get("is_multi_intent", is_multi_intent_active)
                                                    )
                                                    next_node = node_upd.get("next")
                                                    if next_node == "job_search":
                                                        _emit_status("searching_db", "Đang tìm kiếm việc làm phù hợp...")
                                                    elif next_node == "analysis":
                                                        _emit_status("analyzing", "Đang phân tích dữ liệu ứng tuyển...")
                                                    elif next_node == "write_db_agent":
                                                        _emit_status("preparing_confirm", "Đang chuẩn bị thao tác cần xác nhận...")
                                                    elif next_node == "clarify":
                                                        _emit_status("checking_info", "Đang kiểm tra thông tin cần bổ sung...")
                                                    elif next_node == "FINISH":
                                                        _emit_status("writing_response", "Đang soạn phản hồi...")
                                                elif node_name in {"job_search", "analysis", "write_db_agent"}:
                                                    if node_upd.get("next") == "FINISH":
                                                        # Passthrough workers skip responder LLM call; only show status for multi-intent synthesis
                                                        if is_multi_intent_active:
                                                            _emit_status("writing_response", "Đang soạn phản hồi...")
                                except TypeError:
                                    used_fallback_invoke = True
                            else:
                                used_fallback_invoke = True

                            if used_fallback_invoke and not cancel_event.is_set():
                                accumulated_state = active_runner.invoke(graph_input, invoke_config)

                            if not cancel_event.is_set():
                                telemetry_cb.ingest_graph_result_if_needed(
                                    accumulated_state,
                                    prev_msg_count=prev_msg_count,
                                )

                                if effective_thread_id and config is not None:
                                    state_snapshot = runner.get_state(config)
                                    interrupt_resp = cls._build_interrupt_chat_response(
                                        stream_db,
                                        user_id,
                                        state_snapshot,
                                    )
                                    if interrupt_resp is not None:
                                        response = interrupt_resp
                                elif accumulated_state.get("__interrupt__"):
                                    interrupts = accumulated_state["__interrupt__"]
                                    first_int = (
                                        interrupts[0]
                                        if isinstance(interrupts, (list, tuple)) and interrupts
                                        else interrupts
                                    )
                                    val = getattr(first_int, "value", first_int)
                                    clarify_msg = (
                                        str(val.get("message") or "").strip()
                                        if isinstance(val, dict)
                                        else str(val or "").strip()
                                    ) or "Bạn vui lòng cung cấp thêm tiêu chí tìm kiếm (vị trí, kỹ năng hoặc địa điểm) để tôi hỗ trợ chính xác hơn."
                                    response = ChatResponse(final_answer=clarify_msg)

                                if response is None:
                                    snap_vals = None
                                    if effective_thread_id and config is not None:
                                        snap_now = runner.get_state(config)
                                        snap_vals = getattr(snap_now, "values", None)
                                    final_vals = snap_vals if isinstance(snap_vals, dict) and snap_vals else accumulated_state

                                    msgs = final_vals.get("messages") or []
                                    last_msg = msgs[-1] if msgs else None
                                    answer = (
                                        str(final_vals.get("final_answer") or "")
                                        or (extract_text_content(getattr(last_msg, "content", "")) if last_msg else "")
                                        or "".join(streamed_tokens)
                                        or "Thao tác đã được hoàn tất."
                                    )
                                    result_ctx = final_vals.get("search_ctx")
                                    raw_picker = final_vals.get("job_picker_options")
                                    picker_payload = JobPickerPayload(**raw_picker) if raw_picker else None
                                    ref_ids, ctx_options, ctx_source = cls._build_ctx_response_fields(
                                        stream_db, user_id, result_ctx
                                    )
                                    if query_lower in {"/clear", "/reset", "/clear all", "/reset all"}:
                                        ref_ids, ctx_options, ctx_source = [], [], None

                                    response = ChatResponse(
                                        final_answer=answer,
                                        fit_analysis=final_vals.get("fit_analysis"),
                                        skill_gap_analysis=final_vals.get("skill_gap_analysis"),
                                        job_comparison=final_vals.get("job_comparison"),
                                        cv_draft=final_vals.get("cv_draft"),
                                        job_picker=picker_payload,
                                        referenced_job_ids=ref_ids,
                                        search_context_jobs=ctx_options,
                                        search_context_source=ctx_source,
                                    )

                    if cancel_event.is_set():
                        log_id, _ = cls._record_turn_telemetry(
                            query=request.query,
                            user_id=user_id,
                            thread_id=effective_thread_id,
                            request_id=request_id,
                            started_at=started_at,
                            telemetry_cb=telemetry_cb,
                            telemetry_meta=telemetry_meta,
                            cancelled=True,
                            ttft_ms=first_event_ms_box[0],
                        )
                        _push_event(
                            "done",
                            {
                                "status": AIExecutionStatus.CANCELLED.value,
                                "log_id": str(log_id) if log_id else None,
                                "ttft_ms": first_event_ms_box[0],
                            },
                        )
                        return

                    if response is None:
                        response = ChatResponse(
                            final_answer="Thao tác đã được hoàn tất."
                        )

                    effective_ttft = (
                        first_event_ms_box[0]
                        if first_event_ms_box[0] is not None
                        else max(1, int((time.perf_counter() - started_at) * 1000))
                    )
                    log_id, exec_status = cls._record_turn_telemetry(
                        query=request.query,
                        user_id=user_id,
                        thread_id=effective_thread_id,
                        request_id=request_id,
                        started_at=started_at,
                        telemetry_cb=telemetry_cb,
                        telemetry_meta=telemetry_meta,
                        response=response,
                        ttft_ms=effective_ttft,
                    )
                    if log_id is not None:
                        response.log_id = str(log_id)
                    response.ttft_ms = effective_ttft

                    if effective_thread_id:
                        is_clear = query_lower in {"/clear", "/reset", "/clear all", "/reset all"}
                        latest_ctx = cls._load_thread_search_ctx(effective_thread_id, graph_runner=runner)
                        hist = history_service or ChatHistoryService
                        hist.record_turn(
                            db=stream_db,
                            user_id=user_id,
                            thread_id=effective_thread_id,
                            user_query=query,
                            response_payload=response.model_dump(mode="json", exclude_none=True),
                            search_ctx=latest_ctx,
                            clear_search_ctx=is_clear,
                        )
                        if not is_clear:
                            threading.Thread(
                                target=cls.run_post_turn_summarization,
                                args=(effective_thread_id, runner),
                                daemon=True,
                            ).start()

                    _push_event("final_result", response.model_dump(mode="json"))
                    _push_event(
                        "done",
                        {
                            "status": exec_status,
                            "log_id": response.log_id,
                            "ttft_ms": response.ttft_ms,
                        },
                    )
            except Exception as exc:
                telemetry_meta["error"] = exc
                logger.exception(
                    "agent_stream_failed thread_id=%s user_id=%s query=%s",
                    effective_thread_id,
                    user_id,
                    query,
                )
                is_cancelled = cancel_event.is_set()
                effective_ttft = first_event_ms_box[0]
                log_id, exec_status = cls._record_turn_telemetry(
                    query=request.query,
                    user_id=user_id,
                    thread_id=effective_thread_id,
                    request_id=request_id,
                    started_at=started_at,
                    telemetry_cb=telemetry_cb,
                    telemetry_meta=telemetry_meta,
                    cancelled=is_cancelled,
                    ttft_ms=effective_ttft,
                )
                if not is_cancelled:
                    _push_event(
                        "error",
                        {
                            "code": "STREAM_EXECUTION_ERROR",
                            "message": (
                                "Xin lỗi, hệ thống tạm thời gặp sự cố khi xử lý yêu cầu của bạn. "
                                "Vui lòng thử lại sau giây lát."
                            ),
                        },
                    )
                _push_event(
                    "done",
                    {
                        "status": AIExecutionStatus.CANCELLED.value if is_cancelled else exec_status,
                        "log_id": str(log_id) if log_id else None,
                        "ttft_ms": effective_ttft,
                    },
                )
            finally:
                if stream_db is not None:
                    try:
                        stream_db.close()
                    except Exception:
                        pass
                loop.call_soon_threadsafe(event_queue.put_nowait, None)

        worker = threading.Thread(target=_worker, name=f"sse-chat-{uuid.uuid4().hex[:8]}", daemon=True)
        worker.start()

        stream_completed = False
        idle_ticks = 0
        try:
            while True:
                if await http_request.is_disconnected():
                    cancel_event.set()
                    break
                try:
                    item = await asyncio.wait_for(event_queue.get(), timeout=0.5)
                    idle_ticks = 0
                except asyncio.TimeoutError:
                    idle_ticks += 1
                    if await http_request.is_disconnected():
                        cancel_event.set()
                        break
                    if idle_ticks >= 30:
                        idle_ticks = 0
                        yield ": keep-alive\n\n"
                    continue

                if item is None:
                    stream_completed = True
                    break

                ev_name, ev_data = item
                yield f"event: {ev_name}\ndata: {json.dumps(ev_data, ensure_ascii=False)}\n\n"
                if ev_name == "done":
                    stream_completed = True
                    break
        except asyncio.CancelledError:
            cancel_event.set()
            raise
        finally:
            if not stream_completed:
                cancel_event.set()

    @classmethod
    def handle_chat(
        cls,
        db: Session,
        request: ChatRequest,
        current_user: Optional[User],
        background_tasks: Optional[BackgroundTasks] = None,
        *,
        request_id: Optional[str] = None,
        llm_configured: Optional[bool] = None,
        graph_runner: Any = None,
        stateless_runner: Any = None,
        history_service: Any = None,
    ) -> ChatResponse:
        """Orchestrate ownership validation, chat dispatch, telemetry capture, history persistence, and summarization."""
        if current_user is None:
            raise UnauthorizedError("Vui lòng đăng nhập để sử dụng Chatbot AI.")
        user_id = current_user.id
        effective_thread_id = (
            request.thread_id.strip()
            if (current_user and request.thread_id and request.thread_id.strip())
            else None
        )
        if current_user and effective_thread_id:
            assert_thread_access(db, effective_thread_id, current_user)

        started_at = time.perf_counter()
        telemetry_cb = AITelemetryCallback()
        telemetry_meta: Dict[str, Any] = {}

        with use_db_session(db), telemetry_callback_context(telemetry_cb):
            response = cls.dispatch_chat_turn(
                db=db,
                request=request,
                current_user=current_user,
                llm_configured=llm_configured,
                graph_runner=graph_runner,
                stateless_runner=stateless_runner,
                telemetry_cb=telemetry_cb,
                telemetry_meta=telemetry_meta,
            )

        log_id, _ = cls._record_turn_telemetry(
            query=request.query,
            user_id=user_id,
            thread_id=effective_thread_id,
            request_id=request_id,
            started_at=started_at,
            telemetry_cb=telemetry_cb,
            telemetry_meta=telemetry_meta,
            response=response,
        )
        if log_id is not None:
            response.log_id = str(log_id)

        if user_id and effective_thread_id:
            cmd_lower = request.query.strip().lower()
            is_clear = cmd_lower in {"/clear", "/reset", "/clear all", "/reset all"}
            latest_ctx = cls._load_thread_search_ctx(effective_thread_id, graph_runner=graph_runner)
            hist = history_service or ChatHistoryService
            hist.record_turn(
                db=db,
                user_id=user_id,
                thread_id=effective_thread_id,
                user_query=request.query.strip(),
                response_payload=response.model_dump(mode="json", exclude_none=True),
                search_ctx=latest_ctx,
                clear_search_ctx=is_clear,
            )
            if not is_clear and background_tasks is not None:
                background_tasks.add_task(cls.run_post_turn_summarization, effective_thread_id, graph_runner)
        return response

    @classmethod
    def resume_action(
        cls,
        db: Session,
        request: ResumeRequest,
        current_user: User,
        *,
        request_id: Optional[str] = None,
        graph_runner: Any = None,
        write_tool_map: Optional[Dict[str, Any]] = None,
        history_service: Any = None,
    ) -> ResumeResponse:
        """Verify ownership and resume an interrupted or staged HITL write action with telemetry capture."""
        assert_thread_access(db, request.thread_id, current_user)
        started_at = time.perf_counter()
        telemetry_cb = AITelemetryCallback()
        confirmed = _parse_confirmation(request.resume_value)
        current_user_id = current_user.id
        runner = graph_runner or graph
        tool_map = write_tool_map if write_tool_map is not None else WRITE_DB_TOOL_MAP
        config: Dict[str, Any] = {"configurable": {"thread_id": request.thread_id}}
        invoke_config: Dict[str, Any] = {
            "configurable": {"thread_id": request.thread_id},
            "callbacks": [telemetry_cb],
        }
        final_answer: Optional[str] = None
        hitl_tool_name: Optional[str] = None
        exec_status = AIExecutionStatus.SUCCESS.value
        err_type: Optional[str] = None
        err_msg: Optional[str] = None

        with use_db_session(db), telemetry_callback_context(telemetry_cb):
            try:
                state_snapshot = runner.get_state(config)
                hitl_tool_name = cls._extract_pending_tool_name(state_snapshot)
                has_graph_interrupt = bool(
                    state_snapshot
                    and getattr(state_snapshot, "tasks", None)
                    and getattr(state_snapshot.tasks[0], "interrupts", None)
                )

                if has_graph_interrupt:
                    prev_msg_count = len((state_snapshot.values or {}).get("messages") or []) if getattr(state_snapshot, "values", None) else 0
                    res = runner.invoke(Command(resume="yes" if confirmed else "no"), invoke_config)
                    telemetry_cb.ingest_graph_result_if_needed(res, prev_msg_count=prev_msg_count)
                    last_msg = res["messages"][-1] if res.get("messages") else None
                    final_answer = (
                        last_msg.content
                        if last_msg
                        else ("Thao tác đã hoàn tất." if confirmed else "Đã hủy bỏ thao tác.")
                    )
                    if confirmed and (
                        res.get("error")
                        or final_answer.startswith(
                            (
                                "Không thể hoàn tất thao tác:",
                                "Thao tác gặp lỗi",
                                "Không hỗ trợ thao tác",
                            )
                        )
                    ):
                        if (
                            "Không thể hoàn tất thao tác:" in final_answer
                            or "Không hỗ trợ thao tác" in final_answer
                        ):
                            raise BadRequestError(final_answer)
                        raise InternalServerError(final_answer)
                else:
                    staged_pending = (
                        (state_snapshot.values or {}).get("pending_action")
                        if state_snapshot and getattr(state_snapshot, "values", None)
                        else None
                    )
                    if isinstance(staged_pending, dict) and staged_pending.get("tool_name"):
                        hitl_tool_name = str(staged_pending["tool_name"])[:64]
                        if confirmed:
                            tool_name = str(staged_pending["tool_name"])
                            tool_args = dict(staged_pending.get("args") or {})
                            tool_args["user_id"] = str(current_user_id)
                            tool_fn = tool_map.get(tool_name)
                            if tool_fn is None:
                                cls._update_thread_state(
                                    request.thread_id,
                                    {"pending_action": None},
                                    user_id=current_user_id,
                                    graph_runner=runner,
                                )
                                raise BadRequestError(f"Không hỗ trợ thao tác '{tool_name}'.")
                            t0 = time.perf_counter()
                            tool_result = tool_fn.invoke(tool_args)
                            t_ms = max(1, int((time.perf_counter() - t0) * 1000))
                            t_failed = isinstance(tool_result, dict) and "error" in tool_result
                            if not telemetry_cb.tool_calls:
                                telemetry_cb.tool_calls.append(
                                    {
                                        "name": tool_name[:64],
                                        "status": "error" if t_failed else "ok",
                                        "duration_ms": t_ms,
                                    }
                                )
                            cls._update_thread_state(
                                request.thread_id,
                                {"pending_action": None},
                                user_id=current_user_id,
                                graph_runner=runner,
                            )
                            if t_failed:
                                raise BadRequestError(
                                    f"Không thể hoàn tất thao tác: {tool_result['error']}"
                                )
                            final_answer = _format_hitl_execution_reply(tool_name, tool_args, tool_result)
                        else:
                            cls._update_thread_state(
                                request.thread_id,
                                {"pending_action": None},
                                user_id=current_user_id,
                                graph_runner=runner,
                            )
                            final_answer = "Đã hủy bỏ thao tác theo yêu cầu. Dữ liệu của bạn được giữ nguyên."
                    else:
                        raise BadRequestError("Không có thao tác nào đang chờ xác nhận trong phiên hội thoại này.")
            except (BadRequestError, InternalServerError) as exc:
                exec_status = AIExecutionStatus.ERROR.value
                err_type, err_msg = classify_ai_exception(exc, is_hitl=True)
                AITelemetryService.record_log(
                    route_type=AIRouteType.HITL_RESUME.value,
                    latency_ms=max(1, int((time.perf_counter() - started_at) * 1000)),
                    status=exec_status,
                    request_id=request_id,
                    thread_id=request.thread_id,
                    user_id=current_user_id,
                    command_or_intent=hitl_tool_name or "hitl_resume",
                    llm_provider="deterministic",
                    llm_model=None,
                    tool_calls=list(telemetry_cb.tool_calls),
                    error_type=err_type,
                    error_message=err_msg,
                    hitl_tool_name=hitl_tool_name,
                    hitl_decision="APPROVED" if confirmed else "CANCELLED",
                )
                raise
            except Exception as exc:
                exec_status = AIExecutionStatus.ERROR.value
                err_type, err_msg = classify_ai_exception(exc, is_hitl=True)
                AITelemetryService.record_log(
                    route_type=AIRouteType.HITL_RESUME.value,
                    latency_ms=max(1, int((time.perf_counter() - started_at) * 1000)),
                    status=exec_status,
                    request_id=request_id,
                    thread_id=request.thread_id,
                    user_id=current_user_id,
                    command_or_intent=hitl_tool_name or "hitl_resume",
                    llm_provider="deterministic",
                    llm_model=None,
                    tool_calls=list(telemetry_cb.tool_calls),
                    error_type=err_type,
                    error_message=err_msg,
                    hitl_tool_name=hitl_tool_name,
                    hitl_decision="APPROVED" if confirmed else "CANCELLED",
                )
                logger.exception("agent_resume_failed thread_id=%s", request.thread_id)
                raise InternalServerError(
                    "Không thể hoàn tất xác nhận thao tác do lỗi hệ thống. Vui lòng thử lại sau."
                ) from exc

        active_provider, active_model = get_active_llm_info()
        in_tok, out_tok, tot_tok = telemetry_cb.snapshot_tokens()
        resume_log_id = AITelemetryService.record_log(
            route_type=AIRouteType.HITL_RESUME.value,
            latency_ms=max(1, int((time.perf_counter() - started_at) * 1000)),
            status=exec_status,
            request_id=request_id,
            thread_id=request.thread_id,
            user_id=current_user_id,
            command_or_intent=hitl_tool_name or "hitl_resume",
            llm_provider=active_provider if telemetry_cb.llm_call_count > 0 else "deterministic",
            llm_model=(telemetry_cb.detected_model or active_model) if telemetry_cb.llm_call_count > 0 else None,
            tool_calls=list(telemetry_cb.tool_calls),
            input_tokens=in_tok,
            output_tokens=out_tok,
            total_tokens=tot_tok,
            hitl_tool_name=hitl_tool_name,
            hitl_decision="APPROVED" if confirmed else "CANCELLED",
            langsmith_run_id=telemetry_cb.root_run_id,
        )

        hist = history_service or ChatHistoryService
        hist.record_resume(
            db=db,
            user_id=current_user_id,
            thread_id=request.thread_id,
            confirmed=confirmed,
            final_answer=final_answer,
        )
        return ResumeResponse(
            final_answer=final_answer,
            log_id=str(resume_log_id) if resume_log_id else None,
        )

    @classmethod
    def get_thread_detail(
        cls,
        db: Session,
        current_user: User,
        thread_id: str,
        *,
        graph_runner: Any = None,
    ) -> ThreadDetailResponse:
        """Load full thread history and sync saved search_ctx back into LangGraph checkpoint."""
        detail = ChatHistoryService.get_thread_detail(db, current_user.id, thread_id)
        saved_ctx = detail.get("search_ctx")
        if saved_ctx is not None:
            cls._update_thread_state(
                thread_id,
                {"search_ctx": saved_ctx},
                user_id=current_user.id,
                graph_runner=graph_runner,
            )
        return ThreadDetailResponse(
            thread_id=detail["thread_id"],
            title=detail["title"],
            messages=[HistoryMessageItem(**m) for m in detail["messages"]],
            search_context_jobs=[JobPickerOption(**opt) for opt in detail["search_context_jobs"]],
            search_context_source=detail["search_context_source"],
            updated_at=detail["updated_at"],
        )

    @staticmethod
    def get_memory_state(
        db: Session,
        current_user: Optional[User],
        thread_id: Optional[str] = None,
        *,
        graph_runner: Any = None,
    ) -> Dict[str, Any]:
        """Return multi-tier memory state (short-term window stats + long-term user preferences)."""
        if current_user is None:
            raise UnauthorizedError("Vui lòng đăng nhập để sử dụng Chatbot AI.")
        clean_thread_id = thread_id.strip() if thread_id and thread_id.strip() else None
        if clean_thread_id:
            assert_thread_access(db, clean_thread_id, current_user)

        user_id = str(current_user.id) if current_user else None
        prefs = get_user_long_term_preferences(user_id) if user_id else {}
        episodic = get_user_episodic_events(user_id, limit=6) if user_id else []
        memory_block = build_long_term_memory_block(user_id) if user_id else ""

        session_summary = ""
        active_turns_count = 0
        estimated_tokens = 0

        if clean_thread_id:
            try:
                runner = graph_runner or graph
                state_snapshot = runner.get_state({"configurable": {"thread_id": clean_thread_id}})
                if state_snapshot and state_snapshot.values:
                    session_summary = state_snapshot.values.get("session_summary") or ""
                    msgs = state_snapshot.values.get("messages") or []
                    dialogue_msgs = filter_dialogue_messages(msgs)
                    active_turns_count = len(dialogue_msgs)
                    all_text = " ".join([str(getattr(m, "content", "") or "") for m in dialogue_msgs]) + " " + session_summary
                    estimated_tokens = estimate_tokens(all_text)
            except Exception as exc:
                logger.debug("get_memory_state_snapshot_skipped thread_id=%s err=%s", clean_thread_id, exc)

        return {
            "user_id": user_id,
            "short_term": {
                "thread_id": clean_thread_id or "default",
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

    @staticmethod
    def update_preferences(
        current_user: Optional[User],
        request: PreferencesUpdateRequest,
    ) -> Dict[str, Any]:
        """Persist explicit long-term user preference updates."""
        if not current_user:
            raise UnauthorizedError("Vui lòng đăng nhập để lưu sở thích dài hạn.")
        update_data = {k: v for k, v in request.model_dump().items() if v is not None}
        saved = save_user_long_term_preferences(str(current_user.id), update_data)
        return {"message": "Cập nhật sở thích dài hạn thành công", "preferences": saved}

    @staticmethod
    def clear_memory(
        db: Session,
        current_user: User,
        scope: str = "long_term",
        thread_id: Optional[str] = None,
        *,
        checkpointer: Any = None,
    ) -> Dict[str, str]:
        """Clear long-term and/or short-term memory store with ownership validation."""
        clean_thread_id = thread_id.strip() if thread_id and thread_id.strip() else None
        if scope in {"all", "short_term"} and clean_thread_id:
            assert_thread_access(db, clean_thread_id, current_user)

        if scope in {"all", "long_term"}:
            clear_user_long_term_memory(str(current_user.id))
        if scope in {"all", "short_term"} and clean_thread_id:
            try:
                cp = checkpointer or default_checkpointer
                cp.delete_thread(clean_thread_id)
            except Exception as exc:
                logger.warning("delete_thread_failed thread_id=%s err=%s", clean_thread_id, exc)
        return {"message": f"Đã làm mới bộ nhớ ({scope}) thành công", "scope": scope}
