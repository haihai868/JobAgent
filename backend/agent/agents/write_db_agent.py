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
import logging
import uuid
from typing import Any, Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command, interrupt
from langgraph.errors import GraphInterrupt

logger = logging.getLogger(__name__)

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

# Tools bound to the authenticated user's own account (blocked for Guests)
USER_SCOPED_TOOL_NAMES: set[str] = {
    "get_user_profile_by_id",
    "get_saved_jobs",
    "save_job",
    "unsave_job",
    "update_user_profile_by_id",
}

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

WRITE_DB_AGENT_SYSTEM_PROMPT = SystemMessage(
    content="""\
You manage the user's Candidate Profile and Saved Jobs in JobAgent. Respond concisely in the user's language.

- Read operations (`get_user_profile_by_id`, `get_saved_jobs`, `get_job_by_id`): execute directly.
- Write operations (`update_user_profile_by_id`, `save_job`, `unsave_job`): the system pauses for human confirmation before modifying the DB.
- Incremental skill/role edits: prefer `add_skills`/`remove_skills`/`add_target_roles`/`remove_target_roles` (keeps existing skills and proficiency metadata intact); set `merge_mode="replace"` ONLY if the user explicitly asks to overwrite the entire list.
- Job references: map 1-indexed positions ("job 1") to `Recent search result job IDs`, or call `get_saved_jobs` once when removing a saved job named by company/title if its UUID is missing from context. Never fabricate IDs; ask to clarify if the target job cannot be resolved.
"""
)

# Backwards compatibility alias
WRITE_AGENT_SYSTEM_PROMPT = WRITE_DB_AGENT_SYSTEM_PROMPT

# ---------------------------------------------------------------------------
# LLM bound with tools
# ---------------------------------------------------------------------------

