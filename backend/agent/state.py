from langgraph.graph import MessagesState
from typing import TypedDict, Optional, List, Literal
from langchain_core.messages import BaseMessage
from app.schemas.job import JobSearchRequest

class SearchContext(TypedDict, total=False):
    criteria: JobSearchRequest     
    result_job_ids: list[int]
    source: Literal["user", "cv"]
    
class AgentState(MessagesState):
    user_query: str
    user_id: str
    final_answer: str
    search_ctx: Optional[SearchContext]
    hops: int
    error: Optional[str]
    
