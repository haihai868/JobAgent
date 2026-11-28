"""
LangGraph orchestrator for the Job Agent.

Nodes:
  supervisor  - Routes each turn to the appropriate specialised agent.
  job_search     - Searches for jobs, handles criteria/profile search, pagination, and details.
  write_db_agent - Handles profile and saved jobs mutations with HITL confirmation.
  analysis       - Analyses job/profile fit, skill gaps, and job comparison.
  clarify        - Prompts user for missing information via interrupt.
  responder      - Formats final response and handles error fallbacks.

HITL (Human-in-the-Loop):
  `write_db_agent` (`write_plan_node`) plans/stages `pending_action` and hands off to `write_confirm` (`write_confirm_node`).
  `write_confirm` calls `interrupt()` before executing mutating tools (save, unsave, profile update), so resuming
  never re-runs LLM planning or read-only tool calls.
  The `clarify` node calls `interrupt()` to request missing information from the user.
  LangGraph pauses execution and persists state via `SqliteSaver`.
  Execution resumes when caller passes `Command(resume=...)`.
"""

import sqlite3
from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import RetryPolicy

from .agents.supervisor import supervisor
from .agents.job_search_agent import job_search_node
from .agents.analysis_agent import analysis_node
from .agents.write_db_agent import write_plan_node, write_confirm_node
from .agents.clarify_agent import clarify_node
from .agents.responder import responder
from .state import AgentState
from .memory import long_term_store, DEFAULT_MEMORY_DB_PATH
from .checkpoint_adapter import register_checkpoint_adapter


builder = StateGraph(AgentState)

# Register nodes
builder.add_node("supervisor", supervisor)
builder.add_node("job_search", job_search_node, retry_policy=RetryPolicy(max_attempts=1))
builder.add_node("write_db_agent", write_plan_node)
builder.add_node("write_confirm", write_confirm_node)
builder.add_node("analysis", analysis_node)
builder.add_node("clarify", clarify_node)
builder.add_node("responder", responder)

# Entry point
builder.add_edge(START, "supervisor")

# Final exit edge
builder.add_edge("responder", END)

# Checkpointer for short-term thread state & Store for cross-thread long-term memory
conn = sqlite3.connect(DEFAULT_MEMORY_DB_PATH, check_same_thread=False, timeout=30.0)
conn.execute("PRAGMA journal_mode=WAL;")
conn.execute("PRAGMA synchronous=NORMAL;")
memory = SqliteSaver(conn)

# Stateful graph: used when thread_id is provided to persist short-term session state
graph = builder.compile(checkpointer=memory, store=long_term_store)

# Stateless graph: used when thread_id is None (saves memory, no checkpoints created)
stateless_graph = builder.compile(store=long_term_store)

# Register adapter so ChatHistoryService uses SqliteSaver API without importing agent.graph
register_checkpoint_adapter(graph, memory)
