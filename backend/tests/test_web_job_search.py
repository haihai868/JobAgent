"""
Comprehensive tests for IMP-09B: Tavily Web Job Search, Query Builder,
Single-JD URL Filtering, Footer 'Similar Jobs' Noise Sanitizer,
Batch LLM Extraction with Graceful Fallback, Idempotent Upsert,
Hybrid Mode, and /websearch Chatbot AI integration.
"""

import uuid

from app.integrations.search.base import RawWebJobHit
from app.integrations.search.tavily_job_provider import (
    TavilyJobProvider,
    TavilyJobQueryBuilder,
    canonicalize_job_url,
    is_single_jd_url,
)
from app.models.job import Job
from app.models.profile import CandidateProfile
from app.schemas.job import JobSearchRequest
from app.services.job_service import JobService
from app.services.web_job_parser_service import (
    BatchExtractedWebJobs,
    ExtractedWebJobItem,
    WebJobExtractionService,
    sanitize_raw_jd_content,
)
from agent.agents.job_search_agent import extract_search_ctx
from agent.agents.supervisor import supervisor
from agent.tools.search_job import search_jobs_on_web
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage


class _MockTavilyClient:
    def __init__(self, results):
        self._results = results
        self.calls = []

    def search(self, **kwargs):
        self.calls.append(kwargs)
        return {"results": self._results}


def test_ac1_query_builder_and_single_jd_url_filter():
    """AC-1: Query builder merges fields + profile; URL filter rejects listing & blog pages."""
    profile = CandidateProfile(
        user_id=uuid.uuid4(),
        target_roles=["Backend Engineer"],
        skills=[
            {"name": "Python"},
            {"name": "FastAPI"},
            {"name": "Docker"},
            {"name": "Redis"},
        ],
    )
    req = JobSearchRequest(
        query="AI Backend",
        location="Hà Nội",
        experience_level="junior",
        remote=True,
        use_candidate_profile=True,
        search_mode="web",
    )
    built_query = TavilyJobQueryBuilder.build(req, profile=profile)
    assert "AI Backend" in built_query
    assert "Python" in built_query
    assert "FastAPI" in built_query
    assert "Hà Nội" in built_query
    assert "junior" in built_query
    assert "remote" in built_query.lower()

    # Single-JD URLs accepted
    assert is_single_jd_url(
        "https://itviec.com/it-jobs/backend-python-smarttech-1234",
        "Backend Python Developer - SmartTech",
    )
    assert is_single_jd_url(
        "https://topdev.vn/detail-jobs/python-fastapi-engineer-20991",
        "Python FastAPI Engineer | FutureTech",
    )

    # Aggregator listing / blog / category pages rejected
    assert not is_single_jd_url("https://itviec.com/it-jobs", "Việc làm IT mới nhất")
    assert not is_single_jd_url("https://itviec.com/it-jobs/python", "Tuyển dụng 250+ việc làm Python lương cao")
    assert not is_single_jd_url("https://topdev.vn/viec-lam-tai-ha-noi", "Việc làm tại Hà Nội")
    assert not is_single_jd_url("https://example.com/blog/cach-viet-cv-python", "Cách viết CV Python")
    assert not is_single_jd_url("https://topcv.vn/tim-viec-lam-python", "Top 10 việc làm Python")


def test_ac2_sanitize_similar_jobs_footer_noise_and_deterministic_parse(db_session):
    """AC-2: Footer 'Việc làm tương tự' is stripped before skill scanning."""
    noisy_raw = (
        "<h1>Backend Python Engineer at CloudScale</h1>"
        "<p>Location: Ho Chi Minh City. Work with Python, FastAPI, PostgreSQL, and Docker.</p>"
        "<p>Required: 2 năm kinh nghiệm phát triển REST API.</p>"
        "<hr/>"
        "<h3>Việc làm tương tự</h3>"
        "<ul><li>Senior Ruby on Rails Developer - Ruby, PHP, Magento, Laravel</li></ul>"
    )
    clean_text = sanitize_raw_jd_content(noisy_raw)
    assert "FastAPI" in clean_text
    assert "PostgreSQL" in clean_text
    assert "Việc làm tương tự" not in clean_text
    assert "Ruby on Rails" not in clean_text
    assert "Magento" not in clean_text

    hit = RawWebJobHit(
        url="https://itviec.com/it-jobs/backend-python-cloudscale-999?utm_source=tavily",
        canonical_url=canonicalize_job_url("https://itviec.com/it-jobs/backend-python-cloudscale-999?utm_source=tavily"),
        title="Backend Python Engineer - CloudScale | ITViec",
        content=noisy_raw,
        raw_content=noisy_raw,
        source_domain="itviec.com",
        source_label="ITViec (Web)",
    )
    parsed = WebJobExtractionService.extract_batch(db_session, [hit], llm_provider=None)
    assert len(parsed) == 1
    rec = parsed[0]
    assert rec["title"] == "Backend Python Engineer"
    assert rec["company"] == "CloudScale"
    assert rec["location"] == "Ho Chi Minh City"
    norm_canon = set(rec["canonical_skills"])
    assert "python" in norm_canon
    assert "fastapi" in norm_canon
    assert "ruby" not in norm_canon
    assert "magento" not in norm_canon
    assert "php" not in norm_canon


