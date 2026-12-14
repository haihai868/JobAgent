"""
Persona definitions and deterministic seeding helpers for JobAgent Evals (IMP-33A).

Loads 20 Hugging Face IT resumes from data/hf_it_benchmark_snapshot.json plus 2 system
states (`COLDSTART_EMPTY` and `GUEST_ANON`), and populates Users, Taxonomy-enriched
CandidateProfiles, and deterministically ordered SavedJobs.
"""

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.security import get_password_hash
from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.saved_job import SavedJob
from app.models.user import User
from app.services.taxonomy_service import TaxonomyService

DATA_DIR = Path(__file__).resolve().parent / "data"
HF_SNAPSHOT_PATH = DATA_DIR / "hf_it_benchmark_snapshot.json"

SYSTEM_EVAL_PERSONAS: Dict[str, Dict[str, Any]] = {
    "COLDSTART_EMPTY": {
        "persona_id": "COLDSTART_EMPTY",
        "is_guest": False,
        "user": {
            "id": "20000000-0000-4000-8000-000000000098",
            "email": "coldstart_eval@jobagent.test",
            "full_name": "Cold Start Candidate",
            "password": "EvalPassword123!",
        },
        "profile": {
            "summary": "",
            "target_roles": [],
            "skills": [],
            "experiences": [],
            "projects": [],
            "educations": [],
            "certifications": [],
            "languages": [],
        },
        "saved_job_external_ids": [],
    },
    "GUEST_ANON": {
        "persona_id": "GUEST_ANON",
        "is_guest": True,
        "user": None,
        "profile": None,
        "saved_job_external_ids": [],
    },
}


@dataclass
class SeededPersona:
    persona_id: str
    is_guest: bool
    user_id: Optional[uuid.UUID]
    email: Optional[str]
    full_name: Optional[str]
    profile_id: Optional[uuid.UUID]
    saved_job_ids: List[uuid.UUID]


def load_personas_spec(path: Path = HF_SNAPSHOT_PATH) -> Dict[str, Dict[str, Any]]:
    """Read the 20 HF IT Resume personas + 2 system personas (COLDSTART_EMPTY, GUEST_ANON)."""
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    resumes = raw.get("resumes") or []
    spec: Dict[str, Dict[str, Any]] = {str(r["persona_id"]): r for r in resumes}
    for sys_id, sys_cfg in SYSTEM_EVAL_PERSONAS.items():
        spec[sys_id] = sys_cfg
    return spec


def seed_personas(
    db: Session,
    jobs_by_external_id: Dict[str, Job],
    personas_spec: Optional[Dict[str, Dict[str, Any]]] = None,
    snapshot_path: Path = HF_SNAPSHOT_PATH,
) -> Dict[str, SeededPersona]:
    """Seed all non-guest personas and their CandidateProfiles + SavedJobs into sandbox DB."""
    spec = personas_spec or load_personas_spec(snapshot_path)
    TaxonomyService.ensure_initialized(db)

    seeded: Dict[str, SeededPersona] = {}
    base_time = datetime(2026, 11, 1, 9, 0, 0, tzinfo=timezone.utc)

    for persona_id, cfg in spec.items():
        if cfg.get("is_guest") or not cfg.get("user"):
            seeded[persona_id] = SeededPersona(
                persona_id=persona_id,
                is_guest=True,
                user_id=None,
                email=None,
                full_name=None,
                profile_id=None,
                saved_job_ids=[],
            )
            continue

        u_cfg = cfg["user"]
        user_uuid = uuid.UUID(str(u_cfg["id"]))
        user = User(
            id=user_uuid,
            email=u_cfg["email"].lower().strip(),
            full_name=u_cfg["full_name"],
            password_hash=get_password_hash(u_cfg["password"]),
            is_active=True,
        )
        db.add(user)
        db.flush()

        p_cfg = cfg.get("profile") or {}
        raw_skills = p_cfg.get("skills") or []
        enriched_skills = (
            TaxonomyService.normalize_skill_items(db, raw_skills, allow_ai_learning=False)
            if raw_skills
            else []
        )

        profile = CandidateProfile(
            user_id=user.id,
            summary=p_cfg.get("summary") or "",
            target_roles=p_cfg.get("target_roles") or [],
            skills=enriched_skills,
            experiences=p_cfg.get("experiences") or [],
            projects=p_cfg.get("projects") or [],
            educations=p_cfg.get("educations") or [],
            certifications=p_cfg.get("certifications") or [],
            languages=p_cfg.get("languages") or [],
        )
        db.add(profile)
        db.flush()

        saved_ids: List[uuid.UUID] = []
        for idx, ext_id in enumerate(cfg.get("saved_job_external_ids") or []):
            job_obj = jobs_by_external_id.get(ext_id)
            if job_obj is None:
                continue
            saved_row = SavedJob(
                user_id=user.id,
                job_id=job_obj.id,
                # Ascending timestamps ensure SavedJob.created_at DESC is strictly deterministic
                created_at=base_time + timedelta(minutes=idx * 10),
            )
            db.add(saved_row)
            saved_ids.append(job_obj.id)

        seeded[persona_id] = SeededPersona(
            persona_id=persona_id,
            is_guest=False,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            profile_id=profile.id,
            saved_job_ids=saved_ids,
        )

    db.commit()
    return seeded
