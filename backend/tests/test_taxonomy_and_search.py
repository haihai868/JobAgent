"""
Comprehensive tests for IMP-27: Lightcast Open Skills Free Taxonomy,
In-Memory O(1) Cache, On-the-fly Self-Learning (AI_EXTRACTED),
Pre-parsed Single-SQL Search, and 3-Tier Hierarchical Matching.
"""

import time
import uuid
from unittest.mock import MagicMock

from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.taxonomy import TaxonomyAlias, TaxonomySkill
from app.models.user import User
from app.schemas.job import JobSearchRequest
from app.services.analysis_service import AnalysisService
from app.services.job_service import JobService
from app.services.taxonomy_service import (
    BatchDiscoveredSkills,
    DiscoveredSkillClassification,
    TaxonomyService,
)
from app.integrations.taxonomy.lightcast_client import LightcastOpenSkillClient


def test_ac1_in_memory_o1_normalization(db_session):
    """AC-1: Verify O(1) In-Memory alias lookup with Lightcast KS IDs & sub-millisecond speed."""
    TaxonomyService.ensure_initialized(db_session)

    expected_cases = [
        ("K8s", "kubernetes", "containers_orchestration"),
        ("React.js 18", "react", "frontend_frameworks"),
        ("Postgres", "postgresql", "relational_databases"),
        ("Golang", "golang", "programming_languages"),
        ("Lang-Graph", "langgraph", "llm_genai_agentic"),
    ]

    for raw, exp_canonical, exp_cat in expected_cases:
        dto = TaxonomyService.resolve_skill(raw, db=db_session, allow_ai_learning=False)
        assert dto.canonical_name == exp_canonical
        assert dto.category_id == exp_cat
        assert dto.taxonomy_id is not None and dto.taxonomy_id.startswith("KS")

    # Measure lookup throughput (1,000 lookups should execute in well under 100ms total)
    t0 = time.perf_counter()
    for _ in range(200):
        for raw, _, _ in expected_cases:
            TaxonomyService.resolve_skill(raw, allow_ai_learning=False)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert (elapsed_ms / 1000) < 1.0


def test_ac2_on_the_fly_self_learning_ai_extracted(db_session):
    """AC-2: Unknown skills are learned on-the-fly (`AI_EXTRACTED`), persisted to DB, and cached in RAM."""
    TaxonomyService.ensure_initialized(db_session)

    # 1. Heuristic offline learning for DeepSeek-R1
    dto1 = TaxonomyService.resolve_skill("DeepSeek-R1", db=db_session, allow_ai_learning=True)
    assert dto1.canonical_name == "deepseek_r1"
    assert dto1.category_id == "llm_genai_agentic"
    assert dto1.source == "AI_EXTRACTED"
    assert dto1.is_hot_tech is True

    db_skill = db_session.query(TaxonomySkill).filter(TaxonomySkill.canonical_name == "deepseek_r1").first()
    assert db_skill is not None
    assert db_skill.source == "AI_EXTRACTED"
    db_alias = db_session.query(TaxonomyAlias).filter(TaxonomyAlias.skill_id == db_skill.id).first()
    assert db_alias is not None

    # Subsequent lookup hits RAM cache immediately even without allow_ai_learning
    cached_dto1 = TaxonomyService.resolve_skill("DeepSeek-R1", allow_ai_learning=False)
    assert cached_dto1.canonical_name == "deepseek_r1"
    assert cached_dto1.source == "AI_EXTRACTED"

    # 2. Mock LLM structured classification learning for AstroJS
    mock_structured = MagicMock()
    mock_structured.invoke.return_value = BatchDiscoveredSkills(
        items=[
            DiscoveredSkillClassification(
                raw_name="AstroJS",
                canonical_name="astrojs",
                display_name="Astro.js",
                category_id="frontend_frameworks",
                category="technical",
                is_hot_tech=True,
            )
        ]
    )
    mock_llm = MagicMock()
    mock_llm.with_structured_output.return_value = mock_structured

    dto2 = TaxonomyService.resolve_skill(
        "AstroJS", db=db_session, allow_ai_learning=True, llm_provider=mock_llm
    )
    assert dto2.canonical_name == "astrojs"
    assert dto2.display_name == "Astro.js"
    assert dto2.category_id == "frontend_frameworks"
    assert dto2.source == "AI_EXTRACTED"
    mock_structured.invoke.assert_called_once()