write_llm = model.bind_tools(ALL_TOOLS) if model and hasattr(model, "bind_tools") else None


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
        labels = {
            "summary": "tóm tắt hồ sơ",
            "target_roles": "vị trí mục tiêu",
            "add_target_roles": "thêm vị trí mục tiêu",
            "remove_target_roles": "xóa vị trí mục tiêu",
            "skills": "kỹ năng",
            "add_skills": "thêm kỹ năng",
            "remove_skills": "xóa kỹ năng",
        }
        changed = [
            labels.get(k, k)
            for k, v in args.items()
            if k != "user_id" and v is not None and not (k == "merge_mode" and v == "merge")
        ]
        if changed:
            return f"Đã cập nhật hồ sơ ứng viên thành công (các mục đã cập nhật: {', '.join(changed)})."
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
        tool_name = pending["tool_name"]
        tool_args = dict(pending.get("args") or {})
        state_uid = str(state.get("user_id") or "").strip()
        if tool_name in USER_SCOPED_TOOL_NAMES:
            if not state_uid:
                msgs.append(
                    AIMessage(
                        content="Vui lòng đăng nhập để thực hiện thao tác dữ liệu cá nhân.",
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
            tool_args["user_id"] = state_uid

        tool_fn = TOOL_MAP.get(tool_name)
        if tool_fn is None:
            msgs.append(
                AIMessage(
                    content=f"Không hỗ trợ thao tác '{tool_name}'.",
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
            result = tool_fn.invoke(tool_args)
            reply = _format_hitl_execution_reply(tool_name, tool_args, result)
        except Exception:
            logger.exception("write_confirm_tool_failed tool=%s", tool_name)
            reply = "Thao tác gặp lỗi khi cập nhật dữ liệu. Vui lòng thử lại sau."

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


def _stage_write_action(
    tool_name: str,
    tool_args: dict,
    prefix_messages: list[AIMessage],
    state: AgentState,
) -> Command:
    """Build PendingAction and pause at `write_confirm` for HITL approval."""
    human_description = _build_description(tool_name, tool_args)
    pending_action: PendingAction = {
        "tool_name": tool_name,
        "description": human_description,
        "args": tool_args,
    }
    return Command(
        goto="write_confirm",
        update={
            "pending_action": pending_action,
            "hitl_confirmed": None,
            "messages": prefix_messages,
            "hops": state.get("hops", 0) + 1,
            "next": "write_confirm",
        },
    )


def write_plan_node(state: AgentState, config: RunnableConfig) -> Command:  # noqa: C901
    """
    Node 1 of 2 (write_db_agent): invokes `write_llm`, runs read-only tools immediately,
    and hands off staged write operations to `write_confirm` without calling `interrupt()`.
    This guarantees LLM/read steps never re-execute when LangGraph resumes from `interrupt()`.
    """
    user_id: str = state.get("user_id", "")
    messages = state["messages"]

    # Resume path when pending_action + hitl_confirmed are pre-staged directly in state
    if state.get("pending_action") is not None and state.get("hitl_confirmed") is not None:
        return _execute_pending_decision(
            state=state,
            pending=state["pending_action"],
            confirmed=state.get("hitl_confirmed"),
        )

    try:
        context_parts = [WRITE_DB_AGENT_SYSTEM_PROMPT.content]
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
        if not write_llm:
            return Command(
                goto="responder",
                update={
                    "messages": [
                        AIMessage(
                            content="Chức năng trợ lý dữ liệu thông minh hiện chưa kích hoạt mô hình LLM.",
                            name="write_db_agent",
                        )
                    ],
                    "hops": state.get("hops", 0) + 1,
                    "next": "FINISH",
                },
            )

        llm_response = write_llm.invoke(call_messages)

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

        tool_messages: list[AIMessage] = []
        read_tool_msgs: list[ToolMessage] = []
        has_formatted_read_summary = False

        for tc in llm_response.tool_calls:
            tool_name: str = tc["name"]
            tool_args: dict = dict(tc["args"])
            state_uid = str(user_id or "").strip()

            if tool_name in USER_SCOPED_TOOL_NAMES:
                if not state_uid:
                    tool_messages.append(
                        AIMessage(
                            content="Vui lòng đăng nhập để xem hoặc cập nhật dữ liệu cá nhân (hồ sơ, việc làm đã lưu).",
                            name="write_db_agent",
                        )
                    )
                    continue
                # Always overwrite user_id from authoritative state (blocks prompt-injected user_id)
                tool_args["user_id"] = state_uid

            if tool_name not in WRITE_TOOL_NAMES:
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
                    has_formatted_read_summary = True
                elif tool_name == "get_job_by_id" and isinstance(result, dict) and "error" not in result:
                    content_str = _format_job_detail_summary(result)
                    has_formatted_read_summary = True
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
                read_tool_msgs.append(
                    ToolMessage(
                        content=json.dumps(result, ensure_ascii=False, default=str),
                        tool_call_id=tc.get("id") or f"read_{len(read_tool_msgs)}",
                        name=tool_name,
                    )
                )
            else:
                return _stage_write_action(tool_name, tool_args, tool_messages, state)

        # Bounded step 2 (Read -> Plan Write or Natural Summary -> HITL) without keyword heuristics
        if read_tool_msgs:
            followup = write_llm.invoke(list(call_messages) + [llm_response] + read_tool_msgs)
            state_uid = str(user_id or "").strip()
            for ftc in getattr(followup, "tool_calls", None) or []:
                f_name = ftc["name"]
                if f_name not in WRITE_TOOL_NAMES:
                    continue
                f_args = dict(ftc.get("args") or {})
                if f_name in USER_SCOPED_TOOL_NAMES:
                    if not state_uid:
                        return Command(
                            goto="responder",
                            update={
                                "messages": [
                                    AIMessage(
                                        content="Vui lòng đăng nhập để xem hoặc cập nhật dữ liệu cá nhân (hồ sơ, việc làm đã lưu).",
                                        name="write_db_agent",
                                    )
                                ],
                                "hops": state.get("hops", 0) + 1,
                                "next": "FINISH",
                            },
                        )
                    f_args["user_id"] = state_uid
                return _stage_write_action(f_name, f_args, [], state)

            if not has_formatted_read_summary and getattr(followup, "content", None):
                goto = "supervisor" if state.get("is_multi_intent") else "responder"
                return Command(
                    goto=goto,
                    update={
                        "messages": [AIMessage(content=str(followup.content), name="write_db_agent")],
                        "hops": state.get("hops", 0) + 1,
                        "next": "FINISH" if goto == "responder" else "supervisor",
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
        logger.exception("write_plan_node_failed")
        return Command(
            goto="responder",
            update={"error": f"write_db_agent: {exc}"},
        )


def write_confirm_node(state: AgentState, config: RunnableConfig) -> Command:
    """
    Node 2 of 2 (`write_confirm`): immediately pauses via `interrupt()` with zero
    prior LLM/read work so resuming from checkpoint never re-runs planning or read tools.
    """
    pending_action = state.get("pending_action")
    if not pending_action:
        goto = "supervisor" if state.get("is_multi_intent") else "responder"
        return Command(
            goto=goto,
            update={"next": "FINISH" if goto == "responder" else "supervisor"},
        )

    try:
        human_description = pending_action.get("description") or _build_description(
            pending_action["tool_name"], pending_action.get("args") or {}
        )
        user_answer = interrupt(
            {
                "message": (
                    "Thao tác cập nhật dữ liệu yêu cầu xác nhận từ bạn.\n\n"
                    + human_description
                    + "\n\nNhấn Xác nhận để thực thi hoặc Hủy để bỏ qua."
                ),
                "pending_action": pending_action,
            }
        )
        confirmed = _parse_confirmation(user_answer)
        return _execute_pending_decision(
            state=state,
            pending=pending_action,
            confirmed=confirmed,
        )
    except GraphInterrupt:
        raise
    except Exception as exc:
        logger.exception("write_confirm_node_failed")
        return Command(
            goto="responder",
            update={"pending_action": None, "hitl_confirmed": None, "error": f"write_confirm: {exc}"},
        )


# Backwards compatibility aliases
write_db_agent = write_plan_node
write_agent = write_plan_node
write_confirm = write_confirm_node


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_description(tool_name: str, args: dict) -> str:
    """Build a human-readable description of the pending write operation."""
    if tool_name == "update_user_profile_by_id":
        field_labels = {
            "summary": "Tóm tắt hồ sơ",
            "target_roles": "Vị trí mục tiêu",
            "add_target_roles": "Thêm vị trí mục tiêu",
            "remove_target_roles": "Xóa vị trí mục tiêu",
            "skills": "Kỹ năng",
            "add_skills": "Thêm kỹ năng",
            "remove_skills": "Xóa kỹ năng",
            "merge_mode": "Chế độ ghi",
        }
        changes = {
            field_labels.get(k, k): v
            for k, v in args.items()
            if k != "user_id" and v is not None and not (k == "merge_mode" and v == "merge")
        }
        if changes:
            lines = "\n".join(f"  - {k}: {v}" for k, v in changes.items())
            return f"Cập nhật hồ sơ — các thay đổi dự kiến:\n{lines}"
        return "Cập nhật hồ sơ (chưa chỉ định trường thay đổi)"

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
