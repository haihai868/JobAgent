"""
Clarify Agent node.

Prompts the user for missing information identified by the supervisor.
Uses `langgraph.types.interrupt()` to pause execution without calling an LLM.
"""

from typing import Any
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command, interrupt

from agent.state import AgentState


def clarify_node(state: AgentState, config: RunnableConfig) -> Command:
    """
    Pause execution to request missing fields from the user.
    Upon resume, store the user's answer into messages and return to supervisor.
    """
    missing_fields = state.get("missing_fields") or []
    
    if missing_fields:
        fields_str = ", ".join(missing_fields)
        question_text = f"Để hỗ trợ bạn tìm kiếm chính xác hơn, vui lòng cho tôi biết thêm thông tin về: {fields_str}."
    else:
        question_text = "Bạn vui lòng cung cấp thêm chi tiết về yêu cầu công việc bạn đang tìm kiếm nhé."

    # Interrupt execution and surface prompt to the caller
    user_answer = interrupt(
        {
            "message": question_text,
            "missing_fields": missing_fields,
        }
    )

    answer_str = str(user_answer) if user_answer is not None else ""

    # When resumed, append user answer, reset stale turn artifacts/hops, and route to supervisor
    return Command(
        goto="supervisor",
        update={
            "messages": [HumanMessage(content=answer_str)],
            "missing_fields": [],
            "user_query": answer_str,
            "job_picker_options": None,
            "fit_analysis": None,
            "skill_gap_analysis": None,
            "job_comparison": None,
            "cv_draft": None,
            "pending_action": None,
            "hitl_confirmed": None,
            "error": None,
            "hops": 0,
        },
    )
