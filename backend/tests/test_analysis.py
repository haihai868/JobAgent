import uuid
import pytest
from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.user import User
from app.services.job_service import JobService
from app.services.analysis_service import AnalysisService
from app.schemas.analysis import (
    ProjectEvidenceItem,
    StructuredMatchInsight,
    StructuredGapBridgeItem,
    StructuredSkillGapInsight,
    StructuredComparisonInsight,
    StructuredCVDraft,
    StructuredCVExperienceRewrite,
    StructuredCVProjectRewrite,
)
from app.services.ats_cv_engine import validate_ats_compliance
from agent.tools.analysis_tools import (
    analyze_candidate_job_match,
    analyze_job_skill_gap,
    compare_jobs_for_candidate,
    generate_cv_draft_tool,
)
from agent.agents.supervisor import supervisor
from langchain_core.messages import HumanMessage


def _setup_candidate_and_jobs(client):
    """Helper to register user, set up profile, and ensure sample jobs are seeded."""
    email = f"analyst_{uuid.uuid4().hex[:6]}@example.com"
    client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "Password123!",
        "full_name": "Nguyen Van A"
    })
    login_res = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "Password123!"
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Set profile
    client.put("/api/v1/candidate-profile", json={
        "summary": "Junior Python Developer with experience in FastAPI and Docker",
        "target_roles": ["Junior Python Developer", "Backend Engineer"],
        "skills": [
            {"name": "Python", "category": "technical", "level": "intermediate"},
            {"name": "FastAPI", "category": "technical", "level": "intermediate"},
            {"name": "Docker", "category": "technical", "level": "junior"},
        ],
        "experiences": [
            {
                "company": "Tech Corp",
                "role": "Backend Intern",
                "start_date": "2023-01",
                "end_date": "2023-06",
                "description": "Developed REST APIs with FastAPI and PostgreSQL"
            }
        ]
    }, headers=headers)

    # Search to seed initial jobs
    search_res = client.post("/api/v1/jobs/search", json={"page": 1, "page_size": 10}, headers=headers)
    jobs = search_res.json()["items"]
    assert len(jobs) >= 2

    return headers, jobs