def test_ac3_single_sql_skill_and_role_search(db_session):
    """AC-3: Pre-parsed Taxonomy + Single-SQL search resolves aliases, mixed role+skill, and avoids 'java' vs 'javascript' bug."""
    TaxonomyService.ensure_initialized(db_session)
    uid = uuid.uuid4()

    # Ensure distinct Java, JavaScript, Kubernetes, and React jobs exist (self-contained test isolation)
    java_role, java_canon = TaxonomyService.compute_job_taxonomy_fields(
        db_session, "Java Backend Developer", ["Java", "Spring Boot"], ["Docker"]
    )
    js_role, js_canon = TaxonomyService.compute_job_taxonomy_fields(
        db_session, "Frontend JavaScript Engineer", ["JavaScript", "HTML"], []
    )
    k8s_role, k8s_canon = TaxonomyService.compute_job_taxonomy_fields(
        db_session, "Backend Python Kubernetes Engineer", ["Python", "Kubernetes"], ["Docker"]
    )
    react_role, react_canon = TaxonomyService.compute_job_taxonomy_fields(
        db_session, "Frontend React Developer", ["React", "TypeScript"], []
    )
    java_job = Job(
        source="TestSeed",
        external_id=f"java_{uuid.uuid4().hex[:6]}",
        title="Java Backend Developer",
        company="JavaCorp",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=False,
        description="Build enterprise APIs using Java and Spring Boot.",
        required_skills=["Java", "Spring Boot"],
        preferred_skills=["Docker"],
        role_id=java_role,
        canonical_skills=java_canon,
    )
    js_job = Job(
        source="TestSeed",
        external_id=f"js_{uuid.uuid4().hex[:6]}",
        title="Frontend JavaScript Engineer",
        company="JSCorp",
        location="Ho Chi Minh City",
        employment_type="Full-time",
        is_remote=True,
        description="Build web apps with JavaScript.",
        required_skills=["JavaScript", "HTML"],
        preferred_skills=[],
        role_id=js_role,
        canonical_skills=js_canon,
    )
    k8s_job = Job(
        source="TestSeed",
        external_id=f"k8s_{uuid.uuid4().hex[:6]}",
        title="Backend Python Kubernetes Engineer",
        company="CloudScale",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=False,
        description="Build microservices with Python and Kubernetes.",
        required_skills=["Python", "Kubernetes"],
        preferred_skills=["Docker"],
        role_id=k8s_role,
        canonical_skills=k8s_canon,
    )
    react_job = Job(
        source="TestSeed",
        external_id=f"react_{uuid.uuid4().hex[:6]}",
        title="Frontend React Developer",
        company="UILabs",
        location="Ho Chi Minh City",
        employment_type="Full-time",
        is_remote=True,
        description="Build SaaS UI with React and TypeScript.",
        required_skills=["React", "TypeScript"],
        preferred_skills=[],
        role_id=react_role,
        canonical_skills=react_canon,
    )
    db_session.add_all([java_job, js_job, k8s_job, react_job])
    db_session.commit()

    # 1. Alias search: skills=["k8s"] must find jobs requiring/preferring Kubernetes
    res_k8s = JobService.search_jobs(db_session, uid, JobSearchRequest(skills=["k8s"], page_size=50))
    assert res_k8s.total_items >= 1
    assert any("Kubernetes" in (j.required_skills + j.preferred_skills) for j in res_k8s.items)

    # 2. Natural combined query: target_role="backend reactjs" finds Backend & React jobs
    res_combo = JobService.search_jobs(db_session, uid, JobSearchRequest(target_role="backend reactjs", page_size=50))
    titles = [j.title for j in res_combo.items]
    assert any("Backend" in t or "Python" in t for t in titles)
    assert any("React" in t for t in titles)

    # 3. Exact boundary safety: searching skills=["java"] must NOT match job with only JavaScript
    res_java = JobService.search_jobs(db_session, uid, JobSearchRequest(skills=["java"], page_size=50))
    matched_ids = {str(j.id) for j in res_java.items}
    assert str(java_job.id) in matched_ids
    assert str(js_job.id) not in matched_ids


