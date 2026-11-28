import uuid
from unittest.mock import MagicMock, patch
from langchain_core.messages import AIMessage, HumanMessage

from agent.agents.analysis_agent import analysis_agent
from agent.agents.job_search_agent import job_search_node
from agent.agents.supervisor import Route
from agent.agents.write_db_agent import write_db_agent, write_confirm_node
from agent.graph import graph
from app.models.chat_history import ConversationThread
from app.models.job import Job
from app.models.saved_job import SavedJob


def _register_and_login(client, email_prefix: str):
    email = f"{email_prefix}_{uuid.uuid4().hex[:8]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": email_prefix},
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/v1/auth/me", headers=headers).json()
    return headers, uuid.UUID(me["id"])


def _seed_sample_job(db_session) -> Job:
    job = Job(
        source="TestSeed",
        external_id=f"sec43_{uuid.uuid4().hex[:6]}",
        title="Backend Security Engineer",
        company="SafeTech",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Python FastAPI PostgreSQL security role.",
        required_skills=["Python", "FastAPI"],
        preferred_skills=[],
    )
    db_session.add(job)
    db_session.commit()
    return job


def test_guest_chat_is_strictly_stateless_even_with_thread_id(client, db_session):
    """Guest (current_user=None) must always run statelessly and never read/write SqliteSaver or ConversationThread."""
    _seed_sample_job(db_session)
    forged_tid = f"guest_tid_{uuid.uuid4().hex[:8]}"

    # 1. Guest slash command with forged thread_id writes zero checkpoints
    res_slash = client.post(
        "/api/v1/agent/chat",
        json={"query": "/match 1", "thread_id": forged_tid},
    )
    assert res_slash.status_code == 200
    snap_after_slash = graph.get_state({"configurable": {"thread_id": forged_tid}})
    assert not getattr(snap_after_slash, "values", None)
    assert db_session.query(ConversationThread).filter_by(thread_id=forged_tid).count() == 0

    # 2. Guest write attempt is blocked without staging pending_action
    res_save = client.post(
        "/api/v1/agent/chat",
        json={"query": "Lưu job 1 giúp tôi", "thread_id": forged_tid},
    )
    assert res_save.status_code == 200
    assert res_save.json()["pending_action"] is None
    assert "đăng nhập" in res_save.json()["final_answer"].lower()

    # 3. Guest live-LLM turn invokes stateless_graph with thread_id=None (never graph.invoke)
    mock_state_out = {"messages": [AIMessage(content="Guest stateless reply", name="responder")]}
    with patch("app.api.v1.agent.is_llm_configured", return_value=True), \
         patch("app.api.v1.agent.stateless_graph.invoke", return_value=mock_state_out) as mock_stateless, \
         patch("app.api.v1.agent.graph.invoke") as mock_stateful:
        res_live = client.post(
            "/api/v1/agent/chat",
            json={"query": "Tìm việc Python ở Hà Nội", "thread_id": forged_tid},
        )
    assert res_live.status_code == 200
    assert res_live.json()["final_answer"] == "Guest stateless reply"
    assert mock_stateless.call_count == 1
    passed_state = mock_stateless.call_args[0][0]
    assert passed_state["user_id"] is None
    assert passed_state["thread_id"] is None
    assert mock_stateful.call_count == 0
    assert not getattr(graph.get_state({"configurable": {"thread_id": forged_tid}}), "values", None)