def test_ag12_match_analysis_endpoint(client, db_session):
    headers, jobs = _setup_candidate_and_jobs(client)
    python_jobs = [j for j in jobs if "Python" in j["title"] and "FastAPI" in (j.get("required_skills") or [])]
    if python_jobs:
        target_job_id = python_jobs[0]["id"]
    else:
        from app.services.taxonomy_service import TaxonomyService

        TaxonomyService.ensure_initialized(db_session)
        role_id, canon_skills = TaxonomyService.compute_job_taxonomy_fields(
            db=db_session,
            title="Junior Python/FastAPI Developer",
            required_skills=["Python", "FastAPI", "PostgreSQL"],
            preferred_skills=["Docker", "Git", "Redis"],
        )
        seeded_job = Job(
            source="TestSeed",
            external_id=f"ag12_{uuid.uuid4().hex[:6]}",
            title="Junior Python/FastAPI Developer",
            company="SmartTech Vietnam",
            location="Hanoi",
            employment_type="Full-time",
            is_remote=False,
            description="Junior Python Developer working with FastAPI, PostgreSQL, Docker.",
            required_skills=["Python", "FastAPI", "PostgreSQL"],
            preferred_skills=["Docker", "Git", "Redis"],
            canonical_skills=canon_skills,
            role_id=role_id,
        )
        db_session.add(seeded_job)
        db_session.commit()
        target_job_id = str(seeded_job.id)

    res = client.post("/api/v1/analysis/match", json={"job_id": target_job_id}, headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["job_id"] == target_job_id
    assert data["score"] >= 60  # Should be high match due to Python + FastAPI + Docker
    assert "fit_level" in data
    assert any("Python" in s for s in data["matched_skills"])
    assert len(data["strengths"]) > 0
    assert len(data["advice"]) > 0


def test_ag13_skill_gap_analysis_endpoint(client):
    headers, jobs = _setup_candidate_and_jobs(client)
    target_job = jobs[0]

    res = client.post("/api/v1/analysis/skill-gap", json={"job_id": target_job["id"]}, headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["job_id"] == target_job["id"]
    assert "overall_score" in data
    assert "readiness_timeline" in data
    assert isinstance(data["action_plan"], list)
    assert len(data["action_plan"]) >= 2


def test_ag14_compare_multiple_jobs_endpoint(client):
    headers, jobs = _setup_candidate_and_jobs(client)
    job_ids = [jobs[0]["id"], jobs[1]["id"]]

    res = client.post("/api/v1/analysis/compare", json={"job_ids": job_ids}, headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["total_jobs"] == 2
    assert "best_choice" in data
    assert len(data["ranking"]) == 2
    assert data["ranking"][0]["rank"] == 1
    assert data["ranking"][0]["score"] >= data["ranking"][1]["score"]
    assert len(data["summary_advice"]) > 0


def test_ag12_13_14_tools_execution(client):
    headers, jobs = _setup_candidate_and_jobs(client)
    user_info = client.get("/api/v1/auth/me", headers=headers).json()
    uid = user_info["id"]
    jid1 = jobs[0]["id"]
    jid2 = jobs[1]["id"]

    # AG-12 Tool
    match_tool_res = analyze_candidate_job_match.invoke({"user_id": uid, "job_id": jid1})
    assert "score" in match_tool_res
    assert match_tool_res["score"] > 0

    # AG-13 Tool
    gap_tool_res = analyze_job_skill_gap.invoke({"user_id": uid, "job_id": jid1})
    assert "overall_score" in gap_tool_res
    assert "readiness_timeline" in gap_tool_res

    # AG-14 Tool
    cmp_tool_res = compare_jobs_for_candidate.invoke({"user_id": uid, "job_ids": [jid1, jid2]})
    assert "best_choice" in cmp_tool_res
    assert cmp_tool_res["total_jobs"] == 2


def test_ag17_cv_draft_endpoint_profile_and_tailored(client):
    headers, jobs = _setup_candidate_and_jobs(client)
    target_job = jobs[0]

    # Generate tailored CV for job
    res = client.post("/api/v1/analysis/generate-cv", json={"target_job_id": target_job["id"]}, headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "markdown_content" in data
    assert len(data["markdown_content"]) > 100
    assert "TÓM TẮT CHUYÊN MÔN" in data["markdown_content"] or "SUMMARY" in data["markdown_content"]
    assert "KỸ NĂNG" in data["markdown_content"] or "SKILLS" in data["markdown_content"]
    assert data["target_job_title"] == target_job["title"]
    assert len(data["highlights"]) > 0


def test_ag17_cv_draft_endpoint_natural_language(client):
    headers, jobs = _setup_candidate_and_jobs(client)

    nl_prompt = "Kỹ sư phần mềm Golang và Kubernetes có 3 năm kinh nghiệm phát triển microservices chịu tải cao tại công ty Fintech, thành thạo gRPC, PostgreSQL và Kafka."
    res = client.post("/api/v1/analysis/generate-cv", json={"natural_language_input": nl_prompt}, headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "markdown_content" in data
    assert any("ngôn ngữ tự nhiên" in h.lower() for h in data["highlights"])
    assert data["structured_data"]["has_natural_language_input"] is True


def test_ag17_cv_draft_tool_execution(client):
    headers, jobs = _setup_candidate_and_jobs(client)
    user_info = client.get("/api/v1/auth/me", headers=headers).json()
    uid = user_info["id"]

    res = generate_cv_draft_tool.invoke({
        "user_id": uid,
        "natural_language_input": "Chuyên viên React và TypeScript",
        "target_job_id": None
    })
    assert "markdown_content" in res
    assert "title" in res
    assert len(res["markdown_content"]) > 50


def test_ag18_slash_commands_routing(client):
    headers, jobs = _setup_candidate_and_jobs(client)
    thread_id = f"slash_route_{uuid.uuid4().hex[:8]}"

    # 1. /help
    r_help = client.post("/api/v1/agent/chat", json={"query": "/help", "thread_id": thread_id}, headers=headers)
    assert r_help.status_code == 200
    assert "/search" in r_help.json()["final_answer"]

    # 2. /profile
    r_profile = client.post("/api/v1/agent/chat", json={"query": "/profile", "thread_id": thread_id}, headers=headers)
    assert r_profile.status_code == 200
    assert "Hồ sơ ứng viên" in r_profile.json()["final_answer"]

    # 3. /saved (empty before saving)
    r_saved = client.post("/api/v1/agent/chat", json={"query": "/saved", "thread_id": thread_id}, headers=headers)
    assert r_saved.status_code == 200
    assert r_saved.json()["final_answer"]

    # 4. /search Python Hanoi -> populates search_ctx for subsequent /match, /gap, /compare
    r_search = client.post("/api/v1/agent/chat", json={"query": "/search Python", "thread_id": thread_id}, headers=headers)
    assert r_search.status_code == 200
    assert len(r_search.json()["referenced_job_ids"]) >= 1

    # 5. /match 1
    r_match = client.post("/api/v1/agent/chat", json={"query": "/match 1", "thread_id": thread_id}, headers=headers)
    assert r_match.status_code == 200
    assert r_match.json()["fit_analysis"] is not None

    # 6. /gap 1
    r_gap = client.post("/api/v1/agent/chat", json={"query": "/gap 1", "thread_id": thread_id}, headers=headers)
    assert r_gap.status_code == 200
    assert r_gap.json()["skill_gap_analysis"] is not None

    # 7. /compare 1, 2
    if len(r_search.json()["referenced_job_ids"]) >= 2:
        r_cmp = client.post("/api/v1/agent/chat", json={"query": "/compare 1, 2", "thread_id": thread_id}, headers=headers)
        assert r_cmp.status_code == 200
        assert r_cmp.json()["job_comparison"] is not None

    # 8. /cv 3 năm kinh nghiệm Python
    r_cv = client.post("/api/v1/agent/chat", json={"query": "/cv 3 năm kinh nghiệm Python", "thread_id": thread_id}, headers=headers)
    assert r_cv.status_code == 200
    assert r_cv.json()["cv_draft"] is not None

    # 9. /clear resets search_ctx
    r_clear = client.post("/api/v1/agent/chat", json={"query": "/clear", "thread_id": thread_id}, headers=headers)
    assert r_clear.status_code == 200
    assert r_clear.json()["referenced_job_ids"] == []

    # 10. Unknown command
    r_unknown = client.post("/api/v1/agent/chat", json={"query": "/unknown_cmd", "thread_id": thread_id}, headers=headers)
    assert r_unknown.status_code == 200
    assert "⚠️" in r_unknown.json()["final_answer"]


def test_agent_chat_and_resume_endpoints(client):
    headers, jobs = _setup_candidate_and_jobs(client)
    thread_id = f"test_th_{uuid.uuid4().hex[:8]}"

    # 1. Chat with /help
    res_help = client.post("/api/v1/agent/chat", json={"query": "/help", "thread_id": thread_id}, headers=headers)
    assert res_help.status_code == 200
    assert "/search" in res_help.json()["final_answer"]

    # 2. Chat with /match when search_ctx is empty -> returns fallback picker & seeds search_ctx
    res_match_pick = client.post("/api/v1/agent/chat", json={"query": "/match 1", "thread_id": thread_id}, headers=headers)
    assert res_match_pick.status_code == 200
    pick_body = res_match_pick.json()
    assert pick_body["fit_analysis"] is None
    assert pick_body["job_picker"] is not None
    assert pick_body["job_picker"]["picker_source"] == "random"
    assert len(pick_body["search_context_jobs"]) >= 2

    # Subsequent /match 1 on the same thread executes fit_analysis on the seeded job #1
    res_match = client.post("/api/v1/agent/chat", json={"query": "/match 1", "thread_id": thread_id}, headers=headers)
    assert res_match.status_code == 200
    assert res_match.json()["fit_analysis"] is not None
    assert res_match.json()["fit_analysis"]["score"] > 0

    # 3. Chat with /gap
    res_gap = client.post("/api/v1/agent/chat", json={"query": "/gap 1", "thread_id": thread_id}, headers=headers)
    assert res_gap.status_code == 200
    assert res_gap.json()["skill_gap_analysis"] is not None

    # 4. Chat with /compare
    res_cmp = client.post("/api/v1/agent/chat", json={"query": "/compare 1, 2", "thread_id": thread_id}, headers=headers)
    assert res_cmp.status_code == 200
    assert res_cmp.json()["job_comparison"] is not None

    # 5. Chat with /cv stays strictly independent from jobs
    res_cv = client.post("/api/v1/agent/chat", json={"query": "/cv Kỹ sư Python", "thread_id": thread_id}, headers=headers)
    assert res_cv.status_code == 200
    assert res_cv.json()["cv_draft"] is not None
    assert res_cv.json()["cv_draft"]["target_job_title"] is None

    # 6. Chat with mutation triggering pending_action
    res_save = client.post("/api/v1/agent/chat", json={"query": "Lưu job 1 giúp tôi", "thread_id": thread_id}, headers=headers)
    assert res_save.status_code == 200
    assert res_save.json()["pending_action"] is not None
    assert res_save.json()["pending_action"]["tool_name"] == "save_job"
    assert res_save.json()["pending_action"]["args"]["job_id"] == pick_body["search_context_jobs"][0]["id"]

    # 7. Resume action
    res_resume = client.post("/api/v1/agent/resume", json={"thread_id": thread_id, "resume_value": True}, headers=headers)
    assert res_resume.status_code == 200
    assert "final_answer" in res_resume.json()


def _create_user_with_rich_profile(client, db_session, extra_skills=None):
    email = f"imp14b_{uuid.uuid4().hex[:6]}@example.com"
    client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "Password123!",
        "full_name": "Tran Van Hybrid",
    })
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
    user_info = client.get("/api/v1/auth/me", headers=headers).json()

    skills = [
        {"name": "Python", "category": "technical", "level": "intermediate"},
        {"name": "FastAPI", "category": "technical", "level": "intermediate"},
        {"name": "PostgreSQL", "category": "technical", "level": "intermediate"},
        {"name": "Docker", "category": "technical", "level": "junior"},
    ]
    if extra_skills:
        skills.extend(extra_skills)

    client.put("/api/v1/candidate-profile", json={
        "summary": "Backend Developer experienced with Python, FastAPI and Docker",
        "target_roles": ["Backend Engineer", "Python Developer"],
        "skills": skills,
        "projects": [
            {
                "name": "Realtime Order API",
                "role": "Lead Backend",
                "technologies": ["FastAPI", "PostgreSQL", "Docker"],
                "description": "Designed high-throughput REST endpoints for order processing using FastAPI and PostgreSQL.",
            }
        ],
        "experiences": [
            {
                "company": "CloudFin",
                "role": "Backend Intern",
                "start_date": "2024-01",
                "end_date": "2024-08",
                "technologies": ["Python", "Docker"],
                "description": "Implemented backend microservices and containerized deployments.",
            }
        ],
    }, headers=headers)
    return headers, uuid.UUID(user_info["id"])


def test_imp14b_match_evidence_mapping_and_talking_points(client, db_session):
    headers, _ = _create_user_with_rich_profile(client, db_session)
    job = Job(
        source="TestSeed",
        external_id=f"imp14b_m_{uuid.uuid4().hex[:6]}",
        title="Backend Python Engineer",
        company="FinTechCore",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Build reliable REST services using Python, FastAPI, PostgreSQL and Docker.",
        required_skills=["Python", "FastAPI", "Docker"],
        preferred_skills=["PostgreSQL"],
    )
    db_session.add(job)
    db_session.commit()

    res = client.post("/api/v1/analysis/match", json={"job_id": str(job.id)}, headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["analysis_tier"] == "hybrid_deterministic"
    assert len(data["matched_skills"]) >= 3
    assert len(data["evidence_mappings"]) >= 1
    assert any("Realtime Order API" in ev["source_name"] for ev in data["evidence_mappings"])
    assert len(data["interview_talking_points"]) >= 2


def test_imp14b_skill_gap_deep_scan_and_bridge_learning_path(client, db_session):
    headers, _ = _create_user_with_rich_profile(client, db_session)
    job = Job(
        source="TestSeed",
        external_id=f"imp14b_g_{uuid.uuid4().hex[:6]}",
        title="Backend Systems Engineer",
        company="ScaleOps",
        location="Ho Chi Minh City",
        employment_type="Full-time",
        is_remote=False,
        description=(
            "Operate distributed services orchestrated by Kubernetes, backed by Redis caching, "
            "monitored via Prometheus, and integrated with TypeScript admin dashboards."
        ),
        required_skills=["Python", "Kubernetes"],
        preferred_skills=["Terraform"],
    )
    db_session.add(job)
    db_session.commit()

    res = client.post("/api/v1/analysis/skill-gap", json={"job_id": str(job.id)}, headers=headers)
    assert res.status_code == 200
    data = res.json()

    important_names = {g["skill"].lower() for g in data["important_gaps"]}
    assert "redis" in important_names
    assert "prometheus" in important_names
    assert "typescript" in important_names

    all_priority_gaps = data["critical_gaps"] + data["important_gaps"]
    assert len(all_priority_gaps) >= 4
    for gap in all_priority_gaps:
        assert gap["bridge_strategy"] and len(gap["bridge_strategy"]) > 10
        assert gap["project_upgrade_suggestion"] and len(gap["project_upgrade_suggestion"]) > 10
        assert isinstance(gap["existing_foundation"], list) and len(gap["existing_foundation"]) >= 1
        assert "[Công nghệ xu hướng]" not in gap["reason"]
        assert "(Hot Tech)" not in gap["importance"]

    k8s_gap = next(g for g in all_priority_gaps if g["skill"] == "Kubernetes")
    assert "Docker" in k8s_gap["existing_foundation"]
    assert data["capstone_project_idea"] and "Realtime Order API" in data["capstone_project_idea"]


def test_imp14b_compare_jobs_career_tradeoff_matrix(client, db_session):
    headers, _ = _create_user_with_rich_profile(client, db_session)
    job_immediate = Job(
        source="TestSeed",
        external_id=f"imp14b_c1_{uuid.uuid4().hex[:6]}",
        title="Backend Engineer",
        company="FastMatch Corp",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Develop Python and FastAPI APIs with PostgreSQL and Docker.",
        required_skills=["Python", "FastAPI", "Docker"],
        preferred_skills=[],
    )
    job_growth = Job(
        source="TestSeed",
        external_id=f"imp14b_c2_{uuid.uuid4().hex[:6]}",
        title="Platform AI Engineer",
        company="FutureScale Lab",
        location="Ho Chi Minh City",
        employment_type="Full-time",
        is_remote=False,
        description="Build distributed event pipelines with Kubernetes, Kafka, LangGraph and AWS.",
        required_skills=["Python", "Kubernetes", "Kafka"],
        preferred_skills=["LangGraph", "AWS"],
    )
    db_session.add_all([job_immediate, job_growth])
    db_session.commit()

    res = client.post(
        "/api/v1/analysis/compare",
        json={"job_ids": [str(job_immediate.id), str(job_growth.id)]},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()

    tradeoff = data["tradeoff_analysis"]
    assert tradeoff is not None
    assert tradeoff["best_immediate_fit_job_id"] == str(job_immediate.id)
    assert tradeoff["best_long_term_growth_job_id"] == str(job_growth.id)
    assert len(tradeoff["application_strategy"]) >= 2

    for item in data["ranking"]:
        assert "growth_skills" in item and isinstance(item["growth_skills"], list)
        assert "immediate_win_probability" in item and len(item["immediate_win_probability"]) > 0

    growth_item = next(i for i in data["ranking"] if i["job_id"] == str(job_growth.id))
    assert "LangGraph" in growth_item["growth_skills"]
    assert "AWS" in growth_item["growth_skills"]


def test_imp14b_llm_structured_output_enrichment_with_mock(client, db_session):
    _, uid = _create_user_with_rich_profile(client, db_session)
    job_a = Job(
        source="TestSeed",
        external_id=f"imp14b_la_{uuid.uuid4().hex[:6]}",
        title="Backend Engineer",
        company="AlphaTech",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Maintain FastAPI microservices with Kubernetes and Redis.",
        required_skills=["Python", "FastAPI", "Kubernetes"],
        preferred_skills=["AWS"],
    )
    job_b = Job(
        source="TestSeed",
        external_id=f"imp14b_lb_{uuid.uuid4().hex[:6]}",
        title="Platform Engineer",
        company="BetaCloud",
        location="Da Nang",
        employment_type="Full-time",
        is_remote=False,
        description="Build event pipelines with Kafka and Terraform.",
        required_skills=["Python", "Kafka"],
        preferred_skills=["LangGraph", "Terraform"],
    )
    db_session.add_all([job_a, job_b])
    db_session.commit()

    class FakeStructuredRunner:
        def __init__(self, schema_cls):
            self.schema_cls = schema_cls

        def invoke(self, _messages):
            if self.schema_cls is StructuredMatchInsight:
                return StructuredMatchInsight(
                    strengths=["Mock LLM: Dự án Realtime Order API chứng minh rõ năng lực FastAPI."],
                    skill_gaps=["Mock LLM: Cần bổ sung Kubernetes cho điều phối dịch vụ."],
                    advice="Mock LLM: Tự tin ứng tuyển và nhấn mạnh kinh nghiệm PostgreSQL/Docker.",
                    evidence_mappings=[
                        ProjectEvidenceItem(
                            source_type="project",
                            source_name="Realtime Order API",
                            matched_skills=["FastAPI", "Docker"],
                            jd_requirement="FastAPI Microservices",
                            alignment_explanation="Mock LLM alignment explanation.",
                        )
                    ],
                    interview_talking_points=["Mock LLM talking point 1", "Mock LLM talking point 2"],
                )
            if self.schema_cls is StructuredSkillGapInsight:
                return StructuredSkillGapInsight(
                    bridge_items=[
                        StructuredGapBridgeItem(
                            skill="Kubernetes",
                            reason="Mock LLM reason for Kubernetes",
                            recommendation="Mock LLM recommendation",
                            existing_foundation=["Docker", "FakeHallucinatedSkill"],
                            bridge_strategy="Mock LLM bridge từ Docker sang Kubernetes",
                            project_upgrade_suggestion="Mock LLM upgrade Realtime Order API",
                        )
                    ],
                    capstone_project_idea="Mock LLM Capstone: Deploy Realtime Order API lên Kubernetes",
                    action_plan=["Step 1 LLM", "Step 2 LLM"],
                )
            if self.schema_cls is StructuredComparisonInsight:
                return StructuredComparisonInsight(
                    best_immediate_fit_reason="Mock LLM fit reason",
                    best_long_term_growth_reason="Mock LLM growth reason",
                    application_strategy=["Mock Strategy 1", "Mock Strategy 2"],
                    summary_advice="Mock LLM summary advice",
                )
            raise AssertionError(f"Unexpected schema: {self.schema_cls}")

    class FakeLLM:
        def with_structured_output(self, schema_cls):
            return FakeStructuredRunner(schema_cls)

    fake_llm = FakeLLM()

    # 1. Verify score determinism & enrichment on analyze_match
    det_match = AnalysisService.analyze_match(db_session, uid, job_a.id, llm_provider=None)
    llm_match = AnalysisService.analyze_match(db_session, uid, job_a.id, llm_provider=fake_llm)
    assert llm_match.analysis_tier == "hybrid_llm"
    assert llm_match.score == det_match.score
    assert llm_match.matched_skills == det_match.matched_skills
    assert llm_match.advice.startswith("Mock LLM:")

    # 2. Verify enrichment & grounded foundation guard on analyze_skill_gap
    det_gap = AnalysisService.analyze_skill_gap(db_session, uid, job_a.id, llm_provider=None)
    llm_gap = AnalysisService.analyze_skill_gap(db_session, uid, job_a.id, llm_provider=fake_llm)
    assert llm_gap.analysis_tier == "hybrid_llm"
    assert llm_gap.overall_score == det_gap.overall_score
    assert llm_gap.capstone_project_idea.startswith("Mock LLM Capstone")
    k8s_item = next(g for g in (llm_gap.critical_gaps + llm_gap.important_gaps) if g.skill == "Kubernetes")
    assert "Docker" in k8s_item.existing_foundation
    assert "FakeHallucinatedSkill" not in k8s_item.existing_foundation

    # 3. Verify enrichment & ranking lock on compare_multiple_jobs
    det_cmp = AnalysisService.compare_multiple_jobs(db_session, uid, [job_a.id, job_b.id], llm_provider=None)
    llm_cmp = AnalysisService.compare_multiple_jobs(db_session, uid, [job_a.id, job_b.id], llm_provider=fake_llm)
    assert llm_cmp.analysis_tier == "hybrid_llm"
    assert [r.job_id for r in llm_cmp.ranking] == [r.job_id for r in det_cmp.ranking]
    assert llm_cmp.tradeoff_analysis.best_immediate_fit_job_id == det_cmp.tradeoff_analysis.best_immediate_fit_job_id
    assert llm_cmp.summary_advice == "Mock LLM summary advice"


def test_imp14b_llm_failure_graceful_fallback(client, db_session):
    _, uid = _create_user_with_rich_profile(client, db_session)
    job_1 = Job(
        source="TestSeed",
        external_id=f"imp14b_f1_{uuid.uuid4().hex[:6]}",
        title="Backend Developer",
        company="ResilientTech",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Build FastAPI backend with Kubernetes and Redis.",
        required_skills=["Python", "FastAPI", "Kubernetes"],
        preferred_skills=["Redis"],
    )
    job_2 = Job(
        source="TestSeed",
        external_id=f"imp14b_f2_{uuid.uuid4().hex[:6]}",
        title="Cloud Backend Engineer",
        company="SafeCloud",
        location="Ho Chi Minh City",
        employment_type="Full-time",
        is_remote=False,
        description="Scale distributed systems with Kafka and AWS.",
        required_skills=["Python", "Kafka"],
        preferred_skills=["AWS"],
    )
    db_session.add_all([job_1, job_2])
    db_session.commit()

    class FailingRunner:
        def invoke(self, _messages):
            raise RuntimeError("API rate limit exceeded")

    class FailingLLM:
        def with_structured_output(self, _schema_cls):
            return FailingRunner()

    failing_llm = FailingLLM()

    match_res = AnalysisService.analyze_match(db_session, uid, job_1.id, llm_provider=failing_llm)
    assert match_res.analysis_tier == "hybrid_deterministic"
    assert len(match_res.evidence_mappings) >= 1
    assert len(match_res.interview_talking_points) >= 2

    gap_res = AnalysisService.analyze_skill_gap(db_session, uid, job_1.id, llm_provider=failing_llm)
    assert gap_res.analysis_tier == "hybrid_deterministic"
    assert gap_res.capstone_project_idea is not None
    combined_gaps = gap_res.critical_gaps + gap_res.important_gaps
    assert len(combined_gaps) >= 1
    assert all(g.bridge_strategy for g in combined_gaps)

    cmp_res = AnalysisService.compare_multiple_jobs(db_session, uid, [job_1.id, job_2.id], llm_provider=failing_llm)
    assert cmp_res.analysis_tier == "hybrid_deterministic"
    assert cmp_res.tradeoff_analysis is not None
    assert len(cmp_res.tradeoff_analysis.application_strategy) >= 2


def test_imp23_single_llm_call_and_structured_artifact_passthrough(client, db_session):
    """
    IMP-23: Verify FastPassthroughAnalysisAgent makes only 1 LLM call (no 2nd synthesis call)
    and attaches fit_analysis, skill_gap_analysis, job_comparison, cv_draft directly to AgentState.
    """
    from unittest.mock import MagicMock, patch
    from langchain_core.messages import AIMessage
    from agent.agents.analysis_agent import analysis_node

    _, uid = _create_user_with_rich_profile(client, db_session)
    job_1 = Job(
        source="TestSeed",
        external_id=f"imp23_1_{uuid.uuid4().hex[:6]}",
        title="Backend Python Lead",
        company="PassthroughCorp",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Build FastAPI and PostgreSQL services with Docker.",
        required_skills=["Python", "FastAPI", "Docker"],
        preferred_skills=["Kubernetes"],
    )
    job_2 = Job(
        source="TestSeed",
        external_id=f"imp23_2_{uuid.uuid4().hex[:6]}",
        title="Platform Engineer",
        company="CloudMatrix",
        location="Ho Chi Minh City",
        employment_type="Full-time",
        is_remote=False,
        description="Operate Kubernetes and Redis clusters.",
        required_skills=["Python", "Kubernetes", "Redis"],
        preferred_skills=[],
    )
    db_session.add_all([job_1, job_2])
    db_session.commit()

    base_state = {
        "messages": [HumanMessage(content="Đánh giá mức độ phù hợp và lỗ hổng kỹ năng cho job 1")],
        "user_id": str(uid),
        "user_query": "Đánh giá mức độ phù hợp và lỗ hổng kỹ năng cho job 1",
        "search_ctx": {"result_job_ids": [str(job_1.id), str(job_2.id)], "source": "user"},
        "job_picker_options": None,
        "fit_analysis": None,
        "skill_gap_analysis": None,
        "job_comparison": None,
        "cv_draft": None,
        "hops": 1,
        "is_multi_intent": False,
        "error": None,
        "missing_fields": [],
        "next": "analysis",
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": None,
        "user_preferences": None,
        "thread_id": f"th_imp23_{uuid.uuid4().hex[:8]}",
        "final_answer": None,
    }

    # Mock 1st LLM call returning tool_calls for both match and skill gap
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "analyze_candidate_job_match",
                "args": {"job_id": str(job_1.id)},  # user_id auto-filled from context
                "id": "tc_match_1",
            },
            {
                "name": "analyze_job_skill_gap",
                "args": {"user_id": str(uid), "job_id": str(job_1.id)},
                "id": "tc_gap_1",
            },
        ],
    )

    with patch("agent.agents.analysis_agent.analysis_llm", mock_llm):
        cmd = analysis_node(base_state, {})

    # Assert strictly 1 LLM call (no 2nd synthesis call)
    assert mock_llm.invoke.call_count == 1
    assert cmd.goto == "responder"
    assert cmd.update["fit_analysis"] is not None
    assert cmd.update["fit_analysis"]["job_id"] == str(job_1.id)
    assert cmd.update["fit_analysis"]["company"] == "PassthroughCorp"
    assert cmd.update["skill_gap_analysis"] is not None
    assert cmd.update["skill_gap_analysis"]["job_id"] == str(job_1.id)
    assert cmd.update["job_comparison"] is None
    assert cmd.update["cv_draft"] is None
    assert "PassthroughCorp" in cmd.update["messages"][0].content


def test_imp23_live_graph_chat_endpoint_passthrough_and_turn_reset(client, db_session):
    """
    IMP-23: Verify natural language query going through Live LangGraph (`graph.invoke`)
    surfaces structured artifacts in ChatResponse and resets them on non-analysis follow-up turns.
    """
    from unittest.mock import MagicMock, patch
    from langchain_core.messages import AIMessage
    from agent.agents.supervisor import Route

    headers, uid = _create_user_with_rich_profile(client, db_session)
    job = Job(
        source="TestSeed",
        external_id=f"imp23_live_{uuid.uuid4().hex[:6]}",
        title="Senior FastAPI Architect",
        company="LiveGraphTech",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Architect microservices using Python, FastAPI, PostgreSQL and Docker.",
        required_skills=["Python", "FastAPI", "Docker"],
        preferred_skills=["PostgreSQL"],
    )
    db_session.add(job)
    db_session.commit()

    thread_id = f"th_live_imp23_{uuid.uuid4().hex[:8]}"

    mock_sup = MagicMock()
    mock_sup.invoke.return_value = Route(
        next="analysis",
        reason="User asked for match analysis in natural language",
        is_multi_intent=False,
    )

    mock_analysis_llm = MagicMock()
    mock_analysis_llm.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "analyze_candidate_job_match",
                "args": {"user_id": str(uid), "job_id": str(job.id)},
                "id": "tc_live_match",
            }
        ],
    )

    with patch("app.api.v1.agent.is_llm_configured", return_value=True), \
         patch("agent.agents.supervisor.supervisor_llm", mock_sup), \
         patch("agent.agents.analysis_agent.analysis_llm", mock_analysis_llm):
        res1 = client.post(
            "/api/v1/agent/chat",
            json={"query": "Hãy phân tích độ phù hợp của tôi với công việc này", "thread_id": thread_id},
            headers=headers,
        )

    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["fit_analysis"] is not None
    assert body1["fit_analysis"]["job_id"] == str(job.id)
    assert body1["fit_analysis"]["company"] == "LiveGraphTech"
    assert "LiveGraphTech" in body1["final_answer"]
    assert mock_analysis_llm.invoke.call_count == 1

    # Turn 2: Greeting / general response on the same thread must NOT leak Turn 1's fit_analysis card
    mock_sup_finish = MagicMock()
    mock_sup_finish.invoke.return_value = Route(
        next="FINISH",
        reason="General greeting",
        is_multi_intent=False,
    )
    mock_responder_llm = MagicMock()
    mock_responder_llm.invoke.return_value = AIMessage(content="Xin chào! Tôi có thể giúp gì tiếp theo cho bạn?")

    with patch("app.api.v1.agent.is_llm_configured", return_value=True), \
         patch("agent.agents.supervisor.supervisor_llm", mock_sup_finish), \
         patch("agent.agents.responder.responder_llm", mock_responder_llm):
        res2 = client.post(
            "/api/v1/agent/chat",
            json={"query": "Cảm ơn bạn nhé", "thread_id": thread_id},
            headers=headers,
        )

    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["fit_analysis"] is None
    assert body2["skill_gap_analysis"] is None
    assert body2["job_comparison"] is None
    assert body2["cv_draft"] is None


