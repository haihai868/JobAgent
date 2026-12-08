"""
Supervisor agent.

Examines the conversation state and routes to the appropriate specialised node:

  job_search     - User wants to find / search for jobs.
  analysis       - User wants analysis / gap analysis / job-fit evaluation.
  write_db_agent - User wants to mutate data (update profile, save/unsave a job) or view profile/saved jobs.
  clarify        - Insufficient information; agent needs to ask the user.
  FINISH         - Task is complete; route to responder.

The ``missing_fields`` list is used by the clarify agent to prompt the user
for the specific information that is missing.
"""

from typing import Literal, Optional
from pydantic import BaseModel
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langgraph.types import Command

from agent.state import AgentState
from agent.memory import (
    build_memory_context_messages,
    get_user_long_term_preferences,
    build_long_term_memory_block,
    clear_user_long_term_memory,
    DEFAULT_WINDOW_SIZE,
)
from app.integrations.llm import model

SUPERVISOR_PROMPT = """\
You are the supervisor of a Job Agent system. Your job is to route the user's
request to the most appropriate specialised agent.

Available agents:
  - job_search     : Search for jobs based on criteria or profile, view job details.
  - analysis       : Analyse job/profile fit, identify skill gaps, compare jobs, or generate ATS-compliant CV drafts (from profile and/or natural language description).
  - write_db_agent : Perform DB write operations (update profile, save/unsave a job) or view profile/saved jobs.
  - clarify        : Ask the user for missing information before proceeding.
  - FINISH         : General conversational responses, greetings, capability discovery, general career/CV/interview advice (no DB/tool action needed), out-of-domain queries, or when the task is fully complete.

Rules:
  1. Choose ``FINISH`` for greetings (e.g. "hi", "hello"), capability questions (e.g. "what can you do?"), general career/CV/ATS/interview advice that does not inspect user data or generate a concrete CV draft (e.g. "làm sao để có 1 CV tốt?", "ATS là gì?", "cách trả lời phỏng vấn STAR"), out-of-domain requests (e.g. general chit-chat, poetry, cooking, unrelated topics), or stating work/job preferences without asking to search or edit profile fields (e.g. "Tôi chỉ quan tâm việc remote"). The responder will handle these directly.
  2. Choose ``write_db_agent`` whenever the user wants to view or update their profile, or view, save, or remove saved jobs. If the user refers to a job relatively (e.g. "save job 2", "lưu job đầu tiên"), route to ``write_db_agent``.
  3. Choose ``job_search`` for searching jobs (by criteria or profile), refining or paginating searches, resetting filters, or viewing/explaining details of a specific job (including relative references like "job 1", "first job").
  4. Choose ``analysis`` ONLY when the user wants concrete evaluation or generation backed by data: match scoring, gap analysis, job comparison, profile evaluation, or actually generating/tailoring a CV draft (from candidate profile or natural language). Do NOT route general "how to write a good CV" advice questions to ``analysis``. In multi-intent turns requiring fit/gap/compare/CV, you MUST route to ``analysis`` before ``FINISH`` (never rely on narrative fit commentary from ``job_search``).
  5. Choose ``clarify`` only when critical information is missing and cannot be inferred; list the missing fields in ``missing_fields``.
  6. Choose ``FINISH`` once the requested action is complete and the agent has responded.
  7. After 6 hops, always route to FINISH to avoid infinite loops.
  8. Set ``is_multi_intent`` to True only if the user query explicitly demands multiple distinct operations across different agents in one prompt (e.g. "find python jobs and then evaluate fit for the first job"). For single-task queries, set ``is_multi_intent`` to False.
"""

HELP_MESSAGE = """\
### ⚡ Danh mục lệnh nhanh

Bạn có thể sử dụng các lệnh tắt sau để thao tác trực tiếp và chính xác:
- `/search <từ khóa / tiêu chí>`: Tìm kiếm việc làm nhanh trong kho dữ liệu (vd: `/search Python Hanoi`, `/search remote React`).
- `/websearch <từ khóa / tiêu chí>`: Tìm kiếm việc làm mới trực tiếp trên Web qua Tavily (vd: `/websearch Golang Hanoi`).
- `/match <#số hoặc tên>`: Đánh giá độ phù hợp với công việc trong bối cảnh tìm kiếm (vd: `/match 1`, `/match MoMo`).
- `/gap <#số hoặc tên>`: Phân tích chi tiết lỗ hổng kỹ năng (vd: `/gap 1`).
- `/compare <#1, #2>`: So sánh đa chiều các công việc (vd: `/compare 1, 2`).
- `/cv [mô tả thêm]`: Sinh bản thảo CV chuẩn ATS từ hồ sơ ứng viên cá nhân (vd: `/cv`, `/cv 2 năm kinh nghiệm backend`).
- `/profile` hoặc `/me`: Xem hồ sơ ứng viên cá nhân hiện tại.
- `/saved`: Xem danh sách việc làm đã lưu.
- `/clear` hoặc `/reset`: Đặt lại ngữ cảnh hội thoại và bộ lọc tìm kiếm.
- `/help`: Xem danh mục hướng dẫn các lệnh tắt.
"""


