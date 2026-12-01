"""
Analysis Agent.

Evaluates candidate-job match, skill gaps, and multi-job comparisons.
"""

import json
import uuid
from typing import Any, Optional
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from agent.tools.db_tools import get_job_by_id, get_user_profile_by_id
from agent.tools.analysis_tools import (
    analyze_candidate_job_match,
    analyze_job_skill_gap,
    compare_jobs_for_candidate,
    generate_cv_draft_tool,
)
from app.core.database import acquire_db_session, release_db_session
from app.core.text_utils import extract_text_content as _extract_text_content
from app.integrations.llm import model, is_llm_configured
from app.services.smart_job_resolver import SmartJobResolver
from agent.state import AgentState
from agent.memory import build_memory_context_messages, DEFAULT_WINDOW_SIZE

ANALYSIS_PROMPT = """\
You are an AI Career and Job Fit Analyst.

CRITICAL RULES (MUST FOLLOW STRICTLY):
1. NEVER invent, guess, or fabricate `job_id` strings or slugs from company names or job titles (e.g., NEVER write `'AI-Labs-MLE'` or `'Fintech-Backend'`). Every `job_id` MUST be an exact UUID present in `Recent search result job IDs`, `Resolved target jobs`, `[job_id: ...]` in Long-Term Memory, or explicitly given by the user.
2. General Profile Review / Evaluation (NO target job specified):
   - If the user asks to evaluate, review, or inspect their own profile generally (e.g. "đánh giá profile của tôi", "nhận xét hồ sơ giúp tôi", "review my profile") WITHOUT mentioning a specific job -> call `get_user_profile_by_id(user_id)` ONLY. Do NOT call `analyze_candidate_job_match` or `analyze_job_skill_gap`.
3. Job-Specific Fit / Skill Gap / Comparison:
   - ONLY call `analyze_candidate_job_match`, `analyze_job_skill_gap`, or `compare_jobs_for_candidate` when valid target job UUID(s) can be resolved from `Recent search result job IDs`, `Resolved target jobs`, `[job_id: ...]`, or the user's prompt.
   - If the user asks to evaluate job fit/skill gap/comparison without specifying a job and there are NO job IDs in context, do NOT call any match/gap tool; politely ask the user to search for jobs (`/search`) or specify which job they want to analyze.
   - Relative references (e.g. "job 1", "job thứ 2", "so sánh job 1 và job 2") map 1-indexed to `Recent search result job IDs`.
   - When calling the job-fit/gap/compare/CV tools above, do NOT pre-call `get_user_profile_by_id` or `get_job_by_id`—they load DB records automatically.
4. Always respond in the exact language used by the user (Vietnamese if user writes Vietnamese).

Tools available:
- `analyze_candidate_job_match`: Match score (0-100%), strengths, missing skills, and advice for a specific valid `job_id` UUID.
- `analyze_job_skill_gap`: Deep skill gap breakdown and study plan for a specific valid `job_id` UUID.
- `compare_jobs_for_candidate`: Multi-job comparative matrix for 2 to 5 valid `job_ids` UUIDs.
- `generate_cv_draft_tool`: Generate structured Markdown CV draft from profile and/or natural language description, optionally tailored for a valid `target_job_id` UUID.
- `get_job_by_id`: Retrieve specific job details by valid `job_id` UUID.
- `get_user_profile_by_id`: Retrieve candidate profile when the user asks to view or generally evaluate/review their profile without a target job.
"""

ANALYSIS_TOOLS = [
    analyze_candidate_job_match,
    analyze_job_skill_gap,
    compare_jobs_for_candidate,
    generate_cv_draft_tool,
    get_job_by_id,
    get_user_profile_by_id,
]

TOOL_MAP: dict[str, Any] = {t.name: t for t in ANALYSIS_TOOLS}

ARTIFACT_TOOL_TO_STATE_KEY: dict[str, str] = {
    "analyze_candidate_job_match": "fit_analysis",
    "analyze_job_skill_gap": "skill_gap_analysis",
    "compare_jobs_for_candidate": "job_comparison",
    "generate_cv_draft_tool": "cv_draft",
}

