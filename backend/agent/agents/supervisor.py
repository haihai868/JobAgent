from pydantic import BaseModel
from langgraph.types import Command
from typing import Literal, Optional

from agent.state import AgentState
from app.integrations.llm import model

SUPERVISOR_PROMPT = """
"""

class Route(BaseModel):
    next: Literal["job_search", "saved_jobs", "profile",
                  "analysis", "clarify", "FINISH"]
    missing_fields: list[str] = []
    reason: str

    # for analysis agent
    analysis_mode: Literal["match", "gap", "both"] = "both"
    job_ref: Optional[str] = None     # "this", "2", "first", hoặc None

supervisor_llm = model.with_structured_output(Route)

def supervisor(state: AgentState) -> Command:
    if state["hops"] >= 6 or state.get("error"):
        return Command(goto="responder")

    decision = supervisor_llm.invoke([SUPERVISOR_PROMPT, *state["messages"]])

    goto = "responder" if decision.next == "FINISH" else decision.next
    return Command(
        goto=goto,
        update={"next": decision.next,
                "missing_fields": decision.missing_fields,
                "hops": state["hops"] + 1},
    )