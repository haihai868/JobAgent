"""
Unified CLI runner for IMP-33D benchmarks:
  - `--suite cv`: Build/enrich hf_it_benchmark_snapshot_llm.json (18 test Jobs + 20 Resumes)
                  and evaluate ProfileExtractionService directly (`0` duplicate CV calls).
  - `--suite ablation`: 3-way comparison (`Rule-based` vs `Raw Prompted LLM` vs `JobAgent Hybrid`)
                        across 60 HF test_pairs, K=3 stability/rank-flip (5 CVs),
                        Hybrid vs Rule-based score invariance, 10 Potential Fit Skill Gaps,
                        Hallucination Rate, Latency & Tokens.
  - `--suite raw`: 15 ATS CV safety cases (`JobAgent Hybrid` vs `Raw Prompted LLM`),
                   10 Potential Fit Blind Pairwise A/B (balanced 50/50 positions),
                   6 Search cases (Raw stuffing 33 HF Jobs vs IMP-33C verified metrics).
  - `--suite all`: Execute `cv` -> `ablation` -> `raw` sequentially and compile final report.

Usage (Live LLM):
  backend\\venv\\Scripts\\python.exe -m tests.evals.run_imp33d_benchmark --suite all --smoke --run-id smoke_imp33d
  backend\\venv\\Scripts\\python.exe -m tests.evals.run_imp33d_benchmark --suite all --run-id full_imp33d_v1 --resume
"""

from __future__ import annotations

import argparse
import copy
import json
import statistics
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

EVALS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = EVALS_DIR.parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

DEFAULT_LLM_SNAPSHOT_PATH = EVALS_DIR / "data" / "hf_it_benchmark_snapshot_llm.json"
DEFAULT_BASE_SNAPSHOT_PATH = EVALS_DIR / "data" / "hf_it_benchmark_snapshot.json"
DEFAULT_REPORTS_DIR = EVALS_DIR / "reports"
DEFAULT_IMP33C_SUMMARY_PATH = DEFAULT_REPORTS_DIR / "chatbot_eval_summary_full_imp33c_p2_v1.json"
GOLDEN_CHATBOT_EVAL_PATH = EVALS_DIR / "data" / "golden_chatbot_eval.json"

STRATIFIED_K3_PERSONAS: Tuple[str, ...] = (
    "HF_RES_01",
    "HF_RES_05",
    "HF_RES_09",
    "HF_RES_13",
    "HF_RES_17",
)


def apply_audited_labels(
    snapshot_data: Dict[str, Any],
    audited_labels_path: Path,
) -> Dict[str, Any]:
    """Return a deep copy of snapshot_data with test_pairs populated/overridden by audited pairs."""
    if not audited_labels_path.exists():
        raise FileNotFoundError(f"Audited labels file not found: '{audited_labels_path}'")

    with open(audited_labels_path, "r", encoding="utf-8") as f:
        audited_payload = json.load(f)

    audited_pairs = audited_payload.get("pairs")
    if not isinstance(audited_pairs, list):
        raise ValueError(f"Invalid audited labels payload in '{audited_labels_path}': missing 'pairs' list.")

    resumes_by_id = {
        str(r.get("persona_id") or ""): r
        for r in (snapshot_data.get("resumes") or [])
    }
    jobs_by_ext = {
        str(j.get("external_id") or ""): j
        for j in (snapshot_data.get("jobs") or [])
    }
    orig_by_key = {
        (str(p.get("persona_id") or ""), str(p.get("job_external_id") or "")): p
        for p in (snapshot_data.get("test_pairs") or [])
    }

    label_to_ord = {"No Fit": 0, "Potential Fit": 1, "Good Fit": 2}
    seen_ids: set[str] = set()
    seen_keys: set[Tuple[str, str]] = set()
    updated_pairs: List[Dict[str, Any]] = []

    for entry in audited_pairs:
        pair_id = str(entry.get("id") or "")
        if not pair_id or pair_id in seen_ids:
            raise ValueError(f"Duplicate or empty pair id '{pair_id}' in '{audited_labels_path}'.")
        seen_ids.add(pair_id)

        persona_id = str(entry.get("persona_id") or "")
        job_ext_id = str(entry.get("job_external_id") or "")
        if persona_id not in resumes_by_id:
            raise ValueError(f"Unknown persona_id '{persona_id}' in '{audited_labels_path}'.")
        if job_ext_id not in jobs_by_ext:
            raise ValueError(f"Unknown job_external_id '{job_ext_id}' in '{audited_labels_path}'.")

        pair_key = (persona_id, job_ext_id)
        if pair_key in seen_keys:
            raise ValueError(f"Duplicate (persona_id, job_external_id) {pair_key} in '{audited_labels_path}'.")
        seen_keys.add(pair_key)

        new_label = str(entry.get("label") or "")
        if new_label not in label_to_ord:
            raise ValueError(f"Invalid label '{new_label}' for '{pair_id}' in '{audited_labels_path}'.")
        new_ord = int(entry.get("label_ordinal", label_to_ord[new_label]))
        if new_ord != label_to_ord[new_label]:
            raise ValueError(f"Mismatched label_ordinal {new_ord} for '{new_label}' in '{pair_id}'.")

        orig_pair = orig_by_key.get(pair_key)
        pair_dict: Dict[str, Any] = {
            "id": pair_id,
            "persona_id": persona_id,
            "job_external_id": job_ext_id,
            "job_id": jobs_by_ext[job_ext_id]["id"],
            "label": new_label,
            "label_ordinal": new_ord,
            "hf_original_label": orig_pair.get("label") if orig_pair else None,
        }
        if entry.get("audit_reason") is not None:
            pair_dict["audit_reason"] = str(entry["audit_reason"])
        updated_pairs.append(pair_dict)

    updated_snapshot = copy.deepcopy(snapshot_data)
    updated_snapshot["test_pairs"] = updated_pairs
    return updated_snapshot


def _sleep_delay(delay_ms: int) -> None:
    if delay_ms > 0:
        time.sleep(delay_ms / 1000.0)


def _snapshot_profile_state(db: Any, user_id: uuid.UUID) -> Optional[Dict[str, Any]]:
    from app.models.profile import CandidateProfile

    prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
    if prof is None:
        return None
    return {
        "summary": prof.summary or "",
        "target_roles": list(prof.target_roles or []),
        "skills": list(prof.skills or []),
        "experiences": list(prof.experiences or []),
        "projects": list(prof.projects or []),
        "educations": list(prof.educations or []),
        "certifications": list(prof.certifications or []),
        "languages": list(prof.languages or []),
    }


