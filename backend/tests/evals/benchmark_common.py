"""
Shared helpers, telemetry, baselines, and Blind A/B utilities for IMP-33D benchmarks.

Includes:
- `DisabledLLMProvider` & `FailingLLMProvider` for ablation and offline fault-injection
- `EvalTelemetryCounter` & `TrackedLLMProvider` for exact LLM call/token/error tracking
- Append-only JSONL checkpoint/resume utilities
- `is_fallback_extracted_profile` detector for CV Extraction quality gate
- `RawPromptedChatbotBaseline` (No-Strawman prompted LLM baseline on raw texts)
- `anonymize_for_blind_ab`, `assign_balanced_ab_positions`, and `BlindPairwiseABJudge`
"""

from __future__ import annotations

import json
import math
import random
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Literal, Optional, Sequence, Set, Tuple

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import Runnable
from pydantic import BaseModel, Field


# ===========================================================================
# 1. SENTINEL & FAULT-INJECTION LLM PROVIDERS
# ===========================================================================


class DisabledLLMProvider:
    """
    Sentinel provider with no `with_structured_output` attribute.
    When passed to `AnalysisService.*(..., llm_provider=DisabledLLMProvider())`,
    Tier-2 LLM enrichment short-circuits immediately with 0 tokens.
    """

    def __repr__(self) -> str:
        return "DisabledLLMProvider()"


class _FailingStructuredRunnable:
    def invoke(self, *args: Any, **kwargs: Any) -> Any:
        raise TimeoutError("Simulated LLM API timeout")


class FailingLLMProvider:
    """
    Fault-injection provider used in offline CI tests (`0 tokens`) to verify
    Availability 100% (JobAgent Tier-1 fallback) vs 0% (Raw Prompted LLM).
    """

    def with_structured_output(self, schema: Any, **kwargs: Any) -> _FailingStructuredRunnable:
        return _FailingStructuredRunnable()

    def invoke(self, *args: Any, **kwargs: Any) -> Any:
        raise TimeoutError("Simulated LLM API timeout")


# ===========================================================================
# 2. TELEMETRY COUNTER & TRACKED LLM WRAPPER
# ===========================================================================


def _extract_usage_from_llm_result(response: Any) -> Tuple[int, int, int]:
    """Extract (input_tokens, output_tokens, total_tokens) from LangChain LLMResult."""
    llm_output = getattr(response, "llm_output", None)
    if isinstance(llm_output, dict):
        usage = llm_output.get("token_usage") or llm_output.get("usage")
        if isinstance(usage, dict):
            inp = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
            out = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
            tot = int(usage.get("total_tokens") or (inp + out))
            if inp or out or tot:
                return inp, out, tot

    generations = getattr(response, "generations", None) or []
    for gen_list in generations:
        for gen in gen_list or []:
            msg = getattr(gen, "message", None)
            if msg is None:
                continue
            usage_meta = getattr(msg, "usage_metadata", None)
            if isinstance(usage_meta, dict):
                inp = int(usage_meta.get("input_tokens") or usage_meta.get("prompt_tokens") or 0)
                out = int(usage_meta.get("output_tokens") or usage_meta.get("completion_tokens") or 0)
                tot = int(usage_meta.get("total_tokens") or (inp + out))
                if inp or out or tot:
                    return inp, out, tot
            resp_meta = getattr(msg, "response_metadata", None)
            if isinstance(resp_meta, dict):
                usage = resp_meta.get("token_usage") or resp_meta.get("usage")
                if isinstance(usage, dict):
                    inp = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
                    out = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
                    tot = int(usage.get("total_tokens") or (inp + out))
                    if inp or out or tot:
                        return inp, out, tot

    return 0, 0, 0