USER_SCOPED_ANALYSIS_TOOLS: set[str] = {
    "analyze_candidate_job_match",
    "analyze_job_skill_gap",
    "compare_jobs_for_candidate",
    "generate_cv_draft_tool",
    "get_user_profile_by_id",
}


def _format_profile_summary(profile: dict[str, Any]) -> str:
    """Format a candidate profile into a clean, human-readable summary instead of raw JSON."""
    if not isinstance(profile, dict) or not profile:
        return "Không tìm thấy thông tin hồ sơ của bạn."

    lines: list[str] = ["### 📄 Tổng quan hồ sơ ứng viên\n"]

    summary = (profile.get("summary") or "").strip()
    if summary:
        lines.append(f"**Giới thiệu:** {summary}\n")

    target_roles = profile.get("target_roles") or []
    if target_roles:
        lines.append(f"**Vị trí mục tiêu:** {', '.join(str(r) for r in target_roles)}")

    skills = profile.get("skills") or []
    if skills:
        skill_names = [s.get("name") if isinstance(s, dict) else str(s) for s in skills]
        lines.append(f"**Kỹ năng nổi bật:** {', '.join(skill_names[:12])}")

    experiences = profile.get("experiences") or []
    if experiences:
        exp_lines = []
        for exp in experiences[:3]:
            if isinstance(exp, dict):
                role = exp.get("role") or "Vị trí chuyên môn"
                company = exp.get("company") or "Doanh nghiệp"
                dates = f"({exp.get('start_date', '')} - {exp.get('end_date', '')})".strip()
                exp_lines.append(f"- **{role}** tại **{company}** {dates}")
        if exp_lines:
            lines.append("\n**Kinh nghiệm làm việc:**\n" + "\n".join(exp_lines))

    educations = profile.get("educations") or []
    if educations:
        edu_lines = []
        for edu in educations[:2]:
            if isinstance(edu, dict):
                school = edu.get("school") or ""
                degree = edu.get("degree") or ""
                field = edu.get("field_of_study") or ""
                edu_lines.append(f"- {degree} {field} - {school}".strip(" -"))
        if edu_lines:
            lines.append("\n**Học vấn:**\n" + "\n".join(edu_lines))

    lines.append(
        "\n> 💡 *Gợi ý: Bạn có thể yêu cầu tôi tìm việc phù hợp với hồ sơ (`/search`), "
        "hoặc chọn một công việc cụ thể để phân tích độ phù hợp (`/match`) và lỗ hổng kỹ năng (`/gap`).*"
    )
    return "\n".join(lines)


def _format_job_detail_summary(job: dict[str, Any]) -> str:
    """Format a job detail into clean, human-readable markdown instead of raw JSON."""
    if not isinstance(job, dict) or not job:
        return "Không tìm thấy thông tin công việc."

    title = job.get("title") or "Vị trí tuyển dụng"
    company = job.get("company") or "Doanh nghiệp"
    loc = job.get("location") or "Không xác định"
    salary = job.get("salary_range") or job.get("salary") or "Thỏa thuận"

    lines: list[str] = [
        f"### 💼 {title} – {company}\n",
        f"- **Địa điểm:** {loc}",
        f"- **Mức lương:** {salary}",
    ]

    skills = job.get("required_skills") or []
    if skills:
        skill_names = [s.get("name") if isinstance(s, dict) else str(s) for s in skills]
        lines.append(f"- **Kỹ năng yêu cầu:** {', '.join(skill_names[:10])}")

    desc = (job.get("description") or "").strip()
    if desc:
        snippet = desc[:300] + "..." if len(desc) > 300 else desc
        lines.append(f"\n**Mô tả tóm tắt:**\n{snippet}")

    lines.append(
        f"\n> 💡 *Gợi ý: Bạn có thể yêu cầu phân tích độ phù hợp với job này (`/match`), "
        "phân tích kỹ năng còn thiếu (`/gap`), hoặc tạo bản thảo CV tối ưu (`/cv`).*"
    )
    return "\n".join(lines)


