from langgraph.graph import MessagesState
from typing import TypedDict, Optional, List, Literal, Any
from langchain_core.messages import BaseMessage
from app.schemas.job import JobSearchRequest


class SearchContext(TypedDict, total=False):
    """Context holding the most recent search parameters and results."""
    criteria: dict[str, Any]
    result_job_ids: list[str]
    source: Literal["user", "cv", "saved", "random"]
    items: Optional[list[dict[str, Any]]]


class PendingAction(TypedDict):
    """Represents a write operation that is buffered and awaiting user confirmation."""
    # Name of the tool/operation to execute (e.g. "update_user_profile_by_id")
    tool_name: str
    # Human-readable description of what will be changed, shown to the user
    description: str
    # Serialised arguments that will be passed to the tool
    args: dict[str, Any]


class UserPreferences(TypedDict, total=False):
    """Long-term user persona & preferences persisted across threads (Tầng 3)."""
    target_roles: list[str]
    preferred_locations: list[str]
    workplace_type: Optional[str]
    min_salary: Optional[int]
    min_salary_currency: Optional[Literal["VND", "USD"]]
    preferred_skills: list[str]
    disliked_companies: list[str]
    career_notes: list[str]


class AgentState(MessagesState):
    """Global state for the Job Agent LangGraph."""
    user_query: Optional[str]
    user_id: Optional[str]
    final_answer: Optional[str]
    search_ctx: Optional[SearchContext]
    job_picker_options: Optional[dict[str, Any]]
    fit_analysis: Optional[dict[str, Any]]
    skill_gap_analysis: Optional[dict[str, Any]]
    job_comparison: Optional[dict[str, Any]]
    cv_draft: Optional[dict[str, Any]]
    hops: int
    error: Optional[str]
    missing_fields: Optional[List[str]]
    next: Optional[str]
    is_multi_intent: Optional[bool]
    pure_search_listing: Optional[bool]

    # The write operation that is waiting for user approval (None when idle)
    pending_action: Optional[PendingAction]
    # Set to True / False after the user responds to the HITL interrupt
    hitl_confirmed: Optional[bool]

    # Short-term Session Memory (Tầng 2: Incremental conversation summary)
    session_summary: Optional[str]
    summarized_msg_count: Optional[int]

    # Long-term Persistent Memory (Tầng 3: Cross-session preferences & facts)
    user_preferences: Optional[UserPreferences]
    # Thread identification (None if running in ad-hoc stateless mode)
    thread_id: Optional[str]