def test_ac3_batch_llm_extraction_gate_and_graceful_fallback(db_session):
    """AC-3: Batch LLM filters is_valid_jd=False; LLM failure falls back cleanly."""
    hits = [
        RawWebJobHit(
            url="https://topdev.vn/detail-jobs/golang-engineer-101",
            canonical_url="https://topdev.vn/detail-jobs/golang-engineer-101",
            title="Golang Microservices Engineer - FinCloud",
            content="Looking for Golang, gRPC, Kafka, Kubernetes engineer in Hanoi.",
            raw_content="Looking for Golang, gRPC, Kafka, Kubernetes engineer in Hanoi.",
            source_domain="topdev.vn",
            source_label="TopDev (Web)",
        ),
        RawWebJobHit(
            url="https://topdev.vn/detail-jobs/summary-guide-102",
            canonical_url="https://topdev.vn/detail-jobs/summary-guide-102",
            title="Career Guide for Developers",
            content="General career overview page discussing tech trends.",
            raw_content="General career overview page discussing tech trends.",
            source_domain="topdev.vn",
            source_label="TopDev (Web)",
        ),
    ]

    class FakeBatchRunner:
        def invoke(self, _messages):
            return BatchExtractedWebJobs(
                jobs=[
                    ExtractedWebJobItem(
                        source_url="https://topdev.vn/detail-jobs/golang-engineer-101",
                        is_valid_jd=True,
                        title="Golang Microservices Engineer",
                        company="FinCloud",
                        location="Hanoi",
                        is_remote=False,
                        required_skills=["Golang", "gRPC", "Kafka"],
                        preferred_skills=["Kubernetes"],
                        experience_level="middle",
                        min_years=2,
                        clean_description="Build high-throughput microservices in Golang with gRPC and Kafka.",
                    ),
                    ExtractedWebJobItem(
                        source_url="https://topdev.vn/detail-jobs/summary-guide-102",
                        is_valid_jd=False,
                        title="Summary Guide",
                        company="",
                    ),
                ]
            )

    class FakeLLM:
        def with_structured_output(self, _schema):
            return FakeBatchRunner()

    parsed_llm = WebJobExtractionService.extract_batch(db_session, hits, llm_provider=FakeLLM())
    assert len(parsed_llm) == 1
    assert parsed_llm[0]["title"] == "Golang Microservices Engineer"
    assert parsed_llm[0]["company"] == "FinCloud"
    assert "golang" in parsed_llm[0]["canonical_skills"]
    assert "kafka" in parsed_llm[0]["canonical_skills"]

    class FailingRunner:
        def invoke(self, _messages):
            raise RuntimeError("LLM timeout")

    class FailingLLM:
        def with_structured_output(self, _schema):
            return FailingRunner()

    fallback_parsed = WebJobExtractionService.extract_batch(db_session, [hits[0]], llm_provider=FailingLLM())
    assert len(fallback_parsed) == 1
    assert "golang" in fallback_parsed[0]["canonical_skills"]