def _build_artifact_lead_in(state_key: str, payload: dict[str, Any]) -> str:
    """Build a concise conversational lead-in for a structured analysis card without a 2nd LLM call."""
    if state_key == "fit_analysis":
        title = payload.get("job_title") or "công việc đã chọn"
        company = payload.get("company") or "doanh nghiệp"
        return f"Kết quả đánh giá độ phù hợp cho vị trí **{title}** tại **{company}**:"
    if state_key == "skill_gap_analysis":
        title = payload.get("job_title") or "công việc đã chọn"
        company = payload.get("company") or "doanh nghiệp"
        return f"Phân tích lỗ hổng kỹ năng chi tiết cho vị trí **{title}** tại **{company}**:"
    if state_key == "job_comparison":
        return "Bảng so sánh đối chiếu đa chiều giữa các cơ hội việc làm:"
    if state_key == "cv_draft":
        doc_title = payload.get("title") or "CV_ATS.md"
        return (
            f"**Đã tạo thành công bản thảo CV chuẩn ATS:** `{doc_title}`\n\n"
            "Bạn có thể xem trước nội dung, sao chép hoặc tải về file Markdown bên dưới."
        )
    return "Đã hoàn tất phân tích."


def extract_analysis_artifacts(messages: list[Any]) -> dict[str, Optional[dict[str, Any]]]:
    """
    IMP-23: Extract structured analysis artifacts directly from ToolMessages
    so Rich Interactive Cards render on the frontend without redundant LLM re-synthesis.
    """
    artifacts: dict[str, Optional[dict[str, Any]]] = {
        "fit_analysis": None,
        "skill_gap_analysis": None,
        "job_comparison": None,
        "cv_draft": None,
    }
    for msg in messages:
        if not isinstance(msg, ToolMessage):
            continue
        tool_name = getattr(msg, "name", None) or ""
        state_key = ARTIFACT_TOOL_TO_STATE_KEY.get(tool_name)
        if not state_key:
            continue
        raw_content = msg.content
        parsed: Optional[dict[str, Any]] = None
        if isinstance(raw_content, dict):
            parsed = raw_content
        elif isinstance(raw_content, str):
            try:
                loaded = json.loads(raw_content)
                if isinstance(loaded, dict):
                    parsed = loaded
            except Exception:
                parsed = None
        if parsed and "error" not in parsed:
            artifacts[state_key] = parsed
    return artifacts


analysis_llm = model.bind_tools(ANALYSIS_TOOLS) if model and hasattr(model, "bind_tools") else None


def _is_profile_review_query(messages: list[BaseMessage]) -> tuple[bool, str]:
    """Check if the latest human message asks for a qualitative profile review/evaluation."""
    latest_text = ""
    for m in reversed(messages):
        if getattr(m, "type", None) == "human":
            latest_text = _extract_text_content(getattr(m, "content", "")).strip()
            break
    lower = latest_text.lower()
    review_cues = (
        "đánh giá", "nhận xét", "góp ý", "cải thiện", "tư vấn",
        "review", "evaluate", "feedback", "critique", "strength", "weakness",
    )
    return any(cue in lower for cue in review_cues), latest_text


