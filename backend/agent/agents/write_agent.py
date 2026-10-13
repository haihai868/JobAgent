"""
Legacy alias for write_db_agent.
All definitions are imported from agent.agents.write_db_agent.
"""

from agent.agents.write_db_agent import (
    write_db_agent,
    write_agent,
    WRITE_DB_AGENT_SYSTEM_PROMPT,
    WRITE_AGENT_SYSTEM_PROMPT,
    WRITE_TOOLS,
    READ_TOOLS,
    ALL_TOOLS,
    TOOL_MAP,
    WRITE_TOOL_NAMES,
    write_llm,
)

__all__ = [
    "write_db_agent",
    "write_agent",
    "WRITE_DB_AGENT_SYSTEM_PROMPT",
    "WRITE_AGENT_SYSTEM_PROMPT",
    "WRITE_TOOLS",
    "READ_TOOLS",
    "ALL_TOOLS",
    "TOOL_MAP",
    "WRITE_TOOL_NAMES",
    "write_llm",
]