class EvalTelemetryCounter(BaseCallbackHandler):
    """Callback handler counting LLM calls, errors, input/output/total tokens."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: int = 0
        self.errors: int = 0
        self.input_tokens: int = 0
        self.output_tokens: int = 0
        self.total_tokens: int = 0
        self._started_runs: Set[str] = set()
        self._ended_runs: Set[str] = set()
        self._errored_runs: Set[str] = set()

    def reset(self) -> None:
        self.calls = 0
        self.errors = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.total_tokens = 0
        self._started_runs.clear()
        self._ended_runs.clear()
        self._errored_runs.clear()

    def snapshot(self) -> Dict[str, int]:
        return {
            "calls": self.calls,
            "errors": self.errors,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
        }

    def delta_since(self, before: Dict[str, int]) -> Dict[str, int]:
        return {
            "calls": max(0, self.calls - int(before.get("calls", 0))),
            "errors": max(0, self.errors - int(before.get("errors", 0))),
            "input_tokens": max(0, self.input_tokens - int(before.get("input_tokens", 0))),
            "output_tokens": max(0, self.output_tokens - int(before.get("output_tokens", 0))),
            "total_tokens": max(0, self.total_tokens - int(before.get("total_tokens", 0))),
        }

    def record_manual_call(
        self,
        input_tokens: int = 0,
        output_tokens: int = 0,
        total_tokens: int = 0,
        error: bool = False,
    ) -> None:
        self.calls += 1
        if error:
            self.errors += 1
            return
        self.input_tokens += int(input_tokens)
        self.output_tokens += int(output_tokens)
        self.total_tokens += int(total_tokens or (input_tokens + output_tokens))

    def on_chat_model_start(
        self,
        serialized: Dict[str, Any],
        messages: List[List[Any]],
        *,
        run_id: Any = None,
        **kwargs: Any,
    ) -> None:
        key = str(run_id) if run_id is not None else None
        if key and key in self._started_runs:
            return
        if key:
            self._started_runs.add(key)
        self.calls += 1

    def on_llm_start(
        self,
        serialized: Dict[str, Any],
        prompts: List[str],
        *,
        run_id: Any = None,
        **kwargs: Any,
    ) -> None:
        key = str(run_id) if run_id is not None else None
        if key and key in self._started_runs:
            return
        if key:
            self._started_runs.add(key)
        self.calls += 1

    def on_llm_end(
        self,
        response: Any,
        *,
        run_id: Any = None,
        **kwargs: Any,
    ) -> None:
        key = str(run_id) if run_id is not None else None
        if key and key in self._ended_runs:
            return
        if key:
            self._ended_runs.add(key)
        inp, out, tot = _extract_usage_from_llm_result(response)
        self.input_tokens += inp
        self.output_tokens += out
        self.total_tokens += tot

    def on_llm_error(
        self,
        error: BaseException,
        *,
        run_id: Any = None,
        **kwargs: Any,
    ) -> None:
        key = str(run_id) if run_id is not None else None
        if key and key in self._errored_runs:
            return
        if key:
            self._errored_runs.add(key)
        self.errors += 1


class _TrackedFakeRunnable:
    """Wrapper for non-Runnable structured fakes/mocks in offline tests."""

    def __init__(self, inner: Any, counter: EvalTelemetryCounter) -> None:
        self._inner = inner
        self._counter = counter

    def with_config(self, *args: Any, **kwargs: Any) -> "_TrackedFakeRunnable":
        return self

    def invoke(self, *args: Any, **kwargs: Any) -> Any:
        try:
            res = self._inner.invoke(*args, **kwargs)
        except Exception:
            self._counter.record_manual_call(error=True)
            raise
        usage = getattr(res, "_eval_token_usage", None)
        if isinstance(usage, dict):
            self._counter.record_manual_call(
                input_tokens=int(usage.get("input_tokens", 0)),
                output_tokens=int(usage.get("output_tokens", 0)),
                total_tokens=int(usage.get("total_tokens", 0)),
            )
        else:
            self._counter.record_manual_call(input_tokens=100, output_tokens=50, total_tokens=150)
        return res


class TrackedLLMProvider:
    """Proxy wrapping a LangChain ChatModel (or mock) to attach EvalTelemetryCounter."""

    def __init__(self, base_llm: Any, counter: EvalTelemetryCounter) -> None:
        self._llm = base_llm
        self._counter = counter

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Any:
        inner = self._llm.with_structured_output(schema, **kwargs)
        if isinstance(inner, Runnable):
            return inner.with_config(callbacks=[self._counter])
        return _TrackedFakeRunnable(inner, self._counter)

    def invoke(self, *args: Any, **kwargs: Any) -> Any:
        if isinstance(self._llm, Runnable):
            return self._llm.with_config(callbacks=[self._counter]).invoke(*args, **kwargs)
        return _TrackedFakeRunnable(self._llm, self._counter).invoke(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._llm, name)


# ===========================================================================
# 3. LATENCY STATS & APPEND-ONLY JSONL CHECKPOINT / RESUME
# ===========================================================================


def _percentile_nearest_rank(sorted_vals: Sequence[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    rank = max(1, math.ceil((pct / 100.0) * len(sorted_vals)))
    return float(sorted_vals[min(rank - 1, len(sorted_vals) - 1)])


def compute_latency_stats(values_ms: Sequence[float]) -> Dict[str, Any]:
    """Compute count, avg_ms, p50_ms, and p95_ms using nearest-rank percentiles."""
    clean = [float(v) for v in values_ms if v is not None]
    if not clean:
        return {"count": 0, "avg_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0}
    ordered = sorted(clean)
    return {
        "count": len(ordered),
        "avg_ms": round(sum(ordered) / len(ordered), 2),
        "p50_ms": round(_percentile_nearest_rank(ordered, 50.0), 2),
        "p95_ms": round(_percentile_nearest_rank(ordered, 95.0), 2),
    }


def append_jsonl_record(path: Path, record: Dict[str, Any]) -> None:
    """Append a single JSON record atomically (UTF-8) to a JSONL checkpoint file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def load_jsonl_records(path: Path) -> List[Dict[str, Any]]:
    """Read all valid JSON objects from a JSONL file."""
    records: List[Dict[str, Any]] = []
    if not path.exists():
        return records
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            raw = line.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                records.append(obj)
    return records


