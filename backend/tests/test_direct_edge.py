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


def test_supervisor_multi_intent_passes_ran_workers_hint():
    """Verify supervisor passes already-ran workers in the current turn when re-evaluating multi-intent."""
    from agent.agents.supervisor import Route, supervisor

    state: AgentState = {
        "messages": [
            HumanMessage(content="Tìm việc Python ở remote rồi đánh giá độ phù hợp với job đầu tiên"),
            AIMessage(content="Tìm thấy 1 job Python remote.", name="job_search"),
        ],
        "user_id": "",
        "search_ctx": None,
        "hops": 1,
        "is_multi_intent": True,
        "error": None,
        "missing_fields": [],
        "next": "supervisor",
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": None,
        "user_preferences": None,
        "thread_id": "thread-multi-1",
        "user_query": "Tìm việc Python ở remote rồi đánh giá độ phù hợp với job đầu tiên",
        "final_answer": None,
    }

    mock_supervisor_llm = MagicMock()
    mock_supervisor_llm.invoke.return_value = Route(
        next="analysis",
        missing_fields=[],
        reason="job_search done; need analysis next",
        is_multi_intent=True,
    )

    with patch("agent.agents.supervisor.supervisor_llm", mock_supervisor_llm):
        cmd: Command = supervisor(state)

    assert cmd.goto == "analysis"
    assert mock_supervisor_llm.invoke.call_count == 1
    invoked_msgs = mock_supervisor_llm.invoke.call_args[0][0]
    assert isinstance(invoked_msgs[-1], HumanMessage)
    assert "Workers already run this turn: ['job_search']" in invoked_msgs[-1].content


def test_write_db_agent_read_then_write_stages_hitl_confirm():
    """Verify write_plan_node runs bounded 2-step Read -> Plan Write -> write_confirm for profile updates."""
    state: AgentState = {
        "messages": [HumanMessage(content="Thêm kỹ năng FastAPI và Pytest vào hồ sơ của tôi")],
        "user_id": "20000000-0000-4000-8000-000000000002",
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
        "thread_id": "thread-rw-1",
        "user_query": "Thêm kỹ năng FastAPI và Pytest vào hồ sơ của tôi",
        "final_answer": None,
    }

    step1_msg = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "get_user_profile_by_id",
                "args": {"user_id": "20000000-0000-4000-8000-000000000002"},
                "id": "tc-read-1",
            }
        ],
    )
    step2_msg = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "update_user_profile_by_id",
                "args": {
                    "user_id": "99999999-9999-4999-8999-999999999999",
                    "skills": ["Python", "FastAPI", "Pytest"],
                },
                "id": "tc-write-1",
            }
        ],
    )

    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = [step1_msg, step2_msg]
    mock_read_tool = MagicMock(invoke=lambda args: {"skills": [{"name": "Python"}]})

    with patch("agent.agents.write_db_agent.write_llm", mock_llm), patch.dict(
        "agent.agents.write_db_agent.TOOL_MAP",
        {"get_user_profile_by_id": mock_read_tool},
    ):
        cmd: Command = write_db_agent(state, {})

    assert mock_llm.invoke.call_count == 2
    assert cmd.goto == "write_confirm"
    assert cmd.update["pending_action"]["tool_name"] == "update_user_profile_by_id"
    assert cmd.update["pending_action"]["args"]["user_id"] == "20000000-0000-4000-8000-000000000002"


def test_responder_multi_intent_includes_structured_fit_artifact():
    """Verify multi-intent responder appends structured analysis artifacts to synthesis facts."""
    from unittest.mock import patch
    from agent.agents.responder import responder

    state: AgentState = {
        "messages": [
            HumanMessage(content="Tìm việc Python remote rồi đánh giá độ phù hợp với job đầu tiên"),
            AIMessage(content="1. Lead Data Engineer – HF Tech Employer #16 – Remote", name="job_search"),
            AIMessage(content="Kết quả đánh giá độ phù hợp cho vị trí **Lead Data Engineer**:", name="analysis"),
        ],
        "user_id": "20000000-0000-4000-8000-000000000002",
        "search_ctx": None,
        "hops": 3,
        "is_multi_intent": False,
        "error": None,
        "missing_fields": [],
        "next": "FINISH",
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": None,
        "user_preferences": None,
        "thread_id": "thread-resp-multi",
        "user_query": "Tìm việc Python remote rồi đánh giá độ phù hợp với job đầu tiên",
        "final_answer": None,
        "fit_analysis": {
            "job_title": "Lead Data Engineer",
            "company": "HF Tech Employer #16",
            "score": 30,
            "fit_level": "ÍT PHÙ HỢP",
            "matched_skills": ["Python (Programming Language)"],
            "missing_skills": ["AWS", "Apache Airflow", "SQL"],
            "strengths": ["Có nền tảng Python thực tế."],
            "skill_gaps": ["Thiếu AWS và Airflow."],
            "advice": "Bổ sung kiến thức Data Engineering.",
        },
    }

    mock_resp_llm = MagicMock()
    mock_resp_llm.invoke.return_value = AIMessage(content="Tổng hợp job và đánh giá phù hợp 30/100.")

    with patch("agent.agents.responder.responder_llm", mock_resp_llm):
        out = responder(state)

    assert mock_resp_llm.invoke.call_count == 1
    human_payload = mock_resp_llm.invoke.call_args[0][0][1].content
    assert "[structured_artifacts]" in human_payload
    assert "30/100" in human_payload
    assert "ÍT PHÙ HỢP" in human_payload
    assert "Python (Programming Language)" in human_payload
    assert "AWS, Apache Airflow, SQL" in human_payload
    assert out["final_answer"] == "Tổng hợp job và đánh giá phù hợp 30/100."


def test_supervisor_blocks_guest_write_db_agent_directly():
    """Verify supervisor short-circuits Guest write_db_agent attempts directly to responder."""
    from agent.agents.supervisor import Route, supervisor

    state: AgentState = {
        "messages": [HumanMessage(content="Lưu giúp tôi việc làm Lead Data Engineer")],
        "user_id": "",
        "search_ctx": None,
        "hops": 0,
        "is_multi_intent": False,
        "error": None,
        "missing_fields": [],
        "next": None,
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": None,
        "user_preferences": None,
        "thread_id": None,
        "user_query": "Lưu giúp tôi việc làm Lead Data Engineer",
        "final_answer": None,
    }

    mock_supervisor_llm = MagicMock()
    mock_supervisor_llm.invoke.return_value = Route(
        next="write_db_agent",
        missing_fields=[],
        reason="save job",
        is_multi_intent=False,
    )

    with patch("agent.agents.supervisor.supervisor_llm", mock_supervisor_llm):
        cmd: Command = supervisor(state)

    assert cmd.goto == "responder"
    assert cmd.update["next"] == "FINISH"
    assert cmd.update["messages"][0].name == "responder"
    assert "đăng nhập" in cmd.update["messages"][0].content.lower()