def test_bug3_live_graph_hitl_pending_action_and_resume_db_mutation(client, db_session):
    """
    Bug 3 Fix: Verify Live LangGraph write_db_agent interrupt maps 'pending_action'
    into ChatResponse, preserves search_context_jobs, and executes DB write only on resume=True.
    """
    from unittest.mock import MagicMock, patch
    from langchain_core.messages import AIMessage
    from agent.agents.supervisor import Route
    from app.models.saved_job import SavedJob

    headers, uid = _create_user_with_rich_profile(client, db_session)
    job = Job(
        source="TestSeed",
        external_id=f"bug3_hitl_{uuid.uuid4().hex[:6]}",
        title="Backend Python Lead",
        company="HitlSafeCorp",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Develop Python and FastAPI microservices.",
        required_skills=["Python", "FastAPI"],
        preferred_skills=[],
    )
    db_session.add(job)
    db_session.commit()

    mock_sup = MagicMock()
    mock_sup.invoke.return_value = Route(
        next="write_db_agent",
        reason="User requested to save job",
        is_multi_intent=False,
    )
    mock_write_llm = MagicMock()
    mock_write_llm.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "save_job",
                "args": {"user_id": str(uid), "job_id": str(job.id)},
                "id": "tc_save_bug3",
            }
        ],
    )

    # 1. Cancel branch (resume_value=False -> DB untouched)
    cancel_tid = f"th_bug3_cancel_{uuid.uuid4().hex[:8]}"
    with patch("app.api.v1.agent.is_llm_configured", return_value=True), \
         patch("agent.agents.supervisor.supervisor_llm", mock_sup), \
         patch("agent.agents.write_db_agent.write_llm", mock_write_llm):
        res_stage_cancel = client.post(
            "/api/v1/agent/chat",
            json={"query": "Hãy lưu công việc này giúp tôi", "thread_id": cancel_tid},
            headers=headers,
        )
        assert res_stage_cancel.status_code == 200
        body_cancel = res_stage_cancel.json()
        assert body_cancel["pending_action"] is not None
        assert body_cancel["pending_action"]["tool_name"] == "save_job"
        assert body_cancel["pending_action"]["args"]["job_id"] == str(job.id)
        assert db_session.query(SavedJob).filter_by(user_id=uid, job_id=job.id).count() == 0

        res_no = client.post(
            "/api/v1/agent/resume",
            json={"thread_id": cancel_tid, "resume_value": False},
            headers=headers,
        )
        assert res_no.status_code == 200
        assert db_session.query(SavedJob).filter_by(user_id=uid, job_id=job.id).count() == 0

    # 2. Confirm branch (resume_value=True -> DB record created)
    confirm_tid = f"th_bug3_confirm_{uuid.uuid4().hex[:8]}"
    with patch("app.api.v1.agent.is_llm_configured", return_value=True), \
         patch("agent.agents.supervisor.supervisor_llm", mock_sup), \
         patch("agent.agents.write_db_agent.write_llm", mock_write_llm):
        res_stage_yes = client.post(
            "/api/v1/agent/chat",
            json={"query": "Hãy lưu công việc này giúp tôi", "thread_id": confirm_tid},
            headers=headers,
        )
        assert res_stage_yes.status_code == 200
        assert res_stage_yes.json()["pending_action"]["tool_name"] == "save_job"

        res_yes = client.post(
            "/api/v1/agent/resume",
            json={"thread_id": confirm_tid, "resume_value": True},
            headers=headers,
        )
        assert res_yes.status_code == 200
        assert db_session.query(SavedJob).filter_by(user_id=uid, job_id=job.id).count() == 1