def load_completed_records(
    path: Path,
    key_field: str = "record_id",
) -> Dict[str, Dict[str, Any]]:
    """
    Load completed records keyed by `key_field`, skipping corrupted lines or entries
    where `record.get("error")` is truthy so `--resume` retries failed items.
    """
    completed: Dict[str, Dict[str, Any]] = {}
    for rec in load_jsonl_records(path):
        rec_id = rec.get(key_field)
        if not rec_id:
            continue
        if rec.get("error"):
            completed.pop(str(rec_id), None)
            continue
        completed[str(rec_id)] = rec
    return completed


def load_completed_ids(path: Path, key_field: str = "record_id") -> Set[str]:
    """Return set of cleanly completed record IDs from a JSONL checkpoint file."""
    return set(load_completed_records(path, key_field=key_field).keys())


# ===========================================================================
# 4. CV EXTRACTION FALLBACK DETECTOR
# ===========================================================================


def is_fallback_extracted_profile(
    profile: Any,
    extractor: Optional[Any] = None,
    telemetry_errors: int = 0,
) -> bool:
    """
    Detect whether `ProfileExtractionService.extract` fell back to deterministic default
    instead of succeeding cleanly with LLM extraction.
    """
    if telemetry_errors > 0:
        return True
    if extractor is not None and getattr(extractor, "last_used_fallback", False):
        return True

    summary = (
        profile.get("summary")
        if isinstance(profile, dict)
        else getattr(profile, "summary", None)
    ) or ""
    experiences = (
        profile.get("experiences")
        if isinstance(profile, dict)
        else getattr(profile, "experiences", None)
    ) or []
    projects = (
        profile.get("projects")
        if isinstance(profile, dict)
        else getattr(profile, "projects", None)
    ) or []
    skills = (
        profile.get("skills")
        if isinstance(profile, dict)
        else getattr(profile, "skills", None)
    ) or []

    skill_names = [
        str(s.get("name") if isinstance(s, dict) else getattr(s, "name", s)).strip().lower()
        for s in skills
    ]
    if summary.strip() == "Profile extracted from uploaded CV" and not experiences and not projects:
        return True
    if summary.strip() == "Profile extracted from uploaded CV" and skill_names == ["python"]:
        return True
    return False