def test_ac4_umbrella_category_matching_095(db_session):
    """AC-4: Candidate with 'PostgreSQL' matches JD requiring parent 'Relational Database' / 'SQL Database' at 0.95 weight."""
    TaxonomyService.ensure_initialized(db_session)

    user = User(
        email=f"umbrella_{uuid.uuid4().hex[:6]}@example.com",
        password_hash="hashed",
        full_name="Umbrella Tester",
    )
    db_session.add(user)
    db_session.commit()

    profile = CandidateProfile(
        user_id=user.id,
        summary="Backend engineer",
        target_roles=["Backend Developer"],
        skills=[{"name": "PostgreSQL", "category": "technical"}],
        experiences=[{"company": "ABC", "role": "Dev"}],
        projects=[{"name": "DB App"}],
    )
    job = Job(
        source="TestSeed",
        external_id=f"umb_{uuid.uuid4().hex[:6]}",
        title="Backend Developer",
        company="DataCorp",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=False,
        description="Maintain enterprise databases.",
        required_skills=["Relational Database", "SQL Database"],
        preferred_skills=[],
        canonical_skills=["relational_database"],
    )
    db_session.add_all([profile, job])
    db_session.commit()

    match_res = AnalysisService.analyze_match(db_session, user.id, job.id)
    assert "Relational Database" in match_res.matched_skills
    assert "SQL Database" in match_res.matched_skills
    assert len(match_res.missing_skills) == 0
    assert any("Hierarchical Match 95%" in s for s in match_res.strengths)
    # 0.95 * 55 (~52.25) + 15 pref fallback + 13 role + 8 readiness -> high score >= 80
    assert match_res.score >= 80

    gap_res = AnalysisService.analyze_skill_gap(db_session, user.id, job.id)
    assert len(gap_res.critical_gaps) == 0


def test_ac5_sibling_tech_equivalence_070(db_session):
    """AC-5: Candidate with 'PostgreSQL' gets 0.70 credit for JD requiring 'MySQL' & downgraded gap severity."""
    TaxonomyService.ensure_initialized(db_session)

    u_sibling = User(
        email=f"sib_{uuid.uuid4().hex[:6]}@example.com",
        password_hash="hashed",
        full_name="Sibling User",
    )
    u_none = User(
        email=f"none_{uuid.uuid4().hex[:6]}@example.com",
        password_hash="hashed",
        full_name="Unrelated User",
    )
    db_session.add_all([u_sibling, u_none])
    db_session.commit()

    p_sibling = CandidateProfile(
        user_id=u_sibling.id,
        summary="DB Engineer",
        target_roles=["Software Engineer"],
        skills=[{"name": "PostgreSQL", "category": "technical"}],
    )
    p_none = CandidateProfile(
        user_id=u_none.id,
        summary="UI Designer",
        target_roles=["Software Engineer"],
        skills=[{"name": "Figma", "category": "technical"}],
    )
    job = Job(
        source="TestSeed",
        external_id=f"sib_{uuid.uuid4().hex[:6]}",
        title="Software Engineer",
        company="MySQLCorp",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=False,
        description="Work with MySQL databases.",
        required_skills=["MySQL"],
        preferred_skills=[],
        canonical_skills=["mysql"],
    )
    db_session.add_all([p_sibling, p_none, job])
    db_session.commit()

    res_sibling = AnalysisService.analyze_match(db_session, u_sibling.id, job.id)
    res_none = AnalysisService.analyze_match(db_session, u_none.id, job.id)

    # Sibling user receives 0.70 * 55 = ~38.5 extra points compared to unrelated user
    assert res_sibling.score > res_none.score + 30
    assert any("PostgreSQL" in g and "70%" in g for g in res_sibling.skill_gaps)

    gap_res = AnalysisService.analyze_skill_gap(db_session, u_sibling.id, job.id)
    # Downgraded from critical_gaps to important_gaps
    assert len(gap_res.critical_gaps) == 0
    assert any(
        g.skill == "MySQL" and "Important (Chuyển đổi nhanh từ PostgreSQL)" in g.importance
        for g in gap_res.important_gaps
    )


