import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from langchain_core.messages import HumanMessage

from app.models.job import Job
from app.models.saved_job import SavedJob
from app.models.user import User
from agent.agents.analysis_agent import analysis_node
from agent.state import AgentState


def _register_and_login(client):
    email = f"imp15b_{uuid.uuid4().hex[:8]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Nguyen Thi Smart"},
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    client.put(
        "/api/v1/candidate-profile",
        json={
            "summary": "Backend Engineer with Python, FastAPI, Docker",
            "target_roles": ["Python Developer", "Backend Engineer"],
            "skills": [
                {"name": "Python", "category": "technical", "level": "intermediate"},
                {"name": "FastAPI", "category": "technical", "level": "intermediate"},
                {"name": "Docker", "category": "technical", "level": "junior"},
            ],
        },
        headers=headers,
    )
    me = client.get("/api/v1/auth/me", headers=headers).json()
    return headers, uuid.UUID(me["id"])


def test_tc15b_01_and_02_empty_ctx_shows_recent_saved_and_seeds_ctx(client, db_session):
    """TC-15B-01 & 02: Empty search_ctx falls back to recent SavedJob.created_at DESC and seeds search_ctx."""
    headers, uid = _register_and_login(client)
    thread_id = f"th_saved_{uuid.uuid4().hex[:8]}"

    job_old = Job(
        source="TestSeed",
        external_id=f"old_{uuid.uuid4().hex[:6]}",
        title="Older Saved Python Role",
        company="OlderCorp",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=False,
        description="Python and SQL backend role.",
        required_skills=["Python", "PostgreSQL"],
        preferred_skills=[],
    )
    job_new = Job(
        source="TestSeed",
        external_id=f"new_{uuid.uuid4().hex[:6]}",
        title="Newest Saved FastAPI Role",
        company="NewestCorp",
        location="Ho Chi Minh",
        employment_type="Full-time",
        is_remote=True,
        description="Build FastAPI microservices.",
        required_skills=["Python", "FastAPI", "Docker"],
        preferred_skills=[],
    )
    db_session.add_all([job_old, job_new])
    db_session.commit()

    now = datetime.now(timezone.utc)
    db_session.add(SavedJob(user_id=uid, job_id=job_old.id, created_at=now - timedelta(hours=2)))
    db_session.add(SavedJob(user_id=uid, job_id=job_new.id, created_at=now))
    db_session.commit()

    # Turn 1: Empty search_ctx -> returns Saved Jobs picker ordered newest first & seeds search_ctx
    res1 = client.post("/api/v1/agent/chat", json={"query": "/match 1", "thread_id": thread_id}, headers=headers)
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["fit_analysis"] is None
    assert body1["job_picker"] is not None
    assert body1["job_picker"]["picker_source"] == "saved"
    assert [item["id"] for item in body1["job_picker"]["items"][:2]] == [str(job_new.id), str(job_old.id)]
    assert body1["search_context_source"] == "saved"

    # Turn 2: Follow-up /match 1 runs immediately against job #1 (job_new)
    res2 = client.post("/api/v1/agent/chat", json={"query": "/match 1", "thread_id": thread_id}, headers=headers)
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["fit_analysis"] is not None
    assert body2["fit_analysis"]["job_id"] == str(job_new.id)


def test_tc15b_03_empty_ctx_no_saved_falls_back_to_random_and_seeds(client, db_session):
    """TC-15B-03: Empty search_ctx + no saved jobs falls back to random (max 5) and seeds search_ctx."""
    headers, _ = _register_and_login(client)
    thread_id = f"th_rand_{uuid.uuid4().hex[:8]}"

    res1 = client.post("/api/v1/agent/chat", json={"query": "/gap", "thread_id": thread_id}, headers=headers)
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["skill_gap_analysis"] is None
    assert body1["job_picker"] is not None
    assert body1["job_picker"]["picker_source"] == "random"
    assert 1 <= len(body1["job_picker"]["items"]) <= 5

    first_random_id = body1["job_picker"]["items"][0]["id"]
    res2 = client.post("/api/v1/agent/chat", json={"query": "/gap 1", "thread_id": thread_id}, headers=headers)
    assert res2.status_code == 200
    assert res2.json()["skill_gap_analysis"] is not None
    assert res2.json()["skill_gap_analysis"]["job_id"] == first_random_id