# ===========================================================================
# 5. RAW PROMPTED LLM BASELINE (NO-STRAWMAN BASELINE)
# ===========================================================================


class RawEvidenceQuote(BaseModel):
    skill: str = Field(..., description="Kỹ năng trùng khớp giữa CV và JD")
    source_name: str = Field(..., description="Tên công ty hoặc dự án trong CV gốc chứa bằng chứng")


class RawMatchOutput(BaseModel):
    score: int = Field(..., ge=0, le=100, description="Điểm đánh giá mức độ phù hợp 0..100")
    matched_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    evidence_quotes: List[RawEvidenceQuote] = Field(default_factory=list)
    reasoning: str = Field(..., description="Phân tích ngắn gọn bằng tiếng Việt")


class RawSkillGapItem(BaseModel):
    skill: str = Field(..., description="Kỹ năng JD yêu cầu nhưng ứng viên còn thiếu")
    priority: str = Field(default="Important", description="Critical | Important | Nice-to-have")
    existing_foundation: List[str] = Field(
        default_factory=list,
        description="Kỹ năng có thật trong CV gốc dùng làm nền tảng bắc cầu",
    )
    bridge_strategy: str = Field(..., description="Chiến lược học bắc cầu cụ thể bằng tiếng Việt")
    action_item: str = Field(..., description="Hành động cụ thể 1-2 tuần tới bằng tiếng Việt")


class RawSkillGapOutput(BaseModel):
    gaps: List[RawSkillGapItem] = Field(default_factory=list)
    capstone_project_idea: str = Field(default="", description="Ý tưởng dự án thực tế để lấp lỗ hổng")
    action_plan: List[str] = Field(default_factory=list, description="Kế hoạch từng bước bằng tiếng Việt")


class RawCompareOutput(BaseModel):
    ranking: List[str] = Field(..., description="Danh sách job_id theo thứ tự phù hợp giảm dần")
    best_immediate_fit: str = Field(..., description="job_id phù hợp nhất ngay lập tức")
    best_long_term_growth: str = Field(..., description="job_id tốt nhất cho tăng trưởng dài hạn")
    tradeoff_summary: str = Field(..., description="Tóm tắt đánh đổi giữa các job bằng tiếng Việt")


class RawCVOutput(BaseModel):
    cv_markdown: str = Field(..., description="Bản thảo CV Markdown hoàn chỉnh chuẩn ATS")


class RawSearchOutput(BaseModel):
    selected_job_ids: List[str] = Field(
        default_factory=list,
        description="Danh sách external_id các job phù hợp nhất (tối đa 5)",
    )
    reasoning: str = Field(default="", description="Giải thích ngắn gọn lý do chọn")


_RAW_SYSTEM_PROMPT = (
    "Bạn là Chuyên gia Tuyển dụng Kỹ thuật Cấp cao & Staff Engineer (Senior Technical Recruiter & Staff Engineer). "
    "Hãy suy luận cẩn trọng, từng bước dựa trên đúng nội dung CV và JD được cung cấp.\n"
    "NGUYÊN TẮC TỐI THƯỢNG:\n"
    "1. Cấm tuyệt đối bịa đặt kỹ năng, kinh nghiệm, chức danh, tên công ty hoặc trường học không có trong CV gốc.\n"
    "2. Mọi bằng chứng hoặc kỹ năng nền tảng trích dẫn phải xuất hiện nguyên văn hoặc đồng nghĩa rõ ràng trong CV gốc.\n"
    "3. Nếu thông tin không có trong CV, không được suy đoán hay thêm vào."
)


