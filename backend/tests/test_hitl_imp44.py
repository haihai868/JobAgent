import uuid
from unittest.mock import MagicMock, patch
from langchain_core.messages import AIMessage

from agent.agents.supervisor import Route
from app.models.chat_history import ConversationMessage, ConversationThread
from app.models.job import Job
from app.models.saved_job import SavedJob


def _register_and_login(client, prefix: str = "imp44"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "HITL User"},
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/v1/auth/me", headers=headers).json()
    return headers, uuid.UUID(me["id"])


def _seed_job(db_session) -> Job:
    job = Job(
        source="TestSeed",
        external_id=f"imp44_{uuid.uuid4().hex[:6]}",
        title="Platform Engineer",
        company="SafeFlow Corp",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Python FastAPI LangGraph backend.",
        required_skills=["Python", "FastAPI"],
        preferred_skills=[],
    )
    db_session.add(job)
    db_session.commit()
    return job


def test_resume_parses_string_rejections_as_false(client, db_session):
    """'no', 'false', '0', and 'cancel' must NOT be coerced to True by bool(...)."""
    job = _seed_job(db_session)
    headers, uid = _register_and_login(client, "reject")

    for bad_val in ("no", "false", "0", "cancel", False):
        tid = f"th_reject_{uuid.uuid4().hex[:8]}"
        client.post(
            "/api/v1/agent/chat",
            json={"query": "/search Platform", "thread_id": tid},
            headers=headers,
        )
        stage_res = client.post(
            "/api/v1/agent/chat",
            json={"query": "Lưu job 1 giúp tôi", "thread_id": tid},
            headers=headers,
        )
        assert stage_res.status_code == 200
        assert stage_res.json()["pending_action"]["tool_name"] == "save_job"

        resume_res = client.post(
            "/api/v1/agent/resume",
            json={"thread_id": tid, "resume_value": bad_val},
            headers=headers,
        )
        assert resume_res.status_code == 200
        assert "hủy" in resume_res.json()["final_answer"].lower()
        assert db_session.query(SavedJob).filter_by(user_id=uid, job_id=job.id).count() == 0


def test_resume_staged_tool_error_returns_400_and_never_records_confirmed(client, db_session):
    """Staged tool returning {'error': ...} must return HTTP 400 and never record hitl_state='confirmed'."""
    _seed_job(db_session)
    headers, _ = _register_and_login(client, "toolerr")
    tid = f"th_toolerr_{uuid.uuid4().hex[:8]}"

    client.post(
        "/api/v1/agent/chat",
        json={"query": "/search Platform", "thread_id": tid},
        headers=headers,
    )
    stage_res = client.post(
        "/api/v1/agent/chat",
        json={"query": "Lưu job 1 giúp tôi", "thread_id": tid},
        headers=headers,
    )
    assert stage_res.status_code == 200

    failing_tool = MagicMock()
    failing_tool.invoke.return_value = {"error": "Công việc đã tồn tại trong danh sách lưu."}

    with patch.dict("app.api.v1.agent.WRITE_DB_TOOL_MAP", {"save_job": failing_tool}):
        res = client.post(
            "/api/v1/agent/resume",
            json={"thread_id": tid, "resume_value": True},
            headers=headers,
        )

    assert res.status_code == 400
    assert "Công việc đã tồn tại" in res.json()["detail"]

    thread = db_session.query(ConversationThread).filter_by(thread_id=tid).first()
    msgs = db_session.query(ConversationMessage).filter_by(thread_ref_id=thread.id).all()
    assert all((m.payload_json or {}).get("hitl_state") != "confirmed" for m in msgs)


def test_resume_exception_returns_500_without_fake_success_or_record_resume(client, db_session):
    """Unhandled exceptions in /agent/resume must return 500 without fake success or record_resume(..., confirmed=True)."""
    _seed_job(db_session)
    headers, _ = _register_and_login(client, "resumeexc")
    tid = f"th_exc_{uuid.uuid4().hex[:8]}"

    client.post(
        "/api/v1/agent/chat",
        json={"query": "/search Platform", "thread_id": tid},
        headers=headers,
    )
    stage_res = client.post(
        "/api/v1/agent/chat",
        json={"query": "Lưu job 1 giúp tôi", "thread_id": tid},
        headers=headers,
    )
    assert stage_res.status_code == 200

    exploding_tool = MagicMock()
    exploding_tool.invoke.side_effect = RuntimeError("database connection lost")

    with patch.dict("app.api.v1.agent.WRITE_DB_TOOL_MAP", {"save_job": exploding_tool}), \
         patch("app.api.v1.agent.ChatHistoryService.record_resume") as mock_record:
        res = client.post(
            "/api/v1/agent/resume",
            json={"thread_id": tid, "resume_value": True},
            headers=headers,
        )

    assert res.status_code == 500
    assert "thành công" not in res.json()["detail"].lower()
    assert mock_record.call_count == 0