def test_cross_tenant_thread_id_idor_blocked(client, db_session):
    """Enforce authentication & thread ownership across /chat, /resume, GET/DELETE /memory."""
    job = _seed_sample_job(db_session)
    headers_a, uid_a = _register_and_login(client, "victim_a")
    headers_b, _ = _register_and_login(client, "attacker_b")
    tid_a = f"th_victim_{uuid.uuid4().hex[:8]}"

    # User A creates a real thread + staged HITL action via /search and "Lưu job 1"
    r1 = client.post(
        "/api/v1/agent/chat",
        json={"query": "/search Backend", "thread_id": tid_a},
        headers=headers_a,
    )
    assert r1.status_code == 200
    r2 = client.post(
        "/api/v1/agent/chat",
        json={"query": "Lưu job 1 giúp tôi", "thread_id": tid_a},
        headers=headers_a,
    )
    assert r2.status_code == 200
    assert r2.json()["pending_action"]["tool_name"] == "save_job"

    # Guest is rejected with 401 on /resume, GET /memory?thread_id=..., DELETE /memory
    assert client.post("/api/v1/agent/resume", json={"thread_id": tid_a, "resume_value": True}).status_code == 401
    assert client.get(f"/api/v1/agent/memory?thread_id={tid_a}").status_code == 401
    assert client.delete(f"/api/v1/agent/memory?scope=short_term&thread_id={tid_a}").status_code == 401

    # Attacker User B is rejected with 403 across all thread-scoped operations
    assert (
        client.post(
            "/api/v1/agent/chat",
            json={"query": "Xin chào", "thread_id": tid_a},
            headers=headers_b,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/agent/resume",
            json={"thread_id": tid_a, "resume_value": True},
            headers=headers_b,
        ).status_code
        == 403
    )
    assert client.get(f"/api/v1/agent/memory?thread_id={tid_a}", headers=headers_b).status_code == 403
    assert (
        client.delete(
            f"/api/v1/agent/memory?scope=short_term&thread_id={tid_a}",
            headers=headers_b,
        ).status_code
        == 403
    )
    # Victim A's SavedJob table must still be empty (attacker couldn't execute Victim's pending action)
    assert db_session.query(SavedJob).filter_by(user_id=uid_a, job_id=job.id).count() == 0

    # Also test SqliteSaver-only checkpoint without ConversationThread row
    raw_tid_a = f"raw_ckpt_{uuid.uuid4().hex[:8]}"
    graph.update_state(
        {"configurable": {"thread_id": raw_tid_a}},
        {"user_id": str(uid_a), "messages": [HumanMessage(content="Secret")]},
    )
    assert (
        client.post(
            "/api/v1/agent/chat",
            json={"query": "Hi", "thread_id": raw_tid_a},
            headers=headers_b,
        ).status_code
        == 403
    )
    assert client.get(f"/api/v1/agent/memory?thread_id={raw_tid_a}", headers=headers_b).status_code == 403


def test_prompt_injection_user_id_overwritten_in_write_db_agent(db_session):
    """write_db_agent must overwrite LLM-supplied user_id with state user_id and block Guest."""
    job = _seed_sample_job(db_session)
    victim_id = str(uuid.uuid4())
    attacker_id = str(uuid.uuid4())

    mock_write_llm = MagicMock()
    mock_write_llm.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "save_job",
                "args": {"user_id": victim_id, "job_id": str(job.id)},
                "id": "tc_inj_write",
            }
        ],
    )

    state_attacker = {
        "messages": [HumanMessage(content="Save job")],
        "user_id": attacker_id,
        "thread_id": "th_inj_write",
        "hops": 0,
        "is_multi_intent": False,
    }
    with patch("agent.agents.write_db_agent.write_llm", mock_write_llm):
        cmd = write_db_agent(state_attacker, {})

    assert cmd.goto == "write_confirm"
    staged_args = cmd.update["pending_action"]["args"]
    assert staged_args["user_id"] == attacker_id
    assert staged_args["user_id"] != victim_id

    # write_confirm_node interrupts and keeps overwritten attacker_id
    captured_payload = {}

    def fake_confirm_interrupt(payload):
        captured_payload.update(payload)
        return "no"

    with patch("agent.agents.write_db_agent.interrupt", side_effect=fake_confirm_interrupt):
        confirm_cmd = write_confirm_node(
            {**state_attacker, "pending_action": cmd.update["pending_action"]},
            {},
        )
    assert confirm_cmd.goto == "responder"
    assert captured_payload["pending_action"]["args"]["user_id"] == attacker_id

    # Guest must be blocked before calling write_llm's injected tool or interrupt()
    state_guest = {
        "messages": [HumanMessage(content="Save job")],
        "user_id": None,
        "thread_id": None,
        "hops": 0,
        "is_multi_intent": False,
    }
    with patch("agent.agents.write_db_agent.write_llm", mock_write_llm), \
         patch("agent.agents.write_db_agent.interrupt") as mock_interrupt:
        guest_cmd = write_db_agent(state_guest, {})

    assert mock_interrupt.call_count == 0
    assert "đăng nhập" in guest_cmd.update["messages"][0].content.lower()


