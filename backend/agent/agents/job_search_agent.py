import json
from typing import Any, Optional
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage, HumanMessage
from langgraph.types import Command

from agent.state import AgentState, SearchContext
from agent.security_context import agent_user_scope, get_active_agent_user_id, is_in_agent_execution
from agent.tools.search_job import search_jobs_in_db, search_jobs_on_web
from agent.tools.db_tools import get_job_by_id
from agent.memory import build_memory_context_messages, record_episodic_event, DEFAULT_WINDOW_SIZE
from langchain_core.runnables import RunnableConfig
from app.core.text_utils import extract_text_content as _extract_text_content
from app.integrations.llm import model


JOB_SEARCH_PROMPT = """\
You are an expert AI Job Search Assistant. Your primary goal is to help candidates discover and evaluate relevant job openings matching their skills, preferences, and background.

Available Tools:
1. `search_jobs_in_db`:
   - Search for jobs in the database by criteria (`target_role`, `location`, `skills`, `experience_level`, `remote`, `employment_type`, `min_salary`, `max_salary`, `salary_currency`, `search_mode`, `page`, `page_size`, `user_id`) (use `remote=True` instead of putting "Remote" in `location`; do not add `target_role` from profile unless searching by profile).
   - Salary rules: use exact currency (`'VND'` or `'USD'`, no auto-conversion). Convert VND millions to integers (e.g., "lương trên 25 triệu" -> `min_salary=25000000, salary_currency="VND"`; "salary >= $2000" -> `min_salary=2000, salary_currency="USD"`). If the user asks to search by preferences and Long-Term Memory records `min_salary`, pass it with `salary_currency="VND"` (or `"USD"` if <= 50000).
   - Set `use_candidate_profile=True` to automatically supplement criteria from the user's candidate profile in the database.
2. `search_jobs_on_web`:
   - Search live job postings directly on recruitment websites via Tavily when the user asks to find live/new jobs on the web (`/websearch`), or when `search_jobs_in_db` yields 0 matching results.
   - Parsed JDs are automatically saved to the database with persistent IDs so the candidate can analyze match, skill gaps, or generate CVs immediately.
3. `get_job_by_id`:
   - Retrieve full details of a specific job posting by its UUID to explain requirements, responsibilities, or match reasons.

Instructions:
- If the user explicitly requests web search (e.g., `/websearch`, "tìm trên web", "search live jobs"), call `search_jobs_on_web`.
- Otherwise, if the user specifies search criteria (e.g., job title, location, skills), extract those parameters and call `search_jobs_in_db`.
- If `search_jobs_in_db` yields 0 results (empty items), automatically try `search_jobs_on_web` with the same criteria once; if still empty, inform the user clearly and proactively suggest ways to broaden their search.
- Scope: ONLY search or show job details. NEVER score fit/match or analyze skill gaps yourself (the analysis agent handles that).
- If the user makes a general request without criteria (e.g., "Find jobs for me", "Tìm việc phù hợp với tôi", "What jobs fit my profile?"):
  - If they have not explicitly confirmed using their profile yet, politely ask in the user's language if they would like you to search using their candidate profile (e.g., in Vietnamese: *"Tôi có thể tìm các công việc phù hợp dựa trên hồ sơ ứng viên của bạn. Bạn có muốn tôi tiến hành tìm kiếm ngay không?"*).
  - Once confirmed or directly requested, call `search_jobs_in_db` with `use_candidate_profile=True` and provide the current `user_id`.
- If the user wants to refine previous search results (e.g., "Only show remote jobs", "In Da Nang") or see the next page, merge the new filters with previous search criteria or increment the `page` number.
- If the user asks to start a fresh search or clear filters (e.g., "Start a new search", "Clear old filters", "Xóa bộ lọc cũ"), discard previous criteria and search with only the new parameters.
- If the user refers to a job by relative position or order (e.g., "the first job", "job 2", "job thứ 2", "the job at <company>"):
  - Locate the corresponding valid job UUID from the `result_job_ids` list in the active search context (1st job = 1st UUID, 2nd job = 2nd UUID, etc.). Only use saved-job `[job_id: ...]` from Long-Term Memory when the user explicitly refers to saved jobs ("việc đã lưu"); in multi-intent queries ("tìm việc ... rồi đánh giá job đầu tiên"), ONLY call `search_jobs_in_db` and list the search results.
  - NEVER invent slug IDs or company strings as `job_id`. Call `get_job_by_id` ONLY with a valid UUID.
- If the user asks about a specific job UUID, call `get_job_by_id` with that UUID and provide a structured, easy-to-read overview.

Formatting:
- Present jobs clearly with: Job Title, Company, Location, Salary (show `salary_range` if provided, otherwise "Thỏa thuận"), Employment Type, and Key Requirements.
- Never hallucinate jobs, salaries, or details that do not exist in the database.
- Always communicate in the language used by the user.
"""