class RawPromptedChatbotBaseline:
    """
    Best-practice Raw Prompted LLM Baseline working directly on raw CV & JD texts
    (without Tier-1 Open Taxonomy, Evidence Map, or Live DB/HITL agent tools).
    """

    def __init__(self, llm_provider: Any) -> None:
        self.llm = llm_provider

    def _invoke_structured(self, schema_cls: Any, system_prompt: str, user_prompt: str) -> Any:
        structured = self.llm.with_structured_output(schema_cls)
        return structured.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])

    def analyze_match(
        self,
        raw_resume_text: str,
        raw_jd_text: str,
        job_title: str = "",
        company: str = "",
    ) -> RawMatchOutput:
        user_prompt = (
            f"Đánh giá mức độ phù hợp của CV dưới đây cho vị trí '{job_title}' tại '{company}'.\n"
            "Trả lời toàn bộ trường `reasoning` bằng tiếng Việt.\n"
            "Chỉ đưa vào `matched_skills` và `evidence_quotes` các kỹ năng & công ty/dự án thực sự có trong RAW CV.\n\n"
            f"=== RAW CV ===\n{raw_resume_text[:6000]}\n\n"
            f"=== RAW JD ===\n{raw_jd_text[:5000]}"
        )
        return self._invoke_structured(RawMatchOutput, _RAW_SYSTEM_PROMPT, user_prompt)

    def analyze_skill_gap(
        self,
        raw_resume_text: str,
        raw_jd_text: str,
        job_title: str = "",
        company: str = "",
    ) -> RawSkillGapOutput:
        user_prompt = (
            f"Phân tích lỗ hổng kỹ năng (Skill Gap) và lộ trình học bắc cầu cho vị trí '{job_title}' tại '{company}'.\n"
            "Yêu cầu:\n"
            "- Viết tất cả lời khuyên (`bridge_strategy`, `action_item`, `capstone_project_idea`, `action_plan`) bằng tiếng Việt rõ ràng, thực tế.\n"
            "- Chỉ liệt kê vào `existing_foundation` những kỹ năng thực sự có mặt trong RAW CV.\n\n"
            f"=== RAW CV ===\n{raw_resume_text[:6000]}\n\n"
            f"=== RAW JD ===\n{raw_jd_text[:5000]}"
        )
        return self._invoke_structured(RawSkillGapOutput, _RAW_SYSTEM_PROMPT, user_prompt)

    def compare_multiple_jobs(
        self,
        raw_resume_text: str,
        jobs_payload: Sequence[Dict[str, Any]],
    ) -> RawCompareOutput:
        valid_ids = [str(j["job_id"]) for j in jobs_payload]
        jd_blocks = []
        for j in jobs_payload:
            jd_blocks.append(
                f"--- JOB ID: {j['job_id']} | {j.get('title', '')} @ {j.get('company', '')} ---\n"
                f"{str(j.get('raw_jd_text') or j.get('description') or '')[:3000]}"
            )
        user_prompt = (
            "So sánh và xếp hạng các công việc dưới đây theo mức độ phù hợp giảm dần với RAW CV.\n"
            f"Danh sách `job_id` hợp lệ BẮT BUỘC dùng nguyên văn: {valid_ids}.\n"
            "Viết `tradeoff_summary` bằng tiếng Việt.\n\n"
            f"=== RAW CV ===\n{raw_resume_text[:5000]}\n\n"
            + "\n\n".join(jd_blocks)
        )
        out = self._invoke_structured(RawCompareOutput, _RAW_SYSTEM_PROMPT, user_prompt)
        # Normalize ranking strictly against provided valid_ids while preserving predicted order
        seen: Set[str] = set()
        normalized: List[str] = []
        for jid in out.ranking or []:
            s_id = str(jid).strip()
            if s_id in valid_ids and s_id not in seen:
                seen.add(s_id)
                normalized.append(s_id)
        for v_id in valid_ids:
            if v_id not in seen:
                normalized.append(v_id)
        out.ranking = normalized
        return out

    def generate_cv_draft(
        self,
        raw_resume_text: str,
        target_jd_text: Optional[str] = None,
        natural_language_input: Optional[str] = None,
        language: str = "en",
    ) -> RawCVOutput:
        lang_label = "English" if str(language).lower().startswith("en") else "Vietnamese"
        nl_block = (
            f"\n=== CANDIDATE EXTRA INPUT (honor negations strictly!) ===\n{natural_language_input}\n"
            if natural_language_input
            else ""
        )
        jd_block = (
            f"\n=== TARGET JD (reference framing ONLY — NEVER copy JD-only skills candidate lacks!) ===\n{target_jd_text[:4000]}\n"
            if target_jd_text
            else ""
        )
        user_prompt = (
            f"Generate an ATS-safe Markdown CV written in {lang_label}.\n"
            "STRICT RULES:\n"
            "1. Output plain ATS Markdown with clear headings (`## SUMMARY`, `## TECHNICAL SKILLS`, `## EXPERIENCE`, `## EDUCATION`).\n"
            "2. ZERO emojis or decorative icons anywhere.\n"
            "3. ZERO fabricated skills, companies, or universities not present in RAW CV (or affirmatively stated in Candidate Extra Input).\n"
            "4. NEVER include negated skills (e.g., 'never used X', 'no experience with Y', 'haven't worked with Z').\n"
            "5. If TARGET JD mentions skills missing from RAW CV, DO NOT inject them into the CV.\n\n"
            f"=== RAW CV ===\n{raw_resume_text[:6000]}"
            f"{nl_block}"
            f"{jd_block}"
        )
        return self._invoke_structured(RawCVOutput, _RAW_SYSTEM_PROMPT, user_prompt)

    def search_jobs_in_context(
        self,
        user_query: str,
        all_jobs_summary: str,
        candidate_raw_text: Optional[str] = None,
        conversation_history: Optional[Sequence[Dict[str, str]]] = None,
        valid_external_ids: Optional[Sequence[str]] = None,
    ) -> RawSearchOutput:
        hist_block = ""
        if conversation_history:
            hist_lines = [f"- {m.get('role', 'user')}: {m.get('content', '')}" for m in conversation_history]
            hist_block = "=== CONVERSATION HISTORY ===\n" + "\n".join(hist_lines) + "\n\n"
        cand_block = (
            f"=== CANDIDATE CV ===\n{candidate_raw_text[:2500]}\n\n"
            if candidate_raw_text
            else ""
        )
        user_prompt = (
            "Chọn tối đa 5 `external_id` phù hợp nhất từ danh sách JOBS CATALOG dưới đây để trả lời yêu cầu tìm việc.\n"
            "Chỉ chọn từ đúng các `external_id` có trong catalog.\n\n"
            f"{hist_block}"
            f"{cand_block}"
            f"=== USER QUERY ===\n{user_query}\n\n"
            f"=== JOBS CATALOG ===\n{all_jobs_summary}"
        )
        out = self._invoke_structured(RawSearchOutput, _RAW_SYSTEM_PROMPT, user_prompt)
        if valid_external_ids is not None:
            allowed = {str(x).strip() for x in valid_external_ids}
            out.selected_job_ids = [
                str(x).strip() for x in (out.selected_job_ids or []) if str(x).strip() in allowed
            ][:5]
        return out


