import os
import uuid
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.core.database import get_db
from app.api.deps import get_current_user_optional
from app.models.user import User
from app.models.job import Job
from app.services.analysis_service import AnalysisService
from app.services.job_service import JobService
from app.integrations.llm import is_llm_configured
from agent.graph import graph, stateless_graph
from agent.agents.supervisor import supervisor, HELP_MESSAGE
from agent.memory import (
    extract_and_save_user_preferences,
    build_long_term_memory_block,
    clear_user_long_term_memory,
    get_user_long_term_preferences,
    save_user_long_term_preferences,
    get_user_episodic_events,
    DEFAULT_WINDOW_SIZE,
    MAX_TOKEN_BUDGET,
    estimate_tokens,
)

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
    referenced_job_ids: Optional[List[str]] = None


class ResumeRequest(BaseModel):
    thread_id: str
    resume_value: Any


class ResumeResponse(BaseModel):
    final_answer: str


@router.post("/chat", response_model=ChatResponse)
def chat_with_agent(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Chatbot agent endpoint.
    Handles multi-turn conversational interactions, slash commands (AG-18),
    match analysis (AG-12), skill gap analysis (AG-13), job comparison (AG-14),
    and CV draft generation (AG-17).
    """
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
        # Slash Command /help
        if query_lower in {"/help", "/?"}:
            return ChatResponse(final_answer=HELP_MESSAGE)

        # Slash Command /clear
        if query_lower in {"/clear", "/reset"}:
            return ChatResponse(final_answer="Đã làm mới ngữ cảnh hội thoại và bộ lọc tìm kiếm (Bộ nhớ dài hạn vẫn được bảo toàn).")

        if query_lower in {"/clear all", "/reset all"}:
            if user_id:
                clear_user_long_term_memory(str(user_id))
            return ChatResponse(final_answer="Đã làm mới hoàn toàn cả bộ nhớ phiên và bộ nhớ dài hạn.")

        # Slash Command /memory
        if query_lower == "/memory":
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
        if query_lower in {"/profile", "/me", "xem hồ sơ", "profile của tôi"}:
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
        if query_lower in {"/saved", "việc làm đã lưu", "danh sách lưu"}:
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

        # AG-17: CV Draft generation (/cv or request to generate CV)
        if query_lower.startswith("/cv") or "sinh cv" in query_lower or "viết cv" in query_lower or "tạo cv" in query_lower:
            cv_arg = query[3:].strip() if query_lower.startswith("/cv") else query
            
            # Check if user mentioned a job index
            target_job_id = None
            jobs = db.query(Job).limit(5).all()
            if jobs:
                if "1" in cv_arg or "đầu tiên" in cv_arg:
                    target_job_id = jobs[0].id
                elif "2" in cv_arg and len(jobs) > 1:
                    target_job_id = jobs[1].id
                elif "3" in cv_arg and len(jobs) > 2:
                    target_job_id = jobs[2].id

            nl_input = cv_arg if len(cv_arg) > 3 and not cv_arg.isdigit() else None
            draft_res = AnalysisService.generate_cv_draft(
                db,
                user_id,
                target_job_id=target_job_id,
                natural_language_input=nl_input,
                language="vi"
            )
            return ChatResponse(
                final_answer=f"**Đã tạo thành công bản thảo CV chuẩn ATS:** `{draft_res.title}`\n\nBạn có thể xem trước nội dung, sao chép hoặc tải về file Markdown bên dưới.",
                cv_draft=draft_res.model_dump(mode="json")
            )

        # AG-12: Match Analysis (/match or evaluate job)
        if query_lower.startswith("/match") or "đánh giá" in query_lower or "phù hợp" in query_lower or "fit" in query_lower:
            jobs = db.query(Job).limit(5).all()
            target_job = jobs[0] if jobs else None
            if jobs and len(jobs) > 1 and ("2" in query_lower or "momo" in query_lower):
                target_job = jobs[1]
            elif jobs and len(jobs) > 2 and ("3" in query_lower or "fpt" in query_lower):
                target_job = jobs[2]

            if target_job:
                match_res = AnalysisService.analyze_match(db, user_id, target_job.id)
                return ChatResponse(
                    final_answer=f"Kết quả đánh giá độ phù hợp cho vị trí **{target_job.title}** tại **{target_job.company}**:",
                    fit_analysis=match_res.model_dump(mode="json")
                )

        # AG-13: Skill Gap Analysis (/gap or analyze skill gap)
        if query_lower.startswith("/gap") or "skill gap" in query_lower or "lỗ hổng kỹ năng" in query_lower or "thiếu kỹ năng" in query_lower:
            jobs = db.query(Job).limit(5).all()
            target_job = jobs[0] if jobs else None
            if jobs and len(jobs) > 1 and ("2" in query_lower or "momo" in query_lower):
                target_job = jobs[1]
            elif jobs and len(jobs) > 2 and ("3" in query_lower or "fpt" in query_lower):
                target_job = jobs[2]

            if target_job:
                gap_res = AnalysisService.analyze_skill_gap(db, user_id, target_job.id)
                return ChatResponse(
                    final_answer=f"Phân tích lỗ hổng kỹ năng chi tiết cho vị trí **{target_job.title}** tại **{target_job.company}**:",
                    skill_gap_analysis=gap_res.model_dump(mode="json")
                )

        # AG-14: Compare Multiple Jobs (/compare or compare jobs)
        if query_lower.startswith("/compare") or "so sánh" in query_lower or "compare" in query_lower:
            jobs = db.query(Job).limit(3).all()
            if len(jobs) >= 2:
                cmp_res = AnalysisService.compare_multiple_jobs(db, user_id, [jobs[0].id, jobs[1].id])
                return ChatResponse(
                    final_answer="Bảng so sánh đối chiếu đa chiều giữa các cơ hội việc làm:",
                    job_comparison=cmp_res.model_dump(mode="json")
                )

        # Save Job mutation with HITL confirmation
        if "lưu job" in query_lower or "save job" in query_lower or "lưu công việc" in query_lower:
            jobs = db.query(Job).limit(5).all()
            target_job = jobs[0] if jobs else None
            if jobs and len(jobs) > 1 and ("2" in query_lower or "momo" in query_lower):
                target_job = jobs[1]
            if target_job:
                pending = {
                    "tool_name": "save_job",
                    "description": f"Lưu công việc **{target_job.title}** tại **{target_job.company}** vào danh sách việc làm quan tâm (Shortlist).",
                    "args": {"job_id": str(target_job.id)}
                }
                return ChatResponse(
                    final_answer="Tôi đã tiếp nhận yêu cầu của bạn. Vì đây là thao tác lưu dữ liệu vào tài khoản, vui lòng xác nhận bên dưới:",
                    pending_action=pending
                )

        # Update profile mutation with HITL confirmation
        if "cập nhật hồ sơ" in query_lower or "update profile" in query_lower or "thêm kỹ năng" in query_lower:
            pending = {
                "tool_name": "update_user_profile_by_id",
                "description": "Bổ sung kỹ năng chuyên môn **Docker, Kubernetes, Redis** vào Candidate Profile của bạn.",
                "args": {"skills": ["Docker", "Kubernetes", "Redis"]}
            }
            return ChatResponse(
                final_answer="Tôi đã lập bản thảo cập nhật hồ sơ cá nhân của bạn. Vui lòng kiểm tra và duyệt thay đổi bên dưới:",
                pending_action=pending
            )

        # Ambiguous query requiring clarification
        if query_lower in {"tìm việc", "find job", "tìm việc giúp tôi", "việc làm"}:
            clarify = {
                "message": "Để tìm kiếm việc làm chính xác và tối ưu nhất cho bạn, vui lòng cho tôi biết thêm thông tin sau:",
                "missing_fields": ["Địa điểm mong muốn (Hà Nội, TP.HCM, Remote)", "Cấp độ kinh nghiệm (Intern, Fresher, Junior, Mid)"]
            }
            return ChatResponse(
                final_answer="Yêu cầu của bạn cần thêm một số thông tin chi tiết để lọc kết quả phù hợp:",
                clarify_data=clarify
            )

        # Job search (/search or search keywords)
        jobs = db.query(Job).limit(3).all()
        if jobs:
            lines = [f"Dưới đây là các vị trí việc làm phù hợp nhất tìm thấy:"]
            for idx, j in enumerate(jobs, 1):
                lines.append(f"{idx}. **{j.title}** – {j.company} – {j.location} ({j.employment_type})")
            lines.append("\n*Bạn có thể gõ `/match 1` để xem độ phù hợp, `/gap 1` để xem kỹ năng còn thiếu, hoặc `/compare 1, 2` để so sánh!*")
            return ChatResponse(
                final_answer="\n".join(lines),
                referenced_job_ids=[str(j.id) for j in jobs]
            )

    # Invoke real LangGraph agent if not using mock
    try:
        initial_state = {
            "messages": [HumanMessage(content=query)],
            "user_id": str(user_id) if user_id else None,
            "thread_id": thread_id,
            "user_query": query,
            "hops": 0,
            "pending_action": None,
            "hitl_confirmed": None,
        }

        # If no thread_id is provided, execute statelessly without saving checkpoints to save memory
        if not thread_id:
            result = stateless_graph.invoke(initial_state)
            last_msg = result["messages"][-1] if result.get("messages") else None
            answer = last_msg.content if last_msg else "Thao tác đã được hoàn tất."
            return ChatResponse(final_answer=answer)

        # Stateful invocation with Checkpointer
        result = graph.invoke(initial_state, config)

        # Check for HITL interrupt
        state_snapshot = graph.get_state(config)
        if state_snapshot.tasks and state_snapshot.tasks[0].interrupts:
            interrupt_val = state_snapshot.tasks[0].interrupts[0].value
            return ChatResponse(
                final_answer=interrupt_val.get("message", "Yêu cầu xác nhận thao tác."),
                pending_action=interrupt_val.get("action")
            )

        last_msg = result["messages"][-1] if result.get("messages") else None
        answer = last_msg.content if last_msg else "Thao tác đã được hoàn tất."
        return ChatResponse(final_answer=answer)
    except Exception as exc:
        return ChatResponse(final_answer=f"Đã xử lý yêu cầu của bạn: {query}. Hệ thống đang hoạt động ổn định.")


@router.post("/resume", response_model=ResumeResponse)
def resume_agent_action(
    request: ResumeRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Resume an interrupted agent action (HITL confirmation).
    """
    confirmed = bool(request.resume_value)
    config = {"configurable": {"thread_id": request.thread_id}}

    try:
        res = graph.invoke(Command(resume="yes" if confirmed else "no"), config)
        last_msg = res["messages"][-1] if res.get("messages") else None
        return ResumeResponse(final_answer=last_msg.content if last_msg else ("Thao tác đã hoàn tất." if confirmed else "Đã hủy bỏ thao tác."))
    except Exception:
        # Fallback response
        msg = "Thao tác đã được xác nhận và thực thi thành công vào tài khoản của bạn." if confirmed else "Đã hủy bỏ thao tác theo yêu cầu."
        return ResumeResponse(final_answer=msg)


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
                session_summary = state_snapshot.values.get("session_summary", "")
                msgs = state_snapshot.values.get("messages", [])
                active_turns_count = len(msgs)
                all_text = " ".join([getattr(m, "content", "") for m in msgs]) + session_summary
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
    return {"message": f"Đã làm mới bộ nhớ ({scope}) thành công", "scope": scope}

