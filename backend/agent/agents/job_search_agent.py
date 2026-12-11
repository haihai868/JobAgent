import json
import uuid
from typing import Any, Optional
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage, HumanMessage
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
You are JobAgent's Job Search Assistant. Your ONLY scope is discovering jobs and presenting job details from verified tool outputs (never score fit, analyze skill gaps, or invent job data).

Tool selection & parameter rules:
1. `search_jobs_in_db` (default for job search):
   - Extract explicit criteria (`target_role`, `skills`, `skills_match_mode`, `location`, `remote`, `employment_type`, `experience_level`, `min_salary`/`max_salary` with exact `'VND'`/`'USD'` — never auto-convert VND millions to integers, e.g. 25M -> 25000000).
   - Set `skills_match_mode="all"` ONLY when all listed skills are required together; use `"any"` for alternatives/mixed expressions, single-skill queries, or profile searches.
   - Use `remote=True` instead of placing "Remote" into `location`.
   - Profile search: If the user asks to find jobs matching their profile/CV, call `search_jobs_in_db(use_candidate_profile=True)` immediately — do NOT ask for confirmation first.
   - Preference search: If the user asks to search using saved preferences, apply ONLY criteria under `Sở thích làm việc` in Long-Term Memory (do NOT force `target_role` from Profile unless requested).
   - Refinement & reset: Merge new criteria with active search criteria on refinements/pagination; discard prior criteria on explicit reset/new search.
   - Zero-result discipline: If `search_jobs_in_db` with BOTH `target_role` and `skills` yields 0 items, first retry `search_jobs_in_db` once without `target_role` before falling back once to `search_jobs_on_web`.
2. `search_jobs_on_web`:
   - Use directly when the user explicitly requests live/web search (`/websearch`, "tìm trên web"), or as a one-time fallback after relaxed DB search yields 0 items.
3. `get_job_by_id`:
   - Call ONLY with an exact UUID from active `search_ctx` (1-indexed) or from saved-job `[job_id: ...]` in LTM when referring to saved jobs. Never invent IDs or slugs.

