import io
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

from docx import Document
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent.agents.clarify_agent import clarify_node
from agent.agents.job_search_agent import extract_search_ctx
from agent.agents.responder import responder
from agent.agents.supervisor import Route, supervisor
from agent.graph import graph
from agent.memory import (
    PersistentLongTermStore,
    build_long_term_memory_block,
    filter_dialogue_messages,
)
from agent.tools.search_job import JobSearchRequest
from app.core.database import engine
from app.integrations.document.docx_parser import DocxParser
from app.integrations.search.tavily_job_provider import TavilyJobProvider
from app.models.job import Job
from app.models.notification import Notification
from app.models.profile import CandidateProfile
from app.schemas.analysis import ProjectEvidenceItem, StructuredMatchInsight
from app.schemas.profile import CandidateProfileUpdate, SkillItem
from app.services.analysis_service import AnalysisService
from app.services.cv_service import CVService
from app.services.job_service import JobService
from app.services.profile_service import ProfileService


def _register_and_login(client, prefix: str = "imp4546"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Nguyen Van Test"},
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/v1/auth/me", headers=headers).json()
    return headers, uuid.UUID(me["id"])


# ---------------------------------------------------------------------------
# IMP-45 Tests
# ---------------------------------------------------------------------------

def test_imp45_responder_passthrough_appends_to_messages():
    """PASSTHROUGH in responder must append AIMessage(name='responder') so STM preserves the reply."""
    state = {
        "messages": [
            HumanMessage(content="Tìm việc Python"),
            AIMessage(content="Tìm thấy 3 việc làm Python phù hợp.", name="job_search"),
        ],
        "error": None,
        "user_id": "u1",
    }
    out = responder(state)
    assert out["final_answer"] == "Tìm thấy 3 việc làm Python phù hợp."
    assert len(out["messages"]) == 1
    assert out["messages"][0].name == "responder"

    merged = state["messages"] + out["messages"]
    dialogue = filter_dialogue_messages(merged)
    assert len(dialogue) == 2
    assert dialogue[-1].content == "Tìm thấy 3 việc làm Python phù hợp."


def test_imp45_mock_provider_startup_does_not_crash():
    """Importing app.main with LLM_PROVIDER=mock (model=None) must succeed without AttributeError."""
    backend_dir = str(Path(__file__).resolve().parent.parent)
    env = dict(os.environ)
    env["TESTING"] = "1"
    env["LLM_PROVIDER"] = "mock"
    env["PYTHONPATH"] = backend_dir
    proc = subprocess.run(
        [sys.executable, "-c", "import app.main; print('MOCK_IMPORT_OK')"],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    assert "MOCK_IMPORT_OK" in proc.stdout


def test_imp45_supervisor_multi_intent_does_not_short_circuit():
    """When is_multi_intent=True, supervisor must invoke supervisor_llm for the next agent step."""
    mock_sup = MagicMock()
    mock_sup.invoke.return_value = Route(
        next="analysis",
        reason="Proceed to fit analysis after job search",
        is_multi_intent=False,
    )
    state = {
        "messages": [
            HumanMessage(content="Tìm việc Python rồi đánh giá job 1"),
            AIMessage(content="Đã tìm thấy 3 công việc.", name="job_search"),
        ],
        "hops": 1,
        "is_multi_intent": True,
        "user_id": None,
    }
    with patch("agent.agents.supervisor.supervisor_llm", mock_sup):
        cmd = supervisor(state)
    assert mock_sup.invoke.call_count == 1
    assert cmd.goto == "analysis"


def test_imp45_delete_thread_does_not_leave_zombie_checkpoint(client):
    """DELETE /agent/threads/{tid} must NOT re-create a zombie SqliteSaver checkpoint."""
    headers, _ = _register_and_login(client, "zombie")
    tid = f"th_zombie_{uuid.uuid4().hex[:8]}"
    res = client.post(
        "/api/v1/agent/chat",
        json={"query": "/match 1", "thread_id": tid},
        headers=headers,
    )
    assert res.status_code == 200
    assert graph.get_state({"configurable": {"thread_id": tid}}).values

    del_res = client.delete(f"/api/v1/agent/threads/{tid}", headers=headers)
    assert del_res.status_code == 200
    assert not getattr(graph.get_state({"configurable": {"thread_id": tid}}), "values", None)


def test_imp45_clarify_node_vietnamese_and_state_reset():
    """clarify_node uses Vietnamese prompts and resets stale artifacts + hops on resume."""
    captured = {}

    def fake_interrupt(payload):
        captured.update(payload)
        return "/search Golang"

    state = {
        "messages": [HumanMessage(content="Tìm việc")],
        "missing_fields": ["địa điểm", "cấp bậc"],
        "hops": 4,
        "fit_analysis": {"score": 88},
        "error": "old error",
    }
    with patch("agent.agents.clarify_agent.interrupt", side_effect=fake_interrupt):
        cmd = clarify_node(state, {})

    assert "địa điểm, cấp bậc" in captured["message"]
    assert cmd.goto == "supervisor"
    assert cmd.update["hops"] == 0
    assert cmd.update["fit_analysis"] is None
    assert cmd.update["error"] is None
    assert cmd.update["user_query"] == "/search Golang"


def test_imp45_extract_search_ctx_matches_tool_call_id_over_get_job_by_id():
    """extract_search_ctx must ignore subsequent get_job_by_id tool calls and keep search result_job_ids."""
    j1 = str(uuid.uuid4())
    msgs = [
        HumanMessage(content="Tìm việc Python và xem job 1"),
        AIMessage(
            content="",
            tool_calls=[
                {"id": "call_search", "name": "search_jobs_in_db", "args": {"target_role": "Python", "user_id": "secret-uid"}},
                {"id": "call_detail", "name": "get_job_by_id", "args": {"job_id": j1}},
            ],
        ),
        ToolMessage(
            content=json.dumps({"items": [{"id": j1, "title": "Python Dev"}]}),
            name="search_jobs_in_db",
            tool_call_id="call_search",
        ),
        ToolMessage(
            content=json.dumps({"id": j1, "title": "Python Dev", "description": "Full details"}),
            name="get_job_by_id",
            tool_call_id="call_detail",
        ),
    ]
    ctx = extract_search_ctx(msgs)
    assert ctx is not None
    assert ctx["result_job_ids"] == [j1]
    assert "user_id" not in ctx["criteria"]


# ---------------------------------------------------------------------------
# IMP-46 Tests
# ---------------------------------------------------------------------------

def test_imp46_cv_upload_security_notification_and_extract_missing_profile(client, db_session):
    """Verify CV magic-byte validation, path traversal stripping, upload notification, and extract-to-profile when no profile exists."""
    headers, uid = _register_and_login(client, "cv46")

    # 1. Invalid PDF magic bytes rejected cleanly with 400
    bad_pdf = client.post(
        "/api/v1/cvs",
        files={"file": ("fake.pdf", io.BytesIO(b"not a real pdf header"), "application/pdf")},
        data={"update_profile": "false"},
        headers=headers,
    )
    assert bad_pdf.status_code == 400

    # 2. Path traversal stripped to safe filename and notification created (no NameError)
    good_pdf = client.post(
        "/api/v1/cvs",
        files={"file": ("../../evil_resume.pdf", io.BytesIO(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj"), "application/pdf")},
        data={"update_profile": "false"},
        headers=headers,
    )
    assert good_pdf.status_code == 202
    cv_data = good_pdf.json()
    assert cv_data["file_name"] == "evil_resume.pdf"

    notifs = db_session.query(Notification).filter_by(user_id=uid, title="Tải lên CV thành công").all()
    assert len(notifs) == 1
    assert "evil_resume.pdf" in notifs[0].content

    # 3. Delete CandidateProfile then run trigger_profile_extraction_from_cv -> creates profile cleanly with zero fabricated skills
    db_session.query(CandidateProfile).filter_by(user_id=uid).delete()
    db_session.commit()

    profile = CVService.trigger_profile_extraction_from_cv(db_session, uuid.UUID(cv_data["id"]), uid)
    assert profile is not None
    assert profile.user_id == uid


def test_imp46_docx_parser_extracts_table_text(tmp_path):
    """DocxParser must extract text inside Word tables in addition to paragraphs."""
    docx_file = tmp_path / "resume_with_tables.docx"
    doc = Document()
    doc.add_paragraph("Tran Thi Resume")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Skill"
    table.cell(0, 1).text = "Experience"
    table.cell(1, 0).text = "FastAPI & Kubernetes"
    table.cell(1, 1).text = "3 years at FinTech"
    doc.save(str(docx_file))

    parsed = DocxParser().parse(str(docx_file))
    assert "Tran Thi Resume" in parsed
    assert "FastAPI & Kubernetes" in parsed
    assert "3 years at FinTech" in parsed


def test_imp46_notifications_seeded_on_register_and_do_not_reseed_after_delete(client):
    """Deleting all notifications must keep total_items=0 (never re-seed on GET /notifications)."""
    headers, _ = _register_and_login(client, "notif46")

    list_res = client.get("/api/v1/notifications", headers=headers)
    assert list_res.status_code == 200
    items = list_res.json()["items"]
    assert len(items) == 3

    for item in items:
        del_res = client.delete(f"/api/v1/notifications/{item['id']}", headers=headers)
        assert del_res.status_code == 200

    after_list = client.get("/api/v1/notifications", headers=headers)
    assert after_list.status_code == 200
    assert after_list.json()["total_items"] == 0
    assert after_list.json()["unread_count"] == 0

    after_unread = client.get("/api/v1/notifications/unread-count", headers=headers)
    assert after_unread.status_code == 200
    assert after_unread.json()["unread_count"] == 0


def test_imp46_zero_fabrication_cv_draft_compare_dedup_and_grounded_match(client, db_session):
    """Verify generate_cv_draft never injects unowned JD skills or fake defaults, and compare deduplicates IDs."""
    headers, uid = _register_and_login(client, "zerofab")
    client.put(
        "/api/v1/candidate-profile",
        json={
            "summary": "Backend intern",
            "target_roles": ["Python Intern"],
            "skills": [{"name": "Python", "category": "technical", "level": "beginner"}],
            "experiences": [
                {"company": "RealCorp", "position": "Backend Intern", "start_date": "2025", "end_date": "Present", "description": "Built APIs"}
            ],
            "certifications": [{"name": "AWS Cloud Practitioner", "issuer": "Amazon Web Services"}],
        },
        headers=headers,
    )
    job = Job(
        source="TestSeed",
        external_id=f"jf_{uuid.uuid4().hex[:6]}",
        title="Senior Rust & Kafka Architect",
        company="ZeroFabTech",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=False,
        description="Requires Rust and Kafka.",
        required_skills=["Rust", "Kafka"],
        preferred_skills=[],
        experience_requirements={"level": "senior"},
    )
    db_session.add(job)
    db_session.commit()

    # 1. generate_cv_draft must NOT inject unowned Rust/Kafka or fake Đại học Bách Khoa
    draft = AnalysisService.generate_cv_draft(db_session, uid, target_job_id=job.id)
    assert "Rust" not in draft.structured_data["skills"]
    assert "Kafka" not in draft.structured_data["skills"]
    assert "Đại học Bách Khoa" not in draft.markdown_content
    assert "RealCorp" in draft.markdown_content
    assert "Backend Intern" in draft.markdown_content
    assert "Amazon Web Services" in draft.markdown_content

    # 2. compare_multiple_jobs with duplicate IDs must raise 400
    from app.core.exceptions import AppError
    try:
        AnalysisService.compare_multiple_jobs(db_session, uid, [job.id, job.id])
        assert False, "Expected AppError for duplicate job_ids"
    except AppError as exc:
        assert exc.status_code == 400

    # 3. analyze_match Tier-2 must discard hallucinated evidence source names
    class FakeRunner:
        def invoke(self, _msgs):
            return StructuredMatchInsight(
                strengths=["Grounded strength"],
                skill_gaps=[],
                advice="Apply",
                evidence_mappings=[
                    ProjectEvidenceItem(
                        source_type="project",
                        source_name="Hallucinated Unicorn Project",
                        matched_skills=["Python"],
                        jd_requirement="Python",
                        alignment_explanation="Fake",
                    )
                ],
                interview_talking_points=[],
            )

    class FakeLLM:
        def with_structured_output(self, _schema):
            return FakeRunner()

    match_res = AnalysisService.analyze_match(db_session, uid, job.id, llm_provider=FakeLLM())
    assert all(ev.source_name != "Hallucinated Unicorn Project" for ev in match_res.evidence_mappings)


def test_imp46_job_service_tavily_safety_ltm_invalidation_and_fk_pragma(client, db_session, tmp_path):
    """Verify JobService JSONB experience filter, batch dedup, Tavily exception guard, LTM invalidation, and SQLite FK pragma."""
    headers, uid = _register_and_login(client, "job46")

    # 1. PRAGMA foreign_keys enabled on SQLite engine
    with engine.connect() as conn:
        fk_val = conn.exec_driver_sql("PRAGMA foreign_keys").scalar()
        assert fk_val == 1

    # 2. Tavily exception safety
    bad_client = MagicMock()
    bad_client.search.side_effect = RuntimeError("Tavily API timeout")
    provider = TavilyJobProvider(api_key="tvly-test", tavily_client=bad_client)
    assert provider.search_raw_jobs(JobSearchRequest(query="Python")) == []

    # 3. JobService deduplicates same URL within batch & supports experience_level cast
    dup_url = f"https://example.com/jobs/dup-{uuid.uuid4().hex[:6]}"
    jobs_saved = JobService.upsert_web_jobs(
        db_session,
        [
            {
                "external_id": f"e1_{uuid.uuid4().hex[:4]}",
                "title": "Junior Python Role",
                "url": dup_url,
                "experience_requirements": {"level": "junior"},
            },
            {
                "external_id": f"e2_{uuid.uuid4().hex[:4]}",
                "title": "Junior Python Role Duplicate",
                "url": dup_url,
                "experience_requirements": {"level": "junior"},
            },
        ],
    )
    assert len(jobs_saved) == 1

    search_res = JobService.search_jobs(
        db_session,
        uid,
        JobSearchRequest(experience_level="junior", search_mode="db"),
    )
    assert search_res.total_items >= 1

    # 4. ProfileService & JobService invalidate LTM cache immediately
    store = PersistentLongTermStore(db_path=str(tmp_path / "ltm_inv.sqlite"))
    block_1 = build_long_term_memory_block(str(uid), store=store)
    ProfileService.update_profile(
        db_session,
        uid,
        CandidateProfileUpdate(skills=[SkillItem(name="Rust")]),
    )
    with patch("app.core.database.SessionLocal", return_value=db_session), \
         patch.object(db_session, "close", lambda: None):
        block_2 = build_long_term_memory_block(str(uid), store=store)
    assert "Rust" in block_2 and block_2 != block_1