def test_tc15b_04_guest_mode_goes_directly_to_random(client, db_session):
    """TC-15B-04: Unauthenticated guest user skips saved jobs and gets random fallback."""
    thread_id = f"th_guest_{uuid.uuid4().hex[:8]}"
    res1 = client.post("/api/v1/agent/chat", json={"query": "/match 1", "thread_id": thread_id})
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["job_picker"] is not None
    assert body1["job_picker"]["picker_source"] == "random"
    assert 1 <= len(body1["job_picker"]["items"]) <= 5


def test_tc15b_05_and_06_strict_search_ctx_isolation(client, db_session):
    """TC-15B-05 & 06: Populated search_ctx never leaks to global DB or JobsView REST searches."""
    headers, _ = _register_and_login(client)
    thread_id = f"th_strict_{uuid.uuid4().hex[:8]}"

    job_py = Job(
        source="TestSeed",
        external_id=f"py_{uuid.uuid4().hex[:6]}",
        title="UniqueZetaPython Engineer",
        company="ZetaTech",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=False,
        description="Pure Python service development.",
        required_skills=["Python"],
        preferred_skills=[],
    )
    job_rust = Job(
        source="TestSeed",
        external_id=f"rs_{uuid.uuid4().hex[:6]}",
        title="UniqueOmegaRust Core",
        company="OmegaSystems",
        location="Da Nang",
        employment_type="Full-time",
        is_remote=True,
        description="Systems programming in Rust.",
        required_skills=["Rust"],
        preferred_skills=[],
    )
    db_session.add_all([job_py, job_rust])
    db_session.commit()

    # Calling UI REST POST /api/v1/jobs/search MUST NOT affect chat search_ctx
    ui_search = client.post("/api/v1/jobs/search", json={"query": "UniqueOmegaRust"}, headers=headers)
    assert ui_search.status_code == 200

    # Fresh chat thread still has empty search_ctx despite UI search above
    pre_chat_thread = f"th_pre_{uuid.uuid4().hex[:8]}"
    res_pre = client.post("/api/v1/agent/chat", json={"query": "/match 1", "thread_id": pre_chat_thread}, headers=headers)
    assert res_pre.status_code == 200
    assert res_pre.json()["job_picker"] is not None
    assert res_pre.json()["job_picker"]["picker_source"] == "random"

    # Chat /search sets search_ctx strictly to UniqueZetaPython
    chat_search = client.post(
        "/api/v1/agent/chat",
        json={"query": "/search UniqueZetaPython", "thread_id": thread_id},
        headers=headers,
    )
    assert chat_search.status_code == 200
    ctx_ids = [j["id"] for j in chat_search.json()["search_context_jobs"]]
    assert ctx_ids == [str(job_py.id)]

    # Trying to reference UniqueOmegaRust or out-of-range #9 must NOT leak out of search_ctx
    res_other = client.post(
        "/api/v1/agent/chat",
        json={"query": "/match OmegaSystems", "thread_id": thread_id},
        headers=headers,
    )
    assert res_other.status_code == 200
    other_body = res_other.json()
    assert other_body["fit_analysis"] is None
    assert other_body["job_picker"] is not None
    assert other_body["job_picker"]["picker_source"] == "search_ctx"
    assert [j["id"] for j in other_body["job_picker"]["items"]] == [str(job_py.id)]

    res_oob = client.post(
        "/api/v1/agent/chat",
        json={"query": "/match 9", "thread_id": thread_id},
        headers=headers,
    )
    assert res_oob.status_code == 200
    assert res_oob.json()["fit_analysis"] is None
    assert res_oob.json()["job_picker"]["picker_source"] == "search_ctx"


def test_tc15b_07_compare_validation_and_single_job_guard(client, db_session):
    """TC-15B-07: /compare requires >= 2 valid jobs inside search_ctx."""
    headers, _ = _register_and_login(client)
    thread_id = f"th_cmp_{uuid.uuid4().hex[:8]}"

    solo_job = Job(
        source="TestSeed",
        external_id=f"solo_{uuid.uuid4().hex[:6]}",
        title="UltraUniqueQuantumCompiler Architect",
        company="QuantumSolo",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Quantum compiler R&D.",
        required_skills=["Python"],
        preferred_skills=[],
    )
    db_session.add(solo_job)
    db_session.commit()

    client.post(
        "/api/v1/agent/chat",
        json={"query": "/search UltraUniqueQuantumCompiler", "thread_id": thread_id},
        headers=headers,
    )

    res_single_cmp = client.post(
        "/api/v1/agent/chat",
        json={"query": "/compare", "thread_id": thread_id},
        headers=headers,
    )
    assert res_single_cmp.status_code == 200
    cmp_body = res_single_cmp.json()
    assert cmp_body["job_comparison"] is None
    assert cmp_body["job_picker"] is None
    assert "tối thiểu 2 công việc" in cmp_body["final_answer"]

    # When search_ctx has >= 2 jobs, partial invalid ref '/compare 1, 99' must show multi-select picker
    client.post(
        "/api/v1/agent/chat",
        json={"query": "/search", "thread_id": thread_id},
        headers=headers,
    )
    res_partial_cmp = client.post(
        "/api/v1/agent/chat",
        json={"query": "/compare 1, 99", "thread_id": thread_id},
        headers=headers,
    )
    assert res_partial_cmp.status_code == 200
    partial_body = res_partial_cmp.json()
    assert partial_body["job_comparison"] is None
    assert partial_body["job_picker"] is not None
    assert partial_body["job_picker"]["multi_select"] is True
    assert partial_body["job_picker"]["picker_source"] == "search_ctx"