def test_two_node_write_plan_and_confirm_never_reinvokes_llm_or_read_tools_on_resume(client, db_session):
    """Verify 2-node write_plan -> write_confirm never re-runs write_llm or read tools on Command(resume=...)."""
    job = _seed_job(db_session)
    headers, uid = _register_and_login(client, "twonode")
    tid = f"th_2node_{uuid.uuid4().hex[:8]}"

    mock_sup = MagicMock()
    mock_sup.invoke.return_value = Route(
        next="write_db_agent",
        reason="Read profile then save job",
        is_multi_intent=False,
    )
    mock_write_llm = MagicMock()
    mock_write_llm.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "get_user_profile_by_id",
                "args": {"user_id": str(uid)},
                "id": "tc_read_profile",
            },
            {
                "name": "save_job",
                "args": {"user_id": str(uid), "job_id": str(job.id)},
                "id": "tc_save_job",
            },
        ],
    )
    mock_read_tool = MagicMock()
    mock_read_tool.invoke.return_value = {"summary": "Python Dev", "skills": []}
    mock_responder_llm = MagicMock()
    mock_responder_llm.invoke.return_value = AIMessage(
        content="Đã xem hồ sơ Python Dev và lưu công việc **Platform Engineer** tại **SafeFlow Corp**."
    )

    with patch("app.api.v1.agent.is_llm_configured", return_value=True), \
         patch("agent.agents.supervisor.supervisor_llm", mock_sup), \
         patch("agent.agents.write_db_agent.write_llm", mock_write_llm), \
         patch("agent.agents.responder.responder_llm", mock_responder_llm), \
         patch.dict("agent.agents.write_db_agent.TOOL_MAP", {"get_user_profile_by_id": mock_read_tool}):
        stage_res = client.post(
            "/api/v1/agent/chat",
            json={"query": "Xem hồ sơ rồi lưu job này giúp tôi", "thread_id": tid},
            headers=headers,
        )
        assert stage_res.status_code == 200
        assert stage_res.json()["pending_action"]["tool_name"] == "save_job"
        assert mock_sup.invoke.call_count == 1
        assert mock_write_llm.invoke.call_count == 1
        assert mock_read_tool.invoke.call_count == 1

        # Resume happens strictly inside `write_confirm`: LLM and read tool MUST stay at 1 call!
        resume_res = client.post(
            "/api/v1/agent/resume",
            json={"thread_id": tid, "resume_value": "yes"},
            headers=headers,
        )
        assert resume_res.status_code == 200
        assert mock_sup.invoke.call_count == 1
        assert mock_write_llm.invoke.call_count == 1
        assert mock_read_tool.invoke.call_count == 1

    assert db_session.query(SavedJob).filter_by(user_id=uid, job_id=job.id).count() == 1
    assert "SafeFlow Corp" in resume_res.json()["final_answer"]


def test_live_graph_resume_tool_error_returns_honest_400(client, db_session):
    """Live LangGraph write_confirm returning tool error must surface HTTP 400 honestly."""
    headers, uid = _register_and_login(client, "liveerr")
    tid = f"th_liveerr_{uuid.uuid4().hex[:8]}"
    missing_job_id = str(uuid.uuid4())

    mock_sup = MagicMock()
    mock_sup.invoke.return_value = Route(
        next="write_db_agent",
        reason="Save missing job",
        is_multi_intent=False,
    )
    mock_write_llm = MagicMock()
    mock_write_llm.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "save_job",
                "args": {"user_id": str(uid), "job_id": missing_job_id},
                "id": "tc_save_missing",
            }
        ],
    )

    with patch("app.api.v1.agent.is_llm_configured", return_value=True), \
         patch("agent.agents.supervisor.supervisor_llm", mock_sup), \
         patch("agent.agents.write_db_agent.write_llm", mock_write_llm):
        stage_res = client.post(
            "/api/v1/agent/chat",
            json={"query": "Lưu job giúp tôi", "thread_id": tid},
            headers=headers,
        )
        assert stage_res.status_code == 200
        assert stage_res.json()["pending_action"]["tool_name"] == "save_job"

        resume_res = client.post(
            "/api/v1/agent/resume",
            json={"thread_id": tid, "resume_value": True},
            headers=headers,
        )

    assert resume_res.status_code == 400
    assert "Không thể hoàn tất thao tác" in resume_res.json()["detail"]
