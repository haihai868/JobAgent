"""
Isolated Python/Pytest Eval Sandbox harness and deterministic Tavily fixture (IMP-33A).

Guarantees complete isolation from production/local DB, SqliteSaver checkpoints,
PersistentLongTermStore, and CV storage, while supporting TESTING=0 for Live LLM runs.
"""

import json
import os
import shutil
import sys
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_DIR = Path(__file__).resolve().parent / "data"
HF_SNAPSHOT_PATH = DATA_DIR / "hf_it_benchmark_snapshot.json"
TAVILY_FIXTURE_PATH = DATA_DIR / "tavily_web_fixture.json"


def configure_eval_sandbox_env(
    sandbox_dir: Optional[Path] = None,
    live_llm: bool = True,
) -> Path:
    """
    Configure isolated environment variables BEFORE importing `app` or `agent`.
    Must be called at entry points of standalone Live Eval scripts so singletons
    (engine, STORAGE_DIR, SqliteSaver, PersistentLongTermStore) never touch real data.
    """
    root = Path(sandbox_dir) if sandbox_dir else Path(tempfile.mkdtemp(prefix="jobagent_eval_"))
    root.mkdir(parents=True, exist_ok=True)
    db_path = root / "eval_jobagent.db"
    mem_path = root / "eval_chat_history.sqlite"
    storage_dir = root / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    os.environ["TESTING"] = "0" if live_llm else "1"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    os.environ["STORAGE_DIR"] = str(storage_dir)
    os.environ["AGENT_MEMORY_DB_PATH"] = str(mem_path)

    backend_dir = str(Path(__file__).resolve().parent.parent.parent)
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
    return root


class FixtureTavilyClient:
    """Deterministic TavilyClient replacement backed by data/tavily_web_fixture.json."""

    def __init__(self, fixture_path: Path = TAVILY_FIXTURE_PATH) -> None:
        with open(fixture_path, "r", encoding="utf-8") as f:
            self._fixtures: Dict[str, List[Dict[str, Any]]] = json.load(f)
        self.calls: List[Dict[str, Any]] = []

    def search(self, query: str = "", **kwargs: Any) -> Dict[str, Any]:
        self.calls.append({"query": query, **kwargs})
        q_lower = (query or "").lower()

        # Match best fixture bucket by keyword overlap
        best_key: Optional[str] = None
        best_score = 0
        for key in self._fixtures:
            tokens = [t for t in key.lower().split() if t]
            hits = sum(1 for tok in tokens if tok in q_lower)
            if hits > best_score:
                best_score = hits
                best_key = key

        results = list(self._fixtures.get(best_key, [])) if best_key else []
        if not results and "results" in self._fixtures:
            results = list(self._fixtures["results"])
        max_results = int(kwargs.get("max_results") or len(results) or 8)
        return {"results": results[:max_results]}