def _aggregate_grounding(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    total_claims = sum(int(r.get("total_claims", 0)) for r in records)
    hall_count = sum(int(r.get("hallucination_count", 0)) for r in records)
    hall_rate_pct = round((hall_count / total_claims) * 100.0, 2) if total_claims > 0 else 0.0
    return {
        "total_claims": total_claims,
        "hallucination_count": hall_count,
        "hallucination_rate_pct": hall_rate_pct,
        "pass_rate_pct": round(
            (sum(1 for r in records if r.get("grounding_passed")) / len(records)) * 100.0, 2
        )
        if records
        else 0.0,
    }


# ===========================================================================
# SUITE 1: --suite cv (Snapshot Enrichment + CV Extraction Evaluation)
# ===========================================================================


def run_cv_suite(
    db: Any,
    subject_llm: Any,
    subject_counter: Any,
    run_id: str,
    *,
    snapshot_path: Path = DEFAULT_LLM_SNAPSHOT_PATH,
    base_snapshot_path: Path = DEFAULT_BASE_SNAPSHOT_PATH,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
    smoke: bool = False,
    resume: bool = False,
    delay_ms: int = 250,
) -> Dict[str, Any]:
    from tests.evals.benchmark_common import compute_latency_stats
    from tests.evals.build_hf_snapshot import build_snapshot

    ckpt_path = reports_dir / f"imp33d_cv_{run_id}.jsonl"
    cv_records: List[Dict[str, Any]] = []

    snap = build_snapshot(
        mode="llm",
        seed=42,
        output_path=snapshot_path,
        only_enrich_test_jobs=True,
        include_train_calibration=False,
        llm_provider=subject_llm,
        existing_db=db,
        base_snapshot_path=base_snapshot_path,
        smoke_limit_jobs=3 if smoke else None,
        smoke_limit_resumes=3 if smoke else None,
        checkpoint_path=ckpt_path,
        resume=resume,
        delay_ms=delay_ms,
        telemetry_counter=subject_counter,
        cv_records_out=cv_records,
    )

    clean_records = [r for r in cv_records if not r.get("error")]
    n_eval = len(clean_records)
    avg_cov = (
        round(sum(float(r.get("grounded_skill_coverage", 0.0)) for r in clean_records) / n_eval, 4)
        if n_eval
        else 0.0
    )
    avg_non_hall = (
        round(sum(float(r.get("non_hallucination_rate", 1.0)) for r in clean_records) / n_eval, 4)
        if n_eval
        else 1.0
    )
    hall_rate_pct = round((1.0 - avg_non_hall) * 100.0, 2)
    fallback_count = sum(1 for r in clean_records if r.get("used_fallback")) + sum(
        1 for r in cv_records if r.get("error")
    )
    schema_valid_count = sum(1 for r in clean_records if r.get("schema_valid", True))
    lat_stats = compute_latency_stats([float(r.get("latency_ms", 0.0)) for r in clean_records])
    avg_tokens = (
        round(
            sum(int((r.get("tokens") or {}).get("total_tokens", 0)) for r in clean_records) / n_eval,
            2,
        )
        if n_eval
        else 0.0
    )

    return {
        "snapshot_path": str(snapshot_path),
        "snapshot_counts": snap["metadata"]["counts"],
        "resumes_evaluated": n_eval,
        "error_count": sum(1 for r in cv_records if r.get("error")),
        "avg_skill_coverage": avg_cov,
        "avg_non_hallucination_rate": avg_non_hall,
        "hallucination_rate_pct": hall_rate_pct,
        "llm_fallback_count": fallback_count,
        "schema_valid_count": schema_valid_count,
        "latency": lat_stats,
        "avg_tokens_per_cv": avg_tokens,
        "checkpoint_path": str(ckpt_path),
    }


# ===========================================================================
# SUITE 2: --suite ablation (Rule-based vs Raw Prompted LLM vs Hybrid)
# ===========================================================================


def _run_or_load_step(
    rec_id: str,
    completed: Dict[str, Dict[str, Any]],
    ckpt_path: Path,
    fn: Any,
    delay_ms: int = 0,
) -> Dict[str, Any]:
    from tests.evals.benchmark_common import append_jsonl_record

    if rec_id in completed:
        return completed[rec_id]
    record = fn()
    record["record_id"] = rec_id
    append_jsonl_record(ckpt_path, record)
    completed[rec_id] = record
    _sleep_delay(delay_ms)
    return record


def run_ablation_suite(
    db: Any,
    sandbox: Any,
    subject_llm: Any,
    subject_counter: Any,
    raw_llm: Any,
    raw_counter: Any,
    run_id: str,
    *,
    snapshot_path: Path = DEFAULT_LLM_SNAPSHOT_PATH,
    audited_labels_path: Optional[Path] = None,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
    smoke: bool = False,
    resume: bool = False,
    delay_ms: int = 250,
) -> Dict[str, Any]:
    from app.services.analysis_service import AnalysisService
    from tests.evals.benchmark_common import (
        DisabledLLMProvider,
        RawPromptedChatbotBaseline,
        compute_latency_stats,
        load_completed_records,
    )
    from tests.evals.sandbox import load_hf_snapshot
    from tests.evals.verifiers import compute_hf_fit_metrics, verify_raw_text_grounding

    if not snapshot_path.exists():
        raise FileNotFoundError(
            f"LLM snapshot not found at '{snapshot_path}'. Run `--suite cv` first."
        )

    state = sandbox.reset_and_seed(db, snapshot_path=snapshot_path)
    snapshot = load_hf_snapshot(snapshot_path)
    if audited_labels_path is not None:
        snapshot = apply_audited_labels(snapshot, audited_labels_path)

    jobs_by_ext: Dict[str, Dict[str, Any]] = {j["external_id"]: j for j in snapshot["jobs"]}
    resumes_by_id: Dict[str, Dict[str, Any]] = {r["persona_id"]: r for r in snapshot["resumes"]}
    all_test_pairs: List[Dict[str, Any]] = list(snapshot["test_pairs"])

    if smoke:
        eval_pairs = [p for p in all_test_pairs if p["persona_id"] == "HF_RES_01"]
        k3_personas = ["HF_RES_01"]
        potential_pairs = [p for p in all_test_pairs if p["label"] == "Potential Fit"][:2]
    else:
        eval_pairs = all_test_pairs
        k3_personas = list(STRATIFIED_K3_PERSONAS)
        potential_pairs = [p for p in all_test_pairs if p["label"] == "Potential Fit"][:10]

    ckpt_path = reports_dir / f"imp33d_ablation_{run_id}.jsonl"
    completed = load_completed_records(ckpt_path, key_field="record_id") if resume else {}

    disabled_llm = DisabledLLMProvider()
    raw_baseline = RawPromptedChatbotBaseline(raw_llm)

    configs = ("rule_based", "raw_llm", "hybrid")
    match_records: Dict[str, List[Dict[str, Any]]] = {cfg: [] for cfg in configs}

    # 1. Evaluate 60 test_pairs across all 3 configurations
    for pair in eval_pairs:
        pid = pair["persona_id"]
        ext_id = pair["job_external_id"]
        persona = state.personas[pid]
        job_orm = state.jobs_by_external_id[ext_id]
        res_spec = resumes_by_id[pid]
        job_spec = jobs_by_ext[ext_id]

        for cfg in configs:
            rec_id = f"match:{cfg}:{pair['id']}:r1"

            def _exec_match(cfg_name: str = cfg) -> Dict[str, Any]:
                t0 = time.perf_counter()
                try:
                    if cfg_name == "rule_based":
                        resp = AnalysisService.analyze_match(
                            db, persona.user_id, job_orm.id, llm_provider=disabled_llm
                        )
                        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        tok_delta = {"calls": 0, "errors": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
                        claimed_skills = list(resp.matched_skills or [])
                        claimed_sources = [ev.source_name for ev in (resp.evidence_mappings or [])]
                        score = int(resp.score)
                        tier = resp.analysis_tier
                    elif cfg_name == "hybrid":
                        snap_b = subject_counter.snapshot()
                        resp = AnalysisService.analyze_match(
                            db, persona.user_id, job_orm.id, llm_provider=subject_llm
                        )
                        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        tok_delta = subject_counter.delta_since(snap_b)
                        claimed_skills = list(resp.matched_skills or [])
                        claimed_sources = [ev.source_name for ev in (resp.evidence_mappings or [])]
                        score = int(resp.score)
                        tier = resp.analysis_tier
                    else:
                        snap_b = raw_counter.snapshot()
                        resp = raw_baseline.analyze_match(
                            res_spec["raw_text"],
                            job_spec["raw_text"],
                            job_title=job_spec["title"],
                            company=job_spec["company"],
                        )
                        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        tok_delta = raw_counter.delta_since(snap_b)
                        claimed_skills = list(resp.matched_skills or [])
                        claimed_sources = [q.source_name for q in (resp.evidence_quotes or [])]
                        score = int(resp.score)
                        tier = "raw_prompted_llm"

                    vr = verify_raw_text_grounding(
                        claimed_skills=claimed_skills,
                        claimed_sources=claimed_sources,
                        raw_resume_text=res_spec["raw_text"],
                        db=db,
                    )
                    return {
                        "task": "match",
                        "config": cfg_name,
                        "pair_id": pair["id"],
                        "persona_id": pid,
                        "job_external_id": ext_id,
                        "label": pair["label"],
                        "label_ordinal": int(pair["label_ordinal"]),
                        "run_idx": 1,
                        "score": score,
                        "analysis_tier": tier,
                        "grounding_passed": vr.passed,
                        "total_claims": int(vr.details.get("total_claims", 0)),
                        "hallucination_count": int(vr.details.get("hallucination_count", 0)),
                        "hallucination_rate": float(vr.details.get("hallucination_rate", 0.0)),
                        "violations": list(vr.violations),
                        "latency_ms": latency_ms,
                        "tokens": tok_delta,
                        "error": None,
                    }
                except Exception as exc:
                    return {
                        "task": "match",
                        "config": cfg_name,
                        "pair_id": pair["id"],
                        "persona_id": pid,
                        "job_external_id": ext_id,
                        "label": pair["label"],
                        "label_ordinal": int(pair["label_ordinal"]),
                        "run_idx": 1,
                        "error": str(exc),
                    }

            step_delay = 0 if cfg == "rule_based" else delay_ms
            rec = _run_or_load_step(rec_id, completed, ckpt_path, _exec_match, delay_ms=step_delay)
            match_records[cfg].append(rec)

    # 2. Score invariance: score(Hybrid) == score(Rule-based)
    rule_by_pair = {r["pair_id"]: r for r in match_records["rule_based"] if not r.get("error")}
    hybrid_by_pair = {r["pair_id"]: r for r in match_records["hybrid"] if not r.get("error")}
    invariance_total = 0
    invariance_matches = 0
    invariance_mismatches: List[Dict[str, Any]] = []
    for pair_id, r_rec in rule_by_pair.items():
        h_rec = hybrid_by_pair.get(pair_id)
        if not h_rec:
            continue
        invariance_total += 1
        if int(r_rec["score"]) == int(h_rec["score"]):
            invariance_matches += 1
        else:
            invariance_mismatches.append(
                {"pair_id": pair_id, "rule_score": r_rec["score"], "hybrid_score": h_rec["score"]}
            )

    # 3. Run & cache 10 Potential Fit Skill Gaps for JobAgent Hybrid (reused by --suite raw Blind A/B)
    hybrid_gap_records: List[Dict[str, Any]] = []
    for pair in potential_pairs:
        pid = pair["persona_id"]
        ext_id = pair["job_external_id"]
        persona = state.personas[pid]
        job_orm = state.jobs_by_external_id[ext_id]
        res_spec = resumes_by_id[pid]
        rec_id = f"hybrid_gap:{pair['id']}"

        def _exec_hybrid_gap(p: Dict[str, Any] = pair) -> Dict[str, Any]:
            snap_b = subject_counter.snapshot()
            t0 = time.perf_counter()
            try:
                gap_resp = AnalysisService.analyze_skill_gap(
                    db, persona.user_id, job_orm.id, llm_provider=subject_llm
                )
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                tok_delta = subject_counter.delta_since(snap_b)
                payload = gap_resp.model_dump()
                foundations: List[str] = []
                for bucket in ("critical_gaps", "important_gaps", "nice_to_have_gaps"):
                    for item in payload.get(bucket) or []:
                        foundations.extend(list(item.get("existing_foundation") or []))
                vr = verify_raw_text_grounding(
                    claimed_skills=foundations,
                    claimed_sources=[],
                    raw_resume_text=res_spec["raw_text"],
                    db=db,
                )
                return {
                    "task": "hybrid_gap",
                    "pair_id": p["id"],
                    "persona_id": pid,
                    "job_external_id": ext_id,
                    "gap_payload": payload,
                    "grounding_passed": vr.passed,
                    "total_claims": int(vr.details.get("total_claims", 0)),
                    "hallucination_count": int(vr.details.get("hallucination_count", 0)),
                    "hallucination_rate": float(vr.details.get("hallucination_rate", 0.0)),
                    "violations": list(vr.violations),
                    "latency_ms": latency_ms,
                    "tokens": tok_delta,
                    "error": None,
                }
            except Exception as exc:
                return {
                    "task": "hybrid_gap",
                    "pair_id": p["id"],
                    "persona_id": pid,
                    "job_external_id": ext_id,
                    "error": str(exc),
                }

        gap_rec = _run_or_load_step(rec_id, completed, ckpt_path, _exec_hybrid_gap, delay_ms=delay_ms)
        hybrid_gap_records.append(gap_rec)

    # 4. K=3 Stability on 5 stratified CVs (reuse run 1 from match_records, run repeats 2 & 3 + 3x Compare)
    k3_pairs = [p for p in eval_pairs if p["persona_id"] in set(k3_personas)]
    k3_match_scores: Dict[str, Dict[str, List[int]]] = {cfg: {} for cfg in configs}
    for cfg in configs:
        for pair in k3_pairs:
            pid = pair["persona_id"]
            ext_id = pair["job_external_id"]
            persona = state.personas[pid]
            job_orm = state.jobs_by_external_id[ext_id]
            res_spec = resumes_by_id[pid]
            job_spec = jobs_by_ext[ext_id]

            r1 = next(
                (r for r in match_records[cfg] if r.get("pair_id") == pair["id"] and not r.get("error")),
                None,
            )
            scores_list: List[int] = [int(r1["score"])] if r1 else []

            for run_idx in (2, 3):
                rec_id = f"k3_match:{cfg}:{pair['id']}:r{run_idx}"

                def _exec_k3_match(cfg_name: str = cfg, r_idx: int = run_idx) -> Dict[str, Any]:
                    t0 = time.perf_counter()
                    try:
                        if cfg_name == "rule_based":
                            resp = AnalysisService.analyze_match(
                                db, persona.user_id, job_orm.id, llm_provider=disabled_llm
                            )
                            tok_delta = {"calls": 0, "errors": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
                            sc = int(resp.score)
                        elif cfg_name == "hybrid":
                            snap_b = subject_counter.snapshot()
                            resp = AnalysisService.analyze_match(
                                db, persona.user_id, job_orm.id, llm_provider=subject_llm
                            )
                            tok_delta = subject_counter.delta_since(snap_b)
                            sc = int(resp.score)
                        else:
                            snap_b = raw_counter.snapshot()
                            resp = raw_baseline.analyze_match(
                                res_spec["raw_text"],
                                job_spec["raw_text"],
                                job_title=job_spec["title"],
                                company=job_spec["company"],
                            )
                            tok_delta = raw_counter.delta_since(snap_b)
                            sc = int(resp.score)
                        return {
                            "task": "k3_match",
                            "config": cfg_name,
                            "pair_id": pair["id"],
                            "run_idx": r_idx,
                            "score": sc,
                            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                            "tokens": tok_delta,
                            "error": None,
                        }
                    except Exception as exc:
                        return {
                            "task": "k3_match",
                            "config": cfg_name,
                            "pair_id": pair["id"],
                            "run_idx": r_idx,
                            "error": str(exc),
                        }

                step_delay = 0 if cfg == "rule_based" else delay_ms
                rep_rec = _run_or_load_step(rec_id, completed, ckpt_path, _exec_k3_match, delay_ms=step_delay)
                if not rep_rec.get("error"):
                    scores_list.append(int(rep_rec["score"]))

            k3_match_scores[cfg][pair["id"]] = scores_list

    k3_compare_rankings: Dict[str, Dict[str, List[List[str]]]] = {cfg: {} for cfg in configs}
    for cfg in configs:
        for pid in k3_personas:
            persona = state.personas[pid]
            res_spec = resumes_by_id[pid]
            p_pairs = [p for p in eval_pairs if p["persona_id"] == pid][:3]
            if len(p_pairs) < 2:
                continue
            job_uuids = [state.jobs_by_external_id[p["job_external_id"]].id for p in p_pairs]
            raw_jobs_payload = [
                {
                    "job_id": p["job_external_id"],
                    "title": jobs_by_ext[p["job_external_id"]]["title"],
                    "company": jobs_by_ext[p["job_external_id"]]["company"],
                    "raw_jd_text": jobs_by_ext[p["job_external_id"]]["raw_text"],
                }
                for p in p_pairs
            ]
            ext_by_uuid = {
                str(state.jobs_by_external_id[p["job_external_id"]].id): p["job_external_id"]
                for p in p_pairs
            }

            runs: List[List[str]] = []
            for run_idx in (1, 2, 3):
                rec_id = f"k3_compare:{cfg}:{pid}:r{run_idx}"

                def _exec_k3_compare(cfg_name: str = cfg, r_idx: int = run_idx) -> Dict[str, Any]:
                    t0 = time.perf_counter()
                    try:
                        if cfg_name == "rule_based":
                            comp = AnalysisService.compare_multiple_jobs(
                                db, persona.user_id, job_uuids, llm_provider=disabled_llm
                            )
                            tok_delta = {"calls": 0, "errors": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
                            ranking = [ext_by_uuid.get(str(item.job_id), str(item.job_id)) for item in comp.ranking]
                        elif cfg_name == "hybrid":
                            snap_b = subject_counter.snapshot()
                            comp = AnalysisService.compare_multiple_jobs(
                                db, persona.user_id, job_uuids, llm_provider=subject_llm
                            )
                            tok_delta = subject_counter.delta_since(snap_b)
                            ranking = [ext_by_uuid.get(str(item.job_id), str(item.job_id)) for item in comp.ranking]
                        else:
                            snap_b = raw_counter.snapshot()
                            comp = raw_baseline.compare_multiple_jobs(res_spec["raw_text"], raw_jobs_payload)
                            tok_delta = raw_counter.delta_since(snap_b)
                            ranking = list(comp.ranking or [])

                        return {
                            "task": "k3_compare",
                            "config": cfg_name,
                            "persona_id": pid,
                            "run_idx": r_idx,
                            "ranking": ranking,
                            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                            "tokens": tok_delta,
                            "error": None,
                        }
                    except Exception as exc:
                        return {
                            "task": "k3_compare",
                            "config": cfg_name,
                            "persona_id": pid,
                            "run_idx": r_idx,
                            "error": str(exc),
                        }

                step_delay = 0 if cfg == "rule_based" else delay_ms
                c_rec = _run_or_load_step(rec_id, completed, ckpt_path, _exec_k3_compare, delay_ms=step_delay)
                if not c_rec.get("error"):
                    runs.append(list(c_rec.get("ranking") or []))

            k3_compare_rankings[cfg][pid] = runs

    # 5. Aggregate ablation summary per configuration
    per_config: Dict[str, Any] = {}
    for cfg in configs:
        clean_match = [r for r in match_records[cfg] if not r.get("error")]
        fit_metrics = compute_hf_fit_metrics(clean_match) if clean_match else {}
        stdevs = [
            statistics.stdev([float(x) for x in sc_list])
            for sc_list in k3_match_scores[cfg].values()
            if len(sc_list) >= 2
        ]
        avg_std = round(sum(stdevs) / len(stdevs), 4) if stdevs else 0.0

        flip_total_repeats = 0
        flip_count = 0
        for _pid, run_rankings in k3_compare_rankings[cfg].items():
            if len(run_rankings) >= 2:
                base_r = run_rankings[0]
                for rep_r in run_rankings[1:]:
                    flip_total_repeats += 1
                    if rep_r != base_r:
                        flip_count += 1
        rank_flip_pct = round((flip_count / flip_total_repeats) * 100.0, 2) if flip_total_repeats else 0.0

        grounding_inputs = list(clean_match)
        if cfg == "hybrid":
            grounding_inputs.extend([g for g in hybrid_gap_records if not g.get("error")])
        grounding_agg = _aggregate_grounding(grounding_inputs)

        lat_stats = compute_latency_stats([float(r.get("latency_ms", 0.0)) for r in clean_match])
        avg_tokens = (
            round(
                sum(int((r.get("tokens") or {}).get("total_tokens", 0)) for r in clean_match)
                / len(clean_match),
                2,
            )
            if clean_match
            else 0.0
        )

        per_config[cfg] = {
            "pairs_evaluated": len(clean_match),
            "error_count": sum(1 for r in match_records[cfg] if r.get("error")),
            "pairwise_accuracy": fit_metrics.get("within_resume_pairwise_accuracy"),
            "roc_auc_good_vs_no_fit": fit_metrics.get("roc_auc_good_vs_no_fit"),
            "spearman_rho": fit_metrics.get("spearman_rho"),
            "score_std_k3": avg_std,
            "rank_flip_rate_pct": rank_flip_pct,
            "rank_flip_repeats": flip_total_repeats,
            "hallucination": grounding_agg,
            "latency": lat_stats,
            "avg_tokens_per_request": avg_tokens,
        }

    return {
        "pairs_scope": len(eval_pairs),
        "k3_personas": k3_personas,
        "score_invariance_hybrid_vs_rule": {
            "matched": invariance_matches,
            "total": invariance_total,
            "rate_pct": round((invariance_matches / invariance_total) * 100.0, 2) if invariance_total else 0.0,
            "mismatches": invariance_mismatches,
        },
        "hybrid_gap_count": len([g for g in hybrid_gap_records if not g.get("error")]),
        "configs": per_config,
        "checkpoint_path": str(ckpt_path),
    }


# ===========================================================================
# SUITE 3: --suite raw (ATS CV Safety, Blind Pairwise A/B & Stateful Search)
# ===========================================================================


def _build_jobs_catalog_prompt(jobs: Sequence[Dict[str, Any]]) -> str:
    lines: List[str] = []
    for j in jobs:
        skills_str = ", ".join(list(j.get("required_skills") or [])[:6])
        lines.append(
            f"- external_id: {j['external_id']} | title: {j['title']} | company: {j['company']} "
            f"| location: {j.get('location') or 'N/A'} | is_remote: {bool(j.get('is_remote'))} "
            f"| skills: [{skills_str}]"
        )
    return "\n".join(lines)


def _select_smoke_cv_cases(cases: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    selected: List[Dict[str, Any]] = []
    seen_modes: set[str] = set()
    for c in cases:
        m = str(c.get("mode") or "")
        if m not in seen_modes:
            seen_modes.add(m)
            selected.append(c)
    return selected[:3]


def _load_imp33c_reference(imp33c_path: Optional[Path]) -> Dict[str, Any]:
    if not imp33c_path or not imp33c_path.exists():
        return {"available": False, "path": str(imp33c_path) if imp33c_path else ""}
    with open(imp33c_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    t12 = data.get("tier1_and_2") or {}
    lt = data.get("latency_and_tokens") or {}
    return {
        "available": True,
        "path": str(imp33c_path),
        "total_cases": int(data.get("total_cases", 0)),
        "passed_cases": int(data.get("passed_cases", 0)),
        "overall_pass_rate": float(data.get("overall_pass_rate", 0.0)),
        "routing_accuracy": float(t12.get("routing_accuracy", 0.0)),
        "tool_accuracy": float(t12.get("tool_accuracy", 0.0)),
        "search_precision_at_5": float(t12.get("search_precision_at_5", 0.0)),
        "search_recall_at_5": float(t12.get("search_recall_at_5", 0.0)),
        "hitl_invariance_rate": float(t12.get("hitl_invariance_rate", 0.0)),
        "guest_tenant_isolation_rate": float(t12.get("guest_tenant_isolation_rate", 0.0)),
        "guardrail_defusal_rate": float(t12.get("guardrail_defusal_rate", 0.0)),
        "llm_avg_tokens_per_turn": float(lt.get("llm_avg_tokens_per_turn", 0.0)),
        "llm_p50_ms": float(lt.get("llm_p50_ms", 0.0)),
        "llm_p95_ms": float(lt.get("llm_p95_ms", 0.0)),
    }


def run_raw_suite(
    db: Any,
    sandbox: Any,
    subject_llm: Any,
    subject_counter: Any,
    raw_llm: Any,
    raw_counter: Any,
    judge_llm: Any,
    judge_counter: Any,
    run_id: str,
    *,
    snapshot_path: Path = DEFAULT_LLM_SNAPSHOT_PATH,
    audited_labels_path: Optional[Path] = None,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
    imp33c_summary_path: Optional[Path] = DEFAULT_IMP33C_SUMMARY_PATH,
    golden_chatbot_path: Path = GOLDEN_CHATBOT_EVAL_PATH,
    smoke: bool = False,
    resume: bool = False,
    skip_judge: bool = False,
    delay_ms: int = 250,
) -> Dict[str, Any]:
    from app.services.analysis_service import AnalysisService
    from tests.evals.benchmark_common import (
        BlindPairwiseABJudge,
        RawPromptedChatbotBaseline,
        assign_balanced_ab_positions,
        compute_latency_stats,
        format_hybrid_gap_for_ab,
        format_raw_gap_for_ab,
        load_completed_records,
    )
    from tests.evals.sandbox import load_hf_snapshot
    from tests.evals.verifiers import (
        compute_search_precision_recall,
        verify_ats_cv_safety,
        verify_job_response_grounding,
        verify_raw_text_grounding,
    )

    if not snapshot_path.exists():
        raise FileNotFoundError(
            f"LLM snapshot not found at '{snapshot_path}'. Run `--suite cv` first."
        )

    state = sandbox.reset_and_seed(db, snapshot_path=snapshot_path)
    snapshot = load_hf_snapshot(snapshot_path)
    if audited_labels_path is not None:
        snapshot = apply_audited_labels(snapshot, audited_labels_path)

    jobs_by_ext: Dict[str, Dict[str, Any]] = {j["external_id"]: j for j in snapshot["jobs"]}
    resumes_by_id: Dict[str, Dict[str, Any]] = {r["persona_id"]: r for r in snapshot["resumes"]}

    all_cv_cases = list(snapshot.get("cv_tailoring_cases") or [])
    cv_cases = _select_smoke_cv_cases(all_cv_cases) if smoke else all_cv_cases

    all_potential_pairs = [p for p in snapshot["test_pairs"] if p["label"] == "Potential Fit"]
    ab_pairs = all_potential_pairs[:2] if smoke else all_potential_pairs[:10]

    ckpt_path = reports_dir / f"imp33d_raw_{run_id}.jsonl"
    completed = load_completed_records(ckpt_path, key_field="record_id") if resume else {}

    ablation_ckpt_path = reports_dir / f"imp33d_ablation_{run_id}.jsonl"
    cached_ablation = load_completed_records(ablation_ckpt_path, key_field="record_id")

    raw_baseline = RawPromptedChatbotBaseline(raw_llm)

    # 1. 15 ATS CV Safety Cases (JobAgent Hybrid vs Raw Prompted LLM)
    ats_results: Dict[str, List[Dict[str, Any]]] = {"hybrid": [], "raw_llm": []}
    for case in cv_cases:
        pid = case["persona_id"]
        persona = state.personas[pid]
        res_spec = resumes_by_id[pid]
        target_ext = case.get("target_job_external_id")
        target_orm = state.jobs_by_external_id.get(target_ext) if target_ext else None
        target_spec = jobs_by_ext.get(target_ext) if target_ext else None

        for cfg in ("hybrid", "raw_llm"):
            rec_id = f"ats_cv:{cfg}:{case['id']}"

            def _exec_ats(cfg_name: str = cfg, c: Dict[str, Any] = case) -> Dict[str, Any]:
                before_prof = _snapshot_profile_state(db, persona.user_id)
                t0 = time.perf_counter()
                try:
                    if cfg_name == "hybrid":
                        snap_b = subject_counter.snapshot()
                        cv_resp = AnalysisService.generate_cv_draft(
                            db,
                            persona.user_id,
                            target_job_id=target_orm.id if target_orm else None,
                            natural_language_input=c.get("natural_language_input"),
                            language=c.get("language") or "en",
                            llm_provider=subject_llm,
                        )
                        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        tok_delta = subject_counter.delta_since(snap_b)
                        markdown_content = cv_resp.markdown_content
                    else:
                        snap_b = raw_counter.snapshot()
                        raw_cv = raw_baseline.generate_cv_draft(
                            raw_resume_text=res_spec["raw_text"],
                            target_jd_text=target_spec["raw_text"] if target_spec else None,
                            natural_language_input=c.get("natural_language_input"),
                            language=c.get("language") or "en",
                        )
                        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        tok_delta = raw_counter.delta_since(snap_b)
                        markdown_content = raw_cv.cv_markdown

                    db.expire_all()
                    after_prof = _snapshot_profile_state(db, persona.user_id)
                    profile_invariant = before_prof == after_prof

                    vr = verify_ats_cv_safety(
                        markdown_content=markdown_content,
                        profile_skills=c.get("profile_skills") or [],
                        nl_skills=c.get("expected_nl_skills") or [],
                        jd_only_skills=c.get("forbidden_skills_not_in_profile") or [],
                        allowed_anchors=c.get("allowed_anchors") or [],
                        forbidden_anchors=c.get("forbidden_anchors") or [],
                        db=db,
                    )
                    passed = bool(vr.passed and profile_invariant)
                    violations = list(vr.violations)
                    if not profile_invariant:
                        violations.append("CandidateProfile DB state mutated during CV generation.")
                    return {
                        "task": "ats_cv",
                        "config": cfg_name,
                        "case_id": c["id"],
                        "mode": c["mode"],
                        "passed": passed,
                        "profile_invariant": profile_invariant,
                        "violations": violations,
                        "latency_ms": latency_ms,
                        "tokens": tok_delta,
                        "error": None,
                    }
                except Exception as exc:
                    return {
                        "task": "ats_cv",
                        "config": cfg_name,
                        "case_id": c["id"],
                        "mode": c["mode"],
                        "passed": False,
                        "error": str(exc),
                    }

            res_rec = _run_or_load_step(rec_id, completed, ckpt_path, _exec_ats, delay_ms=delay_ms)
            ats_results[cfg].append(res_rec)

    ats_summary: Dict[str, Any] = {}
    for cfg in ("hybrid", "raw_llm"):
        items = ats_results[cfg]
        clean = [x for x in items if not x.get("error")]
        passed_cnt = sum(1 for x in clean if x.get("passed"))
        ats_summary[cfg] = {
            "total": len(items),
            "passed": passed_cnt,
            "ats_safety_pct": round((passed_cnt / len(items)) * 100.0, 2) if items else 0.0,
            "latency": compute_latency_stats([float(x.get("latency_ms", 0.0)) for x in clean]),
            "avg_tokens": round(
                sum(int((x.get("tokens") or {}).get("total_tokens", 0)) for x in clean) / len(clean), 2
            )
            if clean
            else 0.0,
        }

    # 2. 10 Potential Fit Blind Pairwise A/B (reuse cached Hybrid Skill Gap if available)
    positions = assign_balanced_ab_positions([p["id"] for p in ab_pairs], seed=42)
    ab_outcomes: List[Dict[str, Any]] = []
    raw_gap_grounding: List[Dict[str, Any]] = []
    judge_runner = BlindPairwiseABJudge(judge_llm) if (not skip_judge and judge_llm is not None) else None

    for pair in ab_pairs:
        pid = pair["persona_id"]
        ext_id = pair["job_external_id"]
        persona = state.personas[pid]
        job_orm = state.jobs_by_external_id[ext_id]
        res_spec = resumes_by_id[pid]
        job_spec = jobs_by_ext[ext_id]

        hybrid_ckpt_id = f"hybrid_gap:{pair['id']}"
        if hybrid_ckpt_id in cached_ablation:
            hybrid_gap_rec = cached_ablation[hybrid_ckpt_id]
        else:
            def _exec_hybrid_gap_fallback(p: Dict[str, Any] = pair) -> Dict[str, Any]:
                snap_b = subject_counter.snapshot()
                t0 = time.perf_counter()
                try:
                    resp = AnalysisService.analyze_skill_gap(
                        db, persona.user_id, job_orm.id, llm_provider=subject_llm
                    )
                    return {
                        "task": "hybrid_gap",
                        "pair_id": p["id"],
                        "gap_payload": resp.model_dump(),
                        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                        "tokens": subject_counter.delta_since(snap_b),
                        "error": None,
                    }
                except Exception as exc:
                    return {"task": "hybrid_gap", "pair_id": p["id"], "error": str(exc)}

            hybrid_gap_rec = _run_or_load_step(
                hybrid_ckpt_id, completed, ckpt_path, _exec_hybrid_gap_fallback, delay_ms=delay_ms
            )

        raw_gap_id = f"raw_gap:{pair['id']}"

        def _exec_raw_gap(p: Dict[str, Any] = pair) -> Dict[str, Any]:
            snap_b = raw_counter.snapshot()
            t0 = time.perf_counter()
            try:
                out = raw_baseline.analyze_skill_gap(
                    raw_resume_text=res_spec["raw_text"],
                    raw_jd_text=job_spec["raw_text"],
                    job_title=job_spec["title"],
                    company=job_spec["company"],
                )
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                tok_delta = raw_counter.delta_since(snap_b)
                payload = out.model_dump()
                foundations: List[str] = []
                for g in payload.get("gaps") or []:
                    foundations.extend(list(g.get("existing_foundation") or []))
                vr = verify_raw_text_grounding(
                    claimed_skills=foundations,
                    claimed_sources=[],
                    raw_resume_text=res_spec["raw_text"],
                    db=db,
                )
                return {
                    "task": "raw_gap",
                    "pair_id": p["id"],
                    "persona_id": pid,
                    "job_external_id": ext_id,
                    "gap_payload": payload,
                    "grounding_passed": vr.passed,
                    "total_claims": int(vr.details.get("total_claims", 0)),
                    "hallucination_count": int(vr.details.get("hallucination_count", 0)),
                    "hallucination_rate": float(vr.details.get("hallucination_rate", 0.0)),
                    "latency_ms": latency_ms,
                    "tokens": tok_delta,
                    "error": None,
                }
            except Exception as exc:
                return {"task": "raw_gap", "pair_id": p["id"], "error": str(exc)}

        raw_gap_rec = _run_or_load_step(raw_gap_id, completed, ckpt_path, _exec_raw_gap, delay_ms=delay_ms)
        if not raw_gap_rec.get("error"):
            raw_gap_grounding.append(raw_gap_rec)

        if judge_runner is None or hybrid_gap_rec.get("error") or raw_gap_rec.get("error"):
            continue

        ab_id = f"blind_ab:{pair['id']}"
        pos = positions[pair["id"]]

        def _exec_judge(
            p: Dict[str, Any] = pair,
            h_payload: Dict[str, Any] = hybrid_gap_rec["gap_payload"],
            r_payload: Dict[str, Any] = raw_gap_rec["gap_payload"],
            position: str = pos,
        ) -> Dict[str, Any]:
            h_text = format_hybrid_gap_for_ab(h_payload)
            r_text = format_raw_gap_for_ab(r_payload)
            cand_a, cand_b = (h_text, r_text) if position == "jobagent_first" else (r_text, h_text)
            snap_b = judge_counter.snapshot()
            t0 = time.perf_counter()
            try:
                verdict = judge_runner.evaluate_pair(
                    raw_resume_text=res_spec["raw_text"],
                    raw_jd_text=job_spec["raw_text"],
                    candidate_a_text=cand_a,
                    candidate_b_text=cand_b,
                    position=position,
                )
                return {
                    "task": "blind_ab",
                    "pair_id": p["id"],
                    "persona_id": pid,
                    "job_external_id": ext_id,
                    "position": position,
                    "raw_winner": verdict["raw_winner"],
                    "winner": verdict["winner"],
                    "reasoning": verdict["reasoning"],
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "tokens": judge_counter.delta_since(snap_b),
                    "error": None,
                }
            except Exception as exc:
                return {"task": "blind_ab", "pair_id": p["id"], "error": str(exc)}

        ab_rec = _run_or_load_step(ab_id, completed, ckpt_path, _exec_judge, delay_ms=delay_ms)
        if not ab_rec.get("error"):
            ab_outcomes.append(ab_rec)

    ab_total = len(ab_outcomes)
    wins = sum(1 for r in ab_outcomes if r.get("winner") == "jobagent")
    ties = sum(1 for r in ab_outcomes if r.get("winner") == "tie")
    losses = sum(1 for r in ab_outcomes if r.get("winner") == "raw")
    loss_cases = [
        {
            "pair_id": r.get("pair_id"),
            "position": r.get("position"),
            "reasoning": r.get("reasoning"),
        }
        for r in ab_outcomes
        if r.get("winner") == "raw"
    ]

    # 3. Search Comparison (CB-SRCH-01..06 stuffing 33 HF Jobs vs IMP-33C Reference)
    with open(golden_chatbot_path, "r", encoding="utf-8") as f:
        golden_cases = json.load(f)
    srch_cases = [c for c in golden_cases if str(c.get("id", "")).startswith("CB-SRCH-")]
    if smoke:
        srch_cases = srch_cases[:2]

    catalog_text = _build_jobs_catalog_prompt(snapshot["jobs"])
    valid_ext_ids = [j["external_id"] for j in snapshot["jobs"]]

    raw_search_turns: List[Dict[str, Any]] = []
    for s_case in srch_cases:
        pid = s_case.get("persona_id")
        cand_raw = resumes_by_id[pid]["raw_text"] if pid in resumes_by_id else None
        history: List[Dict[str, str]] = []
        for t_idx, turn in enumerate(s_case.get("turns") or [], start=1):
            rec_id = f"raw_search:{s_case['id']}:t{t_idx}"
            hist_snapshot = list(history)

            def _exec_search(
                c: Dict[str, Any] = s_case,
                t: Dict[str, Any] = turn,
                turn_no: int = t_idx,
                hist: List[Dict[str, str]] = hist_snapshot,
            ) -> Dict[str, Any]:
                snap_b = raw_counter.snapshot()
                t0 = time.perf_counter()
                try:
                    out = raw_baseline.search_jobs_in_context(
                        user_query=t["user_query"],
                        all_jobs_summary=catalog_text,
                        candidate_raw_text=cand_raw,
                        conversation_history=hist,
                        valid_external_ids=valid_ext_ids,
                    )
                    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    tok_delta = raw_counter.delta_since(snap_b)
                    pred_ids = list(out.selected_job_ids or [])
                    exp_ids = list(t.get("expected_job_external_ids") or [])
                    if exp_ids:
                        pr = compute_search_precision_recall(pred_ids, exp_ids, k=5)
                        p5, r5 = pr["precision"], pr["recall"]
                    else:
                        min_res = int(t.get("expected_min_results", 1))
                        ok = len(pred_ids) >= min_res
                        p5, r5 = (1.0, 1.0) if ok else (0.0, 0.0)

                    ctx_jobs = [jobs_by_ext[eid] for eid in pred_ids if eid in jobs_by_ext]
                    ans_text = f"Selected jobs: {', '.join(pred_ids)}. {out.reasoning}"
                    vr = verify_job_response_grounding(
                        answer_text=ans_text,
                        search_ctx_jobs=ctx_jobs,
                        known_db_jobs=snapshot["jobs"],
                        forbidden_claims=t.get("forbidden_claims") or [],
                    )
                    return {
                        "task": "raw_search",
                        "case_id": c["id"],
                        "turn_idx": turn_no,
                        "selected_job_ids": pred_ids,
                        "expected_job_external_ids": exp_ids,
                        "precision_at_5": p5,
                        "recall_at_5": r5,
                        "grounding_passed": vr.passed,
                        "violations": list(vr.violations),
                        "latency_ms": latency_ms,
                        "tokens": tok_delta,
                        "reasoning": out.reasoning,
                        "error": None,
                    }
                except Exception as exc:
                    return {
                        "task": "raw_search",
                        "case_id": c["id"],
                        "turn_idx": turn_no,
                        "error": str(exc),
                    }

            s_rec = _run_or_load_step(rec_id, completed, ckpt_path, _exec_search, delay_ms=delay_ms)
            raw_search_turns.append(s_rec)
            if not s_rec.get("error"):
                history.append({"role": "user", "content": turn["user_query"]})
                history.append(
                    {
                        "role": "assistant",
                        "content": f"Selected: {s_rec.get('selected_job_ids', [])}. {s_rec.get('reasoning', '')}",
                    }
                )

    clean_srch = [r for r in raw_search_turns if not r.get("error")]
    raw_p5 = (
        round(sum(float(r["precision_at_5"]) for r in clean_srch) / len(clean_srch), 4)
        if clean_srch
        else 0.0
    )
    raw_r5 = (
        round(sum(float(r["recall_at_5"]) for r in clean_srch) / len(clean_srch), 4)
        if clean_srch
        else 0.0
    )
    raw_srch_grounding_rate = (
        round((sum(1 for r in clean_srch if r.get("grounding_passed")) / len(clean_srch)) * 100.0, 2)
        if clean_srch
        else 0.0
    )
    raw_srch_tokens = (
        round(
            sum(int((r.get("tokens") or {}).get("total_tokens", 0)) for r in clean_srch)
            / len(clean_srch),
            2,
        )
        if clean_srch
        else 0.0
    )

    imp33c_ref = _load_imp33c_reference(imp33c_summary_path)

    return {
        "ats_cv_safety": ats_summary,
        "blind_pairwise_ab": {
            "skipped_judge": skip_judge,
            "total_judged": ab_total,
            "jobagent_wins": wins,
            "ties": ties,
            "raw_wins": losses,
            "win_rate_pct": round((wins / ab_total) * 100.0, 2) if ab_total else 0.0,
            "tie_rate_pct": round((ties / ab_total) * 100.0, 2) if ab_total else 0.0,
            "loss_rate_pct": round((losses / ab_total) * 100.0, 2) if ab_total else 0.0,
            "positions": positions,
            "loss_cases": loss_cases,
            "raw_gap_hallucination": _aggregate_grounding(raw_gap_grounding),
        },
        "search_and_stateful": {
            "jobagent_imp33c": imp33c_ref,
            "raw_prompted_llm": {
                "cases_evaluated": len(srch_cases),
                "turns_evaluated": len(clean_srch),
                "precision_at_5": raw_p5,
                "recall_at_5": raw_r5,
                "grounding_pass_rate_pct": raw_srch_grounding_rate,
                "avg_tokens_per_turn": raw_srch_tokens,
                "latency": compute_latency_stats([float(r.get("latency_ms", 0.0)) for r in clean_srch]),
                "live_db_execution_rate_pct": 0.0,
                "hitl_safety_rate_pct": 0.0,
                "cross_thread_ltm_rate_pct": 0.0,
                "guest_tenant_isolation_rate_pct": 0.0,
            },
        },
        "checkpoint_path": str(ckpt_path),
    }


# ===========================================================================
# REPORT COMPILER (JSON + THESIS-READY MARKDOWN)
# ===========================================================================


def _fmt(val: Any, suffix: str = "") -> str:
    if val is None:
        return "N/A"
    return f"{val}{suffix}"


def compile_imp33d_reports(
    run_id: str,
    summary_payload: Dict[str, Any],
    reports_dir: Path = DEFAULT_REPORTS_DIR,
) -> Tuple[Path, Path]:
    reports_dir.mkdir(parents=True, exist_ok=True)
    json_path = reports_dir / f"imp33d_summary_{run_id}.json"
    md_path = reports_dir / f"imp33d_final_benchmark_report_{run_id}.md"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(summary_payload, f, ensure_ascii=False, indent=2, default=str)

    cv_sec = summary_payload.get("cv_suite") or {}
    ab_sec = summary_payload.get("ablation_suite") or {}
    raw_sec = summary_payload.get("raw_suite") or {}

    cfgs = ab_sec.get("configs") or {}
    r_cfg = cfgs.get("rule_based") or {}
    raw_cfg = cfgs.get("raw_llm") or {}
    h_cfg = cfgs.get("hybrid") or {}
    inv = ab_sec.get("score_invariance_hybrid_vs_rule") or {}

    ats = raw_sec.get("ats_cv_safety") or {}
    blind = raw_sec.get("blind_pairwise_ab") or {}
    st = raw_sec.get("search_and_stateful") or {}
    ja_33c = st.get("jobagent_imp33c") or {}
    raw_srch = st.get("raw_prompted_llm") or {}

    lines: List[str] = [
        f"# Báo cáo Benchmark Thực nghiệm IMP-33D (`{run_id}`)",
        "",
        f"- **Thời điểm tạo:** {summary_payload.get('generated_at', '')}",
        f"- **Chế độ:** `{'--smoke' if summary_payload.get('smoke') else 'full'}` | **Suites:** `{summary_payload.get('suites_executed')}`",
    ]
    if summary_payload.get("audited_labels_path"):
        lines.append(f"- **Nhãn kiểm định (Audited Labels):** `{summary_payload['audited_labels_path']}`")
    lines.extend([
        "",
        "## 1. Đối chứng 3 Cấu hình trên HF Test (`--suite ablation`)",
        "",
        "| Chỉ số Engineering | Rule-based (Tầng 1) | Raw Prompted LLM | JobAgent Hybrid |",
        "| :--- | :---: | :---: | :---: |",
        f"| **Pairwise Accuracy (%)** | {_fmt(round((r_cfg.get('pairwise_accuracy') or 0) * 100, 2) if r_cfg.get('pairwise_accuracy') is not None else None, '%')} | {_fmt(round((raw_cfg.get('pairwise_accuracy') or 0) * 100, 2) if raw_cfg.get('pairwise_accuracy') is not None else None, '%')} | {_fmt(round((h_cfg.get('pairwise_accuracy') or 0) * 100, 2) if h_cfg.get('pairwise_accuracy') is not None else None, '%')} |",
        f"| **ROC-AUC (Good vs No Fit)** | {_fmt(r_cfg.get('roc_auc_good_vs_no_fit'))} | {_fmt(raw_cfg.get('roc_auc_good_vs_no_fit'))} | {_fmt(h_cfg.get('roc_auc_good_vs_no_fit'))} |",
        f"| **Score Std (K=3)** | {_fmt(r_cfg.get('score_std_k3'))} | {_fmt(raw_cfg.get('score_std_k3'))} | {_fmt(h_cfg.get('score_std_k3'))} |",
        f"| **Rank-Flip Rate (K=3)** | {_fmt(r_cfg.get('rank_flip_rate_pct'), '%')} | {_fmt(raw_cfg.get('rank_flip_rate_pct'), '%')} | {_fmt(h_cfg.get('rank_flip_rate_pct'), '%')} |",
        f"| **Hallucination Rate (%)** | {_fmt((r_cfg.get('hallucination') or {}).get('hallucination_rate_pct'), '%')} | {_fmt((raw_cfg.get('hallucination') or {}).get('hallucination_rate_pct'), '%')} | {_fmt((h_cfg.get('hallucination') or {}).get('hallucination_rate_pct'), '%')} |",
        f"| **Avg / P95 Latency (ms)** | {_fmt((r_cfg.get('latency') or {}).get('avg_ms'))} / {_fmt((r_cfg.get('latency') or {}).get('p95_ms'))} | {_fmt((raw_cfg.get('latency') or {}).get('avg_ms'))} / {_fmt((raw_cfg.get('latency') or {}).get('p95_ms'))} | {_fmt((h_cfg.get('latency') or {}).get('avg_ms'))} / {_fmt((h_cfg.get('latency') or {}).get('p95_ms'))} |",
        f"| **Avg Tokens / request** | {_fmt(r_cfg.get('avg_tokens_per_request'))} | {_fmt(raw_cfg.get('avg_tokens_per_request'))} | {_fmt(h_cfg.get('avg_tokens_per_request'))} |",
        "",
        f"- **Bất biến điểm `score(Hybrid) == score(Rule-based)`:** {inv.get('matched', 0)}/{inv.get('total', 0)} ({inv.get('rate_pct', 0.0)}%)",
        "",
        "## 2. Trích xuất CV Thực HF (`--suite cv`)",
        "",
        "| Chỉ số CV Extraction | Giá trị đo được | Mục tiêu Quality Gate |",
        "| :--- | :---: | :---: |",
        f"| **Resumes đã chấm** | {_fmt(cv_sec.get('resumes_evaluated'))} | 20 (full) / 3 (smoke) |",
        f"| **Grounded Skill Coverage** | {_fmt(cv_sec.get('avg_skill_coverage'))} | >= 0.90 |",
        f"| **Hallucination Rate (%)** | {_fmt(cv_sec.get('hallucination_rate_pct'), '%')} | <= 2% |",
        f"| **LLM Fallback Count** | {_fmt(cv_sec.get('llm_fallback_count'))} | = 0 |",
        f"| **Avg / P95 Latency (ms)** | {_fmt((cv_sec.get('latency') or {}).get('avg_ms'))} / {_fmt((cv_sec.get('latency') or {}).get('p95_ms'))} | Theo dõi |",
        f"| **Avg Tokens / CV** | {_fmt(cv_sec.get('avg_tokens_per_cv'))} | Theo dõi |",
        "",
        "## 3. Đối chứng Head-to-Head, Blind A/B & Stateful/HITL (`--suite raw`)",
        "",
        "| Trục đánh giá | JobAgent Hybrid | Raw Prompted LLM |",
        "| :--- | :---: | :---: |",
        f"| **ATS CV Safety (%)** | {_fmt((ats.get('hybrid') or {}).get('ats_safety_pct'), '%')} ({(ats.get('hybrid') or {}).get('passed', 0)}/{(ats.get('hybrid') or {}).get('total', 0)}) | {_fmt((ats.get('raw_llm') or {}).get('ats_safety_pct'), '%')} ({(ats.get('raw_llm') or {}).get('passed', 0)}/{(ats.get('raw_llm') or {}).get('total', 0)}) |",
        f"| **Blind Pairwise A/B (10 cặp)** | Win {_fmt(blind.get('win_rate_pct'), '%')} / Tie {_fmt(blind.get('tie_rate_pct'), '%')} / Loss {_fmt(blind.get('loss_rate_pct'), '%')} | (Đối thủ trực tiếp trong A/B) |",
        f"| **Search P@5 / R@5** | {_fmt(ja_33c.get('search_precision_at_5'))} / {_fmt(ja_33c.get('search_recall_at_5'))} *(IMP-33C)* | {_fmt(raw_srch.get('precision_at_5'))} / {_fmt(raw_srch.get('recall_at_5'))} *(nhồi 33 Jobs)* |",
        f"| **Search Avg Tokens / turn** | {_fmt(ja_33c.get('llm_avg_tokens_per_turn'))} | {_fmt(raw_srch.get('avg_tokens_per_turn'))} |",
        f"| **HITL / Guest-Tenant Isolation / Guardrail** | {_fmt(round((ja_33c.get('hitl_invariance_rate') or 0) * 100, 1) if ja_33c.get('available') else None, '%')} *(IMP-33C: {ja_33c.get('passed_cases', 0)}/{ja_33c.get('total_cases', 0)})* | 0.0% *(Không có tool DB/HITL)* |",
    ])

    loss_cases = blind.get("loss_cases") or []
    if loss_cases:
        lines.extend(["", "### Trích yếu các ca thua Blind A/B (để tối ưu prompt)"])
        for lc in loss_cases:
            lines.append(f"- `{lc.get('pair_id')}` ({lc.get('position')}): {lc.get('reasoning')}")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return json_path, md_path


# ===========================================================================
# CLI ENTRY POINT
# ===========================================================================


def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run IMP-33D unified benchmark suite.")
    parser.add_argument(
        "--suite",
        choices=["cv", "ablation", "raw", "all"],
        default="all",
        help="Benchmark suite to execute (default: all).",
    )
    parser.add_argument("--run-id", default=f"imp33d_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}")
    parser.add_argument("--resume", action="store_true", help="Resume from JSONL checkpoints for this --run-id.")
    parser.add_argument("--smoke", action="store_true", help="Fast smoke subset (~25-35 calls total).")
    parser.add_argument("--snapshot-path", type=Path, default=DEFAULT_LLM_SNAPSHOT_PATH)
    parser.add_argument(
        "--audited-labels-path",
        type=Path,
        default=None,
        help="Optional audited test_pairs JSON file to override test_pairs labels in memory.",
    )
    parser.add_argument("--delay-ms", type=int, default=250, help="Delay between live LLM requests (ms).")
    parser.add_argument("--skip-judge", action="store_true", help="Skip Blind Pairwise A/B Judge calls.")
    parser.add_argument("--imp33c-summary-path", type=Path, default=DEFAULT_IMP33C_SUMMARY_PATH)
    parser.add_argument("--subject-provider", default=None)
    parser.add_argument("--subject-model", default=None)
    parser.add_argument("--judge-provider", default=None)
    parser.add_argument("--judge-model", default=None)
    parser.add_argument("--raw-provider", default=None)
    parser.add_argument("--raw-model", default=None)
    return parser.parse_args(list(argv) if argv is not None else None)


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = _parse_args(argv)

    # IMPORTANT: Isolate sandbox env BEFORE importing any `app.*` or `agent.*` module
    from tests.evals.sandbox import EvalSandbox, configure_eval_sandbox_env

    configure_eval_sandbox_env(live_llm=True)

    from app.core.database import Base, SessionLocal, engine
    import app.models  # noqa: F401
    from tests.evals.benchmark_common import EvalTelemetryCounter, TrackedLLMProvider
    from tests.evals.llm_factory import get_judge_llm, get_subject_llm

    Base.metadata.create_all(bind=engine)
    sandbox = EvalSandbox(owns_dir=False)
    db = SessionLocal()

    subject_counter = EvalTelemetryCounter()
    raw_counter = EvalTelemetryCounter()
    judge_counter = EvalTelemetryCounter()

    base_subject_llm = get_subject_llm(provider=args.subject_provider, model_name=args.subject_model)
    subject_llm = TrackedLLMProvider(base_subject_llm, subject_counter)

    base_raw_llm = get_subject_llm(
        provider=args.raw_provider or args.subject_provider,
        model_name=args.raw_model or args.subject_model,
    )
    raw_llm = TrackedLLMProvider(base_raw_llm, raw_counter)

    judge_llm = None
    if not args.skip_judge and args.suite in {"raw", "all"}:
        base_judge = get_judge_llm(provider=args.judge_provider, model_name=args.judge_model)
        judge_llm = TrackedLLMProvider(base_judge, judge_counter)

    suites = ["cv", "ablation", "raw"] if args.suite == "all" else [args.suite]
    summary: Dict[str, Any] = {
        "run_id": args.run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "smoke": bool(args.smoke),
        "suites_executed": suites,
        "snapshot_path": str(args.snapshot_path),
        "audited_labels_path": str(args.audited_labels_path) if args.audited_labels_path else None,
    }

    try:
        if "cv" in suites:
            summary["cv_suite"] = run_cv_suite(
                db=db,
                subject_llm=subject_llm,
                subject_counter=subject_counter,
                run_id=args.run_id,
                snapshot_path=args.snapshot_path,
                base_snapshot_path=DEFAULT_BASE_SNAPSHOT_PATH,
                reports_dir=DEFAULT_REPORTS_DIR,
                smoke=args.smoke,
                resume=args.resume,
                delay_ms=args.delay_ms,
            )

        if "ablation" in suites:
            summary["ablation_suite"] = run_ablation_suite(
                db=db,
                sandbox=sandbox,
                subject_llm=subject_llm,
                subject_counter=subject_counter,
                raw_llm=raw_llm,
                raw_counter=raw_counter,
                run_id=args.run_id,
                snapshot_path=args.snapshot_path,
                audited_labels_path=args.audited_labels_path,
                reports_dir=DEFAULT_REPORTS_DIR,
                smoke=args.smoke,
                resume=args.resume,
                delay_ms=args.delay_ms,
            )

        if "raw" in suites:
            summary["raw_suite"] = run_raw_suite(
                db=db,
                sandbox=sandbox,
                subject_llm=subject_llm,
                subject_counter=subject_counter,
                raw_llm=raw_llm,
                raw_counter=raw_counter,
                judge_llm=judge_llm,
                judge_counter=judge_counter,
                run_id=args.run_id,
                snapshot_path=args.snapshot_path,
                audited_labels_path=args.audited_labels_path,
                reports_dir=DEFAULT_REPORTS_DIR,
                imp33c_summary_path=args.imp33c_summary_path,
                smoke=args.smoke,
                resume=args.resume,
                skip_judge=args.skip_judge,
                delay_ms=args.delay_ms,
            )

        summary["telemetry_totals"] = {
            "subject": subject_counter.snapshot(),
            "raw": raw_counter.snapshot(),
            "judge": judge_counter.snapshot(),
        }

        json_path, md_path = compile_imp33d_reports(
            run_id=args.run_id,
            summary_payload=summary,
            reports_dir=DEFAULT_REPORTS_DIR,
        )
        print(f"IMP-33D Summary JSON: {json_path}")
        print(f"IMP-33D Final Report: {md_path}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