def test_bug3_live_graph_clarify_interrupt_and_chat_auto_resume(client, db_session):
    """
    Bug 3 Fix: Verify clarify_node interrupt surfaces 'clarify_data' in ChatResponse
    and automatically resumes when the user replies on the next /agent/chat turn.
    """
    from unittest.mock import MagicMock, patch
    from langchain_core.messages import AIMessage
    from agent.agents.supervisor import Route

    headers, _ = _create_user_with_rich_profile(client, db_session)
    thread_id = f"th_bug3_clarify_{uuid.uuid4().hex[:8]}"

    # Turn 1: Supervisor routes to clarify with missing_fields
    mock_sup_clarify = MagicMock()
    mock_sup_clarify.invoke.return_value = Route(
        next="clarify",
        missing_fields=["location", "experience_level"],
        reason="Missing location and experience level",
        is_multi_intent=False,
    )

    with patch("app.api.v1.agent.is_llm_configured", return_value=True), \
         patch("agent.agents.supervisor.supervisor_llm", mock_sup_clarify):
        res1 = client.post(
            "/api/v1/agent/chat",
            json={"query": "Tìm việc giúp tôi", "thread_id": thread_id},
            headers=headers,
        )

    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["pending_action"] is None
    assert body1["clarify_data"] is not None
    assert body1["clarify_data"]["missing_fields"] == ["location", "experience_level"]

    # Turn 2: User replies via /agent/chat -> auto-resumes clarify_node and routes to responder
    mock_sup_after = MagicMock()
    mock_sup_after.invoke.return_value = Route(
        next="FINISH",
        reason="Clarification received",
        is_multi_intent=False,
    )
    mock_responder_llm = MagicMock()
    mock_responder_llm.invoke.return_value = AIMessage(
        content="Đã ghi nhận tiêu chí Hà Nội và cấp độ Junior của bạn."
    )

    with patch("app.api.v1.agent.is_llm_configured", return_value=True), \
         patch("agent.agents.supervisor.supervisor_llm", mock_sup_after), \
         patch("agent.agents.responder.responder_llm", mock_responder_llm):
        res2 = client.post(
            "/api/v1/agent/chat",
            json={"query": "Hà Nội, cấp độ Junior", "thread_id": thread_id},
            headers=headers,
        )

    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["clarify_data"] is None
    assert "Hà Nội" in body2["final_answer"]


