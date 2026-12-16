"""
Offline CI unit tests (`TESTING=1`, `0 token`) for IMP-33D:
  1. `DisabledLLMProvider` blocks Tier-2 LLM calls even when `is_llm_configured() == True`.
  2. Fault Injection (`FailingLLMProvider`): JobAgent achieves 100% Availability via Tier-1 fallback vs 0% Raw LLM.
  3. `anonymize_for_blind_ab` strips all system/architecture markers.
  4. `assign_balanced_ab_positions` enforces deterministic 50/50 split.
  5. JSONL checkpoint/resume skips clean completions and retries errored records.
  6. `is_fallback_extracted_profile` accurately detects fallback profiles.
  7. End-to-end offline dry-run of `run_cv_suite` -> `run_ablation_suite` -> `run_raw_suite` -> `compile_imp33d_reports`
     verifying snapshot isolation (SHA-256 of `hf_it_benchmark_snapshot.json` untouched).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List

import pytest

from app.schemas.analysis import (
    StructuredCVDraft,
    StructuredComparisonInsight,
    StructuredMatchInsight,
    StructuredSkillGapInsight,
)
from app.services.web_job_parser_service import BatchExtractedWebJobs, ExtractedWebJobItem
from app.schemas.profile import OutputProfile, SkillItem
from app.services.analysis_service import AnalysisService
from app.services.ats_cv_engine import extract_skills_from_text
from app.services.profile_extraction_service import ProfileExtractionService
from tests.evals.benchmark_common import (
    BlindPairwiseJudgment,
    DisabledLLMProvider,
    EvalTelemetryCounter,
    FailingLLMProvider,
    RawCVOutput,
    RawCompareOutput,
    RawMatchOutput,
    RawPromptedChatbotBaseline,
    RawSearchOutput,
    RawSkillGapItem,
    RawSkillGapOutput,
    TrackedLLMProvider,
    anonymize_for_blind_ab,
    append_jsonl_record,
    assign_balanced_ab_positions,
    is_fallback_extracted_profile,
    load_completed_ids,
    load_completed_records,
)
from tests.evals.run_imp33d_benchmark import (
    apply_audited_labels,
    compile_imp33d_reports,
    run_ablation_suite,
    run_cv_suite,
    run_raw_suite,
)
from tests.evals.sandbox import EvalSandbox, HF_SNAPSHOT_PATH, load_hf_snapshot


# ---------------------------------------------------------------------------
# 1. DisabledLLMProvider Suppresses Tier-2 Even When LLM Is Configured
# ---------------------------------------------------------------------------


def test_disabled_llm_provider_blocks_tier2_when_llm_configured(db_session, monkeypatch):
    from app.integrations import llm as llm_module

    sandbox = EvalSandbox()
    state = sandbox.reset_and_seed(db_session)
    hf01 = state.personas["HF_RES_01"]
    j1 = state.jobs_by_external_id["hf_test_01"]
    j2 = state.jobs_by_external_id["hf_test_02"]

    class _SpyGlobalModel:
        def with_structured_output(self, *args, **kwargs):
            raise AssertionError("Global LLM model must NOT be invoked when DisabledLLMProvider() is passed!")

    monkeypatch.setattr(llm_module, "is_llm_configured", lambda: True)
    monkeypatch.setattr(llm_module, "model", _SpyGlobalModel())

    disabled = DisabledLLMProvider()

    match_res = AnalysisService.analyze_match(db_session, hf01.user_id, j1.id, llm_provider=disabled)
    gap_res = AnalysisService.analyze_skill_gap(db_session, hf01.user_id, j1.id, llm_provider=disabled)
    comp_res = AnalysisService.compare_multiple_jobs(
        db_session, hf01.user_id, [j1.id, j2.id], llm_provider=disabled
    )

    assert match_res.analysis_tier == "hybrid_deterministic"
    assert gap_res.analysis_tier == "hybrid_deterministic"
    assert comp_res.analysis_tier == "hybrid_deterministic"
    assert 0 <= match_res.score <= 100
    assert len(comp_res.ranking) == 2


# ---------------------------------------------------------------------------
# 2. Fault Injection: Availability 100% (JobAgent) vs 0% (Raw Prompted LLM)
# ---------------------------------------------------------------------------


def test_fault_injection_availability_100_vs_0(db_session):
    sandbox = EvalSandbox()
    state = sandbox.reset_and_seed(db_session)
    snap = load_hf_snapshot()

    hf01 = state.personas["HF_RES_01"]
    pair = next(p for p in snap["test_pairs"] if p["persona_id"] == "HF_RES_01")
    job_orm = state.jobs_by_external_id[pair["job_external_id"]]
    raw_res = next(r["raw_text"] for r in snap["resumes"] if r["persona_id"] == "HF_RES_01")
    raw_jd = next(j["raw_text"] for j in snap["jobs"] if j["external_id"] == pair["job_external_id"])

    failing = FailingLLMProvider()

    # JobAgent Tier-1 graceful fallback succeeds (`Availability = 100%`)
    ja_res = AnalysisService.analyze_match(db_session, hf01.user_id, job_orm.id, llm_provider=failing)
    assert 0 <= ja_res.score <= 100
    assert ja_res.analysis_tier == "hybrid_deterministic"

    # Raw Prompted Baseline cannot operate without LLM (`Availability = 0%`)
    raw_baseline = RawPromptedChatbotBaseline(failing)
    with pytest.raises(TimeoutError, match="Simulated LLM API timeout"):
        raw_baseline.analyze_match(raw_res, raw_jd)


# ---------------------------------------------------------------------------
# 3. Blind A/B Anonymization
# ---------------------------------------------------------------------------


def test_anonymize_for_blind_ab_strips_system_markers():
    dirty_text = (
        "🚀 **JobAgent** sử dụng Lightcast Open Taxonomy (Tier-1 + Tier-2 / Tầng 1 & Tầng 2) "
        "với Evidence Map và ATSComplianceValidator ở chế độ hybrid_llm vượt trội Raw Prompted LLM 🎯.\n"
        "- Hãy học Docker và Kubernetes thông qua bài thực hành thực tế."
    )
    cleaned = anonymize_for_blind_ab(dirty_text)

    for forbidden in (
        "jobagent",
        "lightcast",
        "open taxonomy",
        "tier-1",
        "tier-2",
        "tầng 1",
        "tầng 2",
        "evidence map",
        "atscompliancevalidator",
        "hybrid_llm",
        "raw prompted",
        "🚀",
        "🎯",
    ):
        assert forbidden not in cleaned.lower(), f"Marker '{forbidden}' leaked after anonymization: {cleaned}"

    assert "Docker" in cleaned and "Kubernetes" in cleaned


# ---------------------------------------------------------------------------
# 4. Balanced 50/50 Blind A/B Position Assignment
# ---------------------------------------------------------------------------


def test_assign_balanced_ab_positions_exact_50_50():
    pair_ids = [f"HF-PAIR-{i:02d}" for i in range(1, 11)]
    pos1 = assign_balanced_ab_positions(pair_ids, seed=42)
    pos2 = assign_balanced_ab_positions(pair_ids, seed=42)

    assert pos1 == pos2
    assert len(pos1) == 10
    assert sum(1 for v in pos1.values() if v == "jobagent_first") == 5
    assert sum(1 for v in pos1.values() if v == "raw_first") == 5


# ---------------------------------------------------------------------------
# 5. JSONL Checkpoint & Resume Mechanics
# ---------------------------------------------------------------------------


def test_jsonl_checkpoint_resume_skips_completed_and_retries_errors(tmp_path):
    ckpt = tmp_path / "ckpt.jsonl"
    append_jsonl_record(ckpt, {"record_id": "rec-1", "score": 80, "error": None})
    append_jsonl_record(ckpt, {"record_id": "rec-2", "error": "429 Too Many Requests"})
    append_jsonl_record(ckpt, {"record_id": "rec-3", "score": 55})

    ids_before = load_completed_ids(ckpt)
    assert ids_before == {"rec-1", "rec-3"}

    # Retry rec-2 and succeed
    append_jsonl_record(ckpt, {"record_id": "rec-2", "score": 72, "error": None})
    records_after = load_completed_records(ckpt)
    assert set(records_after.keys()) == {"rec-1", "rec-2", "rec-3"}
    assert records_after["rec-2"]["score"] == 72


# ---------------------------------------------------------------------------
# 6. LLM Fallback Detector for CV Extraction
# ---------------------------------------------------------------------------


def test_is_fallback_extracted_profile_detector():
    class _FakeExtractor:
        def __init__(self, used: bool):
            self.last_used_fallback = used

    fallback_out = OutputProfile(
        summary="Profile extracted from uploaded CV",
        target_roles=[],
        skills=[SkillItem(name="Python", category="technical")],
        experiences=[],
        projects=[],
    )
    assert is_fallback_extracted_profile(fallback_out) is True
    assert is_fallback_extracted_profile({"summary": "Real CV summary", "skills": [{"name": "Go"}], "experiences": [{"company": "ACME"}]}, telemetry_errors=1) is True
    assert is_fallback_extracted_profile({"summary": "Real CV summary", "skills": [{"name": "Go"}], "experiences": [{"company": "ACME"}]}, extractor=_FakeExtractor(True)) is True

    valid_out = OutputProfile(
        summary="Backend Engineer with 4 years of Go and Kubernetes experience",
        target_roles=["Backend Engineer"],
        skills=[SkillItem(name="Go", category="technical"), SkillItem(name="Kubernetes", category="technical")],
        experiences=[{"company": "ACME Corp", "role": "Backend Engineer", "highlights": ["Built APIs"]}],
        projects=[],
    )
    assert is_fallback_extracted_profile(valid_out, extractor=_FakeExtractor(False), telemetry_errors=0) is False


# ---------------------------------------------------------------------------
# 7. Offline End-to-End Dry-Run & Root Snapshot Integrity
# ---------------------------------------------------------------------------


class _FakeStructuredRunnable:
    def __init__(self, schema_cls: Any, snapshot_ref: Dict[str, Any]) -> None:
        self.schema_cls = schema_cls
        self.snapshot_ref = snapshot_ref
        self.resumes_list = list(snapshot_ref.get("resumes") or [])
        self.jobs_by_ext = {j["external_id"]: j for j in (snapshot_ref.get("jobs") or [])}

    def _find_matching_resume_skills(self, prompt_text: str) -> List[str]:
        return extract_skills_from_text(prompt_text)

    def invoke(self, prompt_input: Any, **kwargs: Any) -> Any:
        text_blob = (
            "\n".join(str(getattr(m, "content", m)) for m in prompt_input)
            if isinstance(prompt_input, list)
            else str(prompt_input)
        )
        name = self.schema_cls.__name__

        if name == "BatchExtractedWebJobs":
            m_url = re.search(r"URL:\s*(\S+)", text_blob)
            url = m_url.group(1) if m_url else "https://huggingface.co/datasets/eval"
            grounded = self._find_matching_resume_skills(text_blob) or ["Python", "SQL", "Docker"]
            return BatchExtractedWebJobs(
                jobs=[
                    ExtractedWebJobItem(
                        source_url=url,
                        is_valid_jd=True,
                        title="Software Engineer",
                        company="HF Tech Employer",
                        required_skills=grounded[:4],
                        preferred_skills=[],
                        clean_description=text_blob[:300],
                    )
                ]
            )

        if name == "OutputProfile":
            grounded = self._find_matching_resume_skills(text_blob) or ["Python"]
            return OutputProfile(
                summary="Experienced software engineer from offline mock CV extraction.",
                target_roles=["Software Engineer"],
                skills=[SkillItem(name=sk, category="technical") for sk in grounded[:8]],
                experiences=[],
                projects=[],
            )

        if name == "StructuredMatchInsight":
            return StructuredMatchInsight(
                strengths=["Kinh nghiệm lập trình bám sát hồ sơ thực tế."],
                skill_gaps=["Cần bổ sung kỹ năng cloud còn thiếu."],
                advice="Tập trung làm nổi bật kinh nghiệm hiện có.",
                evidence_mappings=[],
                interview_talking_points=["Trình bày rõ kết quả dự án đã triển khai."],
            )

        if name == "StructuredSkillGapInsight":
            return StructuredSkillGapInsight(
                bridge_items=[],
                capstone_project_idea="Xây dựng dịch vụ mẫu tích hợp kiểm thử tự động.",
                action_plan=["Ôn tập kiến thức cốt lõi", "Triển khai mini-project"],
            )

        if name == "StructuredComparisonInsight":
            return StructuredComparisonInsight(
                best_immediate_fit_reason="Khớp kỹ năng cốt lõi hiện tại.",
                best_long_term_growth_reason="Mở rộng sang kiến trúc phân tán.",
                application_strategy=["Ưu tiên ứng tuyển vị trí khớp cao nhất."],
                summary_advice="Nên ứng tuyển song song 2 vị trí đứng đầu.",
            )

        if name == "StructuredCVDraft":
            return StructuredCVDraft(
                professional_summary="Software Engineer with verified background from candidate profile.",
                rewritten_experiences=[],
                rewritten_projects=[],
                tailoring_highlights=["Aligned verified technical skills cleanly for ATS parsing."],
            )

        if name == "RawMatchOutput":
            # Grounded deterministic score for Raw mock
            cv_part = text_blob.split("=== RAW JD ===")[0]
            cv_skills = self._find_matching_resume_skills(cv_part)
            jd_part = text_blob.split("=== RAW JD ===")[-1]
            jd_skills = set(s.lower() for s in self._find_matching_resume_skills(jd_part))
            matched = [s for s in cv_skills if s.lower() in jd_skills][:5]
            return RawMatchOutput(
                score=65 if matched else 25,
                matched_skills=matched,
                missing_skills=[],
                evidence_quotes=[],
                reasoning="Đánh giá mức độ phù hợp bám sát CV gốc.",
            )

        if name == "RawSkillGapOutput":
            cv_part = text_blob.split("=== RAW JD ===")[0]
            cv_skills = self._find_matching_resume_skills(cv_part)[:2]
            return RawSkillGapOutput(
                gaps=[
                    RawSkillGapItem(
                        skill="Kubernetes",
                        priority="Important",
                        existing_foundation=cv_skills,
                        bridge_strategy="Học container orchestration từ nền tảng hiện có.",
                        action_item="Triển khai 1 deployment mẫu trong 1 tuần.",
                    )
                ],
                capstone_project_idea="Triển khai ứng dụng web lên cụm container.",
                action_plan=["Thực hành containerization", "Viết manifest triển khai"],
            )

        if name == "RawCompareOutput":
            m_ids = re.findall(r"hf_(?:test|train)_\d+", text_blob)
            ordered = list(dict.fromkeys(m_ids))
            return RawCompareOutput(
                ranking=ordered,
                best_immediate_fit=ordered[0] if ordered else "hf_test_01",
                best_long_term_growth=ordered[-1] if ordered else "hf_test_02",
                tradeoff_summary="Xếp hạng dựa trên kỹ năng khớp trực tiếp.",
            )

        if name == "RawCVOutput":
            cv_part = text_blob.split("=== RAW CV ===")[-1].split("=== TARGET JD ===")[0]
            grounded_skills = self._find_matching_resume_skills(cv_part)[:6]
            skills_line = ", ".join(grounded_skills) if grounded_skills else "Software Engineering"
            md = (
                "## SUMMARY\nCandidate with verified background.\n\n"
                f"## TECHNICAL SKILLS\n- Core Skills: {skills_line}\n\n"
                "## EXPERIENCE\n- Verified candidate experience.\n"
            )
            return RawCVOutput(cv_markdown=md)

        if name == "RawSearchOutput":
            return RawSearchOutput(
                selected_job_ids=["hf_test_16"],
                reasoning="Chọn hf_test_16 từ catalog dựa trên yêu cầu.",
            )

        if name == "BlindPairwiseJudgment":
            return BlindPairwiseJudgment(
                reasoning="Phương án A có lộ trình chi tiết và bám sát kỹ năng nền tảng.",
                overall_winner="A",
            )

        raise ValueError(f"Unexpected schema class in offline mock: {name}")


class _FakeLLMProvider:
    def __init__(self, snapshot_ref: Dict[str, Any]) -> None:
        self.snapshot_ref = snapshot_ref

    def with_structured_output(self, schema_cls: Any, **kwargs: Any) -> _FakeStructuredRunnable:
        return _FakeStructuredRunnable(schema_cls, self.snapshot_ref)


def test_imp33d_offline_end_to_end_pipeline_and_snapshot_isolation(db_session, tmp_path):
    before_sha256 = hashlib.sha256(HF_SNAPSHOT_PATH.read_bytes()).hexdigest()
    base_snap = load_hf_snapshot(HF_SNAPSHOT_PATH)

    reports_dir = tmp_path / "reports"
    llm_snapshot_path = tmp_path / "hf_it_benchmark_snapshot_llm.json"
    run_id = "offline_ci_smoke"

    subject_counter = EvalTelemetryCounter()
    raw_counter = EvalTelemetryCounter()
    judge_counter = EvalTelemetryCounter()

    fake_base = _FakeLLMProvider(base_snap)
    subject_llm = TrackedLLMProvider(fake_base, subject_counter)
    raw_llm = TrackedLLMProvider(fake_base, raw_counter)
    judge_llm = TrackedLLMProvider(fake_base, judge_counter)

    # Suite 1: --suite cv (smoke)
    cv_summary = run_cv_suite(
        db=db_session,
        subject_llm=subject_llm,
        subject_counter=subject_counter,
        run_id=run_id,
        snapshot_path=llm_snapshot_path,
        base_snapshot_path=HF_SNAPSHOT_PATH,
        reports_dir=reports_dir,
        smoke=True,
        delay_ms=0,
    )
    assert llm_snapshot_path.exists()
    assert cv_summary["resumes_evaluated"] == 3
    assert cv_summary["llm_fallback_count"] == 0
    assert cv_summary["hallucination_rate_pct"] <= 2.0
    assert subject_counter.calls == 6  # 3 jobs + 3 resumes

    # Suite 2: --suite ablation (smoke)
    sandbox = EvalSandbox()
    ablation_summary = run_ablation_suite(
        db=db_session,
        sandbox=sandbox,
        subject_llm=subject_llm,
        subject_counter=subject_counter,
        raw_llm=raw_llm,
        raw_counter=raw_counter,
        run_id=run_id,
        snapshot_path=llm_snapshot_path,
        reports_dir=reports_dir,
        smoke=True,
        delay_ms=0,
    )
    inv = ablation_summary["score_invariance_hybrid_vs_rule"]
    assert inv["total"] == 3
    assert inv["matched"] == 3
    assert inv["rate_pct"] == 100.0
    assert ablation_summary["configs"]["rule_based"]["score_std_k3"] == 0.0
    assert ablation_summary["configs"]["hybrid"]["score_std_k3"] == 0.0
    assert ablation_summary["configs"]["rule_based"]["rank_flip_rate_pct"] == 0.0
    assert ablation_summary["configs"]["hybrid"]["rank_flip_rate_pct"] == 0.0

    # Suite 3: --suite raw (smoke, reusing cached Hybrid Skill Gaps)
    raw_summary = run_raw_suite(
        db=db_session,
        sandbox=sandbox,
        subject_llm=subject_llm,
        subject_counter=subject_counter,
        raw_llm=raw_llm,
        raw_counter=raw_counter,
        judge_llm=judge_llm,
        judge_counter=judge_counter,
        run_id=run_id,
        snapshot_path=llm_snapshot_path,
        reports_dir=reports_dir,
        smoke=True,
        delay_ms=0,
    )
    assert raw_summary["ats_cv_safety"]["hybrid"]["total"] == 3
    assert raw_summary["ats_cv_safety"]["hybrid"]["ats_safety_pct"] == 100.0
    assert raw_summary["blind_pairwise_ab"]["total_judged"] == 2
    assert judge_counter.calls == 2
    assert raw_summary["search_and_stateful"]["raw_prompted_llm"]["live_db_execution_rate_pct"] == 0.0

    summary_payload = {
        "run_id": run_id,
        "generated_at": "2026-12-14T00:00:00Z",
        "smoke": True,
        "suites_executed": ["cv", "ablation", "raw"],
        "cv_suite": cv_summary,
        "ablation_suite": ablation_summary,
        "raw_suite": raw_summary,
    }
    json_path, md_path = compile_imp33d_reports(run_id, summary_payload, reports_dir=reports_dir)
    assert json_path.exists() and md_path.exists()
    md_text = md_path.read_text(encoding="utf-8")
    assert "Báo cáo Benchmark Thực nghiệm IMP-33D" in md_text
    assert "Blind Pairwise A/B" in md_text

    # Root deterministic snapshot must remain untouched byte-for-byte
    after_sha256 = hashlib.sha256(HF_SNAPSHOT_PATH.read_bytes()).hexdigest()
    assert after_sha256 == before_sha256


def test_audited_labels_file_and_override():
    from collections import Counter

    audited_path = HF_SNAPSHOT_PATH.parent / "hf_it_test_pairs_audited.json"
    assert audited_path.exists()

    before_sha256 = hashlib.sha256(HF_SNAPSHOT_PATH.read_bytes()).hexdigest()
    snap_data = load_hf_snapshot(HF_SNAPSHOT_PATH)

    with open(audited_path, "r", encoding="utf-8") as f:
        audited_payload = json.load(f)

    audited_pairs = audited_payload["pairs"]
    assert len(audited_pairs) == 60
    assert len({p["id"] for p in audited_pairs}) == 60
    assert len({(p["persona_id"], p["job_external_id"]) for p in audited_pairs}) == 60

    persona_counts = Counter(p["persona_id"] for p in audited_pairs)
    assert len(persona_counts) == 20
    assert all(cnt == 3 for cnt in persona_counts.values())

    job_counts = Counter(p["job_external_id"] for p in audited_pairs)
    expected_test_jobs = {f"hf_test_{i:02d}" for i in range(1, 19)}
    assert set(job_counts.keys()) == expected_test_jobs
    assert all(2 <= cnt <= 5 for cnt in job_counts.values())

    label_counts = Counter(p["label"] for p in audited_pairs)
    assert dict(label_counts) == {"Good Fit": 14, "Potential Fit": 24, "No Fit": 22}

    overridden = apply_audited_labels(snap_data, audited_path)
    assert len(overridden["test_pairs"]) == 60
    jobs_by_ext = {j["external_id"]: j for j in snap_data["jobs"]}
    for pair in overridden["test_pairs"]:
        assert pair["job_id"] == jobs_by_ext[pair["job_external_id"]]["id"]
    assert overridden["test_pairs"][0]["job_external_id"] == "hf_test_13"
    assert overridden["test_pairs"][0]["label"] == "Good Fit"
    assert overridden["test_pairs"][0]["label_ordinal"] == 2
    # Original snapshot dict & file remain unmutated
    assert snap_data["test_pairs"][0]["job_external_id"] == "hf_test_14"

    after_sha256 = hashlib.sha256(HF_SNAPSHOT_PATH.read_bytes()).hexdigest()
    assert after_sha256 == before_sha256