def test_tc15b_08_and_09_cv_independence_and_clear_reset(client, db_session):
    """TC-15B-08 & 09: /cv ignores jobs even when search_ctx exists; /clear resets thread search_ctx."""
    headers, _ = _register_and_login(client)
    thread_id = f"th_clr_{uuid.uuid4().hex[:8]}"

    # Seed search_ctx via /search
    search_res = client.post(
        "/api/v1/agent/chat",
        json={"query": "/search Python", "thread_id": thread_id},
        headers=headers,
    )
    assert search_res.status_code == 200
    assert len(search_res.json()["search_context_jobs"]) >= 1

    # /cv must stay strictly profile-based with target_job_title=None
    cv_res = client.post(
        "/api/v1/agent/chat",
        json={"query": "/cv 1", "thread_id": thread_id},
        headers=headers,
    )
    assert cv_res.status_code == 200
    assert cv_res.json()["cv_draft"] is not None
    assert cv_res.json()["cv_draft"]["target_job_title"] is None
    assert cv_res.json()["job_picker"] is None

    # /clear clears search_ctx
    clr_res = client.post(
        "/api/v1/agent/chat",
        json={"query": "/clear", "thread_id": thread_id},
        headers=headers,
    )
    assert clr_res.status_code == 200
    assert clr_res.json()["search_context_jobs"] == []
    assert clr_res.json()["referenced_job_ids"] == []

    # Subsequent /gap 1 triggers fresh fallback again
    gap_after_clear = client.post(
        "/api/v1/agent/chat",
        json={"query": "/gap 1", "thread_id": thread_id},
        headers=headers,
    )
    assert gap_after_clear.status_code == 200
    assert gap_after_clear.json()["job_picker"] is not None


def test_tc15b_10_analysis_node_live_graph_picker_short_circuit(client, db_session):
    """TC-15B-10: analysis_node short-circuits with job_picker_options when slash ref needs user pick."""
    _, uid = _register_and_login(client)
    state: AgentState = {
        "messages": [HumanMessage(content="Đánh giá mức độ phù hợp với job 1")],
        "user_id": str(uid),
        "user_query": "/match 1",
        "search_ctx": None,
        "job_picker_options": None,
        "hops": 1,
        "is_multi_intent": False,
        "error": None,
        "missing_fields": [],
        "next": "analysis",
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": None,
        "user_preferences": None,
        "thread_id": f"th_node_{uuid.uuid4().hex[:8]}",
        "final_answer": None,
    }

    with patch("agent.agents.analysis_agent.analysis_agent.invoke") as mock_llm_invoke:
        cmd = analysis_node(state, {})
        mock_llm_invoke.assert_not_called()
        assert cmd.goto == "responder"
        assert cmd.update.get("job_picker_options") is not None
        assert cmd.update.get("search_ctx") is not None
        assert len(cmd.update["search_ctx"]["result_job_ids"]) >= 1


