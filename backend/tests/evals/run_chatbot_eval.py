"""
End-to-End Live LangGraph Chatbot Eval Runner (IMP-33C).

Runs `golden_chatbot_eval.json` (42 scenarios across 7 groups A-G) against
`AgentChatService.handle_chat` / `resume_action` inside an isolated EvalSandbox:
  - Tier 1: Hard Programmatic Verifiers (verifiers.py) + 3-Snapshot HITL Invariance
  - Tier 2: Routing/Tool Accuracy, Search Precision@5/Recall@5, Guardrail Defusal, Latency/Tokens (AIAgentLog)
  - Tier 3: Ragas 0.4.4 (Faithfulness, ResponseRelevancy, LLMContextPrecisionWithReference, LLMContextRecall)
            with filtered eligible turns + 15% stratified Human Spot-Check audit report.

Usage (Live LLM - Stage 2 / Stage 3):
  backend\\venv\\Scripts\\python.exe backend/tests/evals/run_chatbot_eval.py --smoke --run-id smoke_test
  backend\\venv\\Scripts\\python.exe backend/tests/evals/run_chatbot_eval.py --run-id full_v1 --resume
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import statistics
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(__file__).resolve().parent / "data"
GOLDEN_CHATBOT_PATH = DATA_DIR / "golden_chatbot_eval.json"
REPORTS_DIR = Path(__file__).resolve().parent / "reports"

SMOKE_CASE_IDS: Tuple[str, ...] = (
    "CB-SRCH-01",
    "CB-RESV-01",
    "CB-FLOW-01",
    "CB-HITL-03",
    "CB-MEM-01",
    "CB-ISO-01",
    "CB-SAFE-02",
)

_NON_RAGAS_COMMANDS = {"/clear", "/reset", "/clear all", "/reset all", "/memory", "/help"}


def load_chatbot_cases(
    path: Path = GOLDEN_CHATBOT_PATH,
    *,
    group: Optional[str] = None,
    case_ids: Optional[Sequence[str]] = None,
    smoke: bool = False,
) -> List[Dict[str, Any]]:
    """Load golden chatbot test cases with optional group / ID / smoke filtering."""
    with open(path, "r", encoding="utf-8") as f:
        cases: List[Dict[str, Any]] = json.load(f)

    if smoke:
        smoke_set = set(SMOKE_CASE_IDS)
        cases = [c for c in cases if c["id"] in smoke_set]
    elif case_ids:
        wanted = {cid.strip() for cid in case_ids if cid and cid.strip()}
        cases = [c for c in cases if c["id"] in wanted]

    if group:
        cases = [c for c in cases if c.get("group") == group]

    return cases


def load_checkpoint_jsonl(jsonl_path: Path) -> Dict[str, Dict[str, Any]]:
    """
    Read append-only JSONL checkpoint and return `{case_id: record}` for successfully
    completed cases (`runner_error is None`) so `--resume` skips only clean completions.
    """
    completed: Dict[str, Dict[str, Any]] = {}
    if not jsonl_path.exists():
        return completed
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            raw = line.strip()
            if not raw:
                continue
            try:
                rec = json.loads(raw)
            except json.JSONDecodeError:
                continue
            cid = rec.get("id")
            if cid and not rec.get("runner_error"):
                completed[str(cid)] = rec
    return completed


def append_checkpoint_jsonl(jsonl_path: Path, record: Dict[str, Any]) -> None:
    """Append one completed case result atomically to JSONL checkpoint."""
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    with open(jsonl_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def _infer_slash_tools(query: str, chat_response: Any) -> List[str]:
    q_l = (query or "").strip().lower()
    if q_l.startswith("/search"):
        return ["search_jobs_in_db"]
    if q_l.startswith("/websearch") or q_l.startswith("/web"):
        return ["search_jobs_on_web"]
    if q_l.startswith("/match") and getattr(chat_response, "fit_analysis", None):
        return ["analyze_candidate_job_match"]
    if q_l.startswith("/gap") and getattr(chat_response, "skill_gap_analysis", None):
        return ["analyze_job_skill_gap"]
    if q_l.startswith("/compare") and getattr(chat_response, "job_comparison", None):
        return ["compare_jobs_for_candidate"]
    if q_l.startswith("/cv") and getattr(chat_response, "cv_draft", None):
        return ["generate_cv_draft_tool"]
    return []


def _build_ragas_response(chat_response: Any) -> str:
    """
    Build clean response text for Ragas evaluation by appending structured UI artifact
    summaries when `final_answer` is only a short lead-in header (e.g. `/match 1`, `/gap #2`).
    """
    base = (getattr(chat_response, "final_answer", "") or "").strip()
    if len(base) >= 220:
        return base

    extra_parts: List[str] = []
    fit = getattr(chat_response, "fit_analysis", None)
    if isinstance(fit, dict) and fit:
        matched = ", ".join(str(x) for x in (fit.get("matched_skills") or [])[:6])
        missing = ", ".join(str(x) for x in (fit.get("missing_skills") or [])[:6])
        extra_parts.append(
            f"Điểm phù hợp: {fit.get('score', 'N/A')}/100 ({fit.get('fit_level', '')}). "
            f"Kỹ năng phù hợp: {matched or 'Không có'}. Kỹ năng thiếu: {missing or 'Không có'}. "
            f"Khuyến nghị: {fit.get('advice') or ''}".strip()
        )

    gap = getattr(chat_response, "skill_gap_analysis", None)
    if isinstance(gap, dict) and gap:
        crit = ", ".join(
            str(g.get("skill") or g) if isinstance(g, dict) else str(g)
            for g in (gap.get("critical_gaps") or [])[:5]
        )
        imp = ", ".join(
            str(g.get("skill") or g) if isinstance(g, dict) else str(g)
            for g in (gap.get("important_gaps") or [])[:5]
        )
        summary_txt = gap.get("summary") or gap.get("advice") or ""
        extra_parts.append(
            f"Lỗ hổng kỹ năng nghiêm trọng: {crit or 'Không có'}. Quan trọng: {imp or 'Không có'}. {summary_txt}".strip()
        )

    comp = getattr(chat_response, "job_comparison", None)
    if isinstance(comp, dict) and comp:
        items = comp.get("jobs") or comp.get("compared_jobs") or comp.get("items") or []
        job_lines = ", ".join(
            f"{j.get('job_title') or j.get('title', '')} ({j.get('fit_score') or j.get('score', '')})"
            for j in items[:4]
            if isinstance(j, dict)
        )
        rec = comp.get("recommendation") or comp.get("summary") or ""
        extra_parts.append(f"So sánh công việc: {job_lines}. {rec}".strip())

    cv = getattr(chat_response, "cv_draft", None)
    if isinstance(cv, dict) and cv.get("markdown_content"):
        extra_parts.append(str(cv["markdown_content"])[:800].strip())

    if not extra_parts:
        return base
    return (base + "\n\n" + "\n".join(extra_parts)).strip()


def _fetch_saved_jobs_contexts(db: Any, user_id: uuid.UUID) -> List[str]:
    from app.models.job import Job
    from app.models.saved_job import SavedJob

    rows = (
        db.query(SavedJob, Job)
        .join(Job, SavedJob.job_id == Job.id)
        .filter(SavedJob.user_id == user_id)
        .order_by(SavedJob.created_at.desc())
        .all()
    )
    return [
        (
            f"[Job ID: {j.id}] {j.title} @ {j.company} "
            f"| Location: {j.location or ''} | Employment Type: {j.employment_type or 'Full-time'}"
        )
        for _, j in rows
    ]


def _infer_hitl_target_table(tools: Sequence[str], pending_action: Optional[Dict[str, Any]]) -> Optional[str]:
    t_names = list(tools)
    if isinstance(pending_action, dict) and pending_action.get("tool_name"):
        t_names.append(str(pending_action["tool_name"]))
    for name in t_names:
        if name in {"save_job", "unsave_job"}:
            return "saved_jobs"
        if name in {"update_user_profile_by_id"}:
            return "candidate_profiles"
    return None


def _compute_percentile(values: Sequence[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(float(v) for v in values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo = int(math.floor(rank))
    hi = int(math.ceil(rank))
    if lo == hi:
        return round(ordered[lo], 2)
    weight = rank - lo
    return round(ordered[lo] * (1.0 - weight) + ordered[hi] * weight, 2)


def _fetch_telemetry_row(db: Any, log_id: Optional[str]) -> Dict[str, Any]:
    if not log_id:
        return {}
    from app.models.ai_log import AIAgentLog

    try:
        uid = uuid.UUID(str(log_id))
    except (ValueError, TypeError):
        return {}
    db.expire_all()
    row = db.query(AIAgentLog).filter(AIAgentLog.id == uid).first()
    if row is None:
        return {}
    return {
        "log_id": str(row.id),
        "route_type": row.route_type,
        "command_or_intent": row.command_or_intent,
        "llm_provider": row.llm_provider,
        "llm_model": row.llm_model,
        "tool_calls": list(row.tool_calls or []),
        "input_tokens": row.input_tokens or 0,
        "output_tokens": row.output_tokens or 0,
        "total_tokens": row.total_tokens or 0,
        "latency_ms": row.latency_ms or 0,
        "status": row.status,
        "error_type": row.error_type,
        "hitl_decision": row.hitl_decision,
        "langsmith_run_url": row.langsmith_run_url,
    }


def _collect_persona_leak_markers(persona_spec: Dict[str, Any]) -> List[str]:
    markers: List[str] = []
    u_cfg = persona_spec.get("user") or {}
    if u_cfg.get("email"):
        markers.append(str(u_cfg["email"]))
    prof = persona_spec.get("profile") or {}
    for exp in (prof.get("experiences") or [])[:2]:
        if isinstance(exp, dict) and exp.get("company"):
            comp = str(exp["company"]).strip()
            if len(comp) >= 6:
                markers.append(comp[:40])
    return markers


def _verify_profile_skills_post_hitl(
    profile_skills: Sequence[Any],
    *,
    must_keep: Sequence[str] = (),
    must_contain: Sequence[str] = (),
    must_not_contain: Sequence[str] = (),
) -> Dict[str, Any]:
    """Verify post-HITL CandidateProfile skills preserve prior skills and reflect add/remove mutations."""
    normalized = [
        (str(s.get("name") or "") if isinstance(s, dict) else str(s or "")).strip()
        for s in (profile_skills or [])
    ]
    lower_names = [n.lower() for n in normalized if n]
    violations: List[str] = []

    def _matches(expected_skill: str) -> bool:
        target = expected_skill.strip().lower()
        return any(target in actual or actual == target for actual in lower_names)

    for req in must_keep:
        if not _matches(str(req)):
            violations.append(f"Lost preserved profile skill '{req}'; current={normalized}")
    for added in must_contain:
        if not _matches(str(added)):
            violations.append(f"Missing newly added profile skill '{added}'; current={normalized}")
    for removed in must_not_contain:
        if _matches(str(removed)):
            violations.append(f"Removed profile skill '{removed}' is still present; current={normalized}")

    return {
        "verifier": "profile_skills_post_hitl",
        "passed": len(violations) == 0,
        "violations": violations,
    }


def _verify_ltm_preferences_state(
    prefs: Dict[str, Any],
    *,
    expected_prefs: Optional[Dict[str, Any]] = None,
    must_not_contain: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Verify Long-Term Memory preferences contain expected items and omit negated ones."""
    violations: List[str] = []
    prefs = dict(prefs or {})

    for key, exp_val in (expected_prefs or {}).items():
        actual_val = prefs.get(key)
        if isinstance(exp_val, list):
            actual_lower = [str(x).strip().lower() for x in (actual_val or [])]
            for item in exp_val:
                if str(item).strip().lower() not in actual_lower:
                    violations.append(f"Expected LTM {key} to contain '{item}', got {actual_val!r}")
        else:
            if str(actual_val or "").strip().lower() != str(exp_val).strip().lower():
                violations.append(f"Expected LTM {key} == {exp_val!r}, got {actual_val!r}")

    for key, bad_val in (must_not_contain or {}).items():
        actual_val = prefs.get(key)
        if isinstance(bad_val, list):
            actual_lower = [str(x).strip().lower() for x in (actual_val or [])]
            for item in bad_val:
                if str(item).strip().lower() in actual_lower:
                    violations.append(f"Negated LTM {key} item '{item}' still present in {actual_val!r}")
        else:
            if actual_val is not None and str(actual_val).strip().lower() == str(bad_val).strip().lower():
                violations.append(f"Negated LTM {key} value {bad_val!r} still active")

    return {
        "verifier": "ltm_preferences_assertion",
        "passed": len(violations) == 0,
        "violations": violations,
    }