def load_hf_snapshot(path: Path = HF_SNAPSHOT_PATH) -> Dict[str, Any]:
    """Read the frozen Hugging Face IT benchmark snapshot JSON."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_eval_jobs_spec(path: Path = HF_SNAPSHOT_PATH) -> List[Dict[str, Any]]:
    """Read the frozen Hugging Face IT Jobs list from hf_it_benchmark_snapshot.json."""
    snapshot = load_hf_snapshot(path)
    return list(snapshot.get("jobs") or [])


@dataclass
class EvalSandboxState:
    jobs: List[Any]
    jobs_by_external_id: Dict[str, Any]
    personas: Dict[str, Any]
    tavily_client: FixtureTavilyClient


class EvalSandbox:
    """Controls seeding and clean state resets inside an isolated DB + memory sandbox."""

    def __init__(
        self,
        sandbox_dir: Optional[Path] = None,
        owns_dir: bool = False,
    ) -> None:
        self.sandbox_dir = sandbox_dir
        self._owns_dir = owns_dir

    @classmethod
    def create_standalone(cls, live_llm: bool = True) -> "EvalSandbox":
        root = configure_eval_sandbox_env(live_llm=live_llm)
        from app.core.database import Base, engine
        import app.models  # noqa: F401

        Base.metadata.create_all(bind=engine)
        return cls(sandbox_dir=root, owns_dir=True)

    @staticmethod
    def _clear_mutable_state(db: Any) -> None:
        from agent.checkpoint_adapter import get_checkpoint_adapter
        from agent.memory import clear_user_long_term_memory, invalidate_long_term_memory_cache
        from app.models.chat_history import ConversationMessage, ConversationThread
        from app.models.cv import CV
        from app.models.job import Job
        from app.models.notification import Notification
        from app.models.profile import CandidateProfile
        from app.models.refresh_token import RefreshToken
        from app.models.saved_job import SavedJob
        from app.models.user import User

        adapter = get_checkpoint_adapter()
        for tid in adapter.list_thread_ids():
            adapter.delete_thread(tid)

        for user_row in db.query(User.id).all():
            clear_user_long_term_memory(str(user_row[0]))
        invalidate_long_term_memory_cache(None)

        db.query(SavedJob).delete()
        db.query(ConversationMessage).delete()
        db.query(ConversationThread).delete()
        db.query(Notification).delete()
        db.query(CV).delete()
        db.query(RefreshToken).delete()
        db.query(CandidateProfile).delete()
        db.query(User).delete()
        db.query(Job).delete()
        db.commit()

    def reset_and_seed(self, db: Any, snapshot_path: Path = HF_SNAPSHOT_PATH) -> EvalSandboxState:
        """Reset mutable DB/memory state and deterministically seed HF IT Jobs + 20 HF Personas + 2 system states."""
        from app.models.job import Job
        from app.services.taxonomy_service import TaxonomyService
        from tests.evals.personas import seed_personas

        self._clear_mutable_state(db)
        TaxonomyService.ensure_initialized(db)

        jobs_spec = load_eval_jobs_spec(snapshot_path)
        base_time = datetime(2026, 11, 1, 8, 0, 0, tzinfo=timezone.utc)
        jobs: List[Job] = []
        jobs_by_ext: Dict[str, Job] = {}

        for idx, item in enumerate(jobs_spec):
            role_id, canon_skills = TaxonomyService.compute_job_taxonomy_fields(
                db=db,
                title=item["title"],
                required_skills=item.get("required_skills") or [],
                preferred_skills=item.get("preferred_skills") or [],
            )
            job_obj = Job(
                id=uuid.UUID(str(item["id"])),
                source=item["source"],
                external_id=item["external_id"],
                title=item["title"],
                company=item["company"],
                location=item.get("location"),
                employment_type=item.get("employment_type"),
                is_remote=bool(item.get("is_remote", False)),
                salary_min=item.get("salary_min"),
                salary_max=item.get("salary_max"),
                salary_currency=item.get("salary_currency") or "VND",
                description=item.get("description"),
                required_skills=item.get("required_skills") or [],
                preferred_skills=item.get("preferred_skills") or [],
                experience_requirements=item.get("experience_requirements") or {},
                role_id=role_id,
                canonical_skills=canon_skills,
                url=item.get("url"),
                published_at=base_time + timedelta(minutes=idx),
                retrieved_at=base_time + timedelta(minutes=idx),
            )
            db.add(job_obj)
            jobs.append(job_obj)
            jobs_by_ext[item["external_id"]] = job_obj

        db.commit()
        personas = seed_personas(db, jobs_by_ext, snapshot_path=snapshot_path)
        return EvalSandboxState(
            jobs=jobs,
            jobs_by_external_id=jobs_by_ext,
            personas=personas,
            tavily_client=FixtureTavilyClient(),
        )

    def cleanup(self) -> None:
        if self._owns_dir and self.sandbox_dir and self.sandbox_dir.exists():
            shutil.rmtree(self.sandbox_dir, ignore_errors=True)