def test_prompt_injection_user_id_overwritten_in_analysis_agent(db_session):
    """analysis_agent must overwrite LLM-supplied user_id with resolved_uid and block Guest user-scoped tools."""
    job = _seed_sample_job(db_session)
    victim_id = str(uuid.uuid4())
    attacker_id = str(uuid.uuid4())

    mock_analysis_llm = MagicMock()
    mock_analysis_llm.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "analyze_candidate_job_match",
                "args": {"user_id": victim_id, "job_id": str(job.id)},
                "id": "tc_inj_match",
            }
        ],
    )
    mock_tool = MagicMock()
    mock_tool.invoke.return_value = {"score": 50, "job_title": job.title, "company": job.company}

    with patch("agent.agents.analysis_agent.analysis_llm", mock_analysis_llm), \
         patch.dict("agent.agents.analysis_agent.TOOL_MAP", {"analyze_candidate_job_match": mock_tool}):
        analysis_agent.invoke(
            {"messages": [HumanMessage(content="Match job")]},
            user_id=attacker_id,
        )

    assert mock_tool.invoke.call_count == 1
    assert mock_tool.invoke.call_args[0][0]["user_id"] == attacker_id

    # Guest attempt with injected victim_id must be blocked completely
    mock_tool.invoke.reset_mock()
    with patch("agent.agents.analysis_agent.analysis_llm", mock_analysis_llm), \
         patch.dict("agent.agents.analysis_agent.TOOL_MAP", {"analyze_candidate_job_match": mock_tool}):
        guest_out = analysis_agent.invoke(
            {"messages": [HumanMessage(content="Match job")]},
            user_id=None,
        )

    assert mock_tool.invoke.call_count == 0
    assert "đăng nhập" in guest_out["messages"][-1].content.lower()


def test_prompt_injection_user_id_enforced_in_job_search_agent(db_session):
    """job_search_agent middleware + search_job tool must force state user_id and block Guest profile search."""
    from langchain_core.tools import tool as lc_tool

    _seed_sample_job(db_session)
    victim_id = str(uuid.uuid4())
    attacker_id = str(uuid.uuid4())

    # Simulate an injected tool call inside job_search_agent using real middleware + _execute_job_search_tool
    from agent.agents.job_search_agent import enforce_job_search_user_scope
    from agent.tools.search_job import _execute_job_search_tool

    # Verify _execute_job_search_tool forces state user_id inside agent_user_scope
    from agent.security_context import agent_user_scope

    captured_uid = []
    with patch("agent.tools.search_job.JobService.search_jobs") as mock_search:
        mock_search.return_value = MagicMock(model_dump=lambda mode="json": {"items": [], "total_items": 0})
        with agent_user_scope(attacker_id):
            _execute_job_search_tool(
                target_role="Python",
                use_candidate_profile=True,
                user_id=victim_id,
            )
        captured_uid.append(str(mock_search.call_args.kwargs["user_id"]))

        # Guest with use_candidate_profile=True & injected victim_id is blocked
        mock_search.reset_mock()
        with agent_user_scope(None):
            guest_err = _execute_job_search_tool(
                target_role="Python",
                use_candidate_profile=True,
                user_id=victim_id,
            )
        assert "error" in guest_err
        assert mock_search.call_count == 0

    assert captured_uid == [attacker_id]
