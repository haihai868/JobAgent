"""
Backend integration & streaming tests for IMP-26:
SSE Chatbot AI Streaming (/api/v1/agent/chat/stream), 4 Event Groups (A/B/C/D),
Token Leak Prevention, Client Cancellation / Disconnect, and TTFT Telemetry (Migration 0007).
"""

import json
import time
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from langchain_core.messages import AIMessage, AIMessageChunk

from app.models.ai_log import AIAgentLog, AIExecutionStatus
from app.models.job import Job, JobStatus
from app.schemas.analysis import StructuredMatchInsight
from app.services.admin_bootstrap_service import bootstrap_admin_account
from app.services.job_service import JobService
from app.services.taxonomy_service import TaxonomyService


def _login_headers(client, email: str, password: str):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json(), {"Authorization": f"Bearer {res.json()['access_token']}"}


def _register_user_and_login(client, prefix="usr26"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "UserPassword123!"
    reg = client.post("/api/v1/auth/register", json={"email": email, "password": pwd})
    assert reg.status_code == 201, reg.text
    tokens, headers = _login_headers(client, email, pwd)
    return reg.json(), tokens, headers


def _create_admin_and_login(client, db_session, prefix="adm26"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "AdminPassword123!"
    user, _ = bootstrap_admin_account(
        db_session,
        email=email,
        password=pwd,
        full_name="IMP26 Admin",
        source="test",
    )
    tokens, headers = _login_headers(client, email, pwd)
    return user, tokens, headers


def _parse_sse_events(raw_text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    normalized = raw_text.replace("\r\n", "\n")
    for frame in normalized.split("\n\n"):
        frame = frame.strip()
        if not frame:
            continue
        ev_name = "message"
        data_lines: list[str] = []
        for line in frame.split("\n"):
            if not line or line.startswith(":"):
                continue
            if line.startswith("event:"):
                ev_name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].lstrip())
        if data_lines:
            events.append((ev_name, json.loads("\n".join(data_lines))))
    return events


def test_imp26_stream_security_and_headers(client, db_session):
    """AC-1: Stream endpoint enforces 401/403 IDOR pre-stream guards and strict SSE headers."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)

    # Guest blocked -> 401
    unauth = client.post("/api/v1/agent/chat/stream", json={"query": "/help"})
    assert unauth.status_code == 401

    _, _, headers_a = _register_user_and_login(client, prefix="sec26_a")
    _, _, headers_b = _register_user_and_login(client, prefix="sec26_b")
    tid_a = f"thr_imp26_{uuid.uuid4().hex[:8]}"

    res_a = client.post(
        "/api/v1/agent/chat/stream",
        headers=headers_a,
        json={"query": "/help", "thread_id": tid_a},
    )
    assert res_a.status_code == 200
    assert "text/event-stream" in res_a.headers.get("content-type", "")
    assert "no-cache" in res_a.headers.get("cache-control", "")
    assert res_a.headers.get("x-accel-buffering") == "no"

    # Cross-user IDOR blocked pre-stream -> 403
    res_idor = client.post(
        "/api/v1/agent/chat/stream",
        headers=headers_b,
        json={"query": "/help", "thread_id": tid_a},
    )
    assert res_idor.status_code == 403


def test_imp26_group_a_token_streaming_and_leak_filter(client, db_session):
    """AC-2 (Group A): Stream real tokens from responder/analysis review while filtering supervisor JSON & tool args."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    _, _, user_headers = _register_user_and_login(client, prefix="grpa26")
    tid = f"thr_grpa_{uuid.uuid4().hex[:8]}"

    class FakeStreamGraph:
        def get_state(self, config):
            return SimpleNamespace(
                values={
                    "messages": [AIMessage(content="Chào bạn, tôi có thể giúp tìm việc IT.", name="responder")],
                    "final_answer": "Chào bạn, tôi có thể giúp tìm việc IT.",
                    "search_ctx": None,
                },
                tasks=[],
            )

        def stream(self, inputs, config, stream_mode=None):
            # 1. Supervisor JSON chunk -> MUST BE FILTERED
            yield ("messages", (AIMessageChunk(content='{"next": "FINISH"}'), {"langgraph_node": "supervisor", "tags": []}))
            # 2. Supervisor update triggers status
            yield ("updates", {"supervisor": {"next": "FINISH", "is_multi_intent": False}})
            # 3. Internal structured JSON inside responder/analysis -> MUST BE FILTERED
            yield (
                "messages",
                (AIMessageChunk(content='{"secret_json": true}'), {"langgraph_node": "responder", "tags": ["internal_structured"]}),
            )
            # 4. Tool-call chunk inside job_search -> MUST BE FILTERED
            yield (
                "messages",
                (
                    AIMessageChunk(content="leak_arg", tool_call_chunks=[{"name": "search_jobs_in_db", "args": "{}", "id": "c1", "index": 0}]),
                    {"langgraph_node": "job_search", "tags": []},
                ),
            )
            # 5. Analysis tool-selector (no final_answer tag) -> MUST BE FILTERED
            yield (
                "messages",
                (AIMessageChunk(content="SELECT_TOOL_LEAK"), {"langgraph_node": "analysis", "tags": []}),
            )
            # 6. Analysis profile review (with final_answer tag) -> STREAMED
            yield ("messages", (AIMessageChunk(content="Chào bạn, "), {"langgraph_node": "analysis", "tags": ["final_answer"]}))
            # 7. Responder valid tokens -> STREAMED
            yield ("messages", (AIMessageChunk(content="tôi có thể "), {"langgraph_node": "responder", "tags": ["final_answer"]}))
            yield ("messages", (AIMessageChunk(content="giúp tìm việc IT."), {"langgraph_node": "responder", "tags": ["final_answer"]}))
            yield (
                "updates",
                {"responder": {"messages": [AIMessage(content="Chào bạn, tôi có thể giúp tìm việc IT.", name="responder")], "final_answer": "Chào bạn, tôi có thể giúp tìm việc IT."}},
            )

    with (
        patch("app.api.v1.agent.is_llm_configured", return_value=True),
        patch("app.api.v1.agent.graph", FakeStreamGraph()),
        patch("app.services.agent_chat_service.get_active_llm_info", return_value=("mock_stream_provider", "mock-stream-model")),
    ):
        res = client.post(
            "/api/v1/agent/chat/stream",
            headers=user_headers,
            json={"query": "Xin chào trợ lý", "thread_id": tid},
        )

    assert res.status_code == 200
    events = _parse_sse_events(res.text)
    ev_names = [e[0] for e in events]
    assert "status" in ev_names
    assert "token" in ev_names
    assert "final_result" in ev_names
    assert events[-1][0] == "done"
    assert events[-1][1]["status"] == "SUCCESS"

    token_text = "".join(data["content"] for name, data in events if name == "token")
    assert token_text == "Chào bạn, tôi có thể giúp tìm việc IT."
    assert "next" not in token_text
    assert "secret_json" not in token_text
    assert "leak_arg" not in token_text
    assert "SELECT_TOOL_LEAK" not in token_text

    final_payload = next(data for name, data in events if name == "final_result")
    assert final_payload["final_answer"] == "Chào bạn, tôi có thể giúp tìm việc IT."
    assert final_payload["log_id"] is not None
    assert isinstance(final_payload["ttft_ms"], int) and final_payload["ttft_ms"] >= 1


def test_imp26_group_b_c_d_flows_and_rich_cards(client, db_session):
    """AC-3 (Groups B, C, D): Multi-stage status for /match & /cv, HITL INTERRUPTED, and instant /help."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    _, _, user_headers = _register_user_and_login(client, prefix="grpbcd26")
    tid = f"thr_bcd_{uuid.uuid4().hex[:8]}"

    # Seed one active job so /match 1 resolves cleanly via fallback or search_ctx
    job = db_session.query(Job).filter(Job.status == JobStatus.ACTIVE.value).first()
    assert job is not None

    # First run /search to seed search_ctx (Group D: instant command -> no fake status/tokens)
    with patch("app.api.v1.agent.is_llm_configured", return_value=True):
        res_search = client.post(
            "/api/v1/agent/chat/stream",
            headers=user_headers,
            json={"query": "/help", "thread_id": tid},
        )
    assert res_search.status_code == 200
    help_events = _parse_sse_events(res_search.text)
    assert [e[0] for e in help_events] == ["final_result", "done"]
    assert help_events[1][1]["status"] == "SUCCESS"

    # Seed search_ctx explicitly via /search
    with patch("app.api.v1.agent.is_llm_configured", return_value=True):
        s_res = client.post(
            "/api/v1/agent/chat/stream",
            headers=user_headers,
            json={"query": "/search Python", "thread_id": tid},
        )
    assert s_res.status_code == 200

    # Group B: /match 1 emits multi-stage status (scoring_match -> enriching_analysis), 0 tokens, full fit_analysis card
    mock_insight = StructuredMatchInsight(
        strengths=["Nền tảng backend Python vững chắc."],
        skill_gaps=["Cần bổ sung thêm kinh nghiệm thực tế theo JD."],
        advice="Ưu tiên nhấn mạnh dự án API trong CV.",
    )
    with (
        patch("app.api.v1.agent.is_llm_configured", return_value=True),
        patch("app.services.agent_chat_service.get_active_llm_info", return_value=("mock_stream_provider", "mock-stream-model")),
        patch("app.services.analysis_service.AnalysisService._enrich_with_llm", return_value=mock_insight),
    ):
        m_res = client.post(
            "/api/v1/agent/chat/stream",
            headers=user_headers,
            json={"query": "/match 1", "thread_id": tid},
        )
    assert m_res.status_code == 200
    m_events = _parse_sse_events(m_res.text)
    m_stages = [d["stage"] for n, d in m_events if n == "status"]
    assert m_stages == ["scoring_match", "enriching_analysis"]
    assert not any(n == "token" for n, _ in m_events)
    m_final = next(d for n, d in m_events if n == "final_result")
    assert m_final["fit_analysis"] is not None
    assert m_final["log_id"] is not None
    assert m_final["ttft_ms"] >= 1

    # Group B: /cv emits drafting_cv -> enriching_cv -> validating_ats
    with (
        patch("app.api.v1.agent.is_llm_configured", return_value=True),
        patch("app.services.agent_chat_service.get_active_llm_info", return_value=("mock_stream_provider", "mock-stream-model")),
        patch("app.services.ats_cv_engine.enrich_with_llm", return_value=None),
    ):
        cv_res = client.post(
            "/api/v1/agent/chat/stream",
            headers=user_headers,
            json={"query": "/cv Backend Python", "thread_id": tid},
        )
    assert cv_res.status_code == 200
    cv_events = _parse_sse_events(cv_res.text)
    cv_stages = [d["stage"] for n, d in cv_events if n == "status"]
    assert cv_stages == ["drafting_cv", "enriching_cv", "validating_ats"]
    assert next(d for n, d in cv_events if n == "final_result")["cv_draft"] is not None

    # Group C: HITL interrupt() over SSE yields pending_action + done(status="INTERRUPTED")
    pending_payload = {
        "tool_name": "save_job",
        "description": "Lưu công việc mẫu",
        "args": {"job_id": str(job.id)},
    }

    class FakeHitlGraph:
        def get_state(self, config):
            return SimpleNamespace(
                values={"search_ctx": None},
                tasks=[
                    SimpleNamespace(
                        interrupts=[
                            SimpleNamespace(
                                value={
                                    "message": "Vui lòng xác nhận lưu công việc:",
                                    "pending_action": pending_payload,
                                }
                            )
                        ]
                    )
                ],
            )

        def stream(self, inputs, config, stream_mode=None):
            yield ("updates", {"supervisor": {"next": "write_db_agent"}})
            yield ("updates", {"__interrupt__": (SimpleNamespace(value={"pending_action": pending_payload}),)})

    with (
        patch("app.api.v1.agent.is_llm_configured", return_value=True),
        patch("app.api.v1.agent.graph", FakeHitlGraph()),
        patch("app.services.agent_chat_service.get_active_llm_info", return_value=("mock_stream_provider", "mock-stream-model")),
    ):
        hitl_res = client.post(
            "/api/v1/agent/chat/stream",
            headers=user_headers,
            json={"query": "Lưu job #1 giúp tôi", "thread_id": tid},
        )
    assert hitl_res.status_code == 200
    hitl_events = _parse_sse_events(hitl_res.text)
    assert any(d["stage"] == "preparing_confirm" for n, d in hitl_events if n == "status")
    hitl_final = next(d for n, d in hitl_events if n == "final_result")
    assert hitl_final["pending_action"]["tool_name"] == "save_job"
    assert hitl_events[-1][0] == "done"
    assert hitl_events[-1][1]["status"] == "INTERRUPTED"


def test_imp26_cancel_disconnect_skips_history_and_ttft_metrics(client, db_session):
    """AC-4: Client disconnect records CANCELLED without saving broken history; Admin AI metrics exposes TTFT P50/P95."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    _, _, admin_headers = _create_admin_and_login(client, db_session, prefix="adm_ttft26")
    _, _, user_headers = _register_user_and_login(client, prefix="usr_cancel26")
    tid = f"thr_cancel_{uuid.uuid4().hex[:8]}"

    # First complete a valid stream turn so history has 1 message pair and ttft_ms > 0
    with patch("app.api.v1.agent.is_llm_configured", return_value=False):
        ok_res = client.post(
            "/api/v1/agent/chat/stream",
            headers=user_headers,
            json={"query": "/help", "thread_id": tid},
        )
    assert ok_res.status_code == 200

    # Also complete a blocking /chat turn -> ttft_ms MUST be None
    with patch("app.api.v1.agent.is_llm_configured", return_value=False):
        blk_res = client.post(
            "/api/v1/agent/chat",
            headers=user_headers,
            json={"query": "/help", "thread_id": tid},
        )
    assert blk_res.status_code == 200
    blk_log_id = blk_res.json()["log_id"]
    blk_log = db_session.query(AIAgentLog).filter(AIAgentLog.id == uuid.UUID(blk_log_id)).first()
    assert blk_log is not None
    assert blk_log.ttft_ms is None

    # Now simulate client disconnecting mid-stream on a LangGraph turn
    class SlowCancelGraph:
        def get_state(self, config):
            return SimpleNamespace(values={"messages": []}, tasks=[])

        def stream(self, inputs, config, stream_mode=None):
            yield ("updates", {"supervisor": {"next": "FINISH"}})
            yield ("messages", (AIMessageChunk(content="Phần chữ dở dang "), {"langgraph_node": "responder", "tags": ["final_answer"]}))
            time.sleep(0.35)
            yield ("messages", (AIMessageChunk(content="không bao giờ lưu."), {"langgraph_node": "responder", "tags": ["final_answer"]}))

    disconnect_state = {"calls": 0}

    async def fake_is_disconnected(self):
        disconnect_state["calls"] += 1
        # Disconnect after initial check and slow chunk gap
        return disconnect_state["calls"] >= 2

    cancel_tid = f"thr_only_cancel_{uuid.uuid4().hex[:8]}"
    with (
        patch("app.api.v1.agent.is_llm_configured", return_value=True),
        patch("app.api.v1.agent.graph", SlowCancelGraph()),
        patch("app.services.agent_chat_service.get_active_llm_info", return_value=("mock_stream_provider", "mock-stream-model")),
        patch("starlette.requests.Request.is_disconnected", fake_is_disconnected),
    ):
        c_res = client.post(
            "/api/v1/agent/chat/stream",
            headers=user_headers,
            json={"query": "Hội thoại bị dừng giữa chừng", "thread_id": cancel_tid},
        )
    assert c_res.status_code == 200

    # Allow worker thread brief moment to finish finally/record_log
    deadline = time.time() + 2.0
    cancel_log = None
    while time.time() < deadline:
        db_session.expire_all()
        cancel_log = (
            db_session.query(AIAgentLog)
            .filter(AIAgentLog.thread_id == cancel_tid, AIAgentLog.status == AIExecutionStatus.CANCELLED.value)
            .first()
        )
        if cancel_log is not None:
            break
        time.sleep(0.05)

    assert cancel_log is not None, "Expected AIAgentLog with status=CANCELLED on client abort"

    # Cancelled turn MUST NOT be saved into conversation history
    hist_res = client.get("/api/v1/agent/threads", headers=user_headers)
    assert hist_res.status_code == 200
    assert not any(t["thread_id"] == cancel_tid for t in hist_res.json()["threads"])

    # Admin metrics & logs MUST expose TTFT P50/P95 and filter status=CANCELLED cleanly
    metrics_res = client.get("/api/v1/admin/ai/metrics?days=7", headers=admin_headers)
    assert metrics_res.status_code == 200, metrics_res.text
    summary = metrics_res.json()["summary"]
    assert summary["cancelled_calls"] >= 1
    assert summary["ttft_p50_ms"] is not None and summary["ttft_p50_ms"] >= 1
    assert summary["ttft_p95_ms"] is not None and summary["ttft_p95_ms"] >= summary["ttft_p50_ms"]

    logs_res = client.get(
        f"/api/v1/admin/ai/logs?status=CANCELLED&search={cancel_tid}",
        headers=admin_headers,
    )
    assert logs_res.status_code == 200, logs_res.text
    assert logs_res.json()["total_items"] >= 1
    assert logs_res.json()["items"][0]["status"] == "CANCELLED"