def _parse_tool_result_dict(content: Any) -> Optional[dict]:
    if isinstance(content, dict):
        return content
    if isinstance(content, str):
        try:
            loaded = json.loads(content)
            return loaded if isinstance(loaded, dict) else None
        except Exception:
            return None
    return None


def extract_search_ctx(messages: list[Any]) -> Optional[SearchContext]:
    """Extract SearchContext matching tool_call_id and tool name strictly for search tools."""
    search_tool_names = {"search_jobs_in_db", "search_jobs_on_web"}
    results_by_call_id: dict[str, dict] = {}
    fallback_search_result: Optional[dict] = None

    for m in messages:
        if isinstance(m, ToolMessage):
            parsed = _parse_tool_result_dict(m.content)
            if parsed is not None:
                tc_id = getattr(m, "tool_call_id", None)
                if tc_id:
                    results_by_call_id[str(tc_id)] = parsed
                if getattr(m, "name", None) in search_tool_names:
                    fallback_search_result = parsed

    matched_args: Optional[dict] = None
    matched_result: Optional[dict] = None

    for m in reversed(messages):
        if isinstance(m, AIMessage) and getattr(m, "tool_calls", None):
            for tc in reversed(m.tool_calls):
                if tc.get("name") in search_tool_names:
                    matched_args = dict(tc.get("args") or {})
                    tc_id = tc.get("id")
                    if tc_id and str(tc_id) in results_by_call_id:
                        matched_result = results_by_call_id[str(tc_id)]
                    else:
                        matched_result = fallback_search_result
                    break
        if matched_args is not None:
            break

    if matched_args is not None:
        result_job_ids: list[str] = []
        items: list[dict] = []
        if isinstance(matched_result, dict):
            raw_items = matched_result.get("items", [])
            if isinstance(raw_items, list):
                items = raw_items
                result_job_ids = [str(item.get("id")) for item in items if isinstance(item, dict) and "id" in item]

        is_profile = bool(matched_args.get("use_candidate_profile", False))
        clean_criteria = {k: v for k, v in matched_args.items() if k != "user_id"}
        return SearchContext(
            criteria=clean_criteria,
            result_job_ids=result_job_ids,
            source="cv" if is_profile else "user",
            items=items,
        )

    return None


@wrap_tool_call
def enforce_job_search_user_scope(request, handler):
    """Force authoritative state user_id on job search tools and block Guest profile lookups."""
    if not is_in_agent_execution():
        return handler(request)

    tc = request.tool_call
    tool_name = tc.get("name", "")
    if tool_name in {"search_jobs_in_db", "search_jobs_on_web"}:
        args = dict(tc.get("args") or {})
        state_uid = get_active_agent_user_id()
        if not state_uid:
            if args.get("use_candidate_profile"):
                return ToolMessage(
                    content=json.dumps(
                        {"error": "Vui lòng đăng nhập để tìm kiếm việc làm dựa trên hồ sơ cá nhân."},
                        ensure_ascii=False,
                    ),
                    tool_call_id=tc["id"],
                    name=tool_name,
                )
            args.pop("user_id", None)
        else:
            args["user_id"] = state_uid
        request = request.override(tool_call={**tc, "args": args})

    return handler(request)


