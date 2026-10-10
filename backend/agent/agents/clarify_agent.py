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
        question_text = f"To assist you best, could you please provide details about: {fields_str}?"
    else:
        question_text = "Could you please provide more details about the job requirements you are looking for?"

    # Interrupt execution and surface prompt to the caller
    user_answer = interrupt(
        {
            "message": question_text,
            "missing_fields": missing_fields,
        }
    )

    answer_str = str(user_answer) if user_answer is not None else ""

    # When resumed, append user answer and route back to supervisor
    return Command(
        goto="supervisor",
        update={
            "messages": [HumanMessage(content=answer_str)],
            "missing_fields": [],
            "hops": state.get("hops", 0) + 1,
        },
    )