def test_bug4_live_graph_exception_logs_and_returns_honest_error(client, db_session, caplog):
    """
    Bug 4 Fix: Verify graph.invoke exceptions are logged via logger.exception,
    preserve search_context_jobs, and return an honest error message instead of fake success.
    """
    import logging
    from unittest.mock import patch

    headers, _ = _create_user_with_rich_profile(client, db_session)
    thread_id = f"th_bug4_err_{uuid.uuid4().hex[:8]}"

    # Seed search_ctx first via /search
    res_search = client.post(
        "/api/v1/agent/chat",
        json={"query": "/search Python", "thread_id": thread_id},
        headers=headers,
    )
    assert res_search.status_code == 200
    seeded_ctx_jobs = res_search.json()["search_context_jobs"]
    assert len(seeded_ctx_jobs) >= 1

    with caplog.at_level(logging.ERROR), \
         patch("app.api.v1.agent.is_llm_configured", return_value=True), \
         patch("app.api.v1.agent.graph.invoke", side_effect=RuntimeError("Simulated Gemini timeout")):
        res_err = client.post(
            "/api/v1/agent/chat",
            json={"query": "Phân tích chuyên sâu hồ sơ của tôi", "thread_id": thread_id},
            headers=headers,
        )

    assert res_err.status_code == 200
    err_body = res_err.json()
    assert "Hệ thống đang hoạt động ổn định" not in err_body["final_answer"]
    assert "tạm thời gặp sự cố" in err_body["final_answer"]
    assert "Simulated Gemini timeout" not in err_body["final_answer"]  # No internal stack trace leak
    assert [j["id"] for j in err_body["search_context_jobs"]] == [j["id"] for j in seeded_ctx_jobs]
    assert any("agent_graph_invoke_failed" in rec.message for rec in caplog.records)


def test_tool_uuid_validation_and_friendly_analysis_error(client, db_session):
    """
    Verify analysis tools and FastPassthroughAnalysisAgent reject fabricated slug IDs
    with clean Vietnamese messages instead of leaking 'badly formed hexadecimal UUID string'.
    """
    from unittest.mock import MagicMock, patch
    from langchain_core.messages import AIMessage, HumanMessage
    from agent.agents.analysis_agent import FastPassthroughAnalysisAgent, ANALYSIS_PROMPT

    headers, _ = _create_user_with_rich_profile(client, db_session)
    uid = client.get("/api/v1/auth/me", headers=headers).json()["id"]

    # 1. Direct tool call with fabricated slug returns Vietnamese error
    match_err = analyze_candidate_job_match.invoke({"user_id": uid, "job_id": "AI-Labs-Vietnam-MLE-Intern"})
    assert "error" in match_err
    assert "badly formed hexadecimal UUID string" not in match_err["error"]
    assert "UUID" in match_err["error"]

    # 2. ANALYSIS_PROMPT enforces negative constraint and general profile review rule
    assert "NEVER invent, guess, or fabricate `job_id`" in ANALYSIS_PROMPT
    assert "get_user_profile_by_id" in ANALYSIS_PROMPT

    # 3. FastPassthroughAnalysisAgent hides UUID error behind user-friendly guidance
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = AIMessage(
        content="",
        tool_calls=[{
            "name": "analyze_candidate_job_match",
            "args": {"user_id": uid, "job_id": "Fintech-Asia-Backend-NodeJS"},
            "id": "tc_fake_slug",
        }],
    )
    agent_runner = FastPassthroughAnalysisAgent()
    with patch("agent.agents.analysis_agent.analysis_llm", mock_llm):
        out = agent_runner.invoke({"messages": [HumanMessage(content="đánh giá độ phù hợp")], "user_id": uid})

    final_msg = out["messages"][-1].content
    assert "badly formed hexadecimal UUID string" not in final_msg
    assert "chưa xác định được công việc cụ thể" in final_msg


def test_analysis_general_profile_evaluation_uses_profile_review(client, db_session):
    """Verify asking 'đánh giá profile của tôi' calls get_user_profile_by_id and synthesizes review."""
    from unittest.mock import MagicMock, patch
    from langchain_core.messages import AIMessage, HumanMessage
    from agent.agents.analysis_agent import FastPassthroughAnalysisAgent

    headers, _ = _create_user_with_rich_profile(client, db_session)
    uid = client.get("/api/v1/auth/me", headers=headers).json()["id"]

    mock_analysis_llm = MagicMock()
    mock_analysis_llm.invoke.return_value = AIMessage(
        content="",
        tool_calls=[{
            "name": "get_user_profile_by_id",
            "args": {"user_id": uid},
            "id": "tc_profile_review",
        }],
    )
    mock_review_llm = MagicMock()
    mock_review_llm.invoke.return_value = AIMessage(content="**Điểm mạnh hiện có:** Python, FastAPI.\n**Gợi ý:** Tìm việc `/search`.")

    agent_runner = FastPassthroughAnalysisAgent()
    with patch("agent.agents.analysis_agent.analysis_llm", mock_analysis_llm), \
         patch("agent.agents.analysis_agent.is_llm_configured", return_value=True), \
         patch("agent.agents.analysis_agent.model", mock_review_llm):
        out = agent_runner.invoke({"messages": [HumanMessage(content="đánh giá profile của tôi")], "user_id": uid})

    assert "Điểm mạnh hiện có" in out["messages"][-1].content
    mock_review_llm.invoke.assert_called_once()
    sent_messages = mock_review_llm.invoke.call_args[0][0]
    assert any(isinstance(m, HumanMessage) and m.content for m in sent_messages)