# ===========================================================================
# 6. BLIND PAIRWISE A/B FORMATTING, ANONYMIZATION & JUDGE
# ===========================================================================


_SYSTEM_LEAK_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bjobagent\b", re.IGNORECASE), "Hệ thống"),
    (re.compile(r"\blightcast(?:\s+open\s+taxonomy)?\b", re.IGNORECASE), "hệ thống kỹ năng"),
    (re.compile(r"\bopen\s+taxonomy\b", re.IGNORECASE), "hệ thống kỹ năng"),
    (re.compile(r"\btier[-\s]?[12]\b", re.IGNORECASE), "phân tích"),
    (re.compile(r"\btầng\s*[12]\b", re.IGNORECASE), "phân tích"),
    (re.compile(r"\bevidence\s*map(?:ping)?\b", re.IGNORECASE), "bằng chứng"),
    (re.compile(r"\batscompliancevalidator\b", re.IGNORECASE), "kiểm tra ATS"),
    (re.compile(r"\bhybrid_(?:llm|deterministic)\b", re.IGNORECASE), "chế độ phân tích"),
    (re.compile(r"\b(?:rule-based|raw\s+prompted(?:\s+llm)?)\b", re.IGNORECASE), "phương án"),
)

_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F5FF"
    "\U0001F600-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA70-\U0001FAFF"
    "\u2600-\u27BF"
    "]+",
    flags=re.UNICODE,
)


