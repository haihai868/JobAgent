"""Offline regression tests for Phase 1 (P0) Agent Audit Fixes (AUD-01..AUD-04)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import HumanMessage

from agent.agents.job_search_agent import JOB_SEARCH_PROMPT
from agent.agents.supervisor import Route, supervisor
from agent.tools.db_tools import get_saved_jobs, update_user_profile_by_id
from agent.tools.search_job import JobSearchToolInput, search_jobs_in_db
from app.core.exceptions import UnauthorizedError
from app.core.security import get_password_hash
from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.user import User
from app.schemas.job import JobSearchRequest
from app.services.agent_chat_service import AgentChatService
from app.services.job_service import JobService
from app.services.taxonomy_service import TaxonomyService


def _create_user(db_session, prefix: str = "p0") -> User:
    user = User(
        email=f"{prefix}_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=get_password_hash("Password123!"),
        full_name=f"{prefix} User",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _skill_by_key(skills: list[dict], name_sub: str) -> dict | None:
    needle = name_sub.lower()
    for sk in skills:
        if str(sk.get("name", "")).lower() == needle or str(sk.get("canonical_name", "")).lower() == needle:
            return sk
    return None


def test_aud01_update_profile_add_skills_preserves_existing_metadata(db_session):
    """AUD-01: Adding skills via add_skills preserves all prior skills and level/years/taxonomy metadata."""
    user = _create_user(db_session, "aud01_add")
    TaxonomyService.ensure_initialized(db_session)
    py_norm = TaxonomyService.normalize_skill_items(
        db_session,
        [{"name": "Python", "level": "senior", "years": 4}],
        allow_ai_learning=False,
    )[0]
    sql_norm = TaxonomyService.normalize_skill_items(
        db_session,
        [{"name": "PostgreSQL", "level": "intermediate", "years": 2}],
        allow_ai_learning=False,
    )[0]

    profile = CandidateProfile(
        user_id=user.id,
        summary="Backend engineer",
        target_roles=["Backend Developer"],
        skills=[py_norm, sql_norm],
    )
    db_session.add(profile)
    db_session.commit()

    res = update_user_profile_by_id.invoke(
        {
            "user_id": str(user.id),
            "add_skills": ["FastAPI", "Pytest"],
        }
    )
    assert "error" not in res
    updated_skills = res["skills"]
    assert len(updated_skills) == 4

    py_after = _skill_by_key(updated_skills, "python")
    sql_after = _skill_by_key(updated_skills, "postgresql")
    assert py_after is not None
    assert py_after["level"] == "senior"
    assert py_after["years"] == 4
    assert py_after["taxonomy_id"] == py_norm["taxonomy_id"]
    assert sql_after is not None
    assert sql_after["level"] == "intermediate"
    assert sql_after["years"] == 2
    assert _skill_by_key(updated_skills, "fastapi") is not None
    assert _skill_by_key(updated_skills, "pytest") is not None


def test_aud01_update_profile_default_merge_and_remove_and_replace(db_session):
    """AUD-01: skills defaults to merge_mode='merge', supports remove_skills/roles, replace, and safe UUID error."""
    user = _create_user(db_session, "aud01_merge")
    TaxonomyService.ensure_initialized(db_session)
    py_norm = TaxonomyService.normalize_skill_items(
        db_session,
        [{"name": "Python", "level": "senior", "years": 5}],
        allow_ai_learning=False,
    )[0]
    profile = CandidateProfile(
        user_id=user.id,
        summary="",
        target_roles=["Backend Developer"],
        skills=[py_norm],
    )
    db_session.add(profile)
    db_session.commit()

    # 1. Passing `skills=["Docker"]` with default merge_mode="merge" keeps Python intact
    res_merge = update_user_profile_by_id.invoke({"user_id": str(user.id), "skills": ["Docker"]})
    assert _skill_by_key(res_merge["skills"], "python") is not None
    assert _skill_by_key(res_merge["skills"], "python")["level"] == "senior"
    assert _skill_by_key(res_merge["skills"], "docker") is not None

    # 2. Removing Python + adding/removing target roles
    res_mod = update_user_profile_by_id.invoke(
        {
            "user_id": str(user.id),
            "remove_skills": ["Python"],
            "add_target_roles": ["Platform Engineer"],
            "remove_target_roles": ["backend developer"],
        }
    )
    assert _skill_by_key(res_mod["skills"], "python") is None
    assert _skill_by_key(res_mod["skills"], "docker") is not None
    assert res_mod["target_roles"] == ["Platform Engineer"]

    # 3. Explicit replace overwrites list cleanly
    res_replace = update_user_profile_by_id.invoke(
        {"user_id": str(user.id), "skills": ["Go"], "merge_mode": "replace"}
    )
    assert len(res_replace["skills"]) == 1
    assert _skill_by_key(res_replace["skills"], "go") is not None

    # 4. get_saved_jobs returns structured error instead of stacktrace on bad UUID
    bad_saved = get_saved_jobs.invoke({"user_id": "not-a-valid-uuid"})
    assert "error" in bad_saved
    assert "UUID" in bad_saved["error"]


def test_aud02_stateless_thread_none_clarify_never_echoes(db_session):
    """AUD-02: Missing thread_id / stateless clarify never triggers interrupt echo, and Guest handle_chat raises 401."""
    user = _create_user(db_session, "aud02_auth")

    # 1. Guest (current_user=None) is blocked with UnauthorizedError
    with pytest.raises(UnauthorizedError):
        AgentChatService.handle_chat(
            db=db_session,
            request=SimpleNamespace(query="Tìm việc giúp mình", thread_id=None),
            current_user=None,
            llm_configured=False,
        )

    # 2. Authenticated user with thread_id=None hitting `clarify` in supervisor routes safely to responder
    fake_route = Route(
        next="clarify",
        is_multi_intent=False,
        missing_fields=["vị trí", "địa điểm"],
        reason="Missing search criteria",
    )
    with patch("agent.agents.supervisor.supervisor_llm") as mock_sup_llm:
        mock_sup_llm.invoke.return_value = fake_route
        cmd = supervisor(
            {
                "messages": [HumanMessage(content="Tìm việc giúp mình")],
                "user_query": "Tìm việc giúp mình",
                "user_id": str(user.id),
                "thread_id": None,
                "hops": 0,
            }
        )
    assert cmd.goto == "responder"
    assert cmd.update["next"] == "FINISH"
    assert cmd.update["messages"][-1].name == "responder"
    assert "vị trí" in cmd.update["messages"][-1].content
    assert cmd.update["messages"][-1].content != "Tìm việc giúp mình"

    # 3. Secondary defense in dispatch_chat_turn if stateless_runner still returns __interrupt__
    fake_stateless = MagicMock()
    fake_stateless.invoke.return_value = {
        "messages": [HumanMessage(content="Tìm việc")],
        "__interrupt__": [SimpleNamespace(value={"message": "Bạn muốn tìm vị trí nào?", "missing_fields": ["vị trí"]})],
    }
    res = AgentChatService.dispatch_chat_turn(
        db=db_session,
        request=SimpleNamespace(query="Tìm việc", thread_id=None),
        current_user=user,
        llm_configured=True,
        stateless_runner=fake_stateless,
    )
    assert res.final_answer == "Bạn muốn tìm vị trí nào?"


def test_aud03_skills_match_mode_all_vs_any_and_relevance_ranking(db_session):
    """AUD-03: skills_match_mode supports 'all' (AND) vs 'any' (OR) and ranks by relevance score."""
    user = _create_user(db_session, "aud03_search")
    TaxonomyService.ensure_initialized(db_session)
    base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)

    jobs_spec = [
        ("aud03_3of3", "Platform Architect", ["Docker", "Kubernetes", "Google Cloud Platform"], base_time),
        ("aud03_2of2", "DevOps Engineer", ["Docker", "Kubernetes"], base_time + timedelta(hours=1)),
        ("aud03_docker", "Docker Admin", ["Docker"], base_time + timedelta(hours=2)),
        ("aud03_gcp_newest", "Cloud GCP Specialist", ["Google Cloud Platform"], base_time + timedelta(hours=3)),
    ]
    for ext_id, title, skills, created_at in jobs_spec:
        role_id, canon_skills = TaxonomyService.compute_job_taxonomy_fields(
            db=db_session,
            title=title,
            required_skills=skills,
            preferred_skills=[],
        )
        db_session.add(
            Job(
                source="HFTest",
                external_id=ext_id,
                title=title,
                company="CloudCo",
                location="Remote",
                employment_type="Full-time",
                is_remote=True,
                description=f"{title} role requiring {', '.join(skills)}",
                required_skills=skills,
                preferred_skills=[],
                canonical_skills=canon_skills,
                role_id=role_id,
                created_at=created_at,
            )
        )
    db_session.commit()

    # 1. Exact AND: Docker + Kubernetes returns ONLY jobs containing both skills
    res_and = JobService.search_jobs(
        db=db_session,
        user_id=user.id,
        request=JobSearchRequest(
            skills=["Docker", "Kubernetes"],
            skills_match_mode="all",
            location="Remote",
            search_mode="db",
            page_size=10,
        ),
    )
    and_titles = [item.title for item in res_and.items if item.company == "CloudCo"]
    assert set(and_titles) == {"Platform Architect", "DevOps Engineer"}
    assert "Docker Admin" not in [item.title for item in res_and.items]
    assert "Cloud GCP Specialist" not in [item.title for item in res_and.items]

    # 2. Missing combination in AND mode does NOT silently fall back to OR
    res_empty_and = JobService.search_jobs(
        db=db_session,
        user_id=user.id,
        request=JobSearchRequest(
            skills=["Docker", "Rust"],
            skills_match_mode="all",
            location="Remote",
            search_mode="db",
            page_size=10,
        ),
    )
    assert not any(item.company == "CloudCo" for item in res_empty_and.items)

    # 3. OR / mixed query with relevance ranking puts 3/3 first, 2/3 second, 1/3 after despite newest GCP
    res_or_ranked = JobService.search_jobs(
        db=db_session,
        user_id=user.id,
        request=JobSearchRequest(
            skills=["Docker", "Kubernetes", "Google Cloud Platform"],
            skills_match_mode="any",
            location="Remote",
            search_mode="db",
            page_size=20,
        ),
    )
    cloudco_ranked = [item.title for item in res_or_ranked.items if item.company == "CloudCo"]
    assert cloudco_ranked[:2] == ["Platform Architect", "DevOps Engineer"]
    assert set(cloudco_ranked[2:]) == {"Docker Admin", "Cloud GCP Specialist"}

    # 4. use_candidate_profile=True with no explicit skills still uses OR even if skills_match_mode="all"
    db_session.add(
        CandidateProfile(
            user_id=user.id,
            summary="",
            target_roles=[],
            skills=[{"name": "Docker"}, {"name": "Rust"}],
        )
    )
    db_session.commit()
    res_profile = JobService.search_jobs(
        db=db_session,
        user_id=user.id,
        request=JobSearchRequest(
            use_candidate_profile=True,
            skills_match_mode="all",
            search_mode="db",
            page_size=10,
        ),
    )
    assert res_profile.total_items >= 1
    assert "skills_match_mode" in JobSearchToolInput.model_fields
    assert search_jobs_in_db.args_schema is JobSearchToolInput


def test_aud04_job_search_prompt_and_eval_guest_auth_gate(db_session, tmp_path):
    """AUD-04: JOB_SEARCH_PROMPT has no confirmation contradiction, CB-SRCH-04 has 15 IDs, and CB-ISO-01 passes 401 gate."""
    from tests.evals.personas import seed_personas
    from tests.evals.run_chatbot_eval import execute_single_case, load_chatbot_cases

    assert "skills_match_mode" in JOB_SEARCH_PROMPT
    assert "do NOT ask for confirmation first" in JOB_SEARCH_PROMPT
    assert "Bạn có muốn tôi tiến hành tìm kiếm ngay không?" not in JOB_SEARCH_PROMPT

    cases_by_id = {c["id"]: c for c in load_chatbot_cases()}
    assert len(cases_by_id["CB-SRCH-04"]["turns"][0]["expected_job_external_ids"]) == 15

    seeded = seed_personas(db_session, {}, personas_spec={"GUEST_ANON": {"persona_id": "GUEST_ANON", "is_guest": True}})
    sandbox_state = SimpleNamespace(personas=seeded, jobs=[], jobs_by_external_id={}, tavily_client=None)
    mem_db = tmp_path / "eval_gate_mem.sqlite"

    rec = execute_single_case(
        db_session,
        sandbox_state,
        cases_by_id["CB-ISO-01"],
        llm_configured=False,
        checkpoint_db_path=mem_db,
    )
    assert rec["passed"] is True
    assert rec["turns"][0]["observed_route_sequence"] == ["auth_gate"]
