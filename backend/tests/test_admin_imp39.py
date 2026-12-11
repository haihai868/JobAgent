"""
Backend integration tests for IMP-39:
Admin AI Agent Telemetry, HITL Analytics, User Feedback & Dashboard Telemetry Activation.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.runnables import RunnableLambda

from app.models.ai_log import AIAgentLog, AIErrorType, AIExecutionStatus, AIRouteType
from app.services.admin_bootstrap_service import bootstrap_admin_account
from app.services.ai_telemetry_service import (
    AITelemetryCallback,
    AITelemetryService,
    telemetry_callback_context,
)
from app.services.job_service import JobService
from app.services.taxonomy_service import TaxonomyService


def _login_headers(client, email: str, password: str):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json(), {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_admin_and_login(client, db_session, prefix="adm39"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "AdminPassword123!"
    user, _ = bootstrap_admin_account(
        db_session,
        email=email,
        password=pwd,
        full_name="IMP39 Admin",
        source="test",
    )
    tokens, headers = _login_headers(client, email, pwd)
    return user, tokens, headers


def _register_user_and_login(client, prefix="usr39"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "UserPassword123!"
    reg = client.post("/api/v1/auth/register", json={"email": email, "password": pwd})
    assert reg.status_code == 201, reg.text
    tokens, headers = _login_headers(client, email, pwd)
    return reg.json(), tokens, headers


def test_imp39_rbac_and_privacy_first_enforcement(client, db_session):
    """AC-1: Guest (401) & USER (403) blocked on admin AI endpoints; raw chat query/answer NEVER stored or returned."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    _, _, admin_headers = _create_admin_and_login(client, db_session, prefix="rbac39")
    _, _, user_headers = _register_user_and_login(client, prefix="priv39")

    for url in ("/api/v1/admin/ai/metrics", "/api/v1/admin/ai/logs"):
        assert client.get(url).status_code == 401
        assert client.get(url, headers=user_headers).status_code == 403

    # Trigger a stateful chat with secret prompt & secret answer via mocked graph
    secret_prompt = "SECRET_USER_CHAT_PROMPT_39_CONFIDENTIAL"
    secret_answer = "SECRET_ASSISTANT_ANSWER_39_CONFIDENTIAL"
    tid = f"priv_thr_{uuid.uuid4().hex[:8]}"

    fake_graph = MagicMock()
    fake_graph.get_state.return_value = SimpleNamespace(values={"messages": []}, tasks=[])
    fake_graph.invoke.return_value = {
        "messages": [
            AIMessage(
                content=secret_answer,
                usage_metadata={"input_tokens": 110, "output_tokens": 40, "total_tokens": 150},
                response_metadata={"model_name": "gemini/gemini-3.5-flash-lite"},
            )
        ]
    }

    with (
        patch("app.api.v1.agent.is_llm_configured", return_value=True),
        patch("app.api.v1.agent.graph", fake_graph),
    ):
        chat_res = client.post(
            "/api/v1/agent/chat",
            headers=user_headers,
            json={"query": secret_prompt, "thread_id": tid},
        )
    assert chat_res.status_code == 200, chat_res.text
    log_id = chat_res.json().get("log_id")
    assert log_id is not None

    # Admin logs endpoint must NOT contain raw user prompt or assistant answer
    logs_res = client.get(f"/api/v1/admin/ai/logs?search={tid}", headers=admin_headers)
    assert logs_res.status_code == 200, logs_res.text
    assert secret_prompt not in logs_res.text
    assert secret_answer not in logs_res.text
    body = logs_res.json()
    assert body["total_items"] >= 1
    entry = next(i for i in body["items"] if i["id"] == log_id)
    assert entry["input_tokens"] == 110
    assert entry["output_tokens"] == 40
    assert entry["total_tokens"] == 150
    assert entry["llm_model"] == "gemini/gemini-3.5-flash-lite"