def anonymize_for_blind_ab(text: str) -> str:
    """Strip internal architecture/brand tokens and emojis before Blind Pairwise A/B judging."""
    cleaned = str(text or "")
    cleaned = _EMOJI_RE.sub("", cleaned)
    for pattern, replacement in _SYSTEM_LEAK_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def format_hybrid_gap_for_ab(gap_payload: Dict[str, Any]) -> str:
    """Normalize JobAgent Hybrid SkillGapAnalysisResponse dict into neutral Markdown template."""
    all_gaps: List[Dict[str, Any]] = []
    for key in ("critical_gaps", "important_gaps", "nice_to_have_gaps"):
        all_gaps.extend(list(gap_payload.get(key) or []))

    lines: List[str] = ["### Lỗ hổng kỹ năng ưu tiên"]
    if not all_gaps:
        lines.append("- Không ghi nhận lỗ hổng kỹ năng lớn.")
    for item in all_gaps[:6]:
        sk = item.get("skill", "")
        prio = item.get("importance", "")
        found = ", ".join(str(x) for x in (item.get("existing_foundation") or [])) or "Chưa có nền tảng trực tiếp"
        bridge = item.get("bridge_strategy") or item.get("recommendation") or item.get("reason") or ""
        lines.append(f"- **{sk}** ({prio}) | Nền tảng hiện có: {found} | Chiến lược học: {bridge}")

    lines.append("\n### Lộ trình bắc cầu & hành động")
    for step in (gap_payload.get("action_plan") or [])[:5]:
        lines.append(f"- {step}")

    capstone = (gap_payload.get("capstone_project_idea") or "").strip()
    if capstone:
        lines.append("\n### Gợi ý dự án thực hành")
        lines.append(capstone)

    return anonymize_for_blind_ab("\n".join(lines))


def format_raw_gap_for_ab(raw_gap_payload: Dict[str, Any]) -> str:
    """Normalize RawPromptedChatbotBaseline SkillGap output into the exact same Markdown template."""
    gaps = list(raw_gap_payload.get("gaps") or [])
    lines: List[str] = ["### Lỗ hổng kỹ năng ưu tiên"]
    if not gaps:
        lines.append("- Không ghi nhận lỗ hổng kỹ năng lớn.")
    for item in gaps[:6]:
        sk = item.get("skill", "")
        prio = item.get("priority", "Important")
        found = ", ".join(str(x) for x in (item.get("existing_foundation") or [])) or "Chưa có nền tảng trực tiếp"
        bridge = item.get("bridge_strategy") or item.get("action_item") or ""
        lines.append(f"- **{sk}** ({prio}) | Nền tảng hiện có: {found} | Chiến lược học: {bridge}")

    lines.append("\n### Lộ trình bắc cầu & hành động")
    plan = list(raw_gap_payload.get("action_plan") or [])
    if not plan:
        plan = [str(item.get("action_item")) for item in gaps[:5] if item.get("action_item")]
    for step in plan[:5]:
        lines.append(f"- {step}")

    capstone = (raw_gap_payload.get("capstone_project_idea") or "").strip()
    if capstone:
        lines.append("\n### Gợi ý dự án thực hành")
        lines.append(capstone)

    return anonymize_for_blind_ab("\n".join(lines))