class Route(BaseModel):
    next: Literal["job_search", "write_db_agent", "analysis", "clarify", "FINISH"]
    missing_fields: list[str] = []
    reason: str
    is_multi_intent: bool = False


supervisor_llm = (
    model.with_structured_output(Route)
    if model and hasattr(model, "with_structured_output")
    else None
)


def supervisor(state: AgentState) -> Command:
    """Route the current turn to the appropriate specialised agent."""
    hops = state.get("hops", 0)
    messages = state.get("messages", [])

    if hops >= 6 or state.get("error"):
        return Command(goto="responder")

    # Single-intent workers already completed -> route directly to responder.
    # For is_multi_intent=True, let supervisor re-evaluate worker results to run the next step.
    if (
        not state.get("is_multi_intent")
        and messages
        and isinstance(messages[-1], AIMessage)
        and messages[-1].name in {"job_search", "write_db_agent", "analysis"}
    ):
        return Command(
            goto="responder",
            update={"next": "FINISH", "hops": hops + 1}
        )

    # AG-18: Fast Deterministic Slash Commands Handling
    last_human_msg = None
    for m in reversed(messages):
        if isinstance(m, HumanMessage):
            last_human_msg = m
            break

    if last_human_msg and isinstance(last_human_msg.content, str) and last_human_msg.content.strip().startswith("/"):
        raw_cmd = last_human_msg.content.strip()
        parts = raw_cmd.split(maxsplit=1)
        command_name = parts[0].lower()
        args = parts[1].strip() if len(parts) > 1 else ""

        if command_name in {"/help", "/?"}:
            return Command(
                goto="responder",
                update={
                    "messages": [AIMessage(content=HELP_MESSAGE, name="responder")],
                    "next": "FINISH",
                    "hops": hops + 1,
                }
            )

        if command_name in {"/clear", "/reset"}:
            user_id = state.get("user_id")
            if args.lower() == "all" and user_id:
                clear_user_long_term_memory(str(user_id))
                msg_text = " Đã làm mới hoàn toàn cả bộ nhớ phiên (Short-term) và bộ nhớ dài hạn (Long-term)."
                prefs_update = {}
            else:
                msg_text = " Đã làm mới ngữ cảnh hội thoại và bộ lọc tìm kiếm (Bộ nhớ dài hạn vẫn được bảo toàn)."
                prefs_update = state.get("user_preferences")
            return Command(
                goto="responder",
                update={
                    "messages": [AIMessage(content=msg_text, name="responder")],
                    "search_ctx": {"criteria": {}, "result_job_ids": [], "source": "user"},
                    "job_picker_options": None,
                    "session_summary": None,
                    "summarized_msg_count": 0,
                    "user_preferences": prefs_update,
                    "next": "FINISH",
                    "hops": hops + 1,
                }
            )

        if command_name == "/memory":
            user_id = state.get("user_id")
            ltm_block = build_long_term_memory_block(str(user_id)) if user_id else ""
            mem_msg = (
                f"### 🧠 Bộ nhớ Dài hạn (Long-Term Memory)\n{ltm_block}"
                if ltm_block
                else "🧠 Hiện chưa có sở thích dài hạn nào được ghi nhận. Hãy trò chuyện về vị trí, kỹ năng, mức lương hoặc địa điểm bạn mong muốn!"
            )
            return Command(
                goto="responder",
                update={
                    "messages": [AIMessage(content=mem_msg, name="responder")],
                    "next": "FINISH",
                    "hops": hops + 1,
                }
            )

        if command_name in {"/profile", "/me"}:
            return Command(
                goto="write_db_agent",
                update={
                    "messages": [HumanMessage(content="Xem hồ sơ ứng viên cá nhân của tôi")],
                    "next": "write_db_agent",
                    "hops": hops + 1,
                }
            )

        if command_name == "/saved":
            return Command(
                goto="write_db_agent",
                update={
                    "messages": [HumanMessage(content="Xem danh sách việc làm đã lưu")],
                    "next": "write_db_agent",
                    "hops": hops + 1,
                }
            )

        if command_name == "/search":
            search_query = args if args else "việc làm mới nhất"
            return Command(
                goto="job_search",
                update={
                    "messages": [HumanMessage(content=f"Tìm kiếm việc làm {search_query}")],
                    "next": "job_search",
                    "hops": hops + 1,
                }
            )

        if command_name in {"/websearch", "/web"}:
            search_query = args if args else "Software Engineer"
            return Command(
                goto="job_search",
                update={
                    "messages": [HumanMessage(content=f"Hãy gọi search_jobs_on_web để tìm việc làm mới trực tiếp trên Web với tiêu chí: {search_query}")],
                    "next": "job_search",
                    "hops": hops + 1,
                }
            )

        if command_name == "/match":
            target = f"job {args}" if args else "công việc trong bối cảnh tìm kiếm"
            return Command(
                goto="analysis",
                update={
                    "messages": [HumanMessage(content=f"Đánh giá mức độ phù hợp với {target}")],
                    "user_query": raw_cmd,
                    "job_picker_options": None,
                    "next": "analysis",
                    "hops": hops + 1,
                }
            )

        if command_name == "/gap":
            target = f"job {args}" if args else "công việc trong bối cảnh tìm kiếm"
            return Command(
                goto="analysis",
                update={
                    "messages": [HumanMessage(content=f"Phân tích lỗ hổng kỹ năng (skill gap) cho {target}")],
                    "user_query": raw_cmd,
                    "job_picker_options": None,
                    "next": "analysis",
                    "hops": hops + 1,
                }
            )

        if command_name == "/compare":
            target = args if args else "các công việc trong bối cảnh tìm kiếm"
            return Command(
                goto="analysis",
                update={
                    "messages": [HumanMessage(content=f"So sánh các công việc {target}")],
                    "user_query": raw_cmd,
                    "job_picker_options": None,
                    "next": "analysis",
                    "hops": hops + 1,
                }
            )

        if command_name == "/cv":
            cv_prompt = (
                f"Sinh bản thảo CV chuẩn ATS từ hồ sơ ứng viên cá nhân (KHÔNG gắn target_job_id), kết hợp mô tả: {args}"
                if args
                else "Sinh bản thảo CV chuẩn ATS từ hồ sơ ứng viên cá nhân (KHÔNG gắn target_job_id)"
            )
            return Command(
                goto="analysis",
                update={
                    "messages": [HumanMessage(content=cv_prompt)],
                    "user_query": raw_cmd,
                    "job_picker_options": None,
                    "next": "analysis",
                    "hops": hops + 1,
                }
            )

        # Unknown slash command
        unknown_msg = f"⚠️ Không nhận diện được lệnh tắt `{command_name}`.\n\n" + HELP_MESSAGE
        return Command(
            goto="responder",
            update={
                "messages": [AIMessage(content=unknown_msg, name="responder")],
                "next": "FINISH",
                "hops": hops + 1,
            }
        )

    # Long-term memory (Tầng 3): read persisted preferences (extraction runs once at API boundary)
    user_id = state.get("user_id")
    user_preferences = state.get("user_preferences")
    if user_id and not user_preferences:
        user_preferences = get_user_long_term_preferences(str(user_id))

    # Short-term session memory (Tầng 2): use existing summary on hot path (updated post-turn in background)
    session_summary = state.get("session_summary")

    # Format call messages using multi-tier memory (Long-term + Short-term summary + Sliding window)
    call_messages = build_memory_context_messages(
        system_prompt=SUPERVISOR_PROMPT,
        messages=messages,
        session_summary=session_summary,
        window_size=DEFAULT_WINDOW_SIZE,
        include_worker_results_in_current_turn=True,
        user_id=str(user_id) if user_id else None,
    )
    if call_messages and isinstance(call_messages[-1], AIMessage):
        last_h_idx = max(
            (i for i, m in enumerate(messages) if isinstance(m, HumanMessage)),
            default=-1,
        )
        ran_workers = [
            m.name
            for m in messages[last_h_idx + 1 :]
            if isinstance(m, AIMessage) and getattr(m, "name", None) and m.name != "responder"
        ]
        hint = f" Workers already run this turn: {ran_workers}." if ran_workers else ""
        call_messages.append(
            HumanMessage(content=f"Evaluate the state and select the next agent or FINISH.{hint}")
        )

    if not supervisor_llm:
        return Command(
            goto="responder",
            update={
                "next": "FINISH",
                "is_multi_intent": False,
                "hops": hops + 1,
                "error": None
                if (messages and isinstance(messages[-1], AIMessage) and messages[-1].name)
                else "LLM provider is not configured.",
            },
        )

    decision = supervisor_llm.invoke(call_messages)

    goto = "responder" if decision.next == "FINISH" else decision.next
    return Command(
        goto=goto,
        update={
            "next": decision.next,
            "missing_fields": decision.missing_fields,
            "is_multi_intent": False if decision.next == "FINISH" else decision.is_multi_intent,
            "session_summary": session_summary,
            "user_preferences": user_preferences,
            "hops": hops + 1,
        },
    )