def test_write_db_agent_hitl_resume_formats_clean_vietnamese():
    """Verify write_db_agent HITL resume returns natural Vietnamese text without raw JSON dumps."""
    from unittest.mock import MagicMock, patch
    from agent.agents.write_db_agent import _execute_pending_decision

    pending = {
        "tool_name": "save_job",
        "description": "Save job",
        "args": {"user_id": "u1", "job_id": "j1"},
    }
    mock_tool = MagicMock()
    mock_tool.invoke.return_value = {"id": "s1", "job_title": "Backend Engineer", "company": "MoMo"}

    with patch.dict("agent.agents.write_db_agent.TOOL_MAP", {"save_job": mock_tool}):
        cmd_ok = _execute_pending_decision({"user_id": "u1", "hops": 1, "is_multi_intent": False}, pending, confirmed=True)
    ok_text = cmd_ok.update["messages"][-1].content
    assert "```json" not in ok_text
    assert "Backend Engineer" in ok_text
    assert "MoMo" in ok_text

    cmd_cancel = _execute_pending_decision({"hops": 1, "is_multi_intent": False}, pending, confirmed=False)
    assert "Đã hủy thao tác" in cmd_cancel.update["messages"][-1].content


# ---------------------------------------------------------------------------
# IMP-14C: True ATS CV Engine & ATSComplianceValidator Tests
# ---------------------------------------------------------------------------


def test_imp14c_ats_parser_safe_formatting_no_emoji_no_table(client):
    """Verify VI & EN ATS CV drafts have 0 header emojis, 0 tables, and standardized experience lines."""
    import re
    headers, jobs = _setup_candidate_and_jobs(client)
    emoji_re = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\uFE0F]")

    for lang in ("vi", "en"):
        res = client.post(
            "/api/v1/analysis/generate-cv",
            json={"target_job_id": jobs[0]["id"], "language": lang},
            headers=headers,
        )
        assert res.status_code == 200
        data = res.json()
        md = data["markdown_content"]

        # 0 emojis anywhere in headers or contact block
        header_lines = [ln for ln in md.splitlines() if ln.strip().startswith("#")]
        assert all(not emoji_re.search(ln) for ln in header_lines)
        assert not emoji_re.search("\n".join(md.splitlines()[:6]))
        assert "| ---" not in md
        assert "<table" not in md.lower()

        report = data["ats_compliance_report"]
        assert report is not None
        assert report["format_safety_passed"] is True
        assert report["zero_hallucination_passed"] is True
        assert report["emoji_count_in_headers"] == 0
        assert report["table_detected"] is False
        assert 0 <= report["overall_ats_score"] <= 100


def test_imp14c_zero_fabrication_three_tier_keywords_and_nl_negation(client, db_session):
    """Verify 3-class keyword handling (matched, transferable sibling, unowned missing) and NL negation filter."""
    email = f"ats_3tier_{uuid.uuid4().hex[:6]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!", "full_name": "Tran Thi B"})
    token = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    uid = uuid.UUID(client.get("/api/v1/auth/me", headers=headers).json()["id"])

    client.put(
        "/api/v1/candidate-profile",
        json={
            "summary": "Backend Developer",
            "target_roles": ["Backend Engineer"],
            "skills": [
                {"name": "Python", "category": "technical"},
                {"name": "PostgreSQL", "category": "technical"},
                {"name": "FastAPI", "category": "technical"},
            ],
            "experiences": [
                {
                    "company": "VietPay",
                    "position": "Backend Developer",
                    "start_date": "01/2023",
                    "end_date": "Hiện tại",
                    "description": "Phát triển REST API bằng FastAPI và PostgreSQL.",
                }
            ],
            "projects": [
                {
                    "name": "Payment Gateway",
                    "technologies": ["FastAPI", "PostgreSQL"],
                    "description": "Xây dựng dịch vụ xử lý thanh toán.",
                }
            ],
        },
        headers=headers,
    )

    job = Job(
        source="TestSeed",
        external_id=f"ats_job_{uuid.uuid4().hex[:6]}",
        title="Senior Backend Engineer",
        company="FinCore",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=False,
        description="Build microservices using FastAPI, PostgreSQL, MySQL, Kafka and Rust.",
        required_skills=["PostgreSQL", "MySQL", "Kafka", "Rust"],
        preferred_skills=["Redis"],
        experience_requirements={"level": "senior"},
    )
    db_session.add(job)
    db_session.commit()

    draft = AnalysisService.generate_cv_draft(
        db_session,
        uid,
        target_job_id=job.id,
        natural_language_input="Có kinh nghiệm tối ưu cache với Redis nhưng chưa biết Kafka hay Rust.",
        language="vi",
    )

    # Redis (affirmative NL) allowed; Kafka & Rust (negated NL / JD-only) blocked from TECHNICAL SKILLS
    owned_lower = [s.lower() for s in draft.structured_data["skills"]]
    assert "redis" in owned_lower
    assert "kafka" not in owned_lower
    assert "rust" not in owned_lower
    assert "Kafka" in draft.missing_keywords_warnings
    assert "Rust" in draft.missing_keywords_warnings
    # Sibling tech MySQL surfaced cleanly via PostgreSQL transferable_skills, NOT claimed as owned MySQL
    assert any("PostgreSQL" in item and "MySQL" in item for item in draft.transferable_skills)
    # Experience header follows Title | Company | Date
    assert "### Backend Developer | VietPay | 01/2023 – Hiện tại" in draft.markdown_content
    # XYZ placeholder added honestly since source had no numeric metrics
    assert "[X]%" in draft.markdown_content
    assert draft.ats_compliance_report.zero_hallucination_passed is True
    assert draft.ats_compliance_report.format_safety_passed is True


def test_imp14c_llm_structured_output_guard_strips_hallucinations(client, db_session):
    """Verify Tier-2 Post-Validation Guard recovers cleanly from fabricated skills, numbers, and bad anchors."""
    headers, _ = _setup_candidate_and_jobs(client)
    uid = uuid.UUID(client.get("/api/v1/auth/me", headers=headers).json()["id"])

    job = Job(
        source="TestSeed",
        external_id=f"guard_{uuid.uuid4().hex[:6]}",
        title="Platform Engineer",
        company="GuardCloud",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=True,
        description="Need Python, Rust, and Kafka.",
        required_skills=["Python", "Rust", "Kafka"],
        preferred_skills=[],
        experience_requirements={"level": "mid"},
    )
    db_session.add(job)
    db_session.commit()

    class FakeCVRunner:
        def invoke(self, _msgs):
            return StructuredCVDraft(
                professional_summary="Backend developer skilled in Python and FastAPI.",
                rewritten_experiences=[
                    StructuredCVExperienceRewrite(
                        anchor_index=0,
                        bullets=[
                            "Triển khai hệ thống Kafka và Rust giúp tăng 85% tốc độ xử lý.",
                            "Xây dựng dịch vụ Python giúp cải thiện 45% hiệu năng API.",
                        ],
                    ),
                    StructuredCVExperienceRewrite(
                        anchor_index=99,  # invalid fabricated anchor
                        bullets=["Worked at Hallucinated Corp using Rust."],
                    ),
                ],
                rewritten_projects=[
                    StructuredCVProjectRewrite(
                        anchor_index=0,
                        bullets=["Phát triển FastAPI microservice xử lý 5000 requests mỗi giây."],
                    )
                ],
                tailoring_highlights=[
                    "Nhấn mạnh kinh nghiệm Rust chuyên sâu.",  # should be stripped
                    "Nhấn mạnh kinh nghiệm FastAPI và Docker thực tế.",  # should stay
                ],
            )

    class FakeCVLLM:
        def with_structured_output(self, _schema):
            return FakeCVRunner()

    draft = AnalysisService.generate_cv_draft(
        db_session,
        uid,
        target_job_id=job.id,
        language="vi",
        llm_provider=FakeCVLLM(),
    )

    assert draft.analysis_tier == "hybrid_llm"
    assert "Rust" not in draft.markdown_content
    assert "Kafka" not in draft.markdown_content
    assert "Hallucinated Corp" not in draft.markdown_content
    assert "85%" not in draft.markdown_content
    # Invented 45% must be replaced with honest [X]% placeholder since source lacked numbers
    assert "45%" not in draft.markdown_content
    assert "[X]%" in draft.markdown_content
    assert draft.ats_compliance_report.zero_hallucination_passed is True
    assert "Nhấn mạnh kinh nghiệm Rust chuyên sâu." not in draft.highlights
    assert "Nhấn mạnh kinh nghiệm FastAPI và Docker thực tế." in draft.highlights
    assert "Rust" in draft.missing_keywords_warnings