def test_imp39_telemetry_callback_dedup_capture_resume_and_failsafe(client, db_session):
    """AC-2: Callback deduplicates run_id tokens, captures chat/resume/error logs, and fails safely when DB fails."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    _, _, admin_headers = _create_admin_and_login(client, db_session, prefix="cap39")
    user_data, _, user_headers = _register_user_and_login(client, prefix="usr_cap39")

    # 1. Unit-test AITelemetryCallback deduplication & tool timing & ContextVar propagation
    cb = AITelemetryCallback()
    dup_run = uuid.uuid4()
    gen_msg = AIMessage(
        content="ok",
        usage_metadata={"input_tokens": 50, "output_tokens": 25, "total_tokens": 75},
        response_metadata={"model_name": "9router/test-model"},
    )
    fake_llm_res = SimpleNamespace(generations=[[SimpleNamespace(message=gen_msg)]], llm_output={})
    cb.on_llm_end(fake_llm_res, run_id=dup_run)
    cb.on_llm_end(fake_llm_res, run_id=dup_run)  # duplicate run_id MUST NOT double-count

    # Second distinct run using llm_output.token_usage fallback
    run_2 = uuid.uuid4()
    fake_llm_res_2 = SimpleNamespace(
        generations=[[SimpleNamespace(message=AIMessage(content="ok2"))]],
        llm_output={"token_usage": {"prompt_tokens": 30, "completion_tokens": 20, "total_tokens": 50}},
    )
    cb.on_llm_end(fake_llm_res_2, run_id=run_2)

    t_run = uuid.uuid4()
    cb.on_tool_start({"name": "search_jobs_in_db"}, "{}", run_id=t_run)
    cb.on_tool_end({"items": []}, run_id=t_run)
    cb.on_tool_end({"items": []}, run_id=t_run)  # deduplicated

    assert cb.snapshot_tokens() == (80, 45, 125)
    assert cb.detected_model == "9router/test-model"
    assert len(cb.tool_calls) == 1
    assert cb.tool_calls[0]["name"] == "search_jobs_in_db"
    assert cb.tool_calls[0]["status"] == "ok"

    # ContextVar propagation works on nested RunnableLambda
    cb_ctx = AITelemetryCallback()
    seen_in_child = []

    def _inspect_cfg(x, config):
        seen_in_child.append(config.get("callbacks"))
        return x

    with telemetry_callback_context(cb_ctx):
        RunnableLambda(_inspect_cfg).invoke("ping")
    assert seen_in_child and seen_in_child[0] is not None

    # 2. Slash command turn persists log with route_type=slash & deterministic provider
    tid = f"slash_thr_{uuid.uuid4().hex[:8]}"
    slash_res = client.post(
        "/api/v1/agent/chat",
        headers=user_headers,
        json={"query": "/help", "thread_id": tid},
    )
    assert slash_res.status_code == 200, slash_res.text
    slash_log_id = slash_res.json()["log_id"]
    slash_log = db_session.query(AIAgentLog).filter(AIAgentLog.id == uuid.UUID(slash_log_id)).first()
    assert slash_log is not None
    assert slash_log.route_type == AIRouteType.SLASH.value
    assert slash_log.command_or_intent == "/help"
    assert slash_log.llm_provider == "deterministic"
    assert slash_log.latency_ms >= 1
    assert slash_log.status == AIExecutionStatus.SUCCESS.value

    # 3. Authenticated turn without thread_id runs stateless_graph & captures tokens/tool_calls
    fake_stateless = MagicMock()
    fake_stateless.invoke.return_value = {
        "messages": [
            ToolMessage(content="{}", tool_call_id="tc1", name="search_jobs_in_db"),
            AIMessage(
                content="Tìm thấy 3 việc làm.",
                usage_metadata={"input_tokens": 90, "output_tokens": 30, "total_tokens": 120},
            ),
        ]
    }
    with (
        patch("app.api.v1.agent.is_llm_configured", return_value=True),
        patch("app.api.v1.agent.stateless_graph", fake_stateless),
    ):
        stateless_res = client.post(
            "/api/v1/agent/chat",
            headers=user_headers,
            json={"query": "Tìm việc Python"},
        )
    assert stateless_res.status_code == 200, stateless_res.text
    stateless_log_id = stateless_res.json()["log_id"]
    stateless_log = db_session.query(AIAgentLog).filter(AIAgentLog.id == uuid.UUID(stateless_log_id)).first()
    assert stateless_log.user_id == uuid.UUID(user_data["id"])
    assert stateless_log.route_type == AIRouteType.GRAPH_STATELESS.value
    assert stateless_log.total_tokens == 120
    assert any(tc["name"] == "search_jobs_in_db" for tc in stateless_log.tool_calls)

    # 4. Graph exception captures ERROR status + RATE_LIMIT_429 classification while returning graceful 200
    err_graph = MagicMock()
    err_graph.get_state.return_value = SimpleNamespace(values={"messages": []}, tasks=[])
    err_graph.invoke.side_effect = RuntimeError("429 Too Many Requests: quota exceeded")
    with (
        patch("app.api.v1.agent.is_llm_configured", return_value=True),
        patch("app.api.v1.agent.graph", err_graph),
    ):
        err_res = client.post(
            "/api/v1/agent/chat",
            headers=user_headers,
            json={"query": "Gợi ý việc làm", "thread_id": tid},
        )
    assert err_res.status_code == 200
    err_log = db_session.query(AIAgentLog).filter(AIAgentLog.id == uuid.UUID(err_res.json()["log_id"])).first()
    assert err_log.status == AIExecutionStatus.ERROR.value
    assert err_log.error_type == AIErrorType.RATE_LIMIT_429.value

    # 5. HITL resume APPROVED and CANCELLED record route_type=hitl_resume without touching PENDING double-count
    jobs_pool = db_session.query(JobService._seed_initial_jobs_if_empty.__self__ if False else AIAgentLog).all()
    _ = jobs_pool
    resume_tid = f"hitl_thr_{uuid.uuid4().hex[:8]}"
    staged_graph = MagicMock()
    staged_graph.get_state.return_value = SimpleNamespace(
        values={
            "user_id": user_data["id"],
            "pending_action": {
                "tool_name": "save_job",
                "args": {"job_id": str(uuid.uuid4())},
                "description": "Lưu việc làm",
            },
        },
        tasks=[],
    )
    fake_save_tool = MagicMock()
    fake_save_tool.invoke.return_value = {"status": "saved", "message": "Đã lưu việc làm."}

    with (
        patch("app.api.v1.agent.graph", staged_graph),
        patch("app.api.v1.agent.WRITE_DB_TOOL_MAP", {"save_job": fake_save_tool}),
    ):
        ok_resume = client.post(
            "/api/v1/agent/resume",
            headers=user_headers,
            json={"thread_id": resume_tid, "resume_value": True},
        )
        cancel_resume = client.post(
            "/api/v1/agent/resume",
            headers=user_headers,
            json={"thread_id": resume_tid, "resume_value": False},
        )
    assert ok_resume.status_code == 200, ok_resume.text
    assert cancel_resume.status_code == 200, cancel_resume.text
    ok_log = db_session.query(AIAgentLog).filter(AIAgentLog.id == uuid.UUID(ok_resume.json()["log_id"])).first()
    cancel_log = db_session.query(AIAgentLog).filter(AIAgentLog.id == uuid.UUID(cancel_resume.json()["log_id"])).first()
    assert ok_log.route_type == AIRouteType.HITL_RESUME.value
    assert ok_log.hitl_tool_name == "save_job"
    assert ok_log.hitl_decision == "APPROVED"
    assert cancel_log.hitl_decision == "CANCELLED"

    # 6. Fail-safe: DB failure in AITelemetryService.record_log NEVER breaks /agent/chat
    with patch("app.services.ai_telemetry_service.SessionLocal", side_effect=RuntimeError("DB disk full")):
        safe_res = client.post(
            "/api/v1/agent/chat",
            headers=user_headers,
            json={"query": "/help", "thread_id": tid},
        )
    assert safe_res.status_code == 200
    assert safe_res.json()["log_id"] is None


def test_imp39_metrics_hitl_feedback_idor_and_dashboard_activation(client, db_session):
    """AC-3, AC-4, AC-5: Accurate P50/P95/provider/HITL/feedback metrics, IDOR feedback guard, and Dashboard telemetry enabled=True."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    _, _, admin_headers = _create_admin_and_login(client, db_session, prefix="met39")
    user_a, _, headers_a = _register_user_and_login(client, prefix="fba39")
    _, _, headers_b = _register_user_and_login(client, prefix="fbb39")
    uid_a = uuid.UUID(user_a["id"])

    # Seed controlled 9router logs to assert exact provider-filtered metrics
    l1 = AIAgentLog(
        user_id=uid_a,
        route_type=AIRouteType.GRAPH_STATEFUL.value,
        command_or_intent="natural_chat",
        llm_provider="9router",
        llm_model="gemini/gemini-3.5-flash-lite",
        tool_calls=[{"name": "search_jobs_in_db", "status": "ok", "duration_ms": 40}],
        input_tokens=200,
        output_tokens=100,
        total_tokens=300,
        latency_ms=100,
        status=AIExecutionStatus.SUCCESS.value,
    )
    l2 = AIAgentLog(
        user_id=uid_a,
        route_type=AIRouteType.GRAPH_STATEFUL.value,
        command_or_intent="natural_chat",
        llm_provider="9router",
        llm_model="gemini/gemini-3.5-flash-lite",
        tool_calls=[],
        input_tokens=400,
        output_tokens=200,
        total_tokens=600,
        latency_ms=300,
        status=AIExecutionStatus.INTERRUPTED.value,
        hitl_tool_name="save_job",
        hitl_decision="PENDING",  # Must NOT be counted in HITL final decisions!
    )
    l3 = AIAgentLog(
        user_id=uid_a,
        route_type=AIRouteType.HITL_RESUME.value,
        command_or_intent="save_job",
        llm_provider="9router",
        llm_model="gemini/gemini-3.5-flash-lite",
        tool_calls=[{"name": "save_job", "status": "ok", "duration_ms": 15}],
        input_tokens=0,
        output_tokens=0,
        total_tokens=0,
        latency_ms=500,
        status=AIExecutionStatus.SUCCESS.value,
        hitl_tool_name="save_job",
        hitl_decision="APPROVED",
    )
    l4 = AIAgentLog(
        user_id=None,  # Guest log
        route_type=AIRouteType.GRAPH_STATELESS.value,
        command_or_intent="natural_chat",
        llm_provider="9router",
        llm_model="gemini/gemini-3.5-flash-lite",
        tool_calls=[],
        input_tokens=100,
        output_tokens=0,
        total_tokens=100,
        latency_ms=900,
        status=AIExecutionStatus.ERROR.value,
        error_type=AIErrorType.LLM_TIMEOUT.value,
        error_message="Request timed out",
    )
    db_session.add_all([l1, l2, l3, l4])
    db_session.commit()

    # 1. Feedback IDOR protection (AC-4)
    # Guest cannot rate user A's log -> 401
    assert client.post("/api/v1/agent/feedback", json={"log_id": str(l1.id), "rating": "UP"}).status_code == 401
    # User B cannot rate user A's log -> 403
    assert (
        client.post(
            "/api/v1/agent/feedback",
            headers=headers_b,
            json={"log_id": str(l1.id), "rating": "DOWN"},
        ).status_code
        == 403
    )
    # Owner A rates UP, then updates to DOWN with comment -> 200
    fb_up = client.post(
        "/api/v1/agent/feedback",
        headers=headers_a,
        json={"log_id": str(l1.id), "rating": "UP"},
    )
    assert fb_up.status_code == 200, fb_up.text
    assert fb_up.json()["rating"] == "UP"

    fb_upd = client.post(
        "/api/v1/agent/feedback",
        headers=headers_a,
        json={"log_id": str(l2.id), "rating": "DOWN", "comment": "Thiếu mức lương chi tiết"},
    )
    assert fb_upd.status_code == 200
    assert fb_upd.json()["comment"] == "Thiếu mức lương chi tiết"

    # Guest is blocked (401) even for legacy unowned logs; Owner A can rate l3 UP -> up_count >= 2
    fb_guest = client.post(
        "/api/v1/agent/feedback",
        json={"log_id": str(l4.id), "rating": "UP"},
    )
    assert fb_guest.status_code == 401
    fb_up_l3 = client.post(
        "/api/v1/agent/feedback",
        headers=headers_a,
        json={"log_id": str(l3.id), "rating": "UP"},
    )
    assert fb_up_l3.status_code == 200

    # 2. Provider-filtered metrics for 9router (AC-3)
    m7 = client.get("/api/v1/admin/ai/metrics?days=7&provider=9router", headers=admin_headers)
    assert m7.status_code == 200, m7.text
    d7 = m7.json()
    assert d7["window_days"] == 7
    assert len(d7["daily_trends"]) == 7
    assert d7["summary"]["total_calls"] >= 4
    assert d7["summary"]["total_tokens"] >= 1000
    assert d7["summary"]["error_calls"] >= 1
    assert d7["summary"]["p50_latency_ms"] >= 100.0
    assert d7["summary"]["p95_latency_ms"] >= d7["summary"]["p50_latency_ms"]
    assert any(p["provider"] == "9router" for p in d7["by_provider"])
    assert any(e["error_type"] == "LLM_TIMEOUT" for e in d7["error_breakdown"])
    # HITL analytics only counted APPROVED (not PENDING)
    assert d7["hitl_analytics"]["approved_count"] >= 1
    assert d7["hitl_analytics"]["total_decisions"] == (
        d7["hitl_analytics"]["approved_count"] + d7["hitl_analytics"]["cancelled_count"]
    )
    # Feedback analytics reflects UP & DOWN
    assert d7["feedback_analytics"]["up_count"] >= 2
    assert d7["feedback_analytics"]["down_count"] >= 1

    # 30-day window & invalid days validation
    m30 = client.get("/api/v1/admin/ai/metrics?days=30", headers=admin_headers)
    assert m30.status_code == 200
    assert len(m30.json()["daily_trends"]) == 30
    assert client.get("/api/v1/admin/ai/metrics?days=15", headers=admin_headers).status_code == 422

    # 3. Dashboard overview activates live telemetry (AC-5)
    dash = client.get("/api/v1/admin/dashboard/overview?days=7", headers=admin_headers)
    assert dash.status_code == 200, dash.text
    tel = dash.json()["kpis"]["ai_activity"]["telemetry"]
    assert tel["enabled"] is True
    assert tel["total_tokens"] >= 1000
    assert tel["avg_latency_ms"] > 0
    assert tel["p95_latency_ms"] > 0
    assert tel["error_rate_pct"] > 0
