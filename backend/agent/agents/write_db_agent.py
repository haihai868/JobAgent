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
1. Understand the user's intent from the conversation.
2. If a write operation is needed, call the appropriate write tool. The system
   will automatically pause and ask the user to confirm before anything is
   changed in the database.
3. Provide clear, concise summaries of what you did or found.
4. Always use the user_id from the conversation context, never make one up.
5. If the user refers to a job by relative order (e.g., 'save the first job', 'save job 2', 'unsave the second job'), map that position to the corresponding UUID from the recent search results list provided in the context (1st job = index 0, 2nd job = index 1).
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
    # Resume path: the graph was interrupted for HITL and is now resuming
    # ------------------------------------------------------------------
    if state.get("pending_action") is not None:
        pending: PendingAction = state["pending_action"]
        confirmed: bool | None = state.get("hitl_confirmed")

        if confirmed is True:
            # --- Execute the buffered write tool ---
            tool_fn = TOOL_MAP.get(pending["tool_name"])
            if tool_fn is None:
                goto = "supervisor" if state.get("is_multi_intent") else "responder"
                return Command(
                    goto=goto,
                    update={
                        "pending_action": None,
                        "hitl_confirmed": None,
                        "messages": [
                            AIMessage(
                                content=f"Error: unknown tool '{pending['tool_name']}'.",
                                name="write_db_agent",
                            )
                        ],
                        "next": "FINISH" if goto == "responder" else "supervisor",
                    },
                )

            try:
                result = tool_fn.invoke(pending["args"])
                reply = (
                    f"Done! Here is the result:\n\n```json\n"
                    f"{json.dumps(result, default=str, indent=2)}\n```"
                )
            except Exception as exc:
                reply = f"The operation failed with an error: {exc}"

            goto = "supervisor" if state.get("is_multi_intent") else "responder"
            return Command(
                goto=goto,
                update={
                    "pending_action": None,
                    "hitl_confirmed": None,
                    "messages": [AIMessage(content=reply, name="write_db_agent")],
                    "hops": state.get("hops", 0) + 1,
                    "next": "FINISH" if goto == "responder" else "supervisor",
                },
            )

        else:
            # confirmed is False or None -> treat as cancellation
            goto = "supervisor" if state.get("is_multi_intent") else "responder"
            return Command(
                goto=goto,
                update={
                    "pending_action": None,
                    "hitl_confirmed": None,
                    "messages": [
                        AIMessage(
                            content="Operation cancelled. No changes were made.",
                            name="write_db_agent",
                        )
                    ],
                    "hops": state.get("hops", 0) + 1,
                    "next": "FINISH" if goto == "responder" else "supervisor",
                },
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
                tool_messages.append(
                    AIMessage(
                        content=(
                            f"[Read tool `{tool_name}` result]\n"
                            f"```json\n{json.dumps(result, default=str, indent=2)}\n```"
                        ),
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
                # After resume: store the answer and re-enter via the
                # resume path at the top of this function.
                # ----------------------------------------------------------
                confirmed = _parse_confirmation(user_answer)
                return Command(
                    goto="write_db_agent",   # loop back to self for the resume path
                    update={
                        "pending_action": pending_action,
                        "hitl_confirmed": confirmed,
                        "messages": tool_messages,  # flush any read-tool results
                    },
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