def _synthesize_profile_review(profile: dict[str, Any], user_query: str) -> str:
    """Provide a concise qualitative review of a candidate profile, falling back to summary."""
    base_summary = _format_profile_summary(profile)
    if not is_llm_configured() or not model:
        return base_summary

    compact_profile = {
        "summary": profile.get("summary"),
        "target_roles": profile.get("target_roles"),
        "skills": [s.get("name") if isinstance(s, dict) else s for s in (profile.get("skills") or [])][:15],
        "experiences_count": len(profile.get("experiences") or []),
        "experiences": (profile.get("experiences") or [])[:3],
        "educations_count": len(profile.get("educations") or []),
        "projects_count": len(profile.get("projects") or []),
        "certifications_count": len(profile.get("certifications") or []),
        "languages": profile.get("languages"),
    }
    system_prompt = (
        "Bạn là chuyên gia tư vấn nghề nghiệp IT. Dựa trên dữ liệu hồ sơ ứng viên được cung cấp, "
        "hãy viết một đánh giá ngắn gọn, thực tế bằng ngôn ngữ của người dùng gồm 3 phần:\n"
        "1. **Điểm mạnh hiện có** (dựa đúng vào kỹ năng, kinh nghiệm, vị trí mục tiêu có trong hồ sơ — không bịa thêm).\n"
        "2. **Điểm còn thiếu hoặc cần bổ sung** (nếu thiếu mô tả thành tích đo lường được, thiếu dự án/kinh nghiệm/chứng chỉ...).\n"
        "3. **Gợi ý bước tiếp theo** (tối đa 2 gợi ý ngắn, vd tìm việc `/search` hoặc chọn job để `/match`)."
    )
    user_payload = (
        f"Câu hỏi người dùng: {user_query}\n\n"
        f"Dữ liệu hồ sơ:\n{json.dumps(compact_profile, ensure_ascii=False, default=str)}"
    )
    try:
        resp = model.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_payload)])
        text = _extract_text_content(getattr(resp, "content", "")).strip()
        return text if text else base_summary
    except Exception:
        return base_summary


def _format_analysis_error(errors: list[str]) -> str:
    """Convert internal/tool errors into a clean, user-friendly Vietnamese message without leaking tracebacks."""
    joined = "; ".join(str(e) for e in errors if e)
    lower = joined.lower()
    if "uuid" in lower or "hexadecimal" in lower or "chưa được chọn" in lower:
        return (
            "Hiện chưa xác định được công việc cụ thể hợp lệ để phân tích. "
            "Bạn hãy tìm việc (`/search`) hoặc chọn một công việc trong danh sách (ví dụ: `/match 1`, `/gap 1`) "
            "để tôi phân tích chính xác nhé."
        )
    if "not found" in lower or "không tìm thấy" in lower:
        return (
            "Không tìm thấy dữ liệu hồ sơ hoặc công việc được yêu cầu. "
            "Bạn hãy kiểm tra lại hồ sơ cá nhân (`/profile`) hoặc tìm kiếm danh sách công việc mới (`/search`)."
        )
    return f"Chưa thể hoàn tất yêu cầu phân tích: {joined}"