def test_conversation_history_threads_hydration_and_isolation(client, db_session):
    """Verify multi-thread conversation persistence, search_ctx restoration, HITL resume sync, and strict user isolation."""
    headers_a, _ = _register_and_login(client)
    headers_b, _ = _register_and_login(client)

    thread_1 = f"th_hist_1_{uuid.uuid4().hex[:8]}"
    thread_2 = f"th_hist_2_{uuid.uuid4().hex[:8]}"

    # Thread 1: /search Python -> populates search_ctx and saves conversation
    res_search = client.post(
        "/api/v1/agent/chat",
        json={"query": "/search Python", "thread_id": thread_1},
        headers=headers_a,
    )
    assert res_search.status_code == 200
    assert len(res_search.json()["search_context_jobs"]) >= 1

    # Thread 1: Save job 1 -> triggers HITL pending_action, then resume=True
    res_save = client.post(
        "/api/v1/agent/chat",
        json={"query": "Lưu job 1 giúp tôi", "thread_id": thread_1},
        headers=headers_a,
    )
    assert res_save.status_code == 200
    assert res_save.json()["pending_action"]["tool_name"] == "save_job"

    res_resume = client.post(
        "/api/v1/agent/resume",
        json={"thread_id": thread_1, "resume_value": True},
        headers=headers_a,
    )
    assert res_resume.status_code == 200

    # Thread 2: separate conversation on /match -> seeds random fallback
    res_th2 = client.post(
        "/api/v1/agent/chat",
        json={"query": "/match", "thread_id": thread_2},
        headers=headers_a,
    )
    assert res_th2.status_code == 200

    # 1. List threads for User A (both threads present, User B sees 0 of User A's threads)
    list_a = client.get("/api/v1/agent/threads", headers=headers_a)
    assert list_a.status_code == 200
    threads_a = list_a.json()["threads"]
    assert len(threads_a) == 2
    assert {t["thread_id"] for t in threads_a} == {thread_1, thread_2}

    list_b = client.get("/api/v1/agent/threads", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json()["threads"] == []

    # 2. User B cannot access or delete User A's thread (404 isolation)
    assert client.get(f"/api/v1/agent/threads/{thread_1}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/agent/threads/{thread_1}", headers=headers_b).status_code == 404

    # 3. Loading thread_1 restores all messages, confirmed hitl_state, and search_context_jobs
    detail_1 = client.get(f"/api/v1/agent/threads/{thread_1}", headers=headers_a)
    assert detail_1.status_code == 200
    d1_body = detail_1.json()
    assert len(d1_body["messages"]) == 5  # user + assistant (search), user + assistant (save HITL), assistant (resume)
    assert len(d1_body["search_context_jobs"]) >= 1
    hitl_msg = next(m for m in d1_body["messages"] if (m.get("payload") or {}).get("pending_action"))
    assert hitl_msg["payload"]["hitl_state"] == "confirmed"

    # 4. Delete thread_2 cleanly
    del_res = client.delete(f"/api/v1/agent/threads/{thread_2}", headers=headers_a)
    assert del_res.status_code == 200
    assert client.get(f"/api/v1/agent/threads/{thread_2}", headers=headers_a).status_code == 404

    # 5. Unauthenticated /threads returns 401
    assert client.get("/api/v1/agent/threads").status_code == 401


def test_legacy_checkpoint_sync_and_permanent_delete(client, db_session):
    """Verify legacy LangGraph checkpoints belonging to a user backfill into History and stay deleted after DELETE."""
    from agent.graph import graph, conn as checkpointer_conn
    from langchain_core.messages import AIMessage

    headers_a, uid_a = _register_and_login(client)
    headers_b, _ = _register_and_login(client)

    legacy_tid = f"th_legacy_{uuid.uuid4().hex[:8]}"
    cfg = {"configurable": {"thread_id": legacy_tid}}
    graph.update_state(
        cfg,
        {
            "user_id": uid_a.hex,
            "messages": [
                HumanMessage(content="Tìm việc Backend Python Hà Nội"),
                AIMessage(content="Đã tìm thấy các vị trí Backend Python phù hợp.", name="responder"),
            ],
            "search_ctx": None,
        },
        as_node="supervisor",
    )

    try:
        res_a = client.get("/api/v1/agent/threads", headers=headers_a)
        assert res_a.status_code == 200
        tids_a = [t["thread_id"] for t in res_a.json()["threads"]]
        assert legacy_tid in tids_a

        res_b = client.get("/api/v1/agent/threads", headers=headers_b)
        assert res_b.status_code == 200
        assert legacy_tid not in [t["thread_id"] for t in res_b.json()["threads"]]

        detail = client.get(f"/api/v1/agent/threads/{legacy_tid}", headers=headers_a)
        assert detail.status_code == 200
        assert len(detail.json()["messages"]) == 2

        del_res = client.delete(f"/api/v1/agent/threads/{legacy_tid}", headers=headers_a)
        assert del_res.status_code == 200

        res_a_after = client.get("/api/v1/agent/threads", headers=headers_a)
        assert res_a_after.status_code == 200
        assert legacy_tid not in [t["thread_id"] for t in res_a_after.json()["threads"]]
    finally:
        with checkpointer_conn:
            checkpointer_conn.execute("DELETE FROM checkpoints WHERE thread_id = ?", (legacy_tid,))
            checkpointer_conn.execute("DELETE FROM writes WHERE thread_id = ?", (legacy_tid,))


