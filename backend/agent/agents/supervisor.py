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
from app.integrations.llm import model

SUPERVISOR_PROMPT = """\
You are the supervisor of a Job Agent system. Your job is to route the user's
request to the most appropriate specialised agent.

Available agents:
  - job_search     : Search for jobs based on criteria or profile, view job details.
  - analysis       : Analyse job/profile fit, identify skill gaps, or compare jobs.
  - write_db_agent : Perform DB write operations (update profile, save/unsave a job) or view profile/saved jobs.
  - clarify        : Ask the user for missing information before proceeding.
  - FINISH         : General conversational responses, greetings, capability discovery, out-of-domain queries, or when the task is fully complete.

Rules:
  1. Choose ``FINISH`` for greetings (e.g. "hi", "hello"), capability questions (e.g. "what can you do?"), or out-of-domain requests (e.g. general chit-chat, poetry, cooking, unrelated topics). The responder will handle these directly.
  2. Choose ``write_db_agent`` whenever the user wants to view or update their profile, or view, save, or remove saved jobs. If the user refers to a job relatively (e.g. "save job 2", "lưu job đầu tiên"), route to ``write_db_agent``.
  3. Choose ``job_search`` for searching jobs (by criteria or profile), refining or paginating searches, resetting filters, or viewing/explaining details of a specific job (including relative references like "job 1", "first job").
  4. Choose ``analysis`` for match scoring, gap analysis, or fit evaluation between candidate profile and job(s).
  5. Choose ``clarify`` only when critical information is missing and cannot be inferred; list the missing fields in ``missing_fields``.
  6. Choose ``FINISH`` once the requested action is complete and the agent has responded.
  7. After 6 hops, always route to FINISH to avoid infinite loops.
"""


class Route(BaseModel):
    next: Literal["job_search", "write_db_agent", "analysis", "clarify", "FINISH"]
    missing_fields: list[str] = []
    reason: str

    # For analysis agent
    analysis_mode: Literal["match", "gap", "both"] = "both"
    # Reference to a specific job: "this", "2", "first", or None
    job_ref: Optional[str] = None


supervisor_llm = model.with_structured_output(Route)


def supervisor(state: AgentState) -> Command:
    """Route the current turn to the appropriate specialised agent."""
    hops = state.get("hops", 0)
    messages = state.get("messages", [])

    if hops >= 6 or state.get("error"):
        return Command(goto="responder")

    # If the last message is from a worker agent that just finished, route to responder
    if messages and isinstance(messages[-1], AIMessage) and messages[-1].name in {"job_search", "write_db_agent", "write_agent", "analysis"}:
        return Command(
            goto="responder",
            update={"next": "FINISH", "hops": hops + 1}
        )

    # Format call messages ensuring Gemini's requirement that prompts end with a user turn
    call_messages = [SystemMessage(content=SUPERVISOR_PROMPT)] + list(messages)
    if call_messages and isinstance(call_messages[-1], AIMessage):
        call_messages.append(HumanMessage(content="Evaluate the state and select the next agent or FINISH."))

    decision = supervisor_llm.invoke(call_messages)

    goto = "responder" if decision.next == "FINISH" else decision.next
    return Command(
        goto=goto,
        update={
            "next": decision.next,
            "missing_fields": decision.missing_fields,
            "hops": hops + 1,
        },
    )