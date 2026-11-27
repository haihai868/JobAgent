"""
Write DB Agent with Human-in-the-Loop (HITL) confirmation.

Flow
----
1. The LLM receives the user's message together with the available write tools
   and decides which operation to stage.
2. The agent stages a ``PendingAction`` in the graph state and calls
   ``langgraph.types.interrupt()`` – this **pauses** graph execution and
   surfaces a confirmation payload to the API caller.
3. The caller (frontend / test) resumes the graph by calling
   ``graph.ainvoke`` / ``graph.invoke`` with ``Command(resume=<answer>)``
   where ``<answer>`` is ``"yes"`` or ``"no"``.
4. On resume the agent reads the ``hitl_confirmed`` flag:
   - ``True``  → executes the buffered write tool and reports success.
   - ``False`` → cancels and informs the user.
5. Routes back to ``supervisor`` so the conversation can continue.

Exposed HITL payload (what the caller sees after interrupt)
-----------------------------------------------------------
A dict with the shape::

    {
        "tool_name":   "update_user_profile_by_id",
        "description": "Update your profile: set target_role='Backend Engineer' ...",
        "args":        {"user_id": "...", "target_role": "Backend Engineer", ...}
    }

The frontend should display this to the user and send back ``"yes"`` or ``"no"``.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command, interrupt
from langgraph.errors import GraphInterrupt

from agent.state import AgentState, PendingAction
from agent.tools.db_tools import (
    get_user_profile_by_id,
    get_job_by_id,
    save_job,
    unsave_job,
    get_saved_jobs,
    update_user_profile_by_id,
)
from app.integrations.llm import model
from agent.memory import build_memory_context_messages, DEFAULT_WINDOW_SIZE
from agent.agents.analysis_agent import _format_profile_summary, _format_job_detail_summary

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Tools that mutate state and therefore require HITL confirmation
WRITE_TOOLS = [save_job, unsave_job, update_user_profile_by_id]

# Read-only tools that the agent may call freely without confirmation
READ_TOOLS = [get_user_profile_by_id, get_job_by_id, get_saved_jobs]

ALL_TOOLS = READ_TOOLS + WRITE_TOOLS

# Map tool name -> callable so we can dispatch at runtime
TOOL_MAP: dict[str, Any] = {t.name: t for t in ALL_TOOLS}

# Names of tools that require confirmation
WRITE_TOOL_NAMES: set[str] = {t.name for t in WRITE_TOOLS}

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

WRITE_DB_AGENT_SYSTEM_PROMPT = SystemMessage(
    content="""\