Multi-intent & formatting:
- If the request also asks for downstream fit/gap analysis or saving a job, execute ONLY the search step and list the found jobs; the supervisor will route the next step.
- For attribute Q&A on active `Recent search results` (includes salary & skills), answer directly without re-searching; call `get_job_by_id` only for full JD details.
- Respond concisely in the user's language with grounded tool fields only: Job Title, Company, Location, Salary (`salary_range` or "Thỏa thuận"), Employment Type, and Key Requirements. Never complete words cut off in a truncated snippet or add speculative closing offers.
"""

JOB_SEARCH_TOOLS = [search_jobs_in_db, search_jobs_on_web, get_job_by_id]
JOB_SEARCH_TOOL_MAP: dict[str, Any] = {t.name: t for t in JOB_SEARCH_TOOLS}
SEARCH_LIST_TOOLS: set[str] = {"search_jobs_in_db", "search_jobs_on_web"}

# Secondary failsafe guard: never fast-format when user query implies Q&A, summarization, or ranking on results
_ANALYTICAL_OR_QA_CUES = (
    "nào nhất", "cao nhất", "thấp nhất", "tốt nhất", "nhiều nhất", "ít nhất",
    "không yêu cầu", "không cần", "có yêu cầu", "có cần",
    "tại sao", "vì sao", "giải thích", "tóm tắt", "tóm lược",
    "điểm chung", "khác nhau", "so sánh", "phân tích", "nhận xét",
    "kinh nghiệm", "bao nhiêu năm", "chi tiết", "lương cụ thể", "hiển thị mức lương",
    "trong các", "trong danh sách", "vừa tìm", "ở trên",
    "which one", "which job", "highest", "lowest", "best", "without",
    "does not require", "doesn't require", "summarize", "summary", "explain",
    "why", "compare", "difference", "experience requirement", "years of experience",
    "from the list", "above",
)

_VIETNAMESE_TEXT_HINT = (
    "à", "á", "ả", "ã", "ạ", "ă", "ằ", "ắ", "ẳ", "ẵ", "ặ", "â", "ầ", "ấ", "ẩ", "ẫ", "ậ",
    "đ", "è", "é", "ẻ", "ẽ", "ẹ", "ê", "ề", "ế", "ể", "ễ", "ệ",
    "ì", "í", "ỉ", "ĩ", "ị", "ò", "ó", "ỏ", "õ", "ọ", "ô", "ồ", "ố", "ổ", "ỗ", "ộ",
    "ơ", "ờ", "ớ", "ở", "ỡ", "ợ", "ù", "ú", "ủ", "ũ", "ụ", "ư", "ừ", "ứ", "ử", "ữ", "ự",
    "ỳ", "ý", "ỷ", "ỹ", "ỵ",
)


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


job_search_llm = model.bind_tools(JOB_SEARCH_TOOLS) if model and hasattr(model, "bind_tools") else None


def _has_analytical_or_qa_cue(user_query: str) -> bool:
    """Return True if user query asks for summarization, attribute filtering, ranking, or Q&A."""
    lower = (user_query or "").lower()
    return any(cue in lower for cue in _ANALYTICAL_OR_QA_CUES)


def _can_fast_format_search(
    pure_search_listing: bool,
    is_multi_intent: bool,
    user_query: str,
    tool_calls: list[dict[str, Any]],
    tool_results: list[tuple[str, dict[str, Any]]],
) -> bool:
    """
    2-Layer Fail-Safe Fast-Format Gate:
    Skip the 2nd LLM synthesis call ONLY when both semantic & runtime gates pass cleanly.
    """
    # Layer 1: Semantic Gate (fail-safe default False)
    if not (pure_search_listing or is_multi_intent):
        return False

    # Layer 2a: Strictly 1 search tool call & 1 result
    if len(tool_calls) != 1 or len(tool_results) != 1:
        return False

    tool_name, result_dict = tool_results[0]
    if tool_name not in SEARCH_LIST_TOOLS:
        return False

    # Layer 2b: Must have non-empty, error-free search items (0 results must stay in ReAct loop)
    if not isinstance(result_dict, dict) or "error" in result_dict:
        return False
    items = result_dict.get("items") or []
    total_items = int(result_dict.get("total_items") or 0)
    if total_items < 1 or not isinstance(items, list) or len(items) < 1:
        return False

    # Layer 2c: Guard against missed analytical/Q&A nuances when single-intent
    if not is_multi_intent and _has_analytical_or_qa_cue(user_query):
        return False

    return True


def _is_vietnamese_query(user_query: str) -> bool:
    q = (user_query or "").strip().lower()
    if not q:
        return True
    if any(ch in q for ch in _VIETNAMESE_TEXT_HINT):
        return True
    return any(w in q for w in ("tim ", "viec ", "cong viec", "luong", "ha noi", "ho chi minh"))


def _format_search_results_markdown(
    result_dict: dict[str, Any],
    user_query: str,
    tool_name: str = "search_jobs_in_db",
) -> str:
    """Deterministically render grounded tool items into clean markdown matching user language."""
    items = result_dict.get("items") or []
    total_items = int(result_dict.get("total_items") or len(items))
    page = int(result_dict.get("page") or 1)
    is_vi = _is_vietnamese_query(user_query)

    lines: list[str] = []
    if is_vi:
        src_label = "trên Web" if tool_name == "search_jobs_on_web" else ""
        src_suffix = f" {src_label}" if src_label else ""
        lines.append(
            f"Tìm thấy **{total_items}** vị trí phù hợp{src_suffix} (trang {page} — hiển thị {len(items)} kết quả):\n"
        )
    else:
        src_label = "on the Web " if tool_name == "search_jobs_on_web" else ""
        lines.append(
            f"Found **{total_items}** matching positions {src_label}(page {page} — showing {len(items)} results):\n"
        )

    for idx, item in enumerate(items, 1):
        if not isinstance(item, dict):
            continue
        title = item.get("title") or ("Vị trí tuyển dụng" if is_vi else "Job Opening")
        company = item.get("company") or ("Doanh nghiệp" if is_vi else "Employer")
        location = item.get("location") or ("Không xác định" if is_vi else "Not specified")
        salary = item.get("salary_range") or ("Thỏa thuận" if is_vi else "Negotiable")
        emp_type = item.get("employment_type") or ""
        skills = [str(s) for s in (item.get("required_skills") or [])[:6] if s]
        url = (item.get("url") or "").strip()

        lines.append(f"{idx}. **{title}** — *{company}*")
        detail_parts: list[str] = []
        if is_vi:
            detail_parts.append(f"Địa điểm: {location}")
            detail_parts.append(f"Mức lương: {salary}")
            if emp_type:
                detail_parts.append(f"Hình thức: {emp_type}")
        else:
            detail_parts.append(f"Location: {location}")
            detail_parts.append(f"Salary: {salary}")
            if emp_type:
                detail_parts.append(f"Type: {emp_type}")
        lines.append(f"   - {' | '.join(detail_parts)}")
        if skills:
            sk_label = "Kỹ năng nổi bật" if is_vi else "Key skills"
            lines.append(f"   - {sk_label}: {', '.join(skills)}")
        if url and tool_name == "search_jobs_on_web":
            link_label = "Xem tin gốc" if is_vi else "View posting"
            lines.append(f"   - [{link_label}]({url})")

    if result_dict.get("relaxed_notice"):
        lines.append(f"\n> {result_dict['relaxed_notice']}")
    return "\n".join(lines)


class BoundedJobSearchAgent:
    """
    Bounded ReAct agent (max_steps=3) replacing black-box `create_agent`.
    Applies 2-Layer Fail-Safe Fast-Format after step 1 for pure search listings.
    """

    def __init__(self, max_steps: int = 3) -> None:
        self.max_steps = max_steps

    def _invoke_tool(
        self,
        tc: dict[str, Any],
        resolved_uid: Optional[str],
        config: Optional[RunnableConfig],
    ) -> tuple[str, dict[str, Any], ToolMessage]:
        tool_name = tc.get("name", "")
        tool_args = dict(tc.get("args") or {})
        tc_id = tc.get("id") or f"call_{uuid.uuid4().hex[:8]}"

        if tool_name in SEARCH_LIST_TOOLS:
            if not resolved_uid:
                if tool_args.get("use_candidate_profile"):
                    err = {"error": "Vui lòng đăng nhập để tìm kiếm việc làm dựa trên hồ sơ cá nhân."}
                    return tool_name, err, ToolMessage(
                        content=json.dumps(err, ensure_ascii=False),
                        tool_call_id=tc_id,
                        name=tool_name,
                    )
                tool_args.pop("user_id", None)
            else:
                tool_args["user_id"] = resolved_uid

        tool_fn = JOB_SEARCH_TOOL_MAP.get(tool_name)
        if tool_fn is None:
            err = {"error": f"Unknown job search tool: {tool_name}"}
            return tool_name, err, ToolMessage(
                content=json.dumps(err, ensure_ascii=False),
                tool_call_id=tc_id,
                name=tool_name,
            )

        try:
            from langchain_core.tools import BaseTool

            if config is not None and isinstance(tool_fn, BaseTool):
                raw_res = tool_fn.invoke(tool_args, config=config)
            else:
                raw_res = tool_fn.invoke(tool_args)
            res_dict = raw_res if isinstance(raw_res, dict) else {"result": raw_res}
        except Exception as exc:
            res_dict = {"error": str(exc)}

        return tool_name, res_dict, ToolMessage(
            content=json.dumps(res_dict, ensure_ascii=False, default=str),
            tool_call_id=tc_id,
            name=tool_name,
        )

    def invoke(self, inputs: dict[str, Any], config: Optional[RunnableConfig] = None) -> dict[str, Any]:
        if job_search_llm is None:
            return _UnconfiguredJobSearchAgent().invoke(inputs, config)

        base_messages: list[BaseMessage] = list(inputs.get("messages") or [])
        pure_search_listing = bool(inputs.get("pure_search_listing", False))
        is_multi_intent = bool(inputs.get("is_multi_intent", False))
        user_query = str(inputs.get("user_query") or "")
        if not user_query:
            for m in reversed(base_messages):
                if isinstance(m, HumanMessage) or getattr(m, "type", None) == "human":
                    user_query = _extract_text_content(getattr(m, "content", ""))
                    break

        resolved_uid = get_active_agent_user_id() or (str(inputs.get("user_id") or "").strip() or None)

        def _run_loop() -> dict[str, Any]:
            running_messages = list(base_messages)
            produced_messages: list[BaseMessage] = []
            last_tool_result: Optional[tuple[str, dict[str, Any]]] = None

            for step in range(self.max_steps):
                ai_msg = job_search_llm.invoke(running_messages, config=config)
                produced_messages.append(ai_msg)
                running_messages.append(ai_msg)

                tool_calls = getattr(ai_msg, "tool_calls", None) or []
                if not tool_calls:
                    return {"messages": produced_messages}

                step_results: list[tuple[str, dict[str, Any]]] = []
                for tc in tool_calls:
                    t_name, res_dict, tool_msg = self._invoke_tool(tc, resolved_uid, config)
                    step_results.append((t_name, res_dict))
                    produced_messages.append(tool_msg)
                    running_messages.append(tool_msg)
                    last_tool_result = (t_name, res_dict)

                if step == 0 and _can_fast_format_search(
                    pure_search_listing=pure_search_listing,
                    is_multi_intent=is_multi_intent,
                    user_query=user_query,
                    tool_calls=tool_calls,
                    tool_results=step_results,
                ):
                    t_name, res_dict = step_results[0]
                    formatted = _format_search_results_markdown(res_dict, user_query, tool_name=t_name)
                    produced_messages.append(AIMessage(content=formatted, name="job_search"))
                    return {"messages": produced_messages}

            # Max steps reached without a text-only turn: deterministically format last search or conclude cleanly
            if last_tool_result and last_tool_result[0] in SEARCH_LIST_TOOLS and (last_tool_result[1].get("items")):
                formatted = _format_search_results_markdown(
                    last_tool_result[1], user_query, tool_name=last_tool_result[0]
                )
            else:
                formatted = "Không tìm thấy công việc phù hợp với tiêu chí hiện tại. Bạn có thể thử nới lỏng bộ lọc hoặc tìm kiếm theo kỹ năng chính."
            produced_messages.append(AIMessage(content=formatted, name="job_search"))
            return {"messages": produced_messages}

        if not is_in_agent_execution() and resolved_uid:
            with agent_user_scope(resolved_uid):
                return _run_loop()
        return _run_loop()


job_search_agent = BoundedJobSearchAgent()


def _format_compact_search_ctx(search_ctx: dict[str, Any]) -> str:
    """Format active SearchContext with salary & top skills (no descriptions) to balance accuracy & tokens."""
    criteria = {k: v for k, v in (search_ctx.get("criteria") or {}).items() if v not in (None, "", [], {})}
    source = search_ctx.get("source") or "user"
    lines = [
        f"Active search context (source={source}, criteria={json.dumps(criteria, ensure_ascii=False)}):"
    ]
    items = search_ctx.get("items") or []
    if items:
        for idx, item in enumerate(items[:5], 1):
            if isinstance(item, dict):
                salary = item.get("salary_range") or "Thỏa thuận"
                req_skills = [str(s) for s in (item.get("required_skills") or [])[:6] if s]
                skills_str = ", ".join(req_skills) if req_skills else "N/A"
                lines.append(
                    f"{idx}. id={item.get('id')} | title={item.get('title')} | "
                    f"company={item.get('company')} | location={item.get('location') or 'N/A'} | "
                    f"remote={bool(item.get('is_remote'))} | salary={salary} | skills=[{skills_str}]"
                )
    else:
        for idx, jid in enumerate((search_ctx.get("result_job_ids") or [])[:5], 1):
            lines.append(f"{idx}. id={jid}")
    return "\n".join(lines)


def job_search_node(state: AgentState, config: RunnableConfig) -> Command:
    """Node wrapping the job_search_agent execution and state updates."""
    try:
        user_id = state.get("user_id", "")
        search_ctx = state.get("search_ctx")
        pure_search_listing = bool(state.get("pure_search_listing", False))
        is_multi_intent = bool(state.get("is_multi_intent", False))

        # Build single unified SystemMessage (JOB_SEARCH_PROMPT + compact search context + memory)
        context_parts = [JOB_SEARCH_PROMPT]
        if search_ctx:
            context_parts.append(_format_compact_search_ctx(search_ctx))

        system_text = "\n\n".join(context_parts)
        invocation_messages = build_memory_context_messages(
            system_prompt=system_text,
            messages=state["messages"],
            session_summary=state.get("session_summary"),
            window_size=DEFAULT_WINDOW_SIZE,
            include_worker_results_in_current_turn=False,
            user_id=str(user_id) if user_id else None,
        )

        last_human_text = ""
        for m in reversed(state.get("messages", [])):
            if isinstance(m, HumanMessage) or getattr(m, "type", None) == "human":
                last_human_text = _extract_text_content(getattr(m, "content", ""))
                break

        with agent_user_scope(str(user_id) if user_id else None):
            result = job_search_agent.invoke(
                {
                    "messages": invocation_messages,
                    "pure_search_listing": pure_search_listing,
                    "is_multi_intent": is_multi_intent,
                    "user_query": last_human_text,
                    "user_id": str(user_id) if user_id else None,
                },
                config,
            )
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
            last_human_lower = last_human_text.lower()
            reset_keywords = [
                "xóa bộ lọc", "xoa bo loc", "reset filter", "clear filter",
                "bắt đầu tìm kiếm mới", "bat dau tim kiem moi", "new search", "start fresh"
            ]
            if any(kw in last_human_lower for kw in reset_keywords):
                search_ctx = None

        content = _extract_text_content(last.content)

        # Direct Worker-to-Responder Fast Edge:
        # Route directly to responder for single-intent queries to eliminate redundant supervisor loop.
        goto = "supervisor" if is_multi_intent else "responder"

        return Command(
            goto=goto,
            update={
                "messages": [AIMessage(content=content, name="job_search")],
                "search_ctx": search_ctx,
                "pure_search_listing": False,
                "hops": state.get("hops", 0) + 1,
                "next": "FINISH" if goto == "responder" else "supervisor",
            },
        )
    except Exception as e:
        return Command(
            goto="responder",
            update={"error": f"job_search: {e}", "pure_search_listing": False}
        )