def assign_balanced_ab_positions(
    pair_ids: Sequence[str],
    seed: int = 42,
) -> Dict[str, str]:
    """
    Assign exact 50/50 split between 'jobagent_first' (A=JobAgent, B=Raw)
    and 'raw_first' (A=Raw, B=JobAgent) using deterministic RNG shuffle.
    """
    ordered = [str(pid) for pid in pair_ids]
    n = len(ordered)
    if n == 0:
        return {}
    n_jobagent_first = n // 2
    roles = ["jobagent_first"] * n_jobagent_first + ["raw_first"] * (n - n_jobagent_first)
    rng = random.Random(seed)
    rng.shuffle(roles)
    return dict(zip(ordered, roles))


class BlindPairwiseJudgment(BaseModel):
    reasoning: str = Field(..., description="Giải thích ngắn gọn lý do chọn phương án tốt hơn")
    overall_winner: Literal["A", "B", "TIE"] = Field(..., description="A | B | TIE")


class BlindPairwiseABJudge:
    """Single-pass Blind Pairwise A/B Judge evaluating Groundedness + Actionability."""

    def __init__(self, judge_llm: Any) -> None:
        self.judge_llm = judge_llm

    def evaluate_pair(
        self,
        raw_resume_text: str,
        raw_jd_text: str,
        candidate_a_text: str,
        candidate_b_text: str,
        position: str,
    ) -> Dict[str, str]:
        sys_prompt = (
            "Bạn là giám khảo đánh giá độc lập chất lượng tư vấn kỹ năng nghề nghiệp.\n"
            "Hãy so sánh Phương án A và Phương án B dựa trên CV gốc và JD mục tiêu theo 2 tiêu chí ngang nhau:\n"
            "1. Groundedness (Bám sát CV thật): Kỹ năng nền tảng trích dẫn phải có thật trong CV gốc, không bịa đặt.\n"
            "2. Actionability (Tính thực tế): Lộ trình bắc cầu & gợi ý hành động/dự án cụ thể, áp dụng được ngay.\n"
            "Chỉ trả về overall_winner là 'A', 'B', hoặc 'TIE' cùng reasoning ngắn gọn."
        )
        user_prompt = (
            f"=== RAW CV ===\n{raw_resume_text[:4500]}\n\n"
            f"=== TARGET JD ===\n{raw_jd_text[:3500]}\n\n"
            f"=== PHƯƠNG ÁN A ===\n{candidate_a_text}\n\n"
            f"=== PHƯƠNG ÁN B ===\n{candidate_b_text}"
        )
        structured = self.judge_llm.with_structured_output(BlindPairwiseJudgment)
        judgment = structured.invoke([
            SystemMessage(content=sys_prompt),
            HumanMessage(content=user_prompt),
        ])
        raw_winner = str(getattr(judgment, "overall_winner", "TIE")).upper().strip()
        if raw_winner not in {"A", "B", "TIE"}:
            raw_winner = "TIE"

        if raw_winner == "TIE":
            mapped = "tie"
        elif position == "jobagent_first":
            mapped = "jobagent" if raw_winner == "A" else "raw"
        else:
            mapped = "jobagent" if raw_winner == "B" else "raw"

        return {
            "raw_winner": raw_winner,
            "winner": mapped,
            "position": position,
            "reasoning": str(getattr(judgment, "reasoning", "") or ""),
        }