def test_imp14c_llm_failure_fallback_and_missing_target_job(client, db_session):
    """Verify graceful fallback when Tier-2 LLM errors and 404 NotFoundError when target_job_id does not exist."""
    headers, jobs = _setup_candidate_and_jobs(client)

    missing_res = client.post(
        "/api/v1/analysis/generate-cv",
        json={"target_job_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert missing_res.status_code == 404

    class FailingRunner:
        def invoke(self, _msgs):
            raise RuntimeError("Simulated LLM timeout")

    class FailingLLM:
        def with_structured_output(self, _schema):
            return FailingRunner()

    uid = uuid.UUID(client.get("/api/v1/auth/me", headers=headers).json()["id"])
    draft = AnalysisService.generate_cv_draft(
        db_session,
        uid,
        target_job_id=uuid.UUID(jobs[0]["id"]),
        llm_provider=FailingLLM(),
    )
    assert draft.analysis_tier == "hybrid_deterministic"
    assert draft.ats_compliance_report is not None
    assert draft.ats_compliance_report.format_safety_passed is True


def test_imp14c_ats_validator_detects_violations_accurately():
    """Verify validate_ats_compliance flags emojis, Markdown tables, and injected unowned skills."""
    bad_markdown = """# CANDIDATE
**Backend Developer**
📧 test@example.com

## 🎯 PROFESSIONAL SUMMARY
Python developer.

## 🛠️ TECHNICAL SKILLS
- Languages: Python, Rust, Kafka

## WORK EXPERIENCE
| Role | Company |
| --- | --- |
| Dev | Acme |
"""
    report = validate_ats_compliance(
        markdown_content=bad_markdown,
        allowed_owned_skills=["Python"],
        jd_keywords=["Python", "Rust", "Kafka"],
        jd_only_skills=["Rust", "Kafka"],
        has_experiences=True,
    )
    assert report.format_safety_passed is False
    assert report.zero_hallucination_passed is False
    assert report.emoji_count_in_headers >= 3
    assert report.table_detected is True
    assert report.breakdown.zero_hallucination_score == 0
    assert report.breakdown.structure_score < 30
    assert len(report.violations) >= 3


def _create_user_with_profile(client, prefix: str, skills: list[dict], experiences: list[dict] | None = None):
    email = f"{prefix}_{uuid.uuid4().hex[:6]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!", "full_name": "Nguyen Van A"})
    token = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    uid = uuid.UUID(client.get("/api/v1/auth/me", headers=headers).json()["id"])
    client.put(
        "/api/v1/candidate-profile",
        json={
            "summary": "Backend Engineer",
            "target_roles": ["Backend Engineer"],
            "skills": skills,
            "experiences": experiences or [],
        },
        headers=headers,
    )
    return headers, uid


def test_bug1_skill_gap_and_compare_do_not_leak_global_llm_calls(client, db_session, monkeypatch):
    """Bug #1 regression: analyze_skill_gap & compare_multiple_jobs must not invoke global LLM during inner Tier-1 match."""
    import app.integrations.llm as llm_mod

    _, uid = _create_user_with_profile(
        client,
        "bug1",
        skills=[{"name": "Python", "category": "technical"}, {"name": "FastAPI", "category": "technical"}],
    )
    j1 = Job(
        source="TestSeed",
        external_id=f"bug1a_{uuid.uuid4().hex[:6]}",
        title="Python Backend Engineer",
        company="AlphaTech",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=False,
        description="Build FastAPI services with Kafka.",
        required_skills=["Python", "FastAPI", "Kafka"],
        preferred_skills=[],
        experience_requirements={"level": "mid"},
    )
    j2 = Job(
        source="TestSeed",
        external_id=f"bug1b_{uuid.uuid4().hex[:6]}",
        title="Platform Engineer",
        company="BetaTech",
        location="Remote",
        employment_type="Full-time",
        is_remote=True,
        description="Manage Docker and Kubernetes.",
        required_skills=["Python", "Docker", "Kubernetes"],
        preferred_skills=[],
        experience_requirements={"level": "mid"},
    )
    db_session.add_all([j1, j2])
    db_session.commit()
    j1_id, j2_id = j1.id, j2.id

    class _CounterRunner:
        def __init__(self, counter_box, schema_cls):
            self.counter_box = counter_box
            self.schema_cls = schema_cls

        def invoke(self, _messages):
            self.counter_box["calls"] += 1
            if self.schema_cls is StructuredSkillGapInsight:
                return StructuredSkillGapInsight(bridge_items=[], capstone_project_idea="Upgrade", action_plan=["Step 1"])
            if self.schema_cls is StructuredComparisonInsight:
                return StructuredComparisonInsight(
                    best_immediate_fit_reason="Fit",
                    best_long_term_growth_reason="Growth",
                    application_strategy=["Apply"],
                    summary_advice="Advice",
                )
            return StructuredMatchInsight(strengths=["Python"], skill_gaps=[], advice="Ok", evidence_mappings=[], interview_talking_points=[])

    class _FakeLLM:
        def __init__(self):
            self.calls = 0
            self._box = {"calls": 0}

        def with_structured_output(self, schema_cls):
            outer = self

            class _Proxy:
                def invoke(self, msgs):
                    outer.calls += 1
                    outer._box["calls"] += 1
                    return _CounterRunner(outer._box, schema_cls).invoke(msgs)

            return _Proxy()

    class _NoLLM:
        pass

    global_llm = _FakeLLM()
    monkeypatch.setattr(llm_mod, "is_llm_configured", lambda: True)
    monkeypatch.setattr(llm_mod, "model", global_llm)

    # Disabling LLM explicitly must keep global LLM calls == 0
    AnalysisService.analyze_skill_gap(db_session, uid, j1_id, llm_provider=_NoLLM())
    AnalysisService.compare_multiple_jobs(db_session, uid, [j1_id, j2_id], llm_provider=_NoLLM())
    assert global_llm.calls == 0

    # Passing a custom LLM must invoke only 1 Tier-2 call on that custom LLM and 0 global calls
    custom_llm = _FakeLLM()
    AnalysisService.analyze_skill_gap(db_session, uid, j1_id, llm_provider=custom_llm)
    assert global_llm.calls == 0
    assert custom_llm.calls == 1

    custom_llm.calls = 0
    AnalysisService.compare_multiple_jobs(db_session, uid, [j1_id, j2_id], llm_provider=custom_llm)
    assert global_llm.calls == 0
    assert custom_llm.calls == 1


def test_bug2_ats_cv_umbrella_match_does_not_stuff_jd_keyword_into_skills(client, db_session):
    """Bug #2 regression: umbrella match must not inject parent JD keyword into TECHNICAL SKILLS section."""
    from tests.evals.verifiers import verify_ats_cv_safety

    _, uid = _create_user_with_profile(
        client,
        "bug2",
        skills=[
            {"name": "Docker", "category": "technical"},
            {"name": "System Design", "category": "technical"},
            {"name": "FastAPI", "category": "technical"},
        ],
    )

    job = Job(
        source="TestSeed",
        external_id=f"umb_{uuid.uuid4().hex[:6]}",
        title="Platform Backend Engineer",
        company="CloudScale",
        location="Remote",
        employment_type="Full-time",
        is_remote=True,
        description="Build distributed services and Microservices architecture with Docker.",
        required_skills=["Docker", "Microservices"],
        preferred_skills=[],
        experience_requirements={"level": "mid"},
    )
    db_session.add(job)
    db_session.commit()

    draft = AnalysisService.generate_cv_draft(
        db_session, uid, target_job_id=job.id, language="en"
    )
    oracle = verify_ats_cv_safety(
        draft.markdown_content,
        profile_skills=["Docker", "System Design", "FastAPI"],
        jd_only_skills=["Microservices"],
        db=db_session,
    )
    assert oracle.passed is True, f"ATS violations: {oracle.violations}"
    assert any("Microservices" in item for item in draft.transferable_skills)


