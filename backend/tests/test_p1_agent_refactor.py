"""Offline regression tests for Phase 2 (P1) Agent Audit Refactor (AUD-05..AUD-09 & Token Reduction)."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from langchain_core.messages import AIMessage, HumanMessage

from agent.agents import write_db_agent as write_agent_mod
from agent.agents.analysis_agent import ANALYSIS_PROMPT
from agent.agents.job_search_agent import JOB_SEARCH_PROMPT, _format_compact_search_ctx
from agent.agents.responder import RESPONDER_PROMPT
from agent.agents.supervisor import SUPERVISOR_PROMPT, Route, supervisor
from agent.agents.write_db_agent import WRITE_DB_AGENT_SYSTEM_PROMPT, write_plan_node
from agent.memory import (
    PersistentLongTermStore,
    build_compact_supervisor_memory_block,
    build_long_term_memory_block,
    estimate_tokens,
    save_user_long_term_preferences,
)
from agent.tools.analysis_tools import (
    analyze_candidate_job_match,
    analyze_job_skill_gap,
    compare_jobs_for_candidate,
    generate_cv_draft_tool,
)
from agent.tools.db_tools import (
    get_saved_jobs,
    get_user_profile_by_id,
    save_job,
    unsave_job,
    update_user_profile_by_id,
)
from agent.tools.search_job import search_jobs_in_db, search_jobs_on_web
from app.core.security import get_password_hash
from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.saved_job import SavedJob
from app.models.user import User
from app.schemas.job import JobSearchRequest
from app.services.job_service import JobService
from app.services.taxonomy_service import TaxonomyService


def _create_user(db_session, prefix: str = "p1") -> User:
    user = User(
        email=f"{prefix}_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=get_password_hash("Password123!"),
        full_name=f"{prefix} User",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def test_p1_injected_tool_arg_hides_user_id_and_web_search_mode(db_session):
    """user_id must be excluded from LLM-visible tool schemas via InjectedToolArg while runtime .invoke still works."""
    all_user_scoped = [
        search_jobs_in_db,
        search_jobs_on_web,
        get_user_profile_by_id,
        save_job,
        unsave_job,
        get_saved_jobs,
        update_user_profile_by_id,
        analyze_candidate_job_match,
        analyze_job_skill_gap,
        compare_jobs_for_candidate,
        generate_cv_draft_tool,
    ]
    for tool_obj in all_user_scoped:
        props = tool_obj.tool_call_schema.model_json_schema().get("properties", {})
        assert "user_id" not in props, f"{tool_obj.name} still exposes user_id to LLM schema: {props.keys()}"

    web_props = search_jobs_on_web.tool_call_schema.model_json_schema().get("properties", {})
    assert "search_mode" not in web_props

    user = _create_user(db_session, "p1_inj")
    prof = get_user_profile_by_id.invoke({"user_id": str(user.id)})
    assert prof.get("user_id") == str(user.id)


def test_p1_compact_search_ctx_and_compact_supervisor_ltm_save_tokens(db_session, tmp_path):
    """Compact SearchContext & Supervisor LTM drop heavy payloads while retaining routing signals."""
    jid_1 = str(uuid.uuid4())
    compact_ctx = _format_compact_search_ctx(
        {
            "source": "user",
            "criteria": {"skills": ["Python"], "remote": True, "location": None},
            "result_job_ids": [jid_1],
            "items": [
                {
                    "id": jid_1,
                    "title": "Senior Python Engineer",
                    "company": "Acme Corp",
                    "location": "Remote",
                    "is_remote": True,
                    "required_skills": ["Python", "Docker", "Kubernetes"],
                    "description_snippet": "VERY_LONG_SNIPPET_SHOULD_NOT_BE_IN_COMPACT_CTX_" * 4,
                }
            ],
        }
    )
    assert jid_1 in compact_ctx
    assert "Senior Python Engineer" in compact_ctx
    assert "Acme Corp" in compact_ctx
    assert "VERY_LONG_SNIPPET_SHOULD_NOT_BE_IN_COMPACT_CTX" not in compact_ctx

    user = _create_user(db_session, "p1_ltm")
    TaxonomyService.ensure_initialized(db_session)
    db_session.add(
        CandidateProfile(
            user_id=user.id,
            summary="Experienced Python developer",
            target_roles=["Backend Engineer"],
            skills=[{"name": s} for s in ("Python", "FastAPI", "Docker", "PostgreSQL", "Redis")],
        )
    )
    job = Job(
        source="HFTest",
        external_id=f"p1_ltm_{uuid.uuid4().hex[:6]}",
        title="Backend Engineer",
        company="TinyCloud",
        location="Hanoi",
        employment_type="Full-time",
        is_remote=False,
        description="Backend role",
        required_skills=["Python"],
        preferred_skills=[],
    )
    db_session.add(job)
    db_session.commit()
    db_session.add(SavedJob(user_id=user.id, job_id=job.id))
    db_session.commit()

    store = PersistentLongTermStore(db_path=str(tmp_path / "p1_ltm.sqlite"))
    save_user_long_term_preferences(
        str(user.id),
        {"workplace_type": "Remote", "preferred_skills": ["Python"], "min_salary": 30000000},
        store=store,
    )
    full_block = build_long_term_memory_block(str(user.id), store=store)
    compact_block = build_compact_supervisor_memory_block(str(user.id), store=store)

    assert len(compact_block) < len(full_block)
    assert str(job.id) not in compact_block
    assert "Hồ sơ: có (5 kỹ năng" in compact_block
    assert "Việc làm đã lưu: 1 mục" in compact_block
    assert "workplace_type=Remote" in compact_block


def test_p1_aud05b_supervisor_auto_clears_multi_intent_on_final_analysis():
    """AUD-05b: supervisor clears is_multi_intent on final analysis hop unless query also asks to save/update."""
    base_state = {
        "user_id": "20000000-0000-4000-8000-000000000002",
        "thread_id": "th-aud05b",
        "hops": 1,
        "is_multi_intent": True,
        "error": None,
    }

    with patch("agent.agents.supervisor.supervisor_llm") as mock_sup:
        mock_sup.invoke.return_value = Route(
            next="analysis",
            missing_fields=[],
            reason="job_search finished, run analysis",
            is_multi_intent=True,  # Simulate LLM forgetting to flip to False on final hop
        )
        cmd_final = supervisor(
            {
                **base_state,
                "messages": [
                    HumanMessage(content="Tìm việc Python remote rồi đánh giá độ phù hợp job 1"),
                    AIMessage(content="1. Lead Data Engineer", name="job_search"),
                ],
                "user_query": "Tìm việc Python remote rồi đánh giá độ phù hợp job 1",
            }
        )
        assert cmd_final.goto == "analysis"
        assert cmd_final.update["is_multi_intent"] is False

        cmd_save = supervisor(
            {
                **base_state,
                "messages": [
                    HumanMessage(content="Tìm việc Python rồi đánh giá job 1 và lưu lại giúp tôi"),
                    AIMessage(content="1. Lead Data Engineer", name="job_search"),
                ],
                "user_query": "Tìm việc Python rồi đánh giá job 1 và lưu lại giúp tôi",
            }
        )
        assert cmd_save.goto == "analysis"
        assert cmd_save.update["is_multi_intent"] is True


def test_p1_aud06_write_plan_node_no_keyword_regex_handles_synonyms():
    """AUD-06: _WRITE_INTENT_CUES regex removed; synonym mutations cleanly run Read -> Write -> HITL."""
    assert not hasattr(write_agent_mod, "_WRITE_INTENT_CUES")
    assert not hasattr(write_agent_mod, "_has_write_intent")

    uid = "20000000-0000-4000-8000-000000000002"
    job_uuid = str(uuid.uuid4())
    state = {
        "messages": [HumanMessage(content="Gỡ bỏ công việc tại Allergan giúp mình")],
        "user_id": uid,
        "thread_id": "th-aud06",
        "hops": 1,
        "is_multi_intent": False,
        "pending_action": None,
        "hitl_confirmed": None,
    }
    step1 = AIMessage(content="", tool_calls=[{"name": "get_saved_jobs", "args": {}, "id": "r1"}])
    step2 = AIMessage(content="", tool_calls=[{"name": "unsave_job", "args": {"job_id": job_uuid}, "id": "w1"}])

    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = [step1, step2]
    mock_get_saved = MagicMock(invoke=lambda _args: {"items": [{"job": {"id": job_uuid, "company": "Allergan"}}]})

    with patch("agent.agents.write_db_agent.write_llm", mock_llm), patch.dict(
        "agent.agents.write_db_agent.TOOL_MAP", {"get_saved_jobs": mock_get_saved}
    ):
        cmd = write_plan_node(state, {})

    assert mock_llm.invoke.call_count == 2
    assert cmd.goto == "write_confirm"
    assert cmd.update["pending_action"]["tool_name"] == "unsave_job"
    assert cmd.update["pending_action"]["args"] == {"job_id": job_uuid, "user_id": uid}


def test_p1_aud09_role_skills_relaxation_and_experience_level_normalization(db_session):
    """AUD-09: Over-narrow target_role relaxes to explicit skills on 0 results; experience_level matches min_years."""
    user = _create_user(db_session, "p1_aud09")
    TaxonomyService.ensure_initialized(db_session)
    role_id, canon_skills = TaxonomyService.compute_job_taxonomy_fields(
        db=db_session,
        title="Lead Data Engineer",
        required_skills=["Python", "AWS"],
        preferred_skills=[],
    )
    marker_company = f"RelaxCo_{uuid.uuid4().hex[:6]}"
    db_session.add(
        Job(
            source="HFTest",
            external_id=f"aud09_{uuid.uuid4().hex[:6]}",
            title="Lead Data Engineer",
            company=marker_company,
            location="Remote",
            employment_type="Full-time",
            is_remote=True,
            description="Lead data pipelines on AWS with Python.",
            required_skills=["Python", "AWS"],
            preferred_skills=[],
            canonical_skills=canon_skills,
            role_id=role_id,
            experience_requirements={"min_years": 5},
        )
    )
    db_session.commit()

    # 1. target_role="Python Developer" + skills=["Python"] relaxes role_clause when 0 matches
    res_relaxed = JobService.search_jobs(
        db=db_session,
        user_id=user.id,
        request=JobSearchRequest(
            target_role="Python Developer",
            skills=["Python"],
            remote=True,
            search_mode="db",
            page_size=20,
        ),
    )
    assert any(j.company == marker_company for j in res_relaxed.items)

    # 2. experience_level="senior" matches {"min_years": 5} even without "senior" literal string
    res_senior = JobService.search_jobs(
        db=db_session,
        user_id=user.id,
        request=JobSearchRequest(
            skills=["Python", "AWS"],
            skills_match_mode="all",
            experience_level="senior",
            remote=True,
            search_mode="db",
            page_size=20,
        ),
    )
    assert any(j.company == marker_company for j in res_senior.items)


def test_p1_prompts_concise_and_no_dead_slash_in_supervisor():
    """Verify combined 5-prompt budget is compact (<2,000 est tokens, ~47% cut) and supervisor no longer hardcodes slash commands."""
    total_tokens = sum(
        estimate_tokens(p)
        for p in (
            SUPERVISOR_PROMPT,
            JOB_SEARCH_PROMPT,
            ANALYSIS_PROMPT,
            WRITE_DB_AGENT_SYSTEM_PROMPT.content,
            RESPONDER_PROMPT,
        )
    )
    assert total_tokens < 2000, f"Combined prompts too large: {total_tokens} tokens"

    # Supervisor does not intercept /help deterministically anymore
    with patch("agent.agents.supervisor.supervisor_llm") as mock_sup:
        mock_sup.invoke.return_value = Route(next="FINISH", reason="help")
        supervisor({"messages": [HumanMessage(content="/help")], "user_id": "u1", "hops": 0})
        assert mock_sup.invoke.call_count == 1