def test_ac6_lightcast_free_api_client_modes(db_session):
    """AC-6: Verify LightcastOpenSkillClient supports offline_seed_mode and live OAuth2 emsi_open sync."""
    TaxonomyService.ensure_initialized(db_session)

    # 1. Offline mode (TESTING=1 / no explicit credentials)
    offline_client = LightcastOpenSkillClient()
    assert offline_client.is_configured() is False
    offline_res = offline_client.sync_to_db(db_session, query="Rust")
    assert offline_res == {"mode": "offline_seed_mode", "synced_count": 0}

    # 2. Mocked Live OAuth2 + Skills fetch mode
    mock_http = MagicMock()
    auth_resp = MagicMock()
    auth_resp.json.return_value = {"access_token": "mock_emsi_token", "expires_in": 3600}
    skills_resp = MagicMock()
    skills_resp.json.return_value = {
        "data": [
            {
                "id": "KS_TEST_BUN_001",
                "name": "Bun Runtime",
                "type": {"id": "ST1"},
                "category": {"name": "Information Technology"},
                "subcategory": {"name": "Backend Frameworks"},
            }
        ]
    }
    mock_http.post.return_value = auth_resp
    mock_http.get.return_value = skills_resp

    live_client = LightcastOpenSkillClient(
        client_id="demo_client",
        client_secret="demo_secret",
        http_client=mock_http,
    )
    assert live_client.is_configured() is True
    live_res = live_client.sync_to_db(db_session, query="Bun", limit=10)
    assert live_res == {"mode": "live_api", "synced_count": 1}

    # Verify OAuth2 scope was 'emsi_open' and skill persisted to DB
    post_call = mock_http.post.call_args
    assert post_call.kwargs["data"]["scope"] == "emsi_open"
    persisted = db_session.query(TaxonomySkill).filter(TaxonomySkill.canonical_name == "bun_runtime").first()
    assert persisted is not None
    assert persisted.taxonomy_id == "KS_TEST_BUN_001"
    assert persisted.source == "LIGHTCAST_OPEN"


def test_ac7_profile_update_enriches_taxonomy_fields(client):
    """AC-7: PUT /api/v1/candidate-profile normalizes skills while preserving display names."""
    email = f"prof_tax_{uuid.uuid4().hex[:6]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!", "full_name": "Tax Tester"})
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    update_res = client.put(
        "/api/v1/candidate-profile",
        json={
            "skills": [
                {"name": "K8s", "level": "intermediate"},
                {"name": "React.js 18", "level": "advanced"},
            ]
        },
        headers=headers,
    )
    assert update_res.status_code == 200
    skills = update_res.json()["skills"]
    assert len(skills) == 2

    assert skills[0]["name"] == "K8s"
    assert skills[0]["canonical_name"] == "kubernetes"
    assert skills[0]["category_id"] == "containers_orchestration"
    assert skills[0]["is_hot_tech"] is True
    assert skills[0]["taxonomy_id"].startswith("KS")

    assert skills[1]["name"] == "React.js 18"
    assert skills[1]["canonical_name"] == "react"
    assert skills[1]["category_id"] == "frontend_frameworks"
    assert skills[1]["is_hot_tech"] is True