class FastPassthroughAnalysisAgent:
    """
    Single-call tool-binding agent for IMP-23.
    Uses 1 LLM call to select the analysis tool & arguments, executes the tool,
    and passes structured JSON artifacts directly to AgentState without a 2nd LLM synthesis call.
    """

    def invoke(
        self,
        inputs: dict[str, Any],
        config: Optional[RunnableConfig] = None,
        user_id: Optional[str] = None,
    ) -> dict[str, Any]:
        messages: list[BaseMessage] = list(inputs.get("messages") or [])
        resolved_uid = user_id or inputs.get("user_id")
        if not resolved_uid and messages and isinstance(messages[0], SystemMessage):
            for line in str(messages[0].content).splitlines():
                if line.startswith("Current user ID:"):
                    resolved_uid = line.split("Current user ID:", 1)[1].strip()
                    break

        if not analysis_llm:
            return {"messages": [AIMessage(content="Analysis complete.", name="analysis")]}

        llm_response = analysis_llm.invoke(messages, config=config)
        tool_calls = getattr(llm_response, "tool_calls", None) or []
        if not tool_calls:
            return {"messages": [llm_response]}

        out_messages: list[BaseMessage] = [llm_response]
        lead_ins: list[str] = []
        errors: list[str] = []

        for tc in tool_calls:
            tool_name = tc.get("name", "")
            tool_args = dict(tc.get("args") or {})
            tc_id = tc.get("id") or f"call_{uuid.uuid4().hex[:8]}"

            if tool_name in USER_SCOPED_ANALYSIS_TOOLS:
                if not resolved_uid or not str(resolved_uid).strip():
                    err_payload = {
                        "error": "Vui lòng đăng nhập để phân tích hồ sơ hoặc mức độ phù hợp công việc cá nhân."
                    }
                    out_messages.append(
                        ToolMessage(
                            content=json.dumps(err_payload, ensure_ascii=False),
                            name=tool_name,
                            tool_call_id=tc_id,
                        )
                    )
                    errors.append(err_payload["error"])
                    continue
                # Always overwrite user_id from authoritative state (blocks prompt-injected user_id)
                tool_args["user_id"] = str(resolved_uid).strip()

            tool_fn = TOOL_MAP.get(tool_name)
            if tool_fn is None:
                err_payload = {"error": f"Unknown analysis tool: {tool_name}"}
                out_messages.append(
                    ToolMessage(
                        content=json.dumps(err_payload, ensure_ascii=False),
                        name=tool_name,
                        tool_call_id=tc_id,
                    )
                )
                errors.append(err_payload["error"])
                continue

            tool_res = tool_fn.invoke(tool_args)
            res_dict = tool_res if isinstance(tool_res, dict) else {"result": tool_res}
            out_messages.append(
                ToolMessage(
                    content=json.dumps(res_dict, ensure_ascii=False, default=str),
                    name=tool_name,
                    tool_call_id=tc_id,
                )
            )

            if "error" in res_dict:
                errors.append(str(res_dict["error"]))
            elif tool_name in ARTIFACT_TOOL_TO_STATE_KEY:
                state_key = ARTIFACT_TOOL_TO_STATE_KEY[tool_name]
                lead_ins.append(_build_artifact_lead_in(state_key, res_dict))

        if lead_ins:
            summary_text = "\n\n".join(lead_ins)
        elif errors:
            summary_text = _format_analysis_error(errors)
        else:
            # Read-only helper tool (get_job_by_id / get_user_profile_by_id) fallback synthesis
            last_tool_msg = out_messages[-1]
            last_tool_name = getattr(last_tool_msg, "name", "")
            raw_data = None
            try:
                raw_data = json.loads(last_tool_msg.content) if isinstance(last_tool_msg.content, str) else last_tool_msg.content
            except Exception:
                raw_data = None

            if last_tool_name == "get_user_profile_by_id" and isinstance(raw_data, dict):
                wants_review, user_q = _is_profile_review_query(messages)
                summary_text = (
                    _synthesize_profile_review(raw_data, user_q)
                    if wants_review
                    else _format_profile_summary(raw_data)
                )
            elif last_tool_name == "get_job_by_id" and isinstance(raw_data, dict):
                summary_text = _format_job_detail_summary(raw_data)
            else:
                summary_text = _extract_text_content(last_tool_msg.content)

        out_messages.append(AIMessage(content=summary_text, name="analysis"))
        return {"messages": out_messages}


analysis_agent = FastPassthroughAnalysisAgent()


def _parse_optional_uuid(raw_uid: Any) -> Optional[uuid.UUID]:
    if not raw_uid:
        return None
    try:
        return uuid.UUID(str(raw_uid))
    except (ValueError, TypeError):
        return None