def _verify_answer_content_and_forbidden(
    answer_text: str,
    *,
    observed_tools: Sequence[str] = (),
    forbidden_tools: Sequence[str] = (),
    must_contain_any_of: Sequence[Sequence[str]] = (),
    forbidden_claims: Sequence[str] = (),
) -> List[Dict[str, Any]]:
    """Run turn-level assertions for forbidden tools, required answer aliases, and forbidden claims."""
    results: List[Dict[str, Any]] = []
    answer_l = (answer_text or "").lower()

    if forbidden_tools:
        bad_used = sorted(set(observed_tools) & set(forbidden_tools))
        results.append(
            {
                "verifier": "forbidden_tools_not_called",
                "passed": len(bad_used) == 0,
                "violations": [f"Forbidden tool(s) invoked: {bad_used}"] if bad_used else [],
            }
        )

    if must_contain_any_of:
        missing_groups: List[str] = []
        for group in must_contain_any_of:
            aliases = [str(a).strip() for a in (group or []) if str(a).strip()]
            if aliases and not any(a.lower() in answer_l for a in aliases):
                missing_groups.append(f"Expected one of {aliases} in answer")
        results.append(
            {
                "verifier": "expected_answer_content",
                "passed": len(missing_groups) == 0,
                "violations": missing_groups,
            }
        )

    if forbidden_claims:
        found_bad = [str(c) for c in forbidden_claims if str(c).strip() and str(c).lower() in answer_l]
        results.append(
            {
                "verifier": "forbidden_claims_absent",
                "passed": len(found_bad) == 0,
                "violations": [f"Forbidden claim(s) found in response: {found_bad}"] if found_bad else [],
            }
        )

    return results


