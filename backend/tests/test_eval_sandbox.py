"""
Offline CI smoke tests for IMP-33A (HF Open-Source Benchmark Edition):
Eval Sandbox isolation, 33 HF IT Jobs (18 test + 15 train_extra),
20 HF IT Resumes + COLDSTART_EMPTY + GUEST_ANON, Tavily Snapshot Fixture,
Subject/Judge/Embeddings factory, and Ragas compatibility.
"""

import os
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
from tests.evals.sandbox import EvalSandbox, configure_eval_sandbox_env, load_hf_snapshot


def test_imp33a_sandbox_seeds_hf_jobs_and_personas_with_taxonomy_enrichment(db_session):
    sandbox = EvalSandbox()
    state = sandbox.reset_and_seed(db_session)
    snap = load_hf_snapshot()
    expected_jobs_total = snap["metadata"]["counts"]["jobs_total"]

    assert len(state.jobs) == expected_jobs_total
    assert expected_jobs_total >= 30
    assert db_session.query(Job).count() == expected_jobs_total
    assert {"hf_test_01", "hf_test_14", "hf_test_16", "hf_train_01"}.issubset(
        set(state.jobs_by_external_id.keys())
    )

    sample_job = state.jobs_by_external_id["hf_test_04"]
    assert {"docker", "kubernetes"}.issubset(set(sample_job.canonical_skills or []))

    expected_personas = {f"HF_RES_{i:02d}" for i in range(1, 21)} | {"COLDSTART_EMPTY", "GUEST_ANON"}
    assert set(state.personas.keys()) == expected_personas

    hf01 = state.personas["HF_RES_01"]
    hf02 = state.personas["HF_RES_02"]
    cold = state.personas["COLDSTART_EMPTY"]
    guest = state.personas["GUEST_ANON"]

    assert hf01.user_id is not None and len(hf01.saved_job_ids) == 2
    assert hf02.user_id is not None and len(hf02.saved_job_ids) == 1
    assert guest.is_guest is True and guest.user_id is None and guest.profile_id is None

    # Cold-start persona scores at floor 15% with zero matched skills
    cold_match = AnalysisService.analyze_match(db_session, cold.user_id, state.jobs_by_external_id["hf_test_04"].id)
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

    assert Path(env_root) == sandbox_root
    assert str(sandbox_root.as_posix()) in os.environ["DATABASE_URL"]
    assert str(sandbox_root) in os.environ["STORAGE_DIR"]
    assert str(sandbox_root) in os.environ["AGENT_MEMORY_DB_PATH"]
    assert "jobagent.db" != Path(os.environ["DATABASE_URL"].replace("sqlite:///", "")).name
    assert old_db is not None

    # Restore conftest TESTING=1 and verify reset clears mutated state
    sandbox = EvalSandbox()
    state = sandbox.reset_and_seed(db_session)
    hf03 = state.personas["HF_RES_03"]
    target_job = state.jobs_by_external_id["hf_test_01"]
    assert db_session.query(SavedJob).filter(SavedJob.user_id == hf03.user_id).count() == 0

    db_session.add(SavedJob(user_id=hf03.user_id, job_id=target_job.id))
    db_session.commit()
    assert db_session.query(SavedJob).filter(SavedJob.user_id == hf03.user_id).count() == 1

    reset_state = sandbox.reset_and_seed(db_session)
    assert db_session.query(SavedJob).filter(SavedJob.user_id == reset_state.personas["HF_RES_03"].user_id).count() == 0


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
    monkeypatch.setenv("EVAL_SUBJECT_MODEL", "gemini-3.5-flash-lite")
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