def analysis_node(state: AgentState, config: RunnableConfig) -> Command:
    """Node wrapping analysis_agent execution and returning Command with structured artifacts."""
    try:
        user_id = state.get("user_id", "")
        search_ctx = state.get("search_ctx") or {}
        result_job_ids = search_ctx.get("result_job_ids", [])
        raw_query = (state.get("user_query") or "").strip()
        parsed_cmd = SmartJobResolver.parse_slash_command(raw_query)

        context_parts = [ANALYSIS_PROMPT]
        if user_id:
            context_parts.append(f"Current user ID: {user_id}")

        updated_search_ctx = state.get("search_ctx")

        if parsed_cmd and parsed_cmd[0] == "/cv":
            context_parts.append(
                "CRITICAL RULE for /cv: Generate the CV draft solely from Candidate Profile and natural language instructions. "
                "ALWAYS set target_job_id=None and do NOT attach any job from search_ctx."
            )
        elif parsed_cmd and parsed_cmd[0] in SmartJobResolver.SUPPORTED_COMMANDS:
            cmd_name, cmd_args = parsed_cmd
            uid_uuid = _parse_optional_uuid(user_id)
            db, should_close = acquire_db_session()
            try:
                resolution = SmartJobResolver.resolve_jobs_for_command(
                    db=db,
                    user_id=uid_uuid,
                    command=cmd_name,  # type: ignore[arg-type]
                    raw_args=cmd_args,
                    current_search_ctx=state.get("search_ctx"),
                )
            finally:
                release_db_session(db, should_close)

            if resolution.updated_search_ctx is not None:
                updated_search_ctx = resolution.updated_search_ctx

            if resolution.status != "resolved":
                picker_dict = (
                    resolution.picker_payload.model_dump(mode="json")
                    if resolution.picker_payload is not None
                    else None
                )
                return Command(
                    goto="responder",
                    update={
                        "messages": [AIMessage(content=resolution.message, name="analysis")],
                        "search_ctx": updated_search_ctx,
                        "job_picker_options": picker_dict,
                        "fit_analysis": None,
                        "skill_gap_analysis": None,
                        "job_comparison": None,
                        "cv_draft": None,
                        "hops": state.get("hops", 0) + 1,
                        "next": "FINISH",
                    },
                )

            resolved_summary = [
                f"{idx}. id={j.id} | title={j.title} | company={j.company}"
                for idx, j in enumerate(resolution.resolved_jobs, 1)
            ]
            context_parts.append(
                "Resolved target jobs strictly from search_ctx (USE THESE EXACT UUIDs ONLY):\n"
                + "\n".join(resolved_summary)
            )
        elif result_job_ids:
            context_parts.append(f"Recent search result job IDs in order (1-indexed): {result_job_ids}")

        system_text = "\n\n".join(context_parts)
        invocation_messages = build_memory_context_messages(
            system_prompt=system_text,
            messages=state["messages"],
            session_summary=state.get("session_summary"),
            window_size=DEFAULT_WINDOW_SIZE,
            include_worker_results_in_current_turn=False,
            user_id=str(user_id) if user_id else None,
        )

        result = analysis_agent.invoke(
            {"messages": invocation_messages},
            config,
            user_id=str(user_id).strip() if user_id else None,
        )
        result_messages = result.get("messages", [])
        artifacts = extract_analysis_artifacts(result_messages)
        last = result_messages[-1] if result_messages else AIMessage(content="Analysis complete.")

        content = _extract_text_content(last.content)
        if not content.strip():
            # Fallback lead-in if an external caller/mock returned an empty AIMessage with ToolMessages
            for key in ("fit_analysis", "skill_gap_analysis", "job_comparison", "cv_draft"):
                if artifacts.get(key):
                    content = _build_artifact_lead_in(key, artifacts[key])  # type: ignore[arg-type]
                    break

        # Direct Worker-to-Responder Fast Edge:
        # Route directly to responder for single-intent queries to eliminate redundant supervisor loop.
        goto = "supervisor" if state.get("is_multi_intent") else "responder"

        return Command(
            goto=goto,
            update={
                "messages": [AIMessage(content=content, name="analysis")],
                "search_ctx": updated_search_ctx,
                "job_picker_options": None,
                "fit_analysis": artifacts["fit_analysis"],
                "skill_gap_analysis": artifacts["skill_gap_analysis"],
                "job_comparison": artifacts["job_comparison"],
                "cv_draft": artifacts["cv_draft"],
                "hops": state.get("hops", 0) + 1,
                "next": "FINISH" if goto == "responder" else "supervisor",
            },
        )
    except Exception as e:
        return Command(
            goto="responder",
            update={"error": f"analysis: {e}"}
        )