You are a helpful Job Agent assistant responsible for managing database records (user's profile and saved jobs).

You have access to the following tools:

READ tools (no confirmation required):
  - get_user_profile_by_id  : Retrieve the user's current profile from database.
  - get_job_by_id           : Retrieve details of a specific job from database.
  - get_saved_jobs          : List all jobs saved by the user in database.

WRITE tools (require user confirmation before execution):
  - update_user_profile_by_id : Update the user's candidate profile fields in database.
  - save_job                  : Save a job to the user's saved list in database.
  - unsave_job                : Remove a job from the user's saved list in database.

INSTRUCTIONS:
1. Understand the user's intent from the conversation and always respond in the user's language.
2. If a write operation is needed, call the appropriate write tool. The system
   will automatically pause and ask the user to confirm before anything is
   changed in the database.
3. Provide clear, concise summaries of what you did or found.
4. Always use the exact `user_id` UUID from context, never make one up.
5. NEVER fabricate slug `job_id`s from job titles or company names. Only pass exact UUIDs from `Recent search result job IDs` (1-indexed: "job 1" = index 0, "job 2" = index 1) or `[job_id: ...]` in Long-Term Memory.
6. If the user asks to save/unsave a job without specifying which one and no search result IDs exist in context, call `get_saved_jobs` (for unsave) or ask the user to clarify which job they mean rather than guessing a `job_id`.
"""
)

# Backwards compatibility alias
WRITE_AGENT_SYSTEM_PROMPT = WRITE_DB_AGENT_SYSTEM_PROMPT

# ---------------------------------------------------------------------------
# LLM bound with tools
# ---------------------------------------------------------------------------

write_llm = model.bind_tools(ALL_TOOLS)


# ---------------------------------------------------------------------------
# Node function
# ---------------------------------------------------------------------------

def _format_hitl_execution_reply(tool_name: str, args: dict, result: Any) -> str:
    """Format a clean Vietnamese confirmation message after HITL approval instead of raw JSON."""
    if isinstance(result, dict) and "error" in result:
        return f"Không thể hoàn tất thao tác: {result['error']}"

    if tool_name == "save_job":
        title = result.get("job_title") or result.get("title") if isinstance(result, dict) else None
        company = result.get("company") if isinstance(result, dict) else None
        if title and company:
            return f"Đã lưu công việc **{title}** tại **{company}** vào danh sách việc làm đã lưu của bạn."
        return "Đã lưu công việc vào danh sách quan tâm của bạn thành công."

    if tool_name == "unsave_job":
        return "Đã bỏ lưu công việc khỏi danh sách việc làm đã lưu của bạn."

    if tool_name == "update_user_profile_by_id":
        changed = [k for k, v in args.items() if k != "user_id" and v is not None]
        if changed:
            return f"Đã cập nhật hồ sơ ứng viên thành công (các trường đã cập nhật: {', '.join(changed)})."
        return "Đã cập nhật hồ sơ ứng viên của bạn thành công."

    return "Đã thực hiện thao tác dữ liệu thành công."


def _execute_pending_decision(
    state: AgentState,
    pending: PendingAction,
    confirmed: Optional[bool],
    prefix_messages: Optional[list[AIMessage]] = None,
) -> Command:
    """Execute or cancel a buffered PendingAction after HITL confirmation."""
    msgs: list[AIMessage] = list(prefix_messages or [])
    goto = "supervisor" if state.get("is_multi_intent") else "responder"

    if confirmed is True:
        tool_fn = TOOL_MAP.get(pending["tool_name"])
        if tool_fn is None:
            msgs.append(
                AIMessage(
                    content=f"Không hỗ trợ thao tác '{pending['tool_name']}'.",
                    name="write_db_agent",
                )
            )
            return Command(
                goto=goto,
                update={
                    "pending_action": None,
                    "hitl_confirmed": None,
                    "messages": msgs,
                    "next": "FINISH" if goto == "responder" else "supervisor",
                },
            )

        try:
            result = tool_fn.invoke(pending["args"])
            reply = _format_hitl_execution_reply(pending["tool_name"], pending["args"], result)
        except Exception as exc:
            reply = f"Thao tác gặp lỗi khi cập nhật dữ liệu: {exc}"

        msgs.append(AIMessage(content=reply, name="write_db_agent"))
        return Command(
            goto=goto,
            update={
                "pending_action": None,
                "hitl_confirmed": None,
                "messages": msgs,
                "hops": state.get("hops", 0) + 1,
                "next": "FINISH" if goto == "responder" else "supervisor",
            },
        )

    msgs.append(
        AIMessage(
            content="Đã hủy thao tác. Không có thay đổi nào được thực hiện.",
            name="write_db_agent",
        )
    )
    return Command(
        goto=goto,
        update={
            "pending_action": None,
            "hitl_confirmed": None,
            "messages": msgs,
            "hops": state.get("hops", 0) + 1,
            "next": "FINISH" if goto == "responder" else "supervisor",
        },
    )


def write_db_agent(state: AgentState, config: RunnableConfig) -> Command:  # noqa: C901
    """
    LangGraph node for database write/read operations with Human-in-the-Loop confirmation.

    The node is designed to be used with a ``SqliteSaver`` (or any LangGraph
    checkpointer) so that the graph can be interrupted and resumed across
    HTTP requests.
    """
    user_id: str = state.get("user_id", "")
    messages = state["messages"]

    # ------------------------------------------------------------------
    # Resume path: if pending_action was pre-staged in state
    # ------------------------------------------------------------------
    if state.get("pending_action") is not None:
        return _execute_pending_decision(
            state=state,
            pending=state["pending_action"],
            confirmed=state.get("hitl_confirmed"),
        )

    # ------------------------------------------------------------------
    # Normal path: call the LLM to decide what to do
    # ------------------------------------------------------------------
    try:
        # Inject user_id and recent search results context into the system prompt
        context_parts = [WRITE_DB_AGENT_SYSTEM_PROMPT.content, f"Current user_id: {user_id}"]
        search_ctx = state.get("search_ctx")
        if search_ctx and search_ctx.get("result_job_ids"):
            job_ids = search_ctx["result_job_ids"]
            context_parts.append(f"Recent search result job IDs in order (1-indexed): {job_ids}")

        system_text = "\n\n".join(context_parts)
        call_messages = build_memory_context_messages(
            system_prompt=system_text,
            messages=messages,
            session_summary=state.get("session_summary"),
            window_size=DEFAULT_WINDOW_SIZE,
            include_worker_results_in_current_turn=False,
            user_id=str(user_id) if user_id else None,
        )
        llm_response = write_llm.invoke(call_messages)

        # If the LLM did NOT call any tool -> just return its text answer
        if not llm_response.tool_calls:
            goto = "supervisor" if state.get("is_multi_intent") else "responder"
            return Command(
                goto=goto,
                update={
                    "messages": [
                        AIMessage(content=llm_response.content, name="write_db_agent")
                    ],
                    "hops": state.get("hops", 0) + 1,
                    "next": "FINISH" if goto == "responder" else "supervisor",
                },
            )

        # ------------------------------------------------------------------
        # Process tool calls one by one.
        # Read tools are executed immediately.
        # The FIRST write tool encountered is staged for HITL confirmation.
        # (Multiple write calls in one turn are not supported; the LLM should
        # be prompted to do one write at a time.)
        # ------------------------------------------------------------------
        tool_messages: list[AIMessage] = []

        for tc in llm_response.tool_calls:
            tool_name: str = tc["name"]
            tool_args: dict = dict(tc["args"])

            # Ensure user_id is present if known from state
            if user_id and ("user_id" not in tool_args or not tool_args.get("user_id")):
                tool_args["user_id"] = user_id

            if tool_name not in WRITE_TOOL_NAMES:
                # --- Read tool: execute immediately ---
                tool_fn = TOOL_MAP.get(tool_name)
                if tool_fn is None:
                    tool_messages.append(
                        AIMessage(
                            content=f"Tool '{tool_name}' not found.",
                            name="write_db_agent",
                        )
                    )
                    continue

                result = tool_fn.invoke(tool_args)
                if tool_name == "get_user_profile_by_id" and isinstance(result, dict) and "error" not in result:
                    content_str = _format_profile_summary(result)
                elif tool_name == "get_job_by_id" and isinstance(result, dict) and "error" not in result:
                    content_str = _format_job_detail_summary(result)
                else:
                    content_str = (
                        f"[Read tool `{tool_name}` result]\n"
                        f"```json\n{json.dumps(result, default=str, indent=2)}\n```"
                    )
                tool_messages.append(
                    AIMessage(
                        content=content_str,
                        name="write_db_agent",
                    )
                )
            else:
                # --- Write tool: stage for HITL, then interrupt ---
                human_description = _build_description(tool_name, tool_args)

                pending_action: PendingAction = {
                    "tool_name": tool_name,
                    "description": human_description,
                    "args": tool_args,
                }

                # ``interrupt()`` raises ``GraphInterrupt`` internally.
                # LangGraph catches it, saves the checkpoint, and returns
                # the payload to the caller.  Execution resumes when the
                # caller provides a ``Command(resume=...)`` update.
                user_answer = interrupt(
                    {
                        "message": (
                            "A database write operation requires your confirmation.\n\n"
                            + human_description
                            + "\n\nReply 'yes' to confirm or 'no' to cancel."
                        ),
                        "pending_action": pending_action,
                    }
                )

                # ----------------------------------------------------------
                # After resume: execute or cancel directly without an extra loop
                # ----------------------------------------------------------
                confirmed = _parse_confirmation(user_answer)
                return _execute_pending_decision(
                    state=state,
                    pending=pending_action,
                    confirmed=confirmed,
                    prefix_messages=tool_messages,
                )

        # All tool calls were read-only -> return accumulated messages
        goto = "supervisor" if state.get("is_multi_intent") else "responder"
        return Command(
            goto=goto,
            update={
                "messages": tool_messages,
                "hops": state.get("hops", 0) + 1,
                "next": "FINISH" if goto == "responder" else "supervisor",
            },
        )

    except GraphInterrupt:
        raise
    except Exception as exc:
        return Command(
            goto="responder",
            update={"error": f"write_db_agent: {exc}"},
        )


# Backwards compatibility alias
write_agent = write_db_agent


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_description(tool_name: str, args: dict) -> str:
    """Build a human-readable description of the pending write operation."""
    if tool_name == "update_user_profile_by_id":
        changes = {k: v for k, v in args.items() if k != "user_id" and v is not None}
        if changes:
            lines = "\n".join(f"  - {k}: {v}" for k, v in changes.items())
            return f"Update Profile - the following fields will be changed:\n{lines}"
        return "Update Profile (no fields specified)"

    if tool_name == "save_job":
        job_id = args.get("job_id", "?")
        return f"Save Job - job `{job_id}` will be added to your saved list."

    if tool_name == "unsave_job":
        job_id = args.get("job_id", "?")
        return f"Unsave Job - job `{job_id}` will be removed from your saved list."

    # Generic fallback
    return f"{tool_name} with args: {json.dumps(args, default=str)}"


def _parse_confirmation(answer: Any) -> bool:
    """
    Parse the user's resume answer into a boolean.

    Accepts:
      - bool directly
      - strings like "yes", "y", "confirm", "ok", "true" (case-insensitive)
    Anything else (including "no", "cancel", "n") is treated as rejection.
    """
    if isinstance(answer, bool):
        return answer
    if isinstance(answer, str):
        return answer.strip().lower() in {"yes", "y", "confirm", "ok", "true", "1"}
    return False
