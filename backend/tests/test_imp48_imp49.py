import io
import os
import pathlib
import uuid
from unittest.mock import MagicMock, patch

from alembic import command
from alembic.config import Config
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from sqlalchemy import create_engine, inspect

from agent.agents.job_search_agent import job_search_node
from agent.agents.responder import STATIC_FALLBACK, responder
from agent.graph import conn as graph_checkpointer_conn
from agent.memory import DEFAULT_MEMORY_DB_PATH, long_term_store
from app.core.config import Settings, settings
from app.core.database import engine
from app.integrations.search.tavily_job_provider import TavilyJobProvider
from app.models.job import Job
from app.models.profile import CandidateProfile
from app.schemas.job import JobSearchRequest
from app.services.cv_service import CVService

BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _register_and_login(client, email: str, password: str = "StrongPass123!"):
    reg = client.post("/api/v1/auth/register", json={"email": email, "password": password})
    assert reg.status_code == 201, reg.text
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return uuid.UUID(reg.json()["id"]), {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_config_anchoring_env_example_and_requirements_hygiene():
    """IMP-48: Paths resolve inside backend/, obsolete JSearch/libs removed, dependencies pinned."""
    custom = Settings(
        _env_file=None,
        DATABASE_URL="sqlite:///./jobagent.db",
        STORAGE_DIR="storage",
        LLM_MODEL="  gemini-2.5-flash  ",
        TESTING="1",
    )
    expected_db = f"sqlite:///{(BACKEND_ROOT / 'jobagent.db').as_posix()}"
    assert custom.DATABASE_URL == expected_db
    assert pathlib.Path(custom.STORAGE_DIR).resolve() == (BACKEND_ROOT / "storage").resolve()
    assert custom.LLM_MODEL == "gemini-2.5-flash"
    assert not hasattr(custom, "JOB_PROVIDER_API_KEY")
    assert not hasattr(custom, "JOB_PROVIDER_BASE_URL")

    env_example = (BACKEND_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "TESTING=0" in env_example
    assert "ACCESS_TOKEN_EXPIRE_MINUTES=120" in env_example
    assert "JOB_PROVIDER_" not in env_example
    assert "9router" in env_example

    reqs = (BACKEND_ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "passlib" not in reqs
    assert "langchain-google-vertexai" not in reqs
    for pkg in ("python-dotenv", "psycopg[binary]", "pytest-cov", "ruff", "mypy"):
        assert pkg in reqs
    for line in reqs.splitlines():
        if line.startswith(("langchain", "langgraph")):
            assert "<" in line and ">=" in line, f"Unpinned range in requirements.txt: {line}"

    taxonomy_text = (BACKEND_ROOT / "app" / "services" / "taxonomy_service.py").read_text(encoding="utf-8")
    assert "ALTER TABLE" not in taxonomy_text
    assert "__table__.create" not in taxonomy_text


def test_alembic_baseline_upgrade_and_downgrade(tmp_path):
    """IMP-48/IMP-49/IMP-35: Alembic upgrades all 15 tables (including salary + admin foundation) and downgrades cleanly."""
    db_file = tmp_path / "alembic_smoke.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "head")

    eng = create_engine(db_url)
    try:
        insp = inspect(eng)
        tables = set(insp.get_table_names())
        expected_tables = {
            "users",
            "cvs",
            "candidate_profiles",
            "jobs",
            "saved_jobs",
            "notifications",
            "taxonomy_skills",
            "taxonomy_aliases",
            "taxonomy_roles",
            "conversation_threads",
            "conversation_messages",
            "refresh_tokens",
            "audit_logs",
            "system_logs",
            "system_configs",
            "ai_agent_logs",
        }
        assert expected_tables.issubset(tables)
        job_cols = {c["name"] for c in insp.get_columns("jobs")}
        assert {
            "role_id",
            "canonical_skills",
            "retrieved_at",
            "salary_min",
            "salary_max",
            "salary_currency",
            "status",
            "expires_at",
            "canonical_hash",
            "duplicate_of_id",
        }.issubset(job_cols)
        cv_cols = {c["name"] for c in insp.get_columns("cvs")}
        assert {
            "error_code",
            "error_message",
            "retry_count",
            "processing_duration_ms",
        }.issubset(cv_cols)
        ai_log_cols = {c["name"] for c in insp.get_columns("ai_agent_logs")}
        assert {
            "route_type",
            "llm_provider",
            "llm_model",
            "input_tokens",
            "output_tokens",
            "total_tokens",
            "latency_ms",
            "ttft_ms",
            "hitl_decision",
            "feedback_rating",
            "tool_calls",
        }.issubset(ai_log_cols)
        user_cols = {c["name"] for c in insp.get_columns("users")}
        assert "role" in user_cols
    finally:
        eng.dispose()

    command.downgrade(cfg, "base")
    eng_after = create_engine(db_url)
    try:
        remaining = set(inspect(eng_after).get_table_names()) - {"alembic_version"}
        assert remaining == set()
    finally:
        eng_after.dispose()


def test_pytest_complete_workspace_isolation():
    """IMP-49: Test DB, SqliteSaver, PersistentLongTermStore, and STORAGE_DIR never touch real backend files."""
    real_db = (BACKEND_ROOT / "jobagent.db").resolve()
    real_chat = (BACKEND_ROOT / "chat_history.sqlite").resolve()
    real_storage = (BACKEND_ROOT / "storage").resolve()

    assert pathlib.Path(engine.url.database).resolve() != real_db
    assert pathlib.Path(settings.STORAGE_DIR).resolve() != real_storage
    assert pathlib.Path(DEFAULT_MEMORY_DB_PATH).resolve() != real_chat
    assert pathlib.Path(long_term_store.db_path).resolve() != real_chat

    attached = graph_checkpointer_conn.execute("PRAGMA database_list").fetchall()
    db_files = [pathlib.Path(row[2]).resolve() for row in attached if row[2]]
    assert db_files and all(f != real_chat for f in db_files)


def test_cv_detail_isolation_oversized_upload_and_extract_when_no_profile(client, db_session):
    """IMP-49: Covers GET /cvs/{id}, >MAX_UPLOAD_SIZE_MB rejection, and extract-to-profile without prior profile."""
    from fastapi import UploadFile

    uid_a, headers_a = _register_and_login(client, f"cv_a_{uuid.uuid4().hex[:8]}@example.com")
    _, headers_b = _register_and_login(client, f"cv_b_{uuid.uuid4().hex[:8]}@example.com")

    pdf_bytes = b"%PDF-1.4\n1 0 obj <<>> endobj\nPython FastAPI Developer with 2 years PostgreSQL.\n%%EOF"
    up = client.post(
        "/api/v1/cvs",
        headers=headers_a,
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
        data={"update_profile": "false"},
    )
    assert up.status_code == 202, up.text
    cv_id = up.json()["id"]

    # GET /cvs/{id} owner 200, cross-tenant 404, unauthenticated 401
    assert client.get(f"/api/v1/cvs/{cv_id}", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/cvs/{cv_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/cvs/{cv_id}").status_code == 401

    # Remove CandidateProfile to verify trigger_profile_extraction_from_cv creates one cleanly
    db_session.query(CandidateProfile).filter(CandidateProfile.user_id == uid_a).delete()
    db_session.commit()

    extracted = client.post(f"/api/v1/cvs/{cv_id}/extract-to-profile", headers=headers_a)
    assert extracted.status_code == 200, extracted.text
    assert extracted.json()["user_id"] == str(uid_a)

    # Oversized upload fails with 400 BadRequestError and leaves no file in storage
    oversized = UploadFile(filename="big.pdf", file=io.BytesIO(b"%PDF-1.4\n" + b"x" * (11 * 1024 * 1024)))
    storage_before = set(os.listdir(pathlib.Path(settings.STORAGE_DIR) / str(uid_a)))
    try:
        CVService.upload_and_process_cv(db_session, uid_a, oversized, update_profile=False)
        assert False, "Expected BadRequestError for oversized upload"
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 400
    storage_after = set(os.listdir(pathlib.Path(settings.STORAGE_DIR) / str(uid_a)))
    assert storage_after == storage_before


def test_random_jobs_bounds_and_tavily_error_safety(client, db_session):
    """IMP-49: Covers GET /jobs/random/{num_job} HTTP bounds and Tavily search error fallback."""
    db_session.add(
        Job(
            source="TestSeed",
            title="Python Backend Engineer",
            company="Acme",
            location="Hanoi",
            required_skills=["Python"],
            preferred_skills=[],
        )
    )
    db_session.commit()

    assert client.get("/api/v1/jobs/random/0").status_code == 422
    assert client.get("/api/v1/jobs/random/51").status_code == 422
    ok = client.get("/api/v1/jobs/random/3")
    assert ok.status_code == 200
    assert 1 <= len(ok.json()) <= 3

    fake_client = MagicMock()
    fake_client.search.side_effect = RuntimeError("Network timeout")
    provider = TavilyJobProvider(api_key="tvly-fake-key", tavily_client=fake_client)
    assert provider.search_raw_jobs(JobSearchRequest(query="Python Engineer")) == []


def test_responder_and_job_search_node_flows():
    """IMP-49: Covers responder direct LLM / synthesis / error fallback and job_search_node search_ctx update."""
    # 1. Direct responder call (no worker outputs)
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = AIMessage(content="Xin chào! Tôi có thể giúp bạn tìm việc.")
    with patch("agent.agents.responder.responder_llm", mock_llm):
        out_direct = responder({"messages": [HumanMessage(content="Hi")], "session_summary": "Prior context"})
    assert out_direct["final_answer"] == "Xin chào! Tôi có thể giúp bạn tìm việc."
    assert out_direct["messages"][-1].name == "responder"

    # 2. Multi-worker synthesis
    mock_llm.invoke.return_value = AIMessage(content="Tổng hợp kết quả tìm việc và phân tích.")
    with patch("agent.agents.responder.responder_llm", mock_llm):
        out_synth = responder(
            {
                "messages": [
                    HumanMessage(content="Tìm việc rồi đánh giá"),
                    AIMessage(content="Tìm thấy 2 job", name="job_search"),
                    AIMessage(content="Match 80%", name="analysis"),
                ]
            }
        )
    assert out_synth["final_answer"] == "Tổng hợp kết quả tìm việc và phân tích."

    # 3. Error fallback without leaking traceback text
    with patch("agent.agents.responder.responder_llm", None):
        out_err = responder({"messages": [HumanMessage(content="Tìm việc")], "error": "Sensitive SQL traceback"})
    assert "Sensitive SQL traceback" not in out_err["final_answer"]
    assert out_err["final_answer"]

    # 4. Responder LLM failure returns static fallback
    failing_llm = MagicMock()
    failing_llm.invoke.side_effect = RuntimeError("LLM down")
    with patch("agent.agents.responder.responder_llm", failing_llm):
        out_fail = responder({"messages": [HumanMessage(content="Hello")]})
    assert out_fail["final_answer"] == STATIC_FALLBACK

    # 5. job_search_node updates search_ctx from ToolMessage
    jid = str(uuid.uuid4())
    fake_agent = MagicMock()
    fake_agent.invoke.return_value = {
        "messages": [
            HumanMessage(content="Tìm việc Python"),
            AIMessage(
                content="",
                tool_calls=[{"id": "tc_1", "name": "search_jobs_in_db", "args": {"target_role": "Python"}}],
            ),
            ToolMessage(
                content=f'{{"items": [{{"id": "{jid}", "title": "Python Dev", "company": "Beta"}}]}}',
                tool_call_id="tc_1",
                name="search_jobs_in_db",
            ),
            AIMessage(content="Đã tìm thấy 1 việc làm Python Dev.", name="job_search"),
        ]
    }
    with patch("agent.agents.job_search_agent.job_search_agent", fake_agent):
        cmd = job_search_node(
            {"messages": [HumanMessage(content="Tìm việc Python")], "user_id": str(uuid.uuid4()), "hops": 0},
            config={"configurable": {"thread_id": "t1"}},
        )
    assert cmd.goto == "responder"
    assert cmd.update["search_ctx"]["result_job_ids"] == [jid]