class _UnconfiguredJobSearchAgent:
    """Safe mock fallback when LLM_PROVIDER=mock (model is None) at import time."""

    def invoke(self, inputs: dict[str, Any], config: Optional[RunnableConfig] = None) -> dict[str, Any]:
        return {
            "messages": [
                AIMessage(
                    content="Chức năng tìm kiếm nâng cao bằng AI cần cấu hình LLM. Bạn có thể dùng `/search` hoặc `/websearch`.",
                    name="job_search",
                )
            ]
        }


job_search_agent = (
    create_agent(
        model,
        tools=[search_jobs_in_db, search_jobs_on_web, get_job_by_id],
        middleware=[enforce_job_search_user_scope],
    )
    if model is not None
    else _UnconfiguredJobSearchAgent()
)


def job_search_node(state: AgentState, config: RunnableConfig) -> Command:
    """Node wrapping the job_search_agent execution and state updates."""
    try:
        user_id = state.get("user_id", "")
        search_ctx = state.get("search_ctx")

        # Build single unified SystemMessage (JOB_SEARCH_PROMPT + dynamic context + memory)
        context_parts = [JOB_SEARCH_PROMPT]
        if user_id:
            context_parts.append(f"Current user_id: {user_id}")
        if search_ctx:
            context_parts.append(f"Active search context from previous turn:\n{json.dumps(search_ctx, default=str)}")

        system_text = "\n\n".join(context_parts)
        invocation_messages = build_memory_context_messages(
            system_prompt=system_text,
            messages=state["messages"],
            session_summary=state.get("session_summary"),
            window_size=DEFAULT_WINDOW_SIZE,
            include_worker_results_in_current_turn=False,
            user_id=str(user_id) if user_id else None,
        )

        with agent_user_scope(str(user_id) if user_id else None):
            result = job_search_agent.invoke({"messages": invocation_messages}, config)
        result_messages = result.get("messages", [])
        last = result_messages[-1] if result_messages else AIMessage(content="No response from agent.")

        # Update search_ctx if search_jobs_in_db was invoked during this turn
        new_search_ctx = extract_search_ctx(result_messages)
        if new_search_ctx is not None:
            search_ctx = new_search_ctx
            if user_id and search_ctx.get("criteria"):
                crit_str = ", ".join(f"{k}={v}" for k, v in search_ctx["criteria"].items() if v)
                record_episodic_event(
                    str(user_id),
                    "JOB_SEARCH",
                    f"Tìm kiếm việc làm ({crit_str})",
                    metadata=search_ctx.get("criteria"),
                )
        else:
            # Check if user requested to reset/clear previous search filters
            last_human_text = ""
            for m in reversed(state.get("messages", [])):
                if isinstance(m, HumanMessage) or getattr(m, "type", None) == "human":
                    last_human_text = str(m.content).lower()
                    break

            reset_keywords = [
                "xóa bộ lọc", "xoa bo loc", "reset filter", "clear filter",
                "bắt đầu tìm kiếm mới", "bat dau tim kiem moi", "new search", "start fresh"
            ]
            if any(kw in last_human_text for kw in reset_keywords):
                search_ctx = None

        content = _extract_text_content(last.content)

        # Direct Worker-to-Responder Fast Edge:
        # Route directly to responder for single-intent queries to eliminate redundant supervisor loop.
        goto = "supervisor" if state.get("is_multi_intent") else "responder"

        return Command(
            goto=goto,
            update={
                "messages": [AIMessage(content=content, name="job_search")],
                "search_ctx": search_ctx,
                "hops": state.get("hops", 0) + 1,
                "next": "FINISH" if goto == "responder" else "supervisor",
            },
        )
    except Exception as e:
        return Command(
            goto="responder",
            update={"error": f"job_search: {e}"}
        )