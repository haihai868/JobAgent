"""
Tests verifying the Direct Worker-to-Responder Fast Edge optimization.
Ensures worker agents route directly to 'responder' (next='FINISH') for single-intent turns,
and only return to 'supervisor' when multi-intent is explicitly requested.
"""

from unittest.mock import MagicMock, patch
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command

from agent.state import AgentState
from agent.agents.job_search_agent import job_search_node
from agent.agents.analysis_agent import analysis_node
from agent.agents.write_db_agent import write_db_agent


def test_job_search_direct_to_responder():
    state: AgentState = {
        "messages": [HumanMessage(content="tìm việc python backend")],
        "user_id": "test-user-1",
        "search_ctx": None,
        "hops": 1,
        "is_multi_intent": False,
        "error": None,
        "missing_fields": [],
        "next": "job_search",
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": None,
        "user_preferences": None,
        "thread_id": "thread-1",
        "user_query": "tìm việc python backend",
        "final_answer": None,
    }

    mock_agent_result = {
        "messages": [AIMessage(content="Đã tìm thấy 3 công việc phù hợp.", name="job_search")]
    }

    with patch("agent.agents.job_search_agent.job_search_agent.invoke", return_value=mock_agent_result):
        cmd: Command = job_search_node(state, {})
        assert isinstance(cmd, Command)
        assert cmd.goto == "responder"
        assert cmd.update.get("next") == "FINISH"
        assert cmd.update.get("hops") == 2


def test_job_search_multi_intent_returns_to_supervisor():
    state: AgentState = {
        "messages": [HumanMessage(content="tìm việc python rồi so sánh với hồ sơ")],
        "user_id": "test-user-1",
        "search_ctx": None,
        "hops": 1,
        "is_multi_intent": True,
        "error": None,
        "missing_fields": [],
        "next": "job_search",
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": None,
        "user_preferences": None,
        "thread_id": "thread-1",
        "user_query": "tìm việc python rồi so sánh với hồ sơ",
        "final_answer": None,
    }

    mock_agent_result = {
        "messages": [AIMessage(content="Đã tìm thấy 3 công việc.", name="job_search")]
    }

    with patch("agent.agents.job_search_agent.job_search_agent.invoke", return_value=mock_agent_result):
        cmd: Command = job_search_node(state, {})
        assert isinstance(cmd, Command)
        assert cmd.goto == "supervisor"
        assert cmd.update.get("next") == "supervisor"


def test_analysis_direct_to_responder():
    state: AgentState = {
        "messages": [HumanMessage(content="Đánh giá độ phù hợp với job 1")],
        "user_id": "test-user-1",
        "search_ctx": {"result_job_ids": ["job-123"]},
        "hops": 1,
        "is_multi_intent": False,
        "error": None,
        "missing_fields": [],
        "next": "analysis",
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": None,
        "user_preferences": None,
        "thread_id": "thread-1",
        "user_query": "Đánh giá độ phù hợp với job 1",
        "final_answer": None,
    }

    mock_agent_result = {
        "messages": [AIMessage(content="Match score: 85%", name="analysis")]
    }

    with patch("agent.agents.analysis_agent.analysis_agent.invoke", return_value=mock_agent_result):
        cmd: Command = analysis_node(state, {})
        assert isinstance(cmd, Command)
        assert cmd.goto == "responder"
        assert cmd.update.get("next") == "FINISH"
        assert cmd.update.get("hops") == 2


def test_write_db_agent_read_direct_to_responder():
    state: AgentState = {
        "messages": [HumanMessage(content="Xem hồ sơ của tôi")],
        "user_id": "test-user-1",
        "search_ctx": None,
        "hops": 1,
        "is_multi_intent": False,
        "error": None,
        "missing_fields": [],
        "next": "write_db_agent",
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": None,
        "user_preferences": None,
        "thread_id": "thread-1",
        "user_query": "Xem hồ sơ của tôi",
        "final_answer": None,
    }

    mock_ai_msg = AIMessage(
        content="",
        tool_calls=[{"name": "get_user_profile_by_id", "args": {"user_id": "test-user-1"}, "id": "tc-1"}]
    )

    mock_llm = MagicMock()
    mock_llm.invoke.return_value = mock_ai_msg

    with patch("agent.agents.write_db_agent.write_llm", mock_llm), \
         patch.dict("agent.agents.write_db_agent.TOOL_MAP", {"get_user_profile_by_id": MagicMock(invoke=lambda args: {"full_name": "Nguyen Van A"})}):
        cmd: Command = write_db_agent(state, {})
        assert isinstance(cmd, Command)
        assert cmd.goto == "responder"
        assert cmd.update.get("next") == "FINISH"