def test_search_jobs_normalizes_remote_location_text(db_session):
    """Verify remote-only location strings map to is_remote=True instead of filtering Job.location."""
    TaxonomyService.ensure_initialized(db_session)
    job = Job(
        source="TestSeed",
        external_id=f"rem_{uuid.uuid4().hex[:6]}",
        title="Lead Data Engineer",
        company="RemoteCorp",
        location="Remote",
        employment_type="Full-time",
        is_remote=True,
        description="Remote Python and AWS data pipelines.",
        required_skills=["Python"],
        preferred_skills=[],
        canonical_skills=["python"],
    )
    db_session.add(job)
    db_session.commit()

    res = JobService.search_jobs(
        db=db_session,
        user_id=uuid.uuid4(),
        request=JobSearchRequest(skills=["Python"], location="Remote hoàn toàn"),
        compact=True,
    )
    assert res.total_items >= 1
    assert any(item.id == job.id for item in res.items)

    # Qualified location like 'Remote (Vietnam)' should still filter by location text
    res_qualified = JobService.search_jobs(
        db=db_session,
        user_id=uuid.uuid4(),
        request=JobSearchRequest(skills=["Python"], location="Remote (Vietnam)"),
        compact=True,
    )
    assert all(item.id != job.id for item in res_qualified.items)


def test_enriched_lightcast_seed_integrity_and_enterprise_skills(db_session):
    """Verify expanded offline Lightcast seed integrity (>= 200 skills, clean aliases) and enterprise non-sibling rule."""
    import json
    from app.services.taxonomy_service import SKILLS_SEED_PATH, TaxonomyService, clean_lookup_key

    seed_data = json.loads(SKILLS_SEED_PATH.read_text(encoding="utf-8"))
    assert len(seed_data) >= 200

    seen_ids = set()
    seen_canon = set()
    seen_aliases = {}
    for item in seed_data:
        tid = item["taxonomy_id"]
        canon = item["canonical_name"]
        assert tid.startswith("KS") and len(tid) >= 16
        assert tid not in seen_ids, f"Duplicate taxonomy_id: {tid}"
        assert canon not in seen_canon, f"Duplicate canonical_name: {canon}"
        seen_ids.add(tid)
        seen_canon.add(canon)

        for raw_al in item.get("aliases") or []:
            key = clean_lookup_key(raw_al)
            assert len(key) >= 2, f"Ambiguous <2-char alias '{raw_al}' -> '{key}' in {canon}"
            if key in seen_aliases:
                assert seen_aliases[key] == canon, (
                    f"Duplicate alias '{key}' between {seen_aliases[key]} and {canon}"
                )
            seen_aliases[key] = canon

    # Must not pre-seed terms specifically tested as unknown in test_ac2 / test_ac6
    assert not ({"deepseek_r1", "astrojs", "bun_runtime"} & seen_canon)

    TaxonomyService.ensure_initialized(db_session)
    expected_resolutions = [
        ("PHP", "php"),
        ("Laravel", "laravel"),
        ("Ruby on Rails", "ruby_on_rails"),
        ("Scala", "scala"),
        ("Snowflake", "snowflake"),
        ("Databricks", "databricks"),
        ("Tableau", "tableau"),
        ("Power BI", "power_bi"),
        ("Selenium", "selenium"),
        ("Cypress", "cypress"),
        ("SAP ERP", "sap_erp"),
        ("Salesforce", "salesforce"),
        ("ServiceNow", "servicenow"),
        ("SharePoint", "sharepoint"),
        ("Spring Boot", "spring_boot"),
        ("Datadog", "datadog"),
        ("Splunk", "splunk"),
        ("ArgoCD", "argocd"),
    ]
    for raw_name, exp_canon in expected_resolutions:
        dto = TaxonomyService.resolve_skill(raw_name, db=db_session, allow_ai_learning=False)
        assert dto.canonical_name == exp_canon, f"Expected {exp_canon} for {raw_name}, got {dto.canonical_name}"
        assert dto.source == "LIGHTCAST_OPEN"

    # enterprise_platforms must NOT trigger Tier-3 0.70 sibling matching between unrelated platforms
    user_dtos = TaxonomyService.build_user_skill_dtos(["Salesforce"], db=db_session)
    sap_match = TaxonomyService.match_skill_hierarchical("SAP ERP", user_dtos, db=db_session)
    assert sap_match.match_tier == "missing"

