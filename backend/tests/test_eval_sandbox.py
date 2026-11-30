"""
Offline CI smoke tests for IMP-33A:
Eval Sandbox isolation, 18 Eval Jobs + Taxonomy Traps, 4+1 Personas,
Tavily Snapshot Fixture, Subject/Judge/Embeddings factory, and Ragas compatibility.
"""

from pathlib import Path

from app.integrations.search.tavily_job_provider import TavilyJobProvider
from app.models.job import Job
from app.models.saved_job import SavedJob
from app.schemas.job import JobSearchRequest
from app.services.analysis_service import AnalysisService
from app.services.web_job_parser_service import WebJobExtractionService
from tests.evals.llm_factory import (
    get_eval_embeddings,
    get_judge_llm,
    get_ragas_judge_and_embeddings,
    get_subject_llm,
    resolve_eval_models_config,
)
from tests.evals.sandbox import EvalSandbox, configure_eval_sandbox_env


def test_imp33a_sandbox_seeds_18_jobs_and_5_personas_with_taxonomy_enrichment(db_session):
    sandbox = EvalSandbox()
    state = sandbox.reset_and_seed(db_session)

    # 14 seed + 4 taxonomy traps = 18 jobs
    assert len(state.jobs) == 18
    assert db_session.query(Job).count() == 18
    assert {"ext_001", "ext_trap_a", "ext_trap_b", "ext_trap_c", "ext_trap_d"}.issubset(
        set(state.jobs_by_external_id.keys())
    )

    trap_a = state.jobs_by_external_id["ext_trap_a"]
    trap_b = state.jobs_by_external_id["ext_trap_b"]
    trap_c = state.jobs_by_external_id["ext_trap_c"]
    assert {"relational_database", "cloud_computing", "ci_cd"}.issubset(set(trap_a.canonical_skills or []))
    assert {"mysql", "google_cloud_platform"}.issubset(set(trap_b.canonical_skills or []))

    # 4+1 Personas
    assert set(state.personas.keys()) == {
        "P1_SENIOR_FULL",
        "P2_JUNIOR_GAP",
        "P3_EMPTY_COLDSTART",
        "P4_GUEST",
        "P5_ISOLATION_B",
    }
    p1 = state.personas["P1_SENIOR_FULL"]
    p3 = state.personas["P3_EMPTY_COLDSTART"]
    p4 = state.personas["P4_GUEST"]
    p5 = state.personas["P5_ISOLATION_B"]

    assert p1.user_id is not None and len(p1.saved_job_ids) == 2
    assert p4.is_guest is True and p4.user_id is None and p4.profile_id is None
    assert p5.user_id is not None and len(p5.saved_job_ids) == 1

    # Verify cold-start persona scores at floor 15% on zero-overlap Trap Job C
    cold_match = AnalysisService.analyze_match(db_session, p3.user_id, trap_c.id)
    assert cold_match.score == 15
    assert cold_match.matched_skills == []


def test_imp33a_sandbox_reset_and_env_isolation(db_session, tmp_path, monkeypatch):
    # Verify standalone env helper points exclusively inside sandbox temp dir
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("STORAGE_DIR", raising=False)
    monkeypatch.delenv("AGENT_MEMORY_DB_PATH", raising=False)
    monkeypatch.setenv("TESTING", "1")

    old_db = db_session.bind.url.database
    sandbox_root = tmp_path / "isolated_eval_space"
    env_root = configure_eval_sandbox_env(sandbox_dir=sandbox_root, live_llm=False)

    import os

    assert Path(env_root) == sandbox_root
    assert str(sandbox_root.as_posix()) in os.environ["DATABASE_URL"]
    assert str(sandbox_root) in os.environ["STORAGE_DIR"]
    assert str(sandbox_root) in os.environ["AGENT_MEMORY_DB_PATH"]
    assert "jobagent.db" != Path(os.environ["DATABASE_URL"].replace("sqlite:///", "")).name
    assert old_db is not None

    # Restore conftest TESTING=1 and verify reset clears mutated state
    sandbox = EvalSandbox()
    state = sandbox.reset_and_seed(db_session)
    p2 = state.personas["P2_JUNIOR_GAP"]
    trap_a = state.jobs_by_external_id["ext_trap_a"]
    db_session.add(SavedJob(user_id=p2.user_id, job_id=trap_a.id))
    db_session.commit()
    assert db_session.query(SavedJob).filter(SavedJob.user_id == p2.user_id).count() == 1

    reset_state = sandbox.reset_and_seed(db_session)
    assert db_session.query(SavedJob).filter(SavedJob.user_id == reset_state.personas["P2_JUNIOR_GAP"].user_id).count() == 0


def test_imp33a_tavily_web_fixture_deterministic_and_noise_filtered(db_session):
    sandbox = EvalSandbox()
    state = sandbox.reset_and_seed(db_session)

    provider = TavilyJobProvider(tavily_client=state.tavily_client, api_key="fixture-key")
    req = JobSearchRequest(query="Golang", location="Hanoi", search_mode="web")
    hits = provider.search_raw_jobs(req, max_results=5)
    # Fixture has 3 items for 'golang hanoi', 1 aggregator URL '/it-jobs/golang' must be filtered out
    assert len(hits) == 2
    assert all(not hit.canonical_url.endswith("/it-jobs/golang") for hit in hits)

    parsed = WebJobExtractionService.extract_batch(db_session, hits, llm_provider=None)
    assert len(parsed) == 2
    assert "magento" not in set(parsed[0]["canonical_skills"])
    assert "golang" in set(parsed[0]["canonical_skills"])


def test_imp33a_subject_judge_embeddings_factory_and_ragas_import(monkeypatch):
    import datasets
    import ragas

    assert ragas.__version__
    assert datasets.__version__

    monkeypatch.setenv("EVAL_SUBJECT_PROVIDER", "9router")
    monkeypatch.setenv("EVAL_SUBJECT_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("EVAL_JUDGE_PROVIDER", "openrouter")
    monkeypatch.setenv("EVAL_JUDGE_MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    monkeypatch.setenv("EVAL_EMBEDDING_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")

    cfg = resolve_eval_models_config()
    assert cfg.subject_provider == "9router"
    assert cfg.judge_provider == "openrouter"
    assert cfg.judge_temperature == 0.0
    assert cfg.embedding_provider == "gemini"

    subj_llm = get_subject_llm()
    judge_llm = get_judge_llm()
    embeddings = get_eval_embeddings()
    wrapped_judge, wrapped_emb = get_ragas_judge_and_embeddings()

    assert subj_llm is not None
    assert judge_llm is not None
    assert getattr(judge_llm, "temperature", None) == 0.0
    assert embeddings is not None
    assert wrapped_judge is not None and wrapped_emb is not None