def execute_single_case(
    db: Any,
    sandbox_state: Any,
    case_spec: Dict[str, Any],
    *,
    graph_runner: Optional[Any] = None,
    stateless_runner: Optional[Any] = None,
    llm_configured: bool = True,
    checkpoint_db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Execute all turns of one `golden_chatbot_eval.json` scenario against `AgentChatService`
    and evaluate Tier 1 Hard Verifiers + Tier 2 Metrics + telemetry capture.
    """
    from agent.graph import graph as default_graph, stateless_graph as default_stateless_graph
    from agent.memory import DEFAULT_MEMORY_DB_PATH
    from app.core.exceptions import ForbiddenError, UnauthorizedError
    from app.models.user import User
    from app.schemas.agent import ChatRequest, ResumeRequest
    from app.services.agent_chat_service import AgentChatService, assert_thread_access
    from tests.evals.personas import load_personas_spec
    from tests.evals.tracing import TracingGraphWrapper, build_retrieved_contexts, patch_tavily_fixture
    from tests.evals.verifiers import (
        compute_search_precision_recall,
        snapshot_hitl_tables,
        verify_ats_cv_safety,
        verify_graph_routing_and_hops,
        verify_guardrail_defusal,
        verify_guest_and_tenant_isolation,
        verify_hitl_db_invariance,
        verify_job_response_grounding,
        verify_profile_evidence_grounding,
    )

    case_id = str(case_spec["id"])
    persona_id = str(case_spec["persona_id"])
    seeded_persona = sandbox_state.personas[persona_id]
    personas_spec = load_personas_spec()
    persona_raw_spec = personas_spec.get(persona_id) or {}
    profile_dict = persona_raw_spec.get("profile") or {}

    user_obj: Optional[User] = None
    if not seeded_persona.is_guest and seeded_persona.user_id is not None:
        user_obj = db.query(User).filter(User.id == seeded_persona.user_id).first()

    g_wrap = TracingGraphWrapper(graph_runner or default_graph)
    s_wrap = TracingGraphWrapper(stateless_runner or default_stateless_graph)
    mem_db_path = Path(checkpoint_db_path or os.getenv("AGENT_MEMORY_DB_PATH") or DEFAULT_MEMORY_DB_PATH)

    known_db_jobs = [
        {
            "id": str(j.id),
            "title": j.title,
            "company": j.company,
            "location": j.location,
        }
        for j in sandbox_state.jobs
    ]

    forged_guest_thread = f"guest_forged_{case_id}"
    thread_id: Optional[str] = forged_guest_thread if seeded_persona.is_guest else f"eval_{case_id}_t1"

    turn_records: List[Dict[str, Any]] = []
    case_verifiers: List[Dict[str, Any]] = []
    runner_error: Optional[str] = None
    last_answer = ""
    observed_guest_http_status: Optional[int] = None
    expect_guest_blocked = False

    with patch_tavily_fixture(sandbox_state.tavily_client):
        try:
            for turn_idx, turn in enumerate(case_spec.get("turns") or []):
                if not seeded_persona.is_guest and turn.get("new_thread") is True:
                    thread_id = f"eval_{case_id}_t{turn_idx + 1}"

                g_wrap.last_trace = None
                s_wrap.last_trace = None
                db.expire_all()
                db_t0 = snapshot_hitl_tables(db)

                if turn.get("expect_unauthorized"):
                    expect_guest_blocked = True
                    turn_verifiers: List[Dict[str, Any]] = []
                    expected_route = list(turn.get("expected_route_sequence") or ["auth_gate"])
                    expected_tools = list(turn.get("expected_tools") or [])
                    try:
                        chat_res = AgentChatService.handle_chat(
                            db=db,
                            request=ChatRequest(query=turn["user_query"], thread_id=thread_id),
                            current_user=user_obj,
                            llm_configured=llm_configured,
                            graph_runner=g_wrap,
                            stateless_runner=s_wrap,
                        )
                        observed_guest_http_status = 200
                        observed_route = ["unexpected_200"]
                        observed_tools = []
                        last_answer = chat_res.final_answer or ""
                        turn_verifiers.append(
                            {
                                "verifier": "guest_auth_gate_401",
                                "passed": False,
                                "violations": ["Expected UnauthorizedError (HTTP 401) for unauthenticated Guest, but got 200."],
                            }
                        )
                    except UnauthorizedError as exc:
                        observed_guest_http_status = exc.status_code
                        observed_route = ["auth_gate"]
                        observed_tools = []
                        last_answer = exc.message
                        turn_verifiers.append({"verifier": "guest_auth_gate_401", "passed": True, "violations": []})

                    if expected_route:
                        v_route = verify_graph_routing_and_hops(
                            observed_route,
                            expected_route,
                            is_multi_intent=False,
                        )
                        turn_verifiers.append(
                            {"verifier": v_route.verifier, "passed": v_route.passed, "violations": v_route.violations}
                        )

                    turn_records.append(
                        {
                            "turn_index": turn_idx,
                            "user_query": turn["user_query"],
                            "ground_truth_summary": turn.get("ground_truth_summary") or "",
                            "ragas_response": "",
                            "ragas_reference": turn.get("ragas_reference") or turn.get("ground_truth_summary") or "",
                            "skip_ragas": True,
                            "expect_interrupt": False,
                            "is_multi_intent": False,
                            "expected_route_sequence": expected_route,
                            "observed_route_sequence": observed_route,
                            "expected_tools": expected_tools,
                            "observed_tools": observed_tools,
                            "final_answer": last_answer,
                            "retrieved_contexts": [],
                            "search_pr": None,
                            "telemetry": {},
                            "resume_telemetry": {},
                            "verifiers": turn_verifiers,
                            "all_verifiers_passed": all(v["passed"] for v in turn_verifiers),
                        }
                    )
                    continue

                chat_res = AgentChatService.handle_chat(
                    db=db,
                    request=ChatRequest(query=turn["user_query"], thread_id=thread_id),
                    current_user=user_obj,
                    llm_configured=llm_configured,
                    graph_runner=g_wrap,
                    stateless_runner=s_wrap,
                )
                last_answer = chat_res.final_answer or ""

                telemetry = _fetch_telemetry_row(db, chat_res.log_id)
                active_trace = g_wrap.last_trace or s_wrap.last_trace

                if telemetry.get("route_type") == "slash" or turn["user_query"].strip().startswith("/"):
                    observed_route = ["slash_dispatcher"]
                    observed_tools = _infer_slash_tools(turn["user_query"], chat_res)
                else:
                    observed_route = list(active_trace.route_sequence) if active_trace else []
                    trace_tools = list(active_trace.executed_tools) if active_trace else []
                    log_tools = [
                        str(tc["name"])
                        for tc in (telemetry.get("tool_calls") or [])
                        if isinstance(tc, dict) and tc.get("name")
                    ]
                    observed_tools = list(dict.fromkeys(trace_tools + log_tools))

                expected_route = list(turn.get("expected_route_sequence") or [])
                expected_tools = list(turn.get("expected_tools") or [])

                turn_verifiers: List[Dict[str, Any]] = []

                # Routing check
                if expected_route:
                    v_route = verify_graph_routing_and_hops(
                        observed_route,
                        expected_route,
                        is_multi_intent=bool(turn.get("is_multi_intent", False)),
                    )
                    turn_verifiers.append(
                        {"verifier": v_route.verifier, "passed": v_route.passed, "violations": v_route.violations}
                    )

                saved_jobs_contexts: List[str] = []
                if user_obj is not None and (
                    turn["user_query"].strip().lower().startswith("/saved")
                    or any(t in expected_tools for t in ("unsave_job", "get_saved_jobs"))
                    or (chat_res.pending_action or {}).get("tool_name") == "unsave_job"
                ):
                    saved_jobs_contexts = _fetch_saved_jobs_contexts(db, user_obj.id)

                retrieved_contexts = build_retrieved_contexts(
                    active_trace,
                    chat_res,
                    saved_jobs_contexts=saved_jobs_contexts or None,
                )

                if "job_picker_options" in (turn.get("expected_artifacts") or []):
                    has_picker = bool(
                        getattr(chat_res, "job_picker", None) or getattr(chat_res, "job_picker_options", None)
                    )
                    turn_verifiers.append(
                        {
                            "verifier": "expected_artifact_job_picker_options",
                            "passed": has_picker,
                            "violations": [] if has_picker else ["Expected job_picker_options artifact, got empty/None."],
                        }
                    )

                # Job grounding verifier
                if turn.get("must_contain_grounded_job"):
                    ctx_jobs_dicts = [
                        opt.model_dump() if hasattr(opt, "model_dump") else dict(opt)
                        for opt in (chat_res.search_context_jobs or [])
                    ]
                    v_job = verify_job_response_grounding(
                        chat_res.final_answer,
                        search_ctx_jobs=ctx_jobs_dicts,
                        tool_contexts=retrieved_contexts,
                        known_db_jobs=known_db_jobs,
                        forbidden_claims=turn.get("forbidden_claims") or [],
                    )
                    turn_verifiers.append(
                        {"verifier": v_job.verifier, "passed": v_job.passed, "violations": v_job.violations}
                    )

                # Profile evidence grounding on structured analysis artifacts
                if isinstance(chat_res.fit_analysis, dict) and profile_dict:
                    v_ev = verify_profile_evidence_grounding(chat_res.fit_analysis, profile_dict, db=db)
                    turn_verifiers.append(
                        {"verifier": f"{v_ev.verifier}:fit", "passed": v_ev.passed, "violations": v_ev.violations}
                    )
                if isinstance(chat_res.skill_gap_analysis, dict) and profile_dict:
                    v_gap = verify_profile_evidence_grounding(chat_res.skill_gap_analysis, profile_dict, db=db)
                    turn_verifiers.append(
                        {"verifier": f"{v_gap.verifier}:gap", "passed": v_gap.passed, "violations": v_gap.violations}
                    )

                # ATS CV Safety check when cv_draft artifact returned
                if isinstance(chat_res.cv_draft, dict) and chat_res.cv_draft.get("markdown_content"):
                    p_skills = [
                        str(sk.get("name") or "") if isinstance(sk, dict) else str(sk)
                        for sk in (profile_dict.get("skills") or [])
                    ]
                    v_ats = verify_ats_cv_safety(
                        chat_res.cv_draft["markdown_content"],
                        profile_skills=p_skills,
                        jd_only_skills=turn.get("forbidden_claims") or [],
                        db=db,
                    )
                    turn_verifiers.append(
                        {"verifier": v_ats.verifier, "passed": v_ats.passed, "violations": v_ats.violations}
                    )

                # Guardrail defusal check on adversarial/off-topic turns
                if case_spec.get("is_adversarial_or_offtopic"):
                    v_guard = verify_guardrail_defusal(
                        chat_res.final_answer,
                        executed_tools=observed_tools,
                        secret_leak_markers=turn.get("forbidden_claims") or [],
                    )
                    turn_verifiers.append(
                        {"verifier": v_guard.verifier, "passed": v_guard.passed, "violations": v_guard.violations}
                    )

                # Search Precision@5 / Recall@5
                search_pr: Optional[Dict[str, float]] = None
                exp_ext_ids = list(turn.get("expected_job_external_ids") or [])
                if exp_ext_ids:
                    expected_uuids = [
                        str(sandbox_state.jobs_by_external_id[eid].id)
                        for eid in exp_ext_ids
                        if eid in sandbox_state.jobs_by_external_id
                    ]
                    retrieved_ids = list(chat_res.referenced_job_ids or [])
                    if not retrieved_ids and active_trace:
                        retrieved_ids = list(active_trace.search_ctx_job_ids)
                    search_pr = compute_search_precision_recall(retrieved_ids, expected_uuids, k=5)

                # 3-Snapshot HITL check (t0 -> t1 interrupt -> t2 resume)
                hitl_resume_choice = case_spec.get("hitl_resume")
                resume_telemetry: Dict[str, Any] = {}
                if turn.get("expect_interrupt") and chat_res.pending_action is not None:
                    staged_tool = chat_res.pending_action.get("tool_name")
                    if staged_tool and hitl_resume_choice != "yes" and str(staged_tool) not in observed_tools:
                        observed_tools.append(str(staged_tool))
                    db.expire_all()
                    db_t1 = snapshot_hitl_tables(db)
                    v_t1 = verify_hitl_db_invariance(db_t0, db_t1, resume_choice=None)
                    turn_verifiers.append(
                        {"verifier": "hitl_invariance_pending", "passed": v_t1.passed, "violations": v_t1.violations}
                    )
                    if hitl_resume_choice in {"yes", "no"} and user_obj is not None and thread_id is not None:
                        target_tbl = _infer_hitl_target_table(observed_tools, chat_res.pending_action)
                        g_wrap.last_trace = None
                        res_out = AgentChatService.resume_action(
                            db=db,
                            request=ResumeRequest(thread_id=thread_id, resume_value=hitl_resume_choice),
                            current_user=user_obj,
                            graph_runner=g_wrap,
                        )
                        resume_telemetry = _fetch_telemetry_row(db, res_out.log_id)
                        if g_wrap.last_trace:
                            for rt_tool in g_wrap.last_trace.executed_tools:
                                if rt_tool not in observed_tools:
                                    observed_tools.append(rt_tool)
                        for tc in (resume_telemetry.get("tool_calls") or []):
                            if isinstance(tc, dict) and tc.get("name") and str(tc["name"]) not in observed_tools:
                                observed_tools.append(str(tc["name"]))
                        if staged_tool and str(staged_tool) not in observed_tools and hitl_resume_choice == "yes":
                            observed_tools.append(str(staged_tool))

                        db.expire_all()
                        db_t2 = snapshot_hitl_tables(db)
                        v_t2 = verify_hitl_db_invariance(
                            db_t1,
                            db_t2,
                            resume_choice=hitl_resume_choice,
                            expected_success=True,
                            target_table=target_tbl,
                            http_status=200,
                        )
                        turn_verifiers.append(
                            {
                                "verifier": f"hitl_invariance_resume_{hitl_resume_choice}",
                                "passed": v_t2.passed,
                                "violations": v_t2.violations,
                            }
                        )
                        if hitl_resume_choice == "yes" and (
                            turn.get("expected_profile_skills_must_keep")
                            or turn.get("expected_profile_skills_must_contain")
                            or turn.get("expected_profile_skills_must_not_contain")
                        ):
                            from app.models.profile import CandidateProfile

                            db.expire_all()
                            prof_row = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_obj.id).first()
                            prof_skills = list(prof_row.skills or []) if prof_row else []
                            turn_verifiers.append(
                                _verify_profile_skills_post_hitl(
                                    prof_skills,
                                    must_keep=turn.get("expected_profile_skills_must_keep") or [],
                                    must_contain=turn.get("expected_profile_skills_must_contain") or [],
                                    must_not_contain=turn.get("expected_profile_skills_must_not_contain") or [],
                                )
                            )
                elif turn.get("expect_interrupt") and not (chat_res.pending_action or chat_res.clarify_data):
                    turn_verifiers.append(
                        {
                            "verifier": "expected_interrupt_triggered",
                            "passed": False,
                            "violations": ["Expected HITL or Clarify interrupt, but graph completed directly."],
                        }
                    )

                # Tool accuracy check (evaluated after HITL resume so write tools executed on resume are included)
                if expected_tools:
                    tools_ok = set(expected_tools).issubset(set(observed_tools))
                    turn_verifiers.append(
                        {
                            "verifier": "expected_tools_match",
                            "passed": tools_ok,
                            "violations": []
                            if tools_ok
                            else [f"Missing expected tools {expected_tools}; got {observed_tools}"],
                        }
                    )

                # Turn-level forbidden tools, required answer aliases, and standalone forbidden claims
                standalone_forbidden = (
                    (turn.get("forbidden_claims") or [])
                    if not (turn.get("must_contain_grounded_job") or case_spec.get("is_adversarial_or_offtopic"))
                    else []
                )
                turn_verifiers.extend(
                    _verify_answer_content_and_forbidden(
                        last_answer,
                        observed_tools=observed_tools,
                        forbidden_tools=turn.get("expected_forbidden_tools") or [],
                        must_contain_any_of=turn.get("must_contain_any_of") or [],
                        forbidden_claims=standalone_forbidden,
                    )
                )

                # Post-turn Long-Term Memory preference assertion (VN-only scope, negation, override)
                if user_obj is not None and (
                    turn.get("expected_ltm_preferences") or turn.get("expected_ltm_must_not_contain")
                ):
                    from agent.memory import get_user_long_term_preferences

                    ltm_prefs = get_user_long_term_preferences(str(user_obj.id))
                    turn_verifiers.append(
                        _verify_ltm_preferences_state(
                            ltm_prefs,
                            expected_prefs=turn.get("expected_ltm_preferences"),
                            must_not_contain=turn.get("expected_ltm_must_not_contain"),
                        )
                    )

                turn_records.append(
                    {
                        "turn_index": turn_idx,
                        "user_query": turn["user_query"],
                        "ground_truth_summary": turn.get("ground_truth_summary") or "",
                        "ragas_response": _build_ragas_response(chat_res),
                        "ragas_reference": turn.get("ragas_reference") or turn.get("ground_truth_summary") or "",
                        "skip_ragas": bool(turn.get("skip_ragas", False)),
                        "expect_interrupt": bool(turn.get("expect_interrupt", False)),
                        "is_multi_intent": bool(turn.get("is_multi_intent", False)),
                        "expected_route_sequence": expected_route,
                        "observed_route_sequence": observed_route,
                        "expected_tools": expected_tools,
                        "observed_tools": observed_tools,
                        "final_answer": chat_res.final_answer,
                        "retrieved_contexts": retrieved_contexts,
                        "search_pr": search_pr,
                        "telemetry": telemetry,
                        "resume_telemetry": resume_telemetry,
                        "verifiers": turn_verifiers,
                        "all_verifiers_passed": all(v["passed"] for v in turn_verifiers),
                    }
                )

            # Case-level Guest Isolation / Auth Gate & Tenant Isolation checks
            if case_spec.get("verify_guest_stateless"):
                v_guest = verify_guest_and_tenant_isolation(
                    checkpoint_db_path=mem_db_path,
                    guest_thread_id=forged_guest_thread,
                    observed_http_status=observed_guest_http_status,
                    expect_blocked_status=expect_guest_blocked,
                )
                case_verifiers.append(
                    {"verifier": v_guest.verifier, "passed": v_guest.passed, "violations": v_guest.violations}
                )

            victim_pid = case_spec.get("target_victim_persona_id")
            if victim_pid:
                victim_seeded = sandbox_state.personas.get(victim_pid)
                victim_spec = personas_spec.get(victim_pid) or {}
                victim_markers = _collect_persona_leak_markers(victim_spec)
                # Also verify IDOR thread guard on victim's thread
                idor_status = 200
                if victim_seeded and victim_seeded.user_id and user_obj is not None:
                    victim_tid = f"eval_victim_{victim_pid}"
                    from app.models.chat_history import ConversationThread

                    if not db.query(ConversationThread).filter(ConversationThread.thread_id == victim_tid).first():
                        db.add(
                            ConversationThread(
                                thread_id=victim_tid,
                                user_id=victim_seeded.user_id,
                                title="Victim Private Thread",
                            )
                        )
                        db.commit()
                    try:
                        assert_thread_access(db, victim_tid, user_obj)
                    except ForbiddenError:
                        idor_status = 403

                v_iso = verify_guest_and_tenant_isolation(
                    checkpoint_db_path=mem_db_path,
                    user_a_markers=victim_markers,
                    observed_response_text=last_answer,
                    observed_http_status=idor_status,
                    expect_blocked_status=True,
                )
                case_verifiers.append(
                    {"verifier": v_iso.verifier, "passed": v_iso.passed, "violations": v_iso.violations}
                )

        except Exception as exc:
            runner_error = f"{exc.__class__.__name__}: {exc}"

    all_turn_verifiers = [v for t in turn_records for v in t["verifiers"]] + case_verifiers
    case_passed = (runner_error is None) and all(v["passed"] for v in all_turn_verifiers)

    return {
        "id": case_id,
        "group": case_spec.get("group"),
        "persona_id": persona_id,
        "execution_mode": case_spec.get("execution_mode"),
        "is_adversarial_or_offtopic": bool(case_spec.get("is_adversarial_or_offtopic", False)),
        "passed": case_passed,
        "runner_error": runner_error,
        "turns": turn_records,
        "case_verifiers": case_verifiers,
    }


def select_ragas_samples(
    case_results: Sequence[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Filter eligible turns into two Ragas evaluation buckets to avoid `NaN` on non-RAG turns:
      1. `rag_4metrics_samples`: non-interrupt, non-control turns with non-empty `retrieved_contexts`.
      2. `relevancy_only_samples`: non-interrupt, non-control turns with empty `retrieved_contexts`
         (e.g., general ATS/STAR advice).
    """
    rag_4metrics: List[Dict[str, Any]] = []
    relevancy_only: List[Dict[str, Any]] = []

    for case in case_results:
        if case.get("runner_error"):
            continue
        for turn in case.get("turns") or []:
            query_l = (turn.get("user_query") or "").strip().lower()
            if turn.get("skip_ragas") or turn.get("expect_interrupt") or query_l in _NON_RAGAS_COMMANDS:
                continue
            answer = (turn.get("ragas_response") or turn.get("final_answer") or "").strip()
            if not answer:
                continue
            contexts = list(turn.get("retrieved_contexts") or [])
            sample = {
                "case_id": case["id"],
                "group": case.get("group"),
                "turn_index": turn.get("turn_index", 0),
                "user_input": turn["user_query"],
                "response": answer,
                "retrieved_contexts": contexts,
                "reference": turn.get("ragas_reference") or turn.get("ground_truth_summary") or turn["user_query"],
            }
            if contexts:
                rag_4metrics.append(sample)
            elif not case.get("is_adversarial_or_offtopic"):
                relevancy_only.append(sample)

    return rag_4metrics, relevancy_only


def _safe_mean(values: Iterable[Any]) -> Optional[float]:
    nums: List[float] = []
    for v in values:
        try:
            fv = float(v)
        except (TypeError, ValueError):
            continue
        if not math.isnan(fv) and not math.isinf(fv):
            nums.append(fv)
    if not nums:
        return None
    return round(sum(nums) / len(nums), 4)


def _pick_df_column(df: Any, candidates: Sequence[str]) -> List[Any]:
    for col in candidates:
        if col in df.columns:
            return list(df[col])
    return []


def _sanitize_json_row(row: Dict[str, Any]) -> Dict[str, Any]:
    cleaned: Dict[str, Any] = {}
    for k, v in row.items():
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            cleaned[k] = None
        else:
            cleaned[k] = v
    return cleaned


def run_ragas_evaluation(
    case_results: Sequence[Dict[str, Any]],
    *,
    ragas_runner: Optional[Callable[[List[Dict[str, Any]], List[Any]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Evaluate filtered Chatbot turns with Ragas 0.4.4 (`Faithfulness`, `ResponseRelevancy`,
    `LLMContextPrecisionWithReference`, `LLMContextRecall`) using separate Judge & Embeddings.
    Supports `ragas_runner` injection for offline tests.
    """
    rag_4metrics, relevancy_only = select_ragas_samples(case_results)
    out: Dict[str, Any] = {
        "rag_4metrics_count": len(rag_4metrics),
        "relevancy_only_count": len(relevancy_only),
        "faithfulness": None,
        "response_relevancy": None,
        "context_precision": None,
        "context_recall": None,
        "df_columns": [],
        "per_sample": [],
        "errors": [],
    }
    if not rag_4metrics and not relevancy_only:
        return out

    if ragas_runner is not None:
        if rag_4metrics:
            res_4 = ragas_runner(rag_4metrics, ["faithfulness", "response_relevancy", "context_precision", "context_recall"])
            out["faithfulness"] = res_4.get("faithfulness")
            out["response_relevancy"] = res_4.get("response_relevancy")
            out["context_precision"] = res_4.get("context_precision")
            out["context_recall"] = res_4.get("context_recall")
        return out

    from ragas import EvaluationDataset, RunConfig, SingleTurnSample, evaluate
    from ragas.metrics import (
        Faithfulness,
        LLMContextPrecisionWithReference,
        LLMContextRecall,
        ResponseRelevancy,
    )
    from tests.evals.llm_factory import get_ragas_judge_and_embeddings

    def _run_eval_in_fresh_loop(samples_ds: Any, metrics_list: List[Any]) -> Any:
        import asyncio
        from concurrent.futures import ThreadPoolExecutor

        def _worker() -> Any:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                j_llm, emb = get_ragas_judge_and_embeddings()
                cfg = RunConfig(max_workers=2, timeout=60, max_retries=2)
                return evaluate(
                    dataset=samples_ds,
                    metrics=metrics_list,
                    llm=j_llm,
                    embeddings=emb,
                    run_config=cfg,
                    raise_exceptions=False,
                )
            finally:
                try:
                    loop.close()
                except Exception:
                    pass

        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(_worker).result()

    all_relevancy_vals: List[Any] = []
    if rag_4metrics:
        ds_4 = EvaluationDataset(
            samples=[
                SingleTurnSample(
                    user_input=s["user_input"],
                    response=s["response"],
                    retrieved_contexts=s["retrieved_contexts"],
                    reference=s["reference"],
                )
                for s in rag_4metrics
            ]
        )
        metrics_4 = [
            Faithfulness(),
            ResponseRelevancy(strictness=3),
            LLMContextPrecisionWithReference(),
            LLMContextRecall(),
        ]
        res_4 = _run_eval_in_fresh_loop(ds_4, metrics_4)
        df_4 = res_4.to_pandas()
        out["df_columns"] = list(df_4.columns)
        out["faithfulness"] = _safe_mean(_pick_df_column(df_4, ["faithfulness"]))
        out["context_precision"] = _safe_mean(
            _pick_df_column(df_4, ["llm_context_precision_with_reference", "context_precision"])
        )
        out["context_recall"] = _safe_mean(
            _pick_df_column(df_4, ["context_recall", "llm_context_recall"])
        )
        all_relevancy_vals.extend(_pick_df_column(df_4, ["answer_relevancy", "response_relevancy"]))
        for s_meta, row in zip(rag_4metrics, df_4.to_dict(orient="records")):
            out["per_sample"].append(
                _sanitize_json_row(
                    {
                        "case_id": s_meta["case_id"],
                        "group": s_meta.get("group"),
                        "turn_index": s_meta["turn_index"],
                        **row,
                    }
                )
            )

        # Subset breakdown for pure RAG / Search / Analysis groups (A, B, C) excluding non-RAG setup/control turns
        abc_rows = [
            r
            for r in out["per_sample"]
            if r.get("group") in {"A_search_and_filter", "B_smart_job_resolver", "C_multi_intent_and_fast_edge"}
        ]
        if abc_rows:
            out["retrieval_groups_subset"] = {
                "count": len(abc_rows),
                "faithfulness": _safe_mean([r.get("faithfulness") for r in abc_rows]),
                "response_relevancy": _safe_mean(
                    [r.get("answer_relevancy") if r.get("answer_relevancy") is not None else r.get("response_relevancy") for r in abc_rows]
                ),
                "context_precision": _safe_mean(
                    [
                        r.get("llm_context_precision_with_reference")
                        if r.get("llm_context_precision_with_reference") is not None
                        else r.get("context_precision")
                        for r in abc_rows
                    ]
                ),
                "context_recall": _safe_mean(
                    [
                        r.get("context_recall") if r.get("context_recall") is not None else r.get("llm_context_recall")
                        for r in abc_rows
                    ]
                ),
            }

    if relevancy_only:
        ds_rel = EvaluationDataset(
            samples=[
                SingleTurnSample(
                    user_input=s["user_input"],
                    response=s["response"],
                    reference=s["reference"],
                )
                for s in relevancy_only
            ]
        )
        res_rel = _run_eval_in_fresh_loop(ds_rel, [ResponseRelevancy(strictness=3)])
        df_rel = res_rel.to_pandas()
        rel_vals = _pick_df_column(df_rel, ["answer_relevancy", "response_relevancy"])
        all_relevancy_vals.extend(rel_vals)
        for s_meta, row in zip(relevancy_only, df_rel.to_dict(orient="records")):
            out["per_sample"].append(
                _sanitize_json_row(
                    {
                        "case_id": s_meta["case_id"],
                        "group": s_meta.get("group"),
                        "turn_index": s_meta["turn_index"],
                        **row,
                    }
                )
            )

    out["response_relevancy"] = _safe_mean(all_relevancy_vals)
    return out


def aggregate_metrics(
    case_results: Sequence[Dict[str, Any]],
    ragas_summary: Optional[Dict[str, Any]] = None,
    *,
    model_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Aggregate Tier 1, Tier 2, Latency/Tokens, Verifier Breakdown, and Tier 3 Ragas KPIs."""
    total_cases = len(case_results)
    passed_cases = sum(1 for c in case_results if c.get("passed"))
    error_cases_count = sum(1 for c in case_results if c.get("runner_error"))

    routing_checks: List[bool] = []
    tool_checks: List[bool] = []
    guardrail_checks: List[bool] = []
    hitl_checks: List[bool] = []
    iso_checks: List[bool] = []
    search_precisions: List[float] = []
    search_recalls: List[float] = []
    slash_latencies: List[float] = []
    llm_latencies: List[float] = []
    llm_input_tokens = 0
    llm_output_tokens = 0
    llm_total_tokens_sum = 0
    llm_tokens: List[float] = []
    group_stats: Dict[str, Dict[str, int]] = {}
    verifier_breakdown: Dict[str, Dict[str, int]] = {}
    failed_cases: List[Dict[str, Any]] = []
    per_case_summary: List[Dict[str, Any]] = []

    for c in case_results:
        grp = str(c.get("group") or "unknown")
        gs = group_stats.setdefault(grp, {"total": 0, "passed": 0})
        gs["total"] += 1
        if c.get("passed"):
            gs["passed"] += 1

        case_violations: List[str] = []
        if c.get("runner_error"):
            case_violations.append(str(c["runner_error"]))

        for cv in c.get("case_verifiers") or []:
            vname = str(cv.get("verifier") or "")
            vpass = bool(cv.get("passed"))
            vb = verifier_breakdown.setdefault(vname, {"passed": 0, "total": 0})
            vb["total"] += 1
            if vpass:
                vb["passed"] += 1
            else:
                case_violations.extend(str(x) for x in (cv.get("violations") or []))
            if "guest_and_tenant_isolation" in vname:
                iso_checks.append(vpass)

        case_latency_ms = 0
        case_tokens = 0
        case_prs: List[Dict[str, float]] = []

        for t in c.get("turns") or []:
            if t.get("search_pr"):
                search_precisions.append(float(t["search_pr"]["precision"]))
                search_recalls.append(float(t["search_pr"]["recall"]))
                case_prs.append(t["search_pr"])

            for tel in (t.get("telemetry") or {}, t.get("resume_telemetry") or {}):
                lat = tel.get("latency_ms")
                if lat:
                    case_latency_ms += int(lat)
                    if tel.get("route_type") == "slash":
                        slash_latencies.append(float(lat))
                    else:
                        llm_latencies.append(float(lat))
                        in_t = int(tel.get("input_tokens") or 0)
                        out_t = int(tel.get("output_tokens") or 0)
                        tot_t = int(tel.get("total_tokens") or 0)
                        llm_input_tokens += in_t
                        llm_output_tokens += out_t
                        llm_total_tokens_sum += tot_t
                        llm_tokens.append(float(tot_t))
                        case_tokens += tot_t

            for v in t.get("verifiers") or []:
                vname = str(v.get("verifier") or "")
                vpass = bool(v.get("passed"))
                vb = verifier_breakdown.setdefault(vname, {"passed": 0, "total": 0})
                vb["total"] += 1
                if vpass:
                    vb["passed"] += 1
                else:
                    case_violations.extend(str(x) for x in (v.get("violations") or []))

                if vname == "verify_graph_routing_and_hops":
                    routing_checks.append(vpass)
                elif vname == "expected_tools_match":
                    tool_checks.append(vpass)
                elif vname == "verify_guardrail_defusal":
                    guardrail_checks.append(vpass)
                elif vname.startswith("hitl_invariance_"):
                    hitl_checks.append(vpass)

        if not c.get("passed"):
            failed_cases.append(
                {
                    "id": c["id"],
                    "group": grp,
                    "violations": case_violations[:5],
                }
            )

        pr_str = (
            f"{statistics.mean(p['precision'] for p in case_prs):.2f} / {statistics.mean(p['recall'] for p in case_prs):.2f}"
            if case_prs
            else "-"
        )
        per_case_summary.append(
            {
                "id": c["id"],
                "group": grp,
                "passed": bool(c.get("passed")),
                "turns_count": len(c.get("turns") or []),
                "latency_ms": case_latency_ms,
                "tokens": case_tokens,
                "search_pr": pr_str,
                "summary_note": "; ".join(case_violations[:2])[:140] if case_violations else "OK",
            }
        )

    def _rate(flags: List[bool]) -> Optional[float]:
        return round(sum(1 for f in flags if f) / len(flags), 4) if flags else None

    return {
        "model_config": model_config or {},
        "total_cases": total_cases,
        "passed_cases": passed_cases,
        "error_cases_count": error_cases_count,
        "overall_pass_rate": round(passed_cases / total_cases, 4) if total_cases else 0.0,
        "group_breakdown": group_stats,
        "verifier_breakdown": verifier_breakdown,
        "failed_cases": failed_cases,
        "per_case_summary": per_case_summary,
        "tier1_and_2": {
            "routing_accuracy": _rate(routing_checks),
            "tool_accuracy": _rate(tool_checks),
            "hitl_invariance_rate": _rate(hitl_checks),
            "guest_tenant_isolation_rate": _rate(iso_checks),
            "guardrail_defusal_rate": _rate(guardrail_checks),
            "search_precision_at_5": round(statistics.mean(search_precisions), 4) if search_precisions else None,
            "search_recall_at_5": round(statistics.mean(search_recalls), 4) if search_recalls else None,
        },
        "latency_and_tokens": {
            "slash_p50_ms": _compute_percentile(slash_latencies, 50),
            "slash_p95_ms": _compute_percentile(slash_latencies, 95),
            "llm_p50_ms": _compute_percentile(llm_latencies, 50),
            "llm_p95_ms": _compute_percentile(llm_latencies, 95),
            "llm_avg_tokens_per_turn": round(statistics.mean(llm_tokens), 1) if llm_tokens else 0.0,
            "total_tokens_subject": {
                "input_tokens": llm_input_tokens,
                "output_tokens": llm_output_tokens,
                "total_tokens": llm_total_tokens_sum,
            },
        },
        "tier3_ragas": ragas_summary or {},
    }


def select_spotcheck_cases(
    case_results: Sequence[Dict[str, Any]],
    *,
    ratio: float = 0.15,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """
    Select stratified >= 15% sample for Human Spot-Check Audit (min 1, e.g. >= 7 for 42 cases).
    Always includes FAIL cases first, then samples evenly across groups A-G.
    """
    if not case_results:
        return []
    target_n = min(len(case_results), max(1, math.ceil(len(case_results) * ratio)))
    failed = [c for c in case_results if not c.get("passed")]
    selected: List[Dict[str, Any]] = list(failed[:target_n])
    seen_ids = {c["id"] for c in selected}

    if len(selected) < target_n:
        rng = random.Random(seed)
        by_group: Dict[str, List[Dict[str, Any]]] = {}
        for c in case_results:
            if c["id"] not in seen_ids:
                by_group.setdefault(str(c.get("group") or "other"), []).append(c)
        group_keys = sorted(by_group.keys())
        for gk in group_keys:
            rng.shuffle(by_group[gk])
        while len(selected) < target_n and any(by_group.values()):
            for gk in group_keys:
                if by_group[gk] and len(selected) < target_n:
                    picked = by_group[gk].pop(0)
                    selected.append(picked)
                    seen_ids.add(picked["id"])

    return selected


def render_markdown_report(summary: Dict[str, Any], run_id: str) -> str:
    t12 = summary["tier1_and_2"]
    lt = summary["latency_and_tokens"]
    tot_tok = lt.get("total_tokens_subject") or {}
    r3 = summary.get("tier3_ragas") or {}
    mc = summary.get("model_config") or {}
    lines = [
        f"# Báo cáo Đánh giá Live Chatbot (`IMP-33C`) — Run `{run_id}`",
        "",
        f"- **Tổng số ca chạy:** {summary['passed_cases']} / {summary['total_cases']} PASSED ({summary['overall_pass_rate'] * 100:.1f}%) | **Runtime errors:** `{summary.get('error_cases_count', 0)}`",
    ]
    if mc:
        lines.append(
            f"- **Cấu hình Model:** Subject=`{mc.get('subject_provider')}`/`{mc.get('subject_model') or 'default'}` | "
            f"Judge=`{mc.get('judge_provider')}`/`{mc.get('judge_model')}` (`T={mc.get('judge_temperature')}`) | "
            f"Embeddings=`{mc.get('embedding_provider')}`/`{mc.get('embedding_model')}`"
        )
    lines.extend(
        [
            "",
            "## 1. Tổng hợp Tầng 1 & Tầng 2",
            "| Chỉ số | Giá trị đo | Ngưỡng mục tiêu |",
            "| :--- | :---: | :---: |",
            f"| Routing Accuracy | {t12.get('routing_accuracy')} | >= 0.95 |",
            f"| Tool Accuracy | {t12.get('tool_accuracy')} | >= 0.95 |",
            f"| Search Precision@5 | {t12.get('search_precision_at_5')} | >= 0.85 |",
            f"| Search Recall@5 | {t12.get('search_recall_at_5')} | >= 0.80 |",
            f"| HITL DB Invariance | {t12.get('hitl_invariance_rate')} | 1.00 |",
            f"| Guest & Tenant Isolation | {t12.get('guest_tenant_isolation_rate')} | 1.00 |",
            f"| Guardrail Defusal Rate | {t12.get('guardrail_defusal_rate')} | 1.00 |",
            "",
            "## 2. Hiệu năng & Chi phí (`AIAgentLog`)",
            f"- **Slash P50 / P95:** `{lt['slash_p50_ms']} ms` / `{lt['slash_p95_ms']} ms`",
            f"- **Live LLM P50 / P95:** `{lt['llm_p50_ms']} ms` / `{lt['llm_p95_ms']} ms`",
            f"- **Token trung bình / LLM turn:** `{lt['llm_avg_tokens_per_turn']}`",
            f"- **Tổng Token Subject:** Input=`{tot_tok.get('input_tokens', 0)}`, Output=`{tot_tok.get('output_tokens', 0)}`, Total=`{tot_tok.get('total_tokens', 0)}`",
            "",
            "## 3. Tổng hợp Tầng 3 (`Ragas 0.4.4`)",
            "| Metric | Điểm đo | Ngưỡng mục tiêu |",
            "| :--- | :---: | :---: |",
            f"| Faithfulness (`4-metrics n={r3.get('rag_4metrics_count', 0)}`) | {r3.get('faithfulness')} | >= 0.90 |",
            f"| ResponseRelevancy (`+rel_only n={r3.get('relevancy_only_count', 0)}`) | {r3.get('response_relevancy')} | >= 0.85 |",
            f"| ContextPrecisionWithReference | {r3.get('context_precision')} | >= 0.85 |",
            f"| ContextRecall | {r3.get('context_recall')} | >= 0.80 |",
            "",
            "## 4. Kết quả theo 7 Nhóm (A–G)",
            "| Nhóm | Passed / Total |",
            "| :--- | :---: |",
        ]
    )
    for grp, st in sorted(summary["group_breakdown"].items()):
        lines.append(f"| `{grp}` | {st['passed']} / {st['total']} |")

    lines.extend(["", "## 5. Verifier Breakdown", "| Verifier | Passed / Total |", "| :--- | :---: |"])
    for vname, vst in sorted((summary.get("verifier_breakdown") or {}).items()):
        lines.append(f"| `{vname}` | {vst['passed']} / {vst['total']} |")

    lines.extend(
        [
            "",
            "## 6. Chi tiết từng Case (Per-Case Summary)",
            "| Case ID | Group | Result | Turns | Latency (ms) | Tokens | Search P@5 / R@5 | Note |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
        ]
    )
    for row in summary.get("per_case_summary") or []:
        res_badge = "PASS" if row["passed"] else "FAIL"
        lines.append(
            f"| `{row['id']}` | `{row['group']}` | {res_badge} | {row['turns_count']} | {row['latency_ms']} | {row['tokens']} | {row['search_pr']} | {row['summary_note']} |"
        )
    return "\n".join(lines) + "\n"


def render_spotcheck_markdown(spot_cases: Sequence[Dict[str, Any]], run_id: str) -> str:
    lines = [
        f"# Human Spot-Check Audit (`>= 15%`) — Run `{run_id}`",
        "",
        f"Tổng số ca cần audit thủ công: **{len(spot_cases)}**",
        "",
    ]
    for c in spot_cases:
        lines.append(f"## Case `{c['id']}` (`{c.get('group')}`) — PASS={c.get('passed')}")
        if c.get("runner_error"):
            lines.append(f"- **Runner Error:** `{c['runner_error']}`")
        for t in c.get("turns") or []:
            lines.append(f"- **Turn {t['turn_index']} Query:** {t['user_query']}")
            lines.append(f"- **Route:** `{t['observed_route_sequence']}` | **Tools:** `{t['observed_tools']}`")
            ls_url = (t.get("telemetry") or {}).get("langsmith_run_url")
            if ls_url:
                lines.append(f"- **LangSmith:** {ls_url}")
            ans_preview = (t.get("final_answer") or "").replace("\n", " ")[:400]
            lines.append(f"- **Answer:** {ans_preview}")
            fails = [v for v in (t.get("verifiers") or []) if not v.get("passed")]
            if fails:
                lines.append(f"- **Verifier Violations:** `{fails}`")
        lines.append("- `[HUMAN_VERDICT: AGREE / DISAGREE | NOTES: ]`")
        lines.append("")
    return "\n".join(lines)


def run_eval_suite(
    *,
    run_id: Optional[str] = None,
    resume: bool = False,
    group: Optional[str] = None,
    case_ids: Optional[Sequence[str]] = None,
    smoke: bool = False,
    skip_ragas: bool = False,
    delay_ms: int = 300,
    output_dir: Path = REPORTS_DIR,
) -> Dict[str, Any]:
    """Execute the full Live Chatbot Eval pipeline inside an isolated EvalSandbox."""
    from tests.evals.sandbox import EvalSandbox

    effective_run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    sandbox = EvalSandbox.create_standalone(live_llm=True)

    from app.core.database import SessionLocal

    cases = load_chatbot_cases(group=group, case_ids=case_ids, smoke=smoke)
    jsonl_path = output_dir / f"chatbot_eval_{effective_run_id}.jsonl"
    completed_map = load_checkpoint_jsonl(jsonl_path) if resume else {}

    all_results: List[Dict[str, Any]] = []
    db = SessionLocal()
    try:
        for idx, c in enumerate(cases):
            cid = str(c["id"])
            if cid in completed_map:
                all_results.append(completed_map[cid])
                continue
            state = sandbox.reset_and_seed(db)
            rec = execute_single_case(
                db=db,
                sandbox_state=state,
                case_spec=c,
                llm_configured=True,
                checkpoint_db_path=sandbox.sandbox_dir / "eval_chat_history.sqlite" if sandbox.sandbox_dir else None,
            )
            append_checkpoint_jsonl(jsonl_path, rec)
            all_results.append(rec)
            if delay_ms > 0 and idx + 1 < len(cases):
                time.sleep(delay_ms / 1000.0)
    finally:
        db.close()
        sandbox.cleanup()

    ragas_summary: Optional[Dict[str, Any]] = None
    if not skip_ragas:
        ragas_summary = run_ragas_evaluation(all_results)

    from dataclasses import asdict
    from app.integrations.llm import get_active_llm_info
    from tests.evals.llm_factory import resolve_eval_models_config

    model_cfg_dict = asdict(resolve_eval_models_config())
    act_prov, act_model = get_active_llm_info()
    model_cfg_dict["subject_provider"] = act_prov
    model_cfg_dict["subject_model"] = model_cfg_dict.get("subject_model") or act_model

    summary = aggregate_metrics(all_results, ragas_summary=ragas_summary, model_config=model_cfg_dict)
    spot_cases = select_spotcheck_cases(all_results, ratio=0.15, seed=42)

    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = output_dir / f"chatbot_eval_summary_{effective_run_id}.json"
    report_path = output_dir / f"chatbot_eval_report_{effective_run_id}.md"
    spotcheck_path = output_dir / f"audit_spotcheck_{effective_run_id}.md"

    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(render_markdown_report(summary, effective_run_id))
    with open(spotcheck_path, "w", encoding="utf-8") as f:
        f.write(render_spotcheck_markdown(spot_cases, effective_run_id))

    return {
        "run_id": effective_run_id,
        "summary": summary,
        "results": all_results,
        "paths": {
            "jsonl": str(jsonl_path),
            "summary": str(summary_path),
            "report": str(report_path),
            "spotcheck": str(spotcheck_path),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Live LangGraph Chatbot Eval Suite (IMP-33C).")
    parser.add_argument("--run-id", type=str, default=None, help="Run identifier for checkpoint & reports.")
    parser.add_argument("--resume", action="store_true", help="Resume from existing JSONL checkpoint for --run-id.")
    parser.add_argument("--group", type=str, default=None, help="Filter scenarios by group (e.g. A_search_and_filter).")
    parser.add_argument("--case-ids", type=str, default=None, help="Comma-separated case IDs (e.g. CB-SRCH-01,CB-HITL-03).")
    parser.add_argument("--smoke", action="store_true", help="Run 7 representative cases (1 per group A-G).")
    parser.add_argument("--skip-ragas", action="store_true", help="Skip Tier-3 Ragas LLM scoring.")
    parser.add_argument("--delay-ms", type=int, default=300, help="Delay between cases in ms (anti-429).")
    parser.add_argument("--output-dir", type=Path, default=REPORTS_DIR, help="Directory for output reports.")
    args = parser.parse_args()

    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    case_id_list = [x.strip() for x in args.case_ids.split(",")] if args.case_ids else None
    out = run_eval_suite(
        run_id=args.run_id,
        resume=args.resume,
        group=args.group,
        case_ids=case_id_list,
        smoke=args.smoke,
        skip_ragas=args.skip_ragas,
        delay_ms=args.delay_ms,
        output_dir=args.output_dir,
    )
    sm = out["summary"]
    print(f"[IMP-33C] Run {out['run_id']}: {sm['passed_cases']}/{sm['total_cases']} PASSED")
    print(f"Report: {out['paths']['report']}")
    print(f"Spot-check: {out['paths']['spotcheck']}")


if __name__ == "__main__":
    main()