def test_ac4_idempotent_upsert_and_downstream_match_gap_save(client, db_session):
    """AC-4: Re-discovering same canonical URL reuses UUID; Match/Gap/Save work immediately."""
    mock_results = [
        {
            "url": "https://itviec.com/it-jobs/rust-backend-edgecorp-555?utm_source=google",
            "title": "Rust Systems Engineer - EdgeCorp | ITViec",
            "content": "Build network proxies in Rust, Docker, Linux, and Kubernetes. Location: Hanoi.",
            "raw_content": "Build network proxies in Rust, Docker, Linux, and Kubernetes. Location: Hanoi.",
            "score": 0.92,
        }
    ]
    provider1 = TavilyJobProvider(tavily_client=_MockTavilyClient(mock_results))
    uid = uuid.uuid4()

    res1 = JobService.search_jobs(
        db_session,
        uid,
        JobSearchRequest(query="Rust Systems Engineer", search_mode="web", page_size=5),
        web_provider=provider1,
    )
    assert res1.total_items == 1
    job_id_1 = res1.items[0].id
    assert res1.items[0].source == "ITViec (Web)"

    # Second run with different utm_campaign tracking param must update same row without duplicate
    mock_results_2 = [
        {
            "url": "https://itviec.com/it-jobs/rust-backend-edgecorp-555?utm_campaign=retarget",
            "title": "Rust Systems Engineer - EdgeCorp | ITViec",
            "content": "Build network proxies in Rust, Docker, Linux, and Kubernetes. Location: Hanoi.",
            "raw_content": "Build network proxies in Rust, Docker, Linux, and Kubernetes. Location: Hanoi.",
            "score": 0.95,
        }
    ]
    provider2 = TavilyJobProvider(tavily_client=_MockTavilyClient(mock_results_2))
    res2 = JobService.search_jobs(
        db_session,
        uid,
        JobSearchRequest(query="Rust Systems Engineer", search_mode="web", page_size=5),
        web_provider=provider2,
    )
    assert res2.total_items == 1
    assert res2.items[0].id == job_id_1
    assert db_session.query(Job).filter(Job.url == "https://itviec.com/it-jobs/rust-backend-edgecorp-555").count() == 1

    # Register test user & verify downstream match, skill-gap, and saved-jobs APIs work seamlessly on web job UUID
    email = f"webjob_{uuid.uuid4().hex[:6]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!", "full_name": "Web Tester"})
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
    client.put(
        "/api/v1/candidate-profile",
        json={"skills": [{"name": "Docker", "category": "technical"}], "target_roles": ["Systems Engineer"]},
        headers=headers,
    )

    m_res = client.post("/api/v1/analysis/match", json={"job_id": str(job_id_1)}, headers=headers)
    assert m_res.status_code == 200
    assert m_res.json()["score"] >= 15

    g_res = client.post("/api/v1/analysis/skill-gap", json={"job_id": str(job_id_1)}, headers=headers)
    assert g_res.status_code == 200

    s_res = client.post(f"/api/v1/saved-jobs/{job_id_1}", headers=headers)
    assert s_res.status_code in {200, 201}


def test_ac5_hybrid_mode_and_offline_tavily_safety(db_session):
    """AC-5: Hybrid mode skips web when DB suffices, expands when DB lacks results, and fails safely offline."""
    uid = uuid.uuid4()

    # 1. When DB has >= 3 matches, hybrid mode does not hit Tavily
    mock_client_unused = _MockTavilyClient([
        {
            "url": "https://itviec.com/it-jobs/should-not-be-called-1",
            "title": "Unused Job - Nobody",
            "content": "Python developer",
            "raw_content": "Python developer",
        }
    ])
    provider_unused = TavilyJobProvider(tavily_client=mock_client_unused)
    res_broad = JobService.search_jobs(
        db_session,
        uid,
        JobSearchRequest(search_mode="hybrid", page=1, page_size=10),
        web_provider=provider_unused,
    )
    assert res_broad.total_items >= 3
    assert len(mock_client_unused.calls) == 0

    # 2. When DB yields < 3 matches (e.g. niche query 'Elixir Phoenix'), hybrid invokes web provider
    niche_client = _MockTavilyClient([
        {
            "url": "https://glints.com/opportunities/jobs/elixir-phoenix-dev-777",
            "title": "Elixir Phoenix Backend Developer - BeamWorks",
            "content": "Work remotely on distributed Elixir and PostgreSQL services.",
            "raw_content": "Work remotely on distributed Elixir and PostgreSQL services.",
        }
    ])
    niche_provider = TavilyJobProvider(tavily_client=niche_client)
    res_niche = JobService.search_jobs(
        db_session,
        uid,
        JobSearchRequest(query="Elixir Phoenix", search_mode="hybrid", page=1, page_size=10),
        web_provider=niche_provider,
    )
    assert len(niche_client.calls) == 1
    assert any("Elixir Phoenix" in j.title for j in res_niche.items)

    # 3. Offline safety (no TAVILY_API_KEY in TESTING=1) -> zero exceptions
    offline_provider = TavilyJobProvider()
    assert offline_provider.is_configured() is False
    safe_res = JobService.search_jobs(
        db_session,
        uid,
        JobSearchRequest(query="Python", search_mode="web", page_size=5),
    )
    assert safe_res is not None


