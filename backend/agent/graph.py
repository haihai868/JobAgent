from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import RetryPolicy
import sqlite3

from .agents.supervisor import supervisor
from .agents.job_search_agent import job_search_agent
from .state import AgentState


builder = StateGraph(AgentState)
builder.add_node("supervisor", supervisor)
builder.add_node("job_search", job_search_agent, retry_policy=RetryPolicy(max_attempts=3))
# builder.add_node("saved_jobs", saved_jobs_agent)
# builder.add_node("profile", profile_agent)
# builder.add_node("analysis", analysis_agent)
# builder.add_node("clarify", clarify_agent)
# builder.add_node("responder", responder_agent)

builder.add_edge(START, "supervisor")
# builder.add_edge("responder", END)
# các edge còn lại do Command(goto=...) đảm nhiệm

conn = sqlite3.connect('chat_history.sqlite', check_same_thread=False)
memory = SqliteSaver(conn)

graph = builder.compile(checkpointer=memory)