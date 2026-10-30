import uuid
import pytest
from app.models.job import Job
from app.models.profile import CandidateProfile
from app.services.job_service import JobService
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
    assert "✅" in cmd_clear.update["messages"][0].content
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