def test_ac6_chatbot_websearch_routing_and_search_ctx(db_session):
    """AC-6: /websearch slash command invokes search_mode='web' and extract_search_ctx captures search_jobs_on_web results."""
    from unittest.mock import patch
    from app.schemas.job import JobSearchResponse
    from app.services.agent_chat_service import AgentChatService

    uid_obj = uuid.uuid4()
    with patch("app.services.agent_chat_service.JobService.search_jobs") as mock_search:
        mock_search.return_value = JobSearchResponse(items=[], total_items=0, page=1, page_size=5, total_pages=0)
        res = AgentChatService._handle_slash_or_mock_turn(
            db=db_session,
            user_id=uid_obj,
            thread_id=f"th_ws_{uuid.uuid4().hex[:6]}",
            query="/websearch Golang Hanoi",
        )
    assert res is not None
    assert mock_search.call_count == 1
    assert mock_search.call_args.kwargs["request"].search_mode == "web"

    tool_out = search_jobs_on_web.invoke({"target_role": "Python", "page_size": 5})
    assert isinstance(tool_out, dict)
    assert "items" in tool_out

    fake_jid = str(uuid.uuid4())
    fake_messages = [
        AIMessage(
            content="",
            tool_calls=[{"name": "search_jobs_on_web", "args": {"target_role": "Golang"}, "id": "call_1"}],
        ),
        ToolMessage(
            content=f'{{"items": [{{"id": "{fake_jid}", "title": "Golang Dev", "company": "WebCorp"}}]}}',
            tool_call_id="call_1",
        ),
    ]
    ctx = extract_search_ctx(fake_messages)
    assert ctx is not None
    assert ctx["result_job_ids"] == [fake_jid]


def test_bug7b_web_job_parser_long_jd_us_location_and_fallback_flag(db_session):
    """Bug #7b regression: sanitize_raw_jd_content preserves 6500 chars, _infer_location detects US cities, and extract_batch supports fallback_invalid_as_deterministic."""
    from app.services.web_job_parser_service import _infer_location

    long_jd = ("Build scalable Python and AWS microservices architecture. " * 115) + " TailSectionMarkerEnd."
    assert len(long_jd) > 6500
    sanitized = sanitize_raw_jd_content(long_jd)
    assert "TailSectionMarkerEnd" in sanitized

    assert _infer_location("Location: Austin, TX (Hybrid)") == "Austin, TX"
    assert _infer_location("Work from San Francisco, CA or Remote") == "San Francisco, CA"
    assert _infer_location("Fully Remote role") == "Remote"

    class _FalseInvalidLLM:
        def with_structured_output(self, _schema):
            class _Runner:
                def invoke(self, _msgs):
                    return BatchExtractedWebJobs(
                        jobs=[
                            ExtractedWebJobItem(
                                source_url="https://huggingface.co/datasets/cnamuangtoun/resume-job-description-fit#job-hf_test_99",
                                is_valid_jd=False,
                                title="Backend Engineer",
                                company="HF Tech",
                            )
                        ]
                    )

            return _Runner()

    hit = RawWebJobHit(
        url="https://huggingface.co/datasets/cnamuangtoun/resume-job-description-fit#job-hf_test_99",
        canonical_url="https://huggingface.co/datasets/cnamuangtoun/resume-job-description-fit#job-hf_test_99",
        title="Backend Python Engineer - HF Tech",
        content="Austin, TX. Required: Python, FastAPI, PostgreSQL.",
        raw_content="Austin, TX. Required: Python, FastAPI, PostgreSQL.",
        source_domain="huggingface.co",
        source_label="hf_test",
    )

    # Default behavior stays strict (aggregator/invalid rejected)
    default_res = WebJobExtractionService.extract_batch(
        db_session, [hit], llm_provider=_FalseInvalidLLM()
    )
    assert default_res == []

    # When enabled for known single-JD datasets, false is_valid_jd falls back deterministically
    fb_res = WebJobExtractionService.extract_batch(
        db_session, [hit], llm_provider=_FalseInvalidLLM(), fallback_invalid_as_deterministic=True
    )
    assert len(fb_res) == 1
    assert fb_res[0]["location"] == "Austin, TX"
    assert "python" in set(fb_res[0]["canonical_skills"])