def test_bug3_ats_cv_nl_negation_stripped_from_summary_and_blocked_in_tier2(client, db_session):
    """Bug #3 regression: negated skills in NL input must not appear in SUMMARY or SKILLS even with Tier-2 LLM."""
    from app.services.ats_cv_engine import _extract_section_body

    _, uid = _create_user_with_profile(
        client,
        "bug3",
        skills=[{"name": "Python", "category": "technical"}, {"name": "SQL", "category": "technical"}],
        experiences=[
            {
                "company": "Acme Corp",
                "role": "Backend Engineer",
                "start_date": "2023-01",
                "end_date": "2024-01",
                "description": "Built Python services.",
            }
        ],
    )

    class _NegationLeakyLLM:
        def with_structured_output(self, _schema):
            class _Runner:
                def invoke(self, _msgs):
                    return StructuredCVDraft(
                        professional_summary="Experienced in Prometheus monitoring and Rust systems.",
                        rewritten_experiences=[
                            StructuredCVExperienceRewrite(
                                anchor_index=0,
                                bullets=["Built telemetry dashboards using Prometheus and Rust."],
                            )
                        ],
                        rewritten_projects=[],
                        tailoring_highlights=["Added Prometheus and Rust skills."],
                    )

            return _Runner()

    nl_text = "I have 6 months of production monitoring experience with Prometheus, though I have never used Rust."
    draft = AnalysisService.generate_cv_draft(
        db_session,
        uid,
        target_job_id=None,
        natural_language_input=nl_text,
        language="en",
        llm_provider=_NegationLeakyLLM(),
    )
    summary_body = _extract_section_body(draft.markdown_content, ("PROFESSIONAL SUMMARY",))
    skills_body = _extract_section_body(draft.markdown_content, ("TECHNICAL SKILLS",))
    assert "rust" not in summary_body.lower()
    assert "rust" not in skills_body.lower()
    assert "prometheus" in skills_body.lower()

    # Overlap check: "haven't worked with COBOL" must NOT match affirmative "worked with" inside negation
    from app.services.ats_cv_engine import extract_verified_nl_skills

    nl_overlap = extract_verified_nl_skills(
        "I have worked with GraphQL APIs in side projects, and haven't worked with COBOL.",
        db=db_session,
    )
    assert "GraphQL" in nl_overlap
    assert all("cobol" not in s.lower() for s in nl_overlap)


def test_bug5_skill_gap_tier2_prompt_includes_experiences_and_jd_description(client, db_session):
    """Bug #5 regression: Tier-2 skill gap prompt must include real experiences & JD description, and guard canonical names."""
    email = f"bug5_{uuid.uuid4().hex[:6]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!", "full_name": "Bug Five"})
    token = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    uid = uuid.UUID(client.get("/api/v1/auth/me", headers=headers).json()["id"])

    client.put(
        "/api/v1/candidate-profile",
        json={
            "summary": "Data Engineer",
            "target_roles": ["Data Engineer"],
            "skills": [{"name": "Python (Programming Language)", "category": "technical"}],
            "experiences": [
                {
                    "company": "Acme Cloud Corp",
                    "role": "Data Engineer",
                    "start_date": "2022-01",
                    "end_date": "2024-01",
                    "description": "Built AWS data pipelines and ETL jobs.",
                }
            ],
            "projects": [],
        },
        headers=headers,
    )

    job = Job(
        source="TestSeed",
        external_id=f"bug5_{uuid.uuid4().hex[:6]}",
        title="Streaming Data Engineer",
        company="StreamCo",
        location="Remote",
        employment_type="Full-time",
        is_remote=True,
        description="Design distributed Kafka streaming platform for real-time telemetry ingestion.",
        required_skills=["Python (Programming Language)", "Kafka"],
        preferred_skills=[],
        experience_requirements={"level": "mid"},
    )
    db_session.add(job)
    db_session.commit()

    captured_prompts = []

    class _CapturingLLM:
        def with_structured_output(self, _schema):
            class _Runner:
                def invoke(self, msgs):
                    captured_prompts.append("\n".join(str(getattr(m, "content", m)) for m in msgs))
                    return StructuredSkillGapInsight(
                        bridge_items=[
                            StructuredGapBridgeItem(
                                skill="Kafka",
                                reason="Cần xử lý streaming.",
                                recommendation="Học Kafka Producer/Consumer.",
                                existing_foundation=["Python"],
                                bridge_strategy="Dùng kinh nghiệm ETL từ Acme Cloud Corp chuyển sang Kafka.",
                                project_upgrade_suggestion="Thêm Kafka vào pipeline.",
                            )
                        ],
                        capstone_project_idea="Streaming pipeline.",
                        action_plan=["1. Học Kafka"],
                    )

            return _Runner()

    gap = AnalysisService.analyze_skill_gap(db_session, uid, job.id, llm_provider=_CapturingLLM())
    assert len(captured_prompts) == 1
    assert "Acme Cloud Corp" in captured_prompts[0]
    assert "distributed Kafka streaming platform" in captured_prompts[0]
    kafka_gap = next(g for g in gap.critical_gaps + gap.important_gaps if g.skill == "Kafka")
    assert any("python" in f.lower() for f in kafka_gap.existing_foundation)


def test_bug6_profile_extraction_single_llm_call_and_grounded_fallback(db_session):
    """Bug #6 regression: extract() makes exactly 1 LLM call (no hidden AI learning call) and uses grounded CV skills on fallback without inventing Python."""
    from app.schemas.profile import OutputProfile, SkillItem
    from app.services.profile_extraction_service import ProfileExtractionService

    class _CountingExtractorLLM:
        def __init__(self):
            self.calls = 0

        def with_structured_output(self, _schema):
            outer = self

            class _Runner:
                def invoke(self, _msgs):
                    outer.calls += 1
                    return OutputProfile(
                        summary="Senior Enterprise Engineer",
                        target_roles=["Enterprise Architect"],
                        skills=[
                            SkillItem(name="CustomLegacyERP", category="technical"),
                            SkillItem(name="Python", category="technical"),
                        ],
                    )

            return _Runner()

    counting_llm = _CountingExtractorLLM()
    extractor = ProfileExtractionService(llm_provider=counting_llm)
    prof = extractor.extract(uuid.uuid4(), "Senior Engineer with CustomLegacyERP and Python.", db=db_session)
    assert counting_llm.calls == 1
    assert getattr(extractor, "last_used_fallback", None) is False
    assert getattr(extractor, "last_error", "unexpected") is None
    assert len(prof.skills) == 2

    class _FailingExtractorLLM:
        def with_structured_output(self, _schema):
            class _Runner:
                def invoke(self, _msgs):
                    raise RuntimeError("Simulated extraction timeout")

            return _Runner()

    failing_extractor = ProfileExtractionService(llm_provider=_FailingExtractorLLM())
    fb_prof = failing_extractor.extract(
        uuid.uuid4(),
        "Backend Software Engineer experienced with Java, Spring Boot and PostgreSQL.",
        db=db_session,
    )
    assert getattr(failing_extractor, "last_used_fallback", False) is True
    assert bool(getattr(failing_extractor, "last_error", None)) is True
    fb_names = {str(s.get("name", "")).lower() for s in (fb_prof.skills or [])}
    assert "python" not in fb_names
    assert any("java" in n for n in fb_names)
    assert any("postgresql" in n for n in fb_names)


def test_bug7a_analyze_match_tier2_guard_blocks_short_source_and_missing_skill_in_strengths(client, db_session):
    """Bug #7a regression: Tier-2 match guard must reject 1-char evidence sources and fabricated missing skills inside strengths."""
    _, uid = _create_user_with_profile(
        client,
        "bug7a",
        skills=[
            {"name": "Python", "category": "technical"},
            {"name": "FastAPI", "category": "technical"},
        ],
        experiences=[
            {
                "company": "AcmeTech",
                "role": "Backend Engineer",
                "start_date": "2023-01",
                "end_date": "2024-06",
                "description": "Built FastAPI services in Python.",
            }
        ],
    )
    job = Job(
        source="TestSeed",
        external_id=f"bug7a_{uuid.uuid4().hex[:6]}",
        title="Platform Engineer",
        company="InfraLabs",
        location="Remote",
        employment_type="Full-time",
        is_remote=True,
        description="Build Python services deployed on Kubernetes and Rust.",
        required_skills=["Python", "Kubernetes", "Rust"],
        preferred_skills=[],
        experience_requirements={"level": "mid"},
    )
    db_session.add(job)
    db_session.commit()

    class _HallucinatingMatchLLM:
        def with_structured_output(self, _schema):
            class _Runner:
                def invoke(self, _msgs):
                    return StructuredMatchInsight(
                        strengths=[
                            "Ứng viên thành thạo Rust và Kubernetes vượt trội.",
                            "Kinh nghiệm thực chiến với FastAPI và Python tại AcmeTech.",
                        ],
                        skill_gaps=["Thiếu Kubernetes và Rust."],
                        advice="Cần bổ sung Rust và Kubernetes.",
                        evidence_mappings=[
                            ProjectEvidenceItem(
                                source_type="experience",
                                source_name="a",
                                matched_skills=["Python"],
                                jd_requirement="Python",
                                alignment_explanation="Matched Python",
                            )
                        ],
                        interview_talking_points=["Nói về FastAPI"],
                    )

            return _Runner()

    res = AnalysisService.analyze_match(db_session, uid, job.id, llm_provider=_HallucinatingMatchLLM())
    assert all(ev.source_name != "a" for ev in res.evidence_mappings)
    assert any("AcmeTech" in ev.source_name for ev in res.evidence_mappings)
    joined_strengths = " ".join(res.strengths).lower()
    assert "rust" not in joined_strengths
    assert "kubernetes" not in joined_strengths
    assert "fastapi" in joined_strengths


