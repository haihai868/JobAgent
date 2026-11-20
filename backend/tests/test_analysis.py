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
)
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


def test_ag12_match_analysis_endpoint(client):
    headers, jobs = _setup_candidate_and_jobs(client)
    python_jobs = [j for j in jobs if "Python" in j["title"]]
    target_job = python_jobs[0] if python_jobs else jobs[0]

    res = client.post("/api/v1/analysis/match", json={"job_id": target_job["id"]}, headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["job_id"] == target_job["id"]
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
    user_info = client.get("/api/v1/auth/me", headers=headers).json()
    uid = user_info["id"]

    # 1. /help
    cmd_help = supervisor({"messages": [HumanMessage(content="/help")], "user_id": uid, "hops": 0})
    assert cmd_help.goto == "responder"
    assert "/search" in cmd_help.update["messages"][0].content

    # 2. /clear
    cmd_clear = supervisor({"messages": [HumanMessage(content="/clear")], "user_id": uid, "hops": 0})
    assert cmd_clear.goto == "responder"
    assert "" in cmd_clear.update["messages"][0].content
    assert cmd_clear.update["search_ctx"]["criteria"] == {}

    # 3. /profile
    cmd_profile = supervisor({"messages": [HumanMessage(content="/profile")], "user_id": uid, "hops": 0})
    assert cmd_profile.goto == "write_db_agent"

    # 4. /saved
    cmd_saved = supervisor({"messages": [HumanMessage(content="/saved")], "user_id": uid, "hops": 0})
    assert cmd_saved.goto == "write_db_agent"

    # 5. /search Python Hanoi
    cmd_search = supervisor({"messages": [HumanMessage(content="/search Python Hanoi")], "user_id": uid, "hops": 0})
    assert cmd_search.goto == "job_search"
    assert "Python Hanoi" in cmd_search.update["messages"][0].content

    # 6. /match 1
    cmd_match = supervisor({"messages": [HumanMessage(content="/match 1")], "user_id": uid, "hops": 0})
    assert cmd_match.goto == "analysis"

    # 7. /gap 1
    cmd_gap = supervisor({"messages": [HumanMessage(content="/gap 1")], "user_id": uid, "hops": 0})
    assert cmd_gap.goto == "analysis"

    # 8. /compare 1, 2
    cmd_compare = supervisor({"messages": [HumanMessage(content="/compare 1, 2")], "user_id": uid, "hops": 0})
    assert cmd_compare.goto == "analysis"

    # 9. /cv 3 năm kinh nghiệm Python
    cmd_cv = supervisor({"messages": [HumanMessage(content="/cv 3 năm kinh nghiệm Python")], "user_id": uid, "hops": 0})
    assert cmd_cv.goto == "analysis"

    # 10. Unknown command
    cmd_unknown = supervisor({"messages": [HumanMessage(content="/unknown_cmd")], "user_id": uid, "hops": 0})
    assert cmd_unknown.goto == "responder"
    assert "⚠️" in cmd_unknown.update["messages"][0].content


def test_agent_chat_and_resume_endpoints(client):
    headers, jobs = _setup_candidate_and_jobs(client)

    # 1. Chat with /help
    res_help = client.post("/api/v1/agent/chat", json={"query": "/help"}, headers=headers)
    assert res_help.status_code == 200
    assert "/search" in res_help.json()["final_answer"]

    # 2. Chat with /match
    res_match = client.post("/api/v1/agent/chat", json={"query": "/match 1"}, headers=headers)
    assert res_match.status_code == 200
    assert "fit_analysis" in res_match.json()
    assert res_match.json()["fit_analysis"]["score"] > 0

    # 3. Chat with /gap
    res_gap = client.post("/api/v1/agent/chat", json={"query": "/gap 1"}, headers=headers)
    assert res_gap.status_code == 200
    assert "skill_gap_analysis" in res_gap.json()

    # 4. Chat with /compare
    res_cmp = client.post("/api/v1/agent/chat", json={"query": "/compare 1, 2"}, headers=headers)
    assert res_cmp.status_code == 200
    assert "job_comparison" in res_cmp.json()

    # 5. Chat with /cv
    res_cv = client.post("/api/v1/agent/chat", json={"query": "/cv Kỹ sư Python"}, headers=headers)
    assert res_cv.status_code == 200
    assert "cv_draft" in res_cv.json()

    # 6. Chat with mutation triggering pending_action
    res_save = client.post("/api/v1/agent/chat", json={"query": "Lưu job 1 giúp tôi"}, headers=headers)
    assert res_save.status_code == 200
    assert "pending_action" in res_save.json()
    assert res_save.json()["pending_action"]["tool_name"] == "save_job"

    # 7. Resume action
    res_resume = client.post("/api/v1/agent/resume", json={"thread_id": "test_th_1", "resume_value": True}, headers=headers)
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



