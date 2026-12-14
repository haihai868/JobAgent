import re
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import Runnable
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.stream_progress import emit_stream_status
from app.integrations import llm as llm_module
from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.user import User
from app.schemas.analysis import (
    ATSComplianceBreakdown,
    ATSComplianceReport,
    CVDraftResponse,
    StructuredCVDraft,
)
from app.services.taxonomy_service import TaxonomyService


SKILL_ALIAS_MAP: Dict[str, str] = {
    "ts": "typescript",
    "js": "javascript",
    "py": "python",
    "pg": "postgresql",
    "mongo": "mongodb",
    "aws": "aws",
    "gcp": "gcp",
    "azure": "azure",
    "cicd": "ci_cd",
    "ci/cd": "ci_cd",
    "githubactions": "ci_cd",
    "github actions": "ci_cd",
    "nextjs": "nextjs",
    "next.js": "nextjs",
    "fastapi": "fastapi",
    "rag": "rag",
    "langchain": "langchain",
    "langgraph": "langgraph",
    "rabbitmq": "rabbitmq",
    "graphql": "graphql",
    "grpc": "grpc",
    "pytest": "pytest",
    "k8s": "kubernetes",
}

EXTENDED_TECH_KEYWORDS: Dict[str, str] = {
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "redis": "Redis",
    "kafka": "Kafka",
    "rabbitmq": "RabbitMQ",
    "aws": "AWS",
    "gcp": "GCP",
    "azure": "Azure",
    "ci/cd": "CI/CD",
    "microservices": "Microservices",
    "unit test": "Unit Test",
    "pytest": "Pytest",
    "postgresql": "PostgreSQL",
    "mongodb": "MongoDB",
    "elasticsearch": "Elasticsearch",
    "graphql": "GraphQL",
    "grpc": "gRPC",
    "typescript": "TypeScript",
    "next.js": "Next.js",
    "tailwind": "Tailwind",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "langchain": "LangChain",
    "langgraph": "LangGraph",
    "rag": "RAG",
    "prometheus": "Prometheus",
    "grafana": "Grafana",
    "terraform": "Terraform",
    "linux": "Linux",
    "nginx": "Nginx",
}

_EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\uFE0F]+"
)
_MARKDOWN_TABLE_RE = re.compile(
    r"^\|.+\|\s*[\r\n]+\|[\s:\-\|]+\|", flags=re.MULTILINE
)
_HTML_TABLE_RE = re.compile(r"<table\b", flags=re.IGNORECASE)
_RATING_BAR_RE = re.compile(r"(?:★|☆|\b[A-Za-z0-9\+\.#]+:\s*\d{1,3}%)")

_NEGATION_CUE_RE = re.compile(
    r"\b(?:chưa\s+(?:biết|có|làm|từng\s+làm|sử\s+dụng|dùng|tiếp\s+xúc)|"
    r"không\s+(?:biết|có|làm|sử\s+dụng|dùng)|chỉ\s+mới\s+nghe|"
    r"haven't\s+used|have\s+not\s+used|haven['’]t\s+worked|"
    r"no\s+experience\s+(?:with|in)|never\s+used|not\s+familiar\s+with|"
    r"lack\s+of|without)\b",
    flags=re.IGNORECASE,
)
_AFFIRMATIVE_CUE_RE = re.compile(
    r"\b(?:có\s+kinh\s+nghiệm|đã\s+làm|đã\s+dùng|đã\s+sử\s+dụng|thành\s+thạo|"
    r"sử\s+dụng|biết|làm\s+với|nắm\s+vững|experienced\s+with|proficient\s+in|"
    r"skilled\s+in|worked\s+with|using|know|built\s+with)\b",
    flags=re.IGNORECASE,
)

_PERCENT_RE = re.compile(r"\b\d+(?:[.,]\d+)?\s*%")
_METRIC_RE = re.compile(
    r"(?:\b\d+(?:[.,]\d+)?\s*%|\b\d+(?:[.,]\d+)?\s*(?:ms|s|giây|phút|giờ|users?|người\s+dùng|requests?|rps|qps|triệu|nghìn|x)\b)",
    flags=re.IGNORECASE,
)

_ACTION_VERBS_VI = (
    "xây dựng", "thiết kế", "phát triển", "tối ưu", "triển khai", "tích hợp",
    "vận hành", "quản lý", "dẫn dắt", "cải tiến", "tự động hóa", "nghiên cứu",
    "chuẩn hóa", "đảm bảo", "kiểm thử", "phân tích",
)
_ACTION_VERBS_EN = (
    "architected", "built", "created", "delivered", "designed", "developed",
    "engineered", "enhanced", "implemented", "improved", "integrated", "led",
    "managed", "migrated", "optimized", "orchestrated", "reduced", "scaled",
    "tested", "automated",
)

_SKILL_BUCKET_ORDER = (
    "languages",
    "frameworks",
    "infra_data",
    "practices",
)

_CATEGORY_TO_BUCKET: Dict[str, str] = {
    "programming_languages": "languages",
    "backend_frameworks": "frameworks",
    "frontend_frameworks": "frameworks",
    "mobile_development": "frameworks",
    "ai_ml_dl_core": "frameworks",
    "llm_genai_agentic": "frameworks",
    "relational_databases": "infra_data",
    "nosql_key_value_databases": "infra_data",
    "vector_databases": "infra_data",
    "cloud_platforms": "infra_data",
    "containers_orchestration": "infra_data",
    "ci_cd_devops": "infra_data",
    "messaging_streaming": "infra_data",
    "mlops_data_engineering": "infra_data",
    "testing_qa_security": "practices",
    "enterprise_platforms": "infra_data",
    "soft_leadership_skills": "practices",
}


def normalize_skill(skill: str) -> str:
    """Normalize skill name via alias map and O(1) In-Memory Open Taxonomy Cache."""
    raw_lower = str(skill or "").strip().lower()
    compact = re.sub(r"[\.\-\_\s]+", "", raw_lower)
    mapped = SKILL_ALIAS_MAP.get(raw_lower) or SKILL_ALIAS_MAP.get(compact) or skill
    return TaxonomyService.resolve_skill(mapped, allow_ai_learning=False).canonical_name


class _DisabledLLM:
    """Sentinel provider that explicitly disables Tier-2 LLM calls even when TESTING=0."""


DISABLED_LLM = _DisabledLLM()


def enrich_with_llm(
    schema_cls: Any,
    system_prompt: str,
    user_prompt: str,
    llm_provider: Any = None,
) -> Optional[Any]:
    """Tier-2 helper: invoke structured LLM safely with graceful fallback to None."""
    active_llm = (
        llm_provider
        if llm_provider is not None
        else (llm_module.model if llm_module.is_llm_configured() else None)
    )
    if active_llm is None or not hasattr(active_llm, "with_structured_output"):
        return None

    try:
        structured_llm = active_llm.with_structured_output(schema_cls)
        if isinstance(structured_llm, Runnable):
            structured_llm = structured_llm.with_config(tags=["internal_structured"])
        return structured_llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
    except Exception:
        return None


def extract_skills_from_text(
    text_content: str,
    existing_norm: Optional[Set[str]] = None,
    db: Optional[Session] = None,
) -> List[str]:
    """Extract technical skills from prose via curated boundary regex + Open Taxonomy RAM cache."""
    if not text_content or not text_content.strip():
        return []

    excluded = existing_norm or set()
    found: List[str] = []
    seen_norm: Set[str] = set()

    def _register_candidate(display_name: str) -> None:
        norm = normalize_skill(display_name)
        if not norm or norm in excluded or norm in seen_norm:
            return
        seen_norm.add(norm)
        found.append(display_name)

    text_lower = text_content.lower()
    for kw, display_name in EXTENDED_TECH_KEYWORDS.items():
        pattern = rf"(?<![A-Za-z0-9]){re.escape(kw)}(?![A-Za-z0-9])"
        if re.search(pattern, text_lower):
            _register_candidate(display_name)

    cleaned_for_scan = re.sub(r"[,;:()\[\]{}•|!?\"']+", " ", text_content)
    for scanned_dto in TaxonomyService.scan_text_for_skills(cleaned_for_scan, db=db):
        _register_candidate(scanned_dto.display_name)

    return found


def strip_emojis(text: str) -> str:
    """Remove graphic emojis/pictographs while collapsing stray spacing."""
    cleaned = _EMOJI_RE.sub("", text or "")
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def split_nl_affirmative_and_negated(
    natural_language_input: Optional[str],
    db: Optional[Session] = None,
) -> Tuple[str, List[str], List[str]]:
    """
    Split candidate natural-language input into affirmative prose/skills and negated clauses/skills
    (e.g. 'chưa biết Kafka', 'haven't used Docker', 'never used Rust').
    Returns: (affirmative_text, verified_skills, negated_skills).
    """
    if not natural_language_input or not natural_language_input.strip():
        return "", [], []

    TaxonomyService.ensure_initialized(db)
    segments = re.split(
        r"[.;\n]+|\b(?:nhưng|tuy nhiên|mặc dù|but|however|except|though|although)\b",
        natural_language_input,
        flags=re.IGNORECASE,
    )
    affirmative_parts: List[str] = []
    negated_parts: List[str] = []
    for seg in segments:
        seg_clean = seg.strip()
        if not seg_clean:
            continue
        # Sub-split on commas only when a negation cue exists to isolate negated vs affirmative clauses
        if _NEGATION_CUE_RE.search(seg_clean):
            sub_clauses = [c.strip() for c in seg_clean.split(",") if c.strip()]
            in_negation_span = False
            for clause in sub_clauses:
                neg_matches = list(_NEGATION_CUE_RE.finditer(clause))
                aff_matches = [
                    am
                    for am in _AFFIRMATIVE_CUE_RE.finditer(clause)
                    if not any(am.start() < nm.end() and am.end() > nm.start() for nm in neg_matches)
                ]
                if neg_matches and not aff_matches:
                    in_negation_span = True
                    negated_parts.append(clause)
                    continue
                if neg_matches and aff_matches:
                    last_neg = neg_matches[-1].end()
                    last_aff = aff_matches[-1].end()
                    if last_aff > last_neg:
                        in_negation_span = False
                        if aff_matches[-1].start() > 0:
                            negated_parts.append(clause[:aff_matches[-1].start()])
                        affirmative_parts.append(clause[aff_matches[-1].start():])
                    else:
                        if neg_matches[0].start() > 0:
                            affirmative_parts.append(clause[:neg_matches[0].start()])
                        negated_parts.append(clause[neg_matches[0].start():])
                        in_negation_span = True
                    continue
                if aff_matches:
                    in_negation_span = False
                    affirmative_parts.append(clause)
                elif not in_negation_span:
                    affirmative_parts.append(clause)
                else:
                    negated_parts.append(clause)
        else:
            affirmative_parts.append(seg_clean)

    affirmative_text = ". ".join(p.strip(" ,.;") for p in affirmative_parts if p.strip(" ,.;"))
    verified_skills = extract_skills_from_text(" . ".join(affirmative_parts), db=db) if affirmative_parts else []
    verified_norm = {normalize_skill(s) for s in verified_skills}
    raw_negated_skills = extract_skills_from_text(" . ".join(negated_parts), db=db) if negated_parts else []
    negated_skills = [s for s in raw_negated_skills if normalize_skill(s) not in verified_norm]
    return affirmative_text, verified_skills, negated_skills


def extract_verified_nl_skills(
    natural_language_input: Optional[str],
    db: Optional[Session] = None,
) -> List[str]:
    """
    Extract verified skills from candidate natural-language input while filtering
    negated clauses (e.g. 'chưa biết Kafka', 'haven't used Docker').
    """
    _, verified_skills, _ = split_nl_affirmative_and_negated(natural_language_input, db=db)
    return verified_skills


def _skill_mentioned_in_text(skill_display: str, text_lower: str) -> bool:
    norm_s = normalize_skill(skill_display)
    candidates = {skill_display.lower().strip()}
    dto = TaxonomyService.resolve_skill(skill_display, allow_ai_learning=False)
    if dto.display_name:
        candidates.add(dto.display_name.lower().strip())
    if dto.canonical_name:
        candidates.add(dto.canonical_name.replace("_", " ").lower())
    for alias, canon in SKILL_ALIAS_MAP.items():
        if canon == norm_s:
            candidates.add(alias.lower())

    for term in candidates:
        if not term:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", text_lower):
            return True
    return False


def _starts_with_action_verb(line: str) -> bool:
    clean = line.lstrip("-* ").strip().lower()
    if not clean:
        return False
    return any(clean.startswith(v) for v in _ACTION_VERBS_VI + _ACTION_VERBS_EN)


def _format_xyz_bullet(raw_desc: str, language: str = "vi") -> str:
    """Format a grounded description into an honest XYZ/STAR bullet without fabricating metrics."""
    desc = strip_emojis(str(raw_desc or "").strip()).lstrip("-*• ").strip()
    if not desc:
        return ""
    if not _starts_with_action_verb(desc):
        prefix = "Triển khai" if language == "vi" else "Delivered"
        first_char = desc[0].lower() if len(desc) > 1 and desc[0].isupper() else desc[0]
        desc = f"{prefix} {first_char}{desc[1:]}"
    has_metric = bool(_METRIC_RE.search(desc)) or "[X]" in desc or "[N]" in desc
    if not has_metric:
        suffix = " (đạt mức cải thiện [X]%)" if language == "vi" else " (achieving [X]% measurable impact)"
        desc = desc.rstrip(".") + suffix
    return desc


def _group_skills_for_ats(
    ordered_skills: List[str],
    transferable_annotations: Dict[str, str],
    db: Optional[Session] = None,
) -> Dict[str, List[str]]:
    buckets: Dict[str, List[str]] = {k: [] for k in _SKILL_BUCKET_ORDER}
    seen_norm: Set[str] = set()

    for raw in ordered_skills:
        norm = normalize_skill(raw)
        if not norm or norm in seen_norm:
            continue
        seen_norm.add(norm)
        dto = TaxonomyService.resolve_skill(raw, db=db, allow_ai_learning=False)
        bucket = _CATEGORY_TO_BUCKET.get(dto.category_id, "practices")
        label = strip_emojis(raw)
        if norm in transferable_annotations:
            label = f"{label} ({transferable_annotations[norm]})"
        buckets[bucket].append(label)

    return buckets


def _format_exp_header(exp: Dict[str, Any], fallback_role: str, language: str) -> str:
    company = strip_emojis(str(exp.get("company") or ("Doanh nghiệp" if language == "vi" else "Company")).strip())
    role = strip_emojis(str(exp.get("role") or exp.get("position") or fallback_role).strip())
    sdate = strip_emojis(str(exp.get("start_date") or "").strip())
    default_present = "Hiện tại" if language == "vi" else "Present"
    edate = strip_emojis(str(exp.get("end_date") or default_present).strip())
    if sdate and edate:
        period = f"{sdate} – {edate}"
    elif sdate or edate:
        period = sdate or edate
    else:
        period = default_present
    return f"### {role} | {company} | {period}"


def _extract_section_body(markdown_content: str, header_keywords: Tuple[str, ...]) -> str:
    lines = (markdown_content or "").splitlines()
    capturing = False
    collected: List[str] = []
    for line in lines:
        stripped = line.strip()
        if re.match(r"^##\s+", stripped):
            upper = stripped.upper()
            if any(k in upper for k in header_keywords):
                capturing = True
                continue
            elif capturing:
                break
        elif capturing:
            collected.append(line)
    return "\n".join(collected)


def validate_ats_compliance(
    markdown_content: str,
    allowed_owned_skills: List[str],
    jd_keywords: Optional[List[str]] = None,
    jd_only_skills: Optional[List[str]] = None,
    has_experiences: bool = False,
    db: Optional[Session] = None,
) -> ATSComplianceReport:
    """
    Deterministically audit final Markdown CV for parser safety, verified JD keyword coverage,
    STAR/Action-Verb bullet quality, and Zero-Hallucination integrity (0 LLM calls).
    """
    violations: List[str] = []
    md = markdown_content or ""
    md_lower = md.lower()

    # 1. Structure & Format Safety (max 30)
    header_lines = [ln for ln in md.splitlines() if re.match(r"^#{1,3}\s+", ln.strip())]
    emoji_count_in_headers = sum(len(_EMOJI_RE.findall(ln)) for ln in header_lines)
    # Also disallow contact-line emojis
    contact_emojis = sum(
        len(_EMOJI_RE.findall(ln))
        for ln in md.splitlines()[:6]
        if not ln.strip().startswith("#")
    )
    total_header_emojis = emoji_count_in_headers + contact_emojis

    table_detected = bool(_MARKDOWN_TABLE_RE.search(md) or _HTML_TABLE_RE.search(md))
    rating_detected = bool(_RATING_BAR_RE.search(md))

    upper_headers = "\n".join(ln.upper() for ln in header_lines)
    has_summary_hdr = "SUMMARY" in upper_headers or "TÓM TẮT" in upper_headers
    has_skills_hdr = "TECHNICAL SKILLS" in upper_headers or "KỸ NĂNG" in upper_headers
    has_exp_or_proj_hdr = (
        "WORK EXPERIENCE" in upper_headers
        or "KINH NGHIỆM" in upper_headers
        or "KEY PROJECTS" in upper_headers
        or "DỰ ÁN" in upper_headers
    )
    has_edu_hdr = "EDUCATION" in upper_headers or "HỌC VẤN" in upper_headers

    exp_headers_valid = True
    exp_section = _extract_section_body(md, ("WORK EXPERIENCE", "KINH NGHIỆM"))
    h3_lines = [ln.strip() for ln in exp_section.splitlines() if ln.strip().startswith("### ")]
    if has_experiences:
        if not h3_lines or any(ln.count("|") < 2 for ln in h3_lines):
            exp_headers_valid = False
    elif h3_lines and any(ln.count("|") < 2 for ln in h3_lines):
        exp_headers_valid = False

    structure_score = 30
    if total_header_emojis > 0:
        structure_score -= 12
        violations.append(f"Phát hiện {total_header_emojis} emoji/biểu tượng trong tiêu đề hoặc thông tin liên hệ.")
    if table_detected:
        structure_score -= 10
        violations.append("Phát hiện bảng nhiều cột có thể làm lỗi parser ATS.")
    if rating_detected:
        structure_score -= 5
        violations.append("Phát hiện thanh đánh giá % hoặc ký hiệu sao tự chấm.")
    if not (has_summary_hdr and has_skills_hdr and has_exp_or_proj_hdr and has_edu_hdr):
        structure_score -= 6
        violations.append("Thiếu một hoặc nhiều tiêu đề mục chuẩn ATS.")
    if not exp_headers_valid:
        structure_score -= 4
        violations.append("Tiêu đề kinh nghiệm chưa đúng chuẩn `Title | Company | Date`.")

    structure_score = max(0, min(30, structure_score))
    format_safety_passed = (
        total_header_emojis == 0
        and not table_detected
        and not rating_detected
        and has_summary_hdr
        and has_skills_hdr
    )

    # 2. Verified Keyword Coverage (max 40)
    jd_kws = list(dict.fromkeys(k for k in (jd_keywords or []) if str(k).strip()))
    if jd_kws:
        total_jd_count = len(jd_kws)
        jd_only_norm = {normalize_skill(s) for s in (jd_only_skills or [])}
        # Only verified (owned or umbrella-matched) keywords count toward legitimate coverage
        matched_in_cv = sum(
            1
            for kw in jd_kws
            if normalize_skill(kw) not in jd_only_norm and _skill_mentioned_in_text(kw, md_lower)
        )
        keyword_coverage_pct = round((matched_in_cv / total_jd_count) * 100.0, 1)
        keyword_coverage_score = int(round((matched_in_cv / total_jd_count) * 40.0))
    else:
        owned_unique = [s for s in dict.fromkeys(allowed_owned_skills) if str(s).strip()]
        total_jd_count = len(owned_unique)
        if owned_unique:
            matched_in_cv = sum(1 for sk in owned_unique if _skill_mentioned_in_text(sk, md_lower))
            keyword_coverage_pct = round((matched_in_cv / len(owned_unique)) * 100.0, 1)
            keyword_coverage_score = int(round((matched_in_cv / len(owned_unique)) * 40.0))
        else:
            matched_in_cv = 0
            keyword_coverage_pct = 0.0
            keyword_coverage_score = 20  # Baseline when user hasn't added any skills yet

    # 3. STAR / Action Verbs Quality (max 20)
    exp_body = _extract_section_body(md, ("WORK EXPERIENCE", "KINH NGHIỆM"))
    proj_body = _extract_section_body(md, ("KEY PROJECTS", "DỰ ÁN"))
    bullet_lines = [
        ln.strip()
        for ln in (exp_body + "\n" + proj_body).splitlines()
        if ln.strip().startswith("- ") and not ln.strip().startswith("- *(")
    ]
    if bullet_lines:
        good_bullets = sum(
            1
            for b in bullet_lines
            if _starts_with_action_verb(b) and (len(b) >= 20 or _METRIC_RE.search(b) or "[X]" in b)
        )
        star_action_score = int(round((good_bullets / len(bullet_lines)) * 20.0))
    else:
        star_action_score = 10  # Neutral baseline when profile has no experiences/projects yet

    # 4. Zero-Hallucination Integrity (max 10)
    allowed_norm = {normalize_skill(s) for s in allowed_owned_skills if str(s).strip()}
    jd_only_norm = {normalize_skill(s) for s in (jd_only_skills or []) if str(s).strip()} - allowed_norm

    skills_section = _extract_section_body(md, ("TECHNICAL SKILLS", "KỸ NĂNG"))
    extracted_in_skills = extract_skills_from_text(skills_section, db=db)
    hallucinated: List[str] = []

    for sk in extracted_in_skills:
        norm_sk = normalize_skill(sk)
        if norm_sk in jd_only_norm:
            hallucinated.append(sk)

    # Also verify no jd_only_skills leaked into TECHNICAL SKILLS text directly
    skills_section_lower = skills_section.lower()
    for unowned in (jd_only_skills or []):
        norm_u = normalize_skill(unowned)
        if norm_u in allowed_norm:
            continue
        if _skill_mentioned_in_text(unowned, skills_section_lower) and unowned not in hallucinated:
            hallucinated.append(unowned)

    zero_hallucination_passed = len(hallucinated) == 0
    zero_hallucination_score = 10 if zero_hallucination_passed else 0
    if not zero_hallucination_passed:
        violations.append(
            f"Phát hiện kỹ năng chưa được kiểm chứng trong mục TECHNICAL SKILLS: {', '.join(hallucinated)}."
        )

    overall_ats_score = max(
        0,
        min(
            100,
            structure_score + keyword_coverage_score + star_action_score + zero_hallucination_score,
        ),
    )

    return ATSComplianceReport(
        overall_ats_score=overall_ats_score,
        keyword_coverage_pct=keyword_coverage_pct,
        matched_keywords_count=matched_in_cv,
        total_jd_keywords_count=total_jd_count,
        format_safety_passed=format_safety_passed,
        zero_hallucination_passed=zero_hallucination_passed,
        emoji_count_in_headers=total_header_emojis,
        table_detected=table_detected,
        violations=violations,
        breakdown=ATSComplianceBreakdown(
            structure_score=structure_score,
            keyword_coverage_score=keyword_coverage_score,
            star_action_score=star_action_score,
            zero_hallucination_score=zero_hallucination_score,
        ),
    )


class ATSCVEngine:
    """
    2-Tier Hybrid ATS CV Tailoring Engine (`IMP-14C`):
      - Tier 1: Deterministic skill grounding, 3-class JD keyword classification,
        4-group skill bucketing, XYZ/STAR formatting & parser-safe Markdown rendering.
      - Tier 2: Grounded LLM `StructuredCVDraft` rewriting + granular Post-Validation Guard.
    """

    @staticmethod
    def _sanitize_summary(
        candidate_summary: Optional[str],
        fallback_summary: str,
        jd_only_norm: Set[str],
        jd_only_skills: List[str],
    ) -> Tuple[str, bool]:
        if not candidate_summary or not candidate_summary.strip():
            return fallback_summary, False
        cleaned = strip_emojis(candidate_summary)
        if _MARKDOWN_TABLE_RE.search(cleaned) or _HTML_TABLE_RE.search(cleaned):
            return fallback_summary, False
        cleaned_lower = cleaned.lower()
        for unowned in jd_only_skills:
            if normalize_skill(unowned) in jd_only_norm and _skill_mentioned_in_text(unowned, cleaned_lower):
                return fallback_summary, False
        return cleaned, True

    @staticmethod
    def _sanitize_bullets(
        raw_bullets: List[str],
        source_text: str,
        fallback_bullets: List[str],
        jd_only_norm: Set[str],
        jd_only_skills: List[str],
        language: str,
    ) -> Tuple[List[str], bool]:
        if not raw_bullets:
            return fallback_bullets, False

        source_has_metrics = bool(_METRIC_RE.search(source_text or ""))
        safe_bullets: List[str] = []
        used_llm = False

        for bullet in raw_bullets:
            b_clean = strip_emojis(str(bullet or "")).lstrip("-*• ").strip()
            if not b_clean:
                continue
            if _MARKDOWN_TABLE_RE.search(b_clean) or _HTML_TABLE_RE.search(b_clean):
                continue
            b_lower = b_clean.lower()
            if any(
                normalize_skill(unowned) in jd_only_norm and _skill_mentioned_in_text(unowned, b_lower)
                for unowned in jd_only_skills
            ):
                continue
            if not source_has_metrics and _METRIC_RE.search(b_clean):
                # Prevent invented specific metrics when original profile entry had none
                b_clean = _PERCENT_RE.sub("[X]%", b_clean)
                b_clean = _METRIC_RE.sub("[N]+", b_clean)
            safe_bullets.append(_format_xyz_bullet(b_clean, language=language))
            used_llm = True

        if not safe_bullets:
            return fallback_bullets, False
        return safe_bullets, used_llm

    @classmethod
    def generate_cv_draft(
        cls,
        db: Session,
        user_id: uuid.UUID,
        target_job_id: Optional[uuid.UUID] = None,
        natural_language_input: Optional[str] = None,
        language: str = "vi",
        llm_provider: Any = None,
    ) -> CVDraftResponse:
        lang = "en" if (language or "").strip().lower() == "en" else "vi"
        emit_stream_status("drafting_cv", "Đang dựng cấu trúc CV chuẩn ATS...")
        TaxonomyService.ensure_initialized(db)

        user = db.query(User).filter(User.id == user_id).first()
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()

        job: Optional[Job] = None
        if target_job_id is not None:
            job = db.query(Job).filter(Job.id == target_job_id).first()
            if not job:
                raise NotFoundError(f"Không tìm thấy công việc mục tiêu '{target_job_id}'.")

        user_name = strip_emojis(user.full_name) if user and user.full_name else ("Candidate" if lang == "en" else "Ứng viên")
        user_email = user.email if user and user.email else "candidate@example.com"

        profile_skills: List[str] = []
        if profile and profile.skills:
            for item in profile.skills:
                if isinstance(item, dict) and "name" in item:
                    profile_skills.append(str(item["name"]))
                elif isinstance(item, str):
                    profile_skills.append(item)

        affirmative_nl_text, nl_skills, negated_nl_skills = split_nl_affirmative_and_negated(
            natural_language_input, db=db
        )

        # Merge owned skills preserving order & deduplicating by canonical taxonomy name
        owned_skills: List[str] = []
        owned_norm: Set[str] = set()
        for raw_sk in profile_skills + nl_skills:
            ns = normalize_skill(raw_sk)
            if ns and ns not in owned_norm:
                owned_norm.add(ns)
                owned_skills.append(strip_emojis(raw_sk))

        target_roles = profile.target_roles if profile and profile.target_roles else []
        summary = strip_emojis(profile.summary) if profile and profile.summary else ""
        experiences = profile.experiences if profile and profile.experiences else []
        projects = profile.projects if profile and profile.projects else []
        educations = profile.educations if profile and profile.educations else []
        certifications = profile.certifications if profile and profile.certifications else []
        languages = profile.languages if profile and profile.languages else []

        target_role = strip_emojis(
            job.title if job else (target_roles[0] if target_roles else "Software Engineer")
        )

        # 3-Class JD Keyword Classification
        jd_keywords: List[str] = []
        matched_jd_keywords: List[str] = []
        umbrella_matched_user_norm: Set[str] = set()
        transferable_skills: List[str] = []
        transferable_annotations: Dict[str, str] = {}
        missing_keywords_warnings: List[str] = []
        jd_only_skills: List[str] = []

        if job is not None:
            user_skill_dtos = TaxonomyService.build_user_skill_dtos(owned_skills, db=db)
            deep_jd = extract_skills_from_text(
                job.description or "",
                existing_norm={normalize_skill(s) for s in ((job.required_skills or []) + (job.preferred_skills or [])) if s},
                db=db,
            )
            seen_jd_norm: Set[str] = set()
            for raw_kw in list(job.required_skills or []) + list(job.preferred_skills or []) + deep_jd:
                nk = normalize_skill(raw_kw)
                if nk and nk not in seen_jd_norm:
                    seen_jd_norm.add(nk)
                    jd_keywords.append(raw_kw)

            for jd_kw in jd_keywords:
                m_res = TaxonomyService.match_skill_hierarchical(jd_kw, user_skill_dtos, db=db)
                if m_res.match_tier == "exact":
                    matched_jd_keywords.append(jd_kw)
                elif m_res.match_tier == "umbrella":
                    matched_jd_keywords.append(jd_kw)
                    u_disp = m_res.matched_user_skill or ""
                    u_norm = normalize_skill(u_disp)
                    if u_norm:
                        umbrella_matched_user_norm.add(u_norm)
                    if u_disp:
                        note = (
                            f"{u_disp} (đáp ứng nhóm {jd_kw})"
                            if lang == "vi"
                            else f"{u_disp} (covers {jd_kw} group)"
                        )
                        if note not in transferable_skills:
                            transferable_skills.append(note)
                elif m_res.match_tier == "sibling":
                    missing_keywords_warnings.append(jd_kw)
                    jd_only_skills.append(jd_kw)
                    u_disp = m_res.matched_user_skill or ""
                    u_norm = normalize_skill(u_disp)
                    if u_disp:
                        note = (
                            f"{u_disp} (tương đương nhóm {m_res.category_title or 'cùng loại'} với {jd_kw})"
                            if lang == "vi"
                            else f"{u_disp} (adjacent in {m_res.category_title or 'same category'} to {jd_kw})"
                        )
                        if note not in transferable_skills:
                            transferable_skills.append(note)
                        if u_norm and u_norm not in transferable_annotations:
                            transferable_annotations[u_norm] = (
                                f"nền tảng {m_res.category_title or 'tương đương'}"
                                if lang == "vi"
                                else f"{m_res.category_title or 'adjacent'} background"
                            )
                else:
                    missing_keywords_warnings.append(jd_kw)
                    jd_only_skills.append(jd_kw)

        missing_keywords_warnings = missing_keywords_warnings[:12]
        guard_forbidden_skills = list(
            dict.fromkeys(
                jd_only_skills
                + [s for s in negated_nl_skills if normalize_skill(s) not in owned_norm]
            )
        )
        guard_forbidden_norm = {normalize_skill(s) for s in guard_forbidden_skills} - owned_norm

        # Order owned skills: matched JD skills first, then remaining owned skills
        matched_norm = {normalize_skill(s) for s in matched_jd_keywords} | umbrella_matched_user_norm
        prioritized_skills = [s for s in owned_skills if normalize_skill(s) in matched_norm]
        other_skills = [s for s in owned_skills if normalize_skill(s) not in matched_norm]
        ordered_owned_skills = prioritized_skills + other_skills

        # Tier-1 Deterministic Content Builders
        if affirmative_nl_text and not summary:
            t1_summary = strip_emojis(affirmative_nl_text.strip())
        elif affirmative_nl_text and summary:
            t1_summary = f"{summary} {strip_emojis(affirmative_nl_text.strip())}"
        elif summary:
            t1_summary = summary
        else:
            if lang == "en":
                t1_summary = (
                    f"Software Engineer targeting {target_role} with grounded technical delivery experience "
                    f"and readiness to contribute across production systems."
                )
            else:
                t1_summary = (
                    f"Kỹ sư phần mềm định hướng vị trí {target_role} với nền tảng kỹ thuật vững chắc, "
                    f"sẵn sàng tham gia thiết kế, phát triển và tối ưu các hệ thống sản phẩm thực tế."
                )

        t1_exp_bullets: List[List[str]] = []
        for exp in experiences:
            if isinstance(exp, dict):
                raw_desc = str(exp.get("description") or "").strip()
                parts = [p.strip() for p in re.split(r"[\n;]+", raw_desc) if p.strip()]
                if parts:
                    t1_exp_bullets.append([_format_xyz_bullet(p, language=lang) for p in parts[:4]])
                else:
                    crole = strip_emojis(str(exp.get("role") or exp.get("position") or target_role))
                    cname = strip_emojis(str(exp.get("company") or ""))
                    fallback_line = (
                        f"Đảm nhiệm vai trò {crole} tại {cname}, phối hợp phát triển tính năng và tối ưu chất lượng hệ thống (đạt [X]% mục tiêu)"
                        if lang == "vi"
                        else f"Delivered core engineering responsibilities as {crole} at {cname} (achieving [X]% reliability gain)"
                    )
                    t1_exp_bullets.append([fallback_line])
            else:
                t1_exp_bullets.append([])

        t1_proj_bullets: List[List[str]] = []
        for prj in projects:
            if isinstance(prj, dict):
                raw_desc = str(prj.get("description") or "").strip()
                parts = [p.strip() for p in re.split(r"[\n;]+", raw_desc) if p.strip()]
                if parts:
                    t1_proj_bullets.append([_format_xyz_bullet(p, language=lang) for p in parts[:3]])
                else:
                    pname = strip_emojis(str(prj.get("name") or "Project"))
                    t1_proj_bullets.append([
                        _format_xyz_bullet(f"Xây dựng và triển khai các chức năng chính cho dự án {pname}" if lang == "vi" else f"Built and deployed core features for {pname}", language=lang)
                    ])
            else:
                t1_proj_bullets.append([])

        # Tier-2 Grounded LLM Structured Rewriting + Granular Post-Validation Guard
        final_summary = t1_summary
        final_exp_bullets = [list(b) for b in t1_exp_bullets]
        final_proj_bullets = [list(b) for b in t1_proj_bullets]
        llm_tailoring_highlights: List[str] = []
        analysis_tier = "hybrid_deterministic"

        if experiences or projects or owned_skills or natural_language_input:
            sys_prompt = (
                "You are an expert ATS CV Writer operating under strict ZERO-FABRICATION constraints.\n"
                f"Output language: {'English' if lang == 'en' else 'Vietnamese'}.\n"
                "Rules:\n"
                "1. NEVER add, mention, or imply any technical skill that is NOT in Owned Skills.\n"
                "2. NEVER invent numbers or percentages if the source entry lacks metrics; use `[X]%` or `[N]+` placeholders.\n"
                "3. Keep `anchor_index` strictly matching the 0-based index of the input experiences/projects.\n"
                "4. Rewrite each bullet using Action Verb + Context + Owned Tech + Impact (XYZ/STAR) with ZERO emojis and ZERO Markdown tables."
            )
            ctx_lines = [
                f"Candidate: {user_name}",
                f"Target Role: {target_role}",
                f"Owned Skills (STRICT WHITELIST): {', '.join(ordered_owned_skills) or 'None'}",
                f"Existing Summary: {summary or 'None'}",
            ]
            if affirmative_nl_text:
                ctx_lines.append(f"Additional Candidate Notes: {affirmative_nl_text}")
            if job is not None:
                ctx_lines.append(f"Target Job: {job.title} at {job.company}")
                if matched_jd_keywords:
                    ctx_lines.append(f"Verified Matched JD Keywords to emphasize: {', '.join(matched_jd_keywords)}")
            if guard_forbidden_skills:
                ctx_lines.append(f"FORBIDDEN Unowned Skills (DO NOT INCLUDE): {', '.join(guard_forbidden_skills)}")
            if experiences:
                exp_ctx = [f"[{i}] {exp}" for i, exp in enumerate(experiences)]
                ctx_lines.append("Experiences:\n" + "\n".join(exp_ctx))
            if projects:
                prj_ctx = [f"[{i}] {prj}" for i, prj in enumerate(projects)]
                ctx_lines.append("Projects:\n" + "\n".join(prj_ctx))

            emit_stream_status("enriching_cv", "Đang tối ưu nội dung kinh nghiệm và dự án...")
            llm_res = enrich_with_llm(
                StructuredCVDraft,
                sys_prompt,
                "\n\n".join(ctx_lines),
                llm_provider=llm_provider,
            )
            if isinstance(llm_res, StructuredCVDraft):
                any_accepted = False
                sanitized_sum, sum_ok = cls._sanitize_summary(
                    llm_res.professional_summary, t1_summary, guard_forbidden_norm, guard_forbidden_skills
                )
                if sum_ok:
                    final_summary = sanitized_sum
                    any_accepted = True

                exp_map = {
                    item.anchor_index: item.bullets
                    for item in (llm_res.rewritten_experiences or [])
                    if 0 <= item.anchor_index < len(experiences)
                }
                for idx, exp in enumerate(experiences):
                    if idx in exp_map:
                        src_text = str(exp.get("description") or "") if isinstance(exp, dict) else ""
                        b_list, b_ok = cls._sanitize_bullets(
                            exp_map[idx], src_text, t1_exp_bullets[idx], guard_forbidden_norm, guard_forbidden_skills, lang
                        )
                        if b_ok:
                            final_exp_bullets[idx] = b_list
                            any_accepted = True

                prj_map = {
                    item.anchor_index: item.bullets
                    for item in (llm_res.rewritten_projects or [])
                    if 0 <= item.anchor_index < len(projects)
                }
                for idx, prj in enumerate(projects):
                    if idx in prj_map:
                        src_text = str(prj.get("description") or "") if isinstance(prj, dict) else ""
                        b_list, b_ok = cls._sanitize_bullets(
                            prj_map[idx], src_text, t1_proj_bullets[idx], guard_forbidden_norm, guard_forbidden_skills, lang
                        )
                        if b_ok:
                            final_proj_bullets[idx] = b_list
                            any_accepted = True

                for hl in (llm_res.tailoring_highlights or []):
                    hl_clean = strip_emojis(hl)
                    if hl_clean and not any(
                        normalize_skill(u) in guard_forbidden_norm and _skill_mentioned_in_text(u, hl_clean.lower())
                        for u in guard_forbidden_skills
                    ):
                        llm_tailoring_highlights.append(hl_clean)

                if any_accepted:
                    analysis_tier = "hybrid_llm"

        # Deterministic Parser-Safe Markdown Renderer (0 Emoji, Single-Column, Standard Headers)
        md_lines: List[str] = [
            f"# {user_name.upper()}",
            f"**{target_role}**",
            (
                f"Email: {user_email} | Location: Vietnam"
                if lang == "en"
                else f"Email: {user_email} | Địa điểm: Việt Nam"
            ),
            "",
            "---",
            "",
        ]

        # 1. Summary
        md_lines.append(
            "## PROFESSIONAL SUMMARY" if lang == "en" else "## TÓM TẮT CHUYÊN MÔN (PROFESSIONAL SUMMARY)"
        )
        md_lines.append(final_summary)
        md_lines.append("")

        # 2. Technical Skills (4 categorized lines)
        md_lines.append(
            "## TECHNICAL SKILLS" if lang == "en" else "## KỸ NĂNG CHUYÊN MÔN (TECHNICAL SKILLS)"
        )
        buckets = _group_skills_for_ats(ordered_owned_skills, transferable_annotations, db=db)
        bucket_labels = (
            {
                "languages": "Programming Languages",
                "frameworks": "Frameworks & Libraries",
                "infra_data": "Databases, Cloud & DevOps",
                "practices": "Architecture, Tools & Practices",
            }
            if lang == "en"
            else {
                "languages": "Ngôn ngữ lập trình (Programming Languages)",
                "frameworks": "Frameworks & Thư viện (Frameworks & Libraries)",
                "infra_data": "Cơ sở dữ liệu, Cloud & DevOps (Databases, Cloud & DevOps)",
                "practices": "Phương pháp & Kỹ năng chuyên môn (Methodologies & Practices)",
            }
        )
        has_any_bucket = False
        for bkey in _SKILL_BUCKET_ORDER:
            if buckets[bkey]:
                has_any_bucket = True
                md_lines.append(f"- **{bucket_labels[bkey]}:** {', '.join(buckets[bkey])}")
        if not has_any_bucket:
            md_lines.append(
                "- *No verified skills recorded in candidate profile yet.*"
                if lang == "en"
                else "- *Chưa cập nhật danh sách kỹ năng trong hồ sơ ứng viên.*"
            )
        md_lines.append("")

        # 3. Work Experience
        md_lines.append(
            "## WORK EXPERIENCE" if lang == "en" else "## KINH NGHIỆM LÀM VIỆC (WORK EXPERIENCE)"
        )
        if experiences:
            for idx, exp in enumerate(experiences):
                if not isinstance(exp, dict):
                    continue
                md_lines.append(_format_exp_header(exp, target_role, lang))
                for b in final_exp_bullets[idx]:
                    md_lines.append(f"- {b}")
                md_lines.append("")
        else:
            md_lines.append(
                "*(No formal work experience listed in profile yet — update profile or include details in prompt to generate XYZ bullets.)*\n"
                if lang == "en"
                else "*(Chưa có dữ liệu kinh nghiệm làm việc trong hồ sơ — hãy bổ sung kinh nghiệm vào Profile để AI chuẩn hóa theo XYZ/STAR.)*\n"
            )

        # 4. Key Projects
        md_lines.append(
            "## KEY PROJECTS" if lang == "en" else "## DỰ ÁN NỔI BẬT (KEY PROJECTS)"
        )
        if projects:
            for idx, prj in enumerate(projects):
                if not isinstance(prj, dict):
                    continue
                pname = strip_emojis(str(prj.get("name") or "Project").strip())
                ptech = prj.get("technologies") or []
                tech_list = [strip_emojis(str(t)) for t in ptech if t] if isinstance(ptech, list) else []
                tech_str = f" | {', '.join(tech_list)}" if tech_list else ""
                md_lines.append(f"### {pname}{tech_str}")
                for b in final_proj_bullets[idx]:
                    md_lines.append(f"- {b}")
                md_lines.append("")
        else:
            md_lines.append(
                "*(No project records listed in profile yet.)*\n"
                if lang == "en"
                else "*(Chưa có dữ liệu dự án trong hồ sơ.)*\n"
            )

        # 5. Education
        md_lines.append("## EDUCATION" if lang == "en" else "## HỌC VẤN (EDUCATION)")
        if educations:
            for edu in educations:
                if not isinstance(edu, dict):
                    continue
                school = strip_emojis(str(edu.get("school") or "University").strip())
                field = strip_emojis(str(edu.get("field_of_study") or "").strip())
                syr = strip_emojis(str(edu.get("start_year") or "").strip())
                eyr = strip_emojis(str(edu.get("end_year") or "").strip())
                gpa = strip_emojis(str(edu.get("gpa") or "").strip())
                field_str = f" — {field}" if field else ""
                yr_str = f" ({syr} – {eyr})" if (syr or eyr) else ""
                gpa_str = f" | GPA: {gpa}" if gpa else ""
                md_lines.append(f"- **{school}**{field_str}{yr_str}{gpa_str}")
        else:
            md_lines.append(
                "*(No education records listed in profile yet.)*"
                if lang == "en"
                else "*(Chưa có dữ liệu học vấn trong hồ sơ.)*"
            )

        # 6. Certifications & Languages
        if certifications:
            md_lines.append("")
            md_lines.append(
                "## CERTIFICATIONS" if lang == "en" else "## CHỨNG CHỈ (CERTIFICATIONS)"
            )
            for cert in certifications:
                if not isinstance(cert, dict):
                    continue
                cname = strip_emojis(str(cert.get("name") or "").strip())
                corg = strip_emojis(str(cert.get("issuer") or cert.get("issuing_organization") or "").strip())
                org_str = f" — {corg}" if corg else ""
                if cname:
                    md_lines.append(f"- {cname}{org_str}")

        if languages:
            md_lines.append("")
            md_lines.append(
                "## LANGUAGES" if lang == "en" else "## NGOẠI NGỮ (LANGUAGES)"
            )
            for lang_item in languages:
                if not isinstance(lang_item, dict):
                    continue
                lname = strip_emojis(str(lang_item.get("language") or "").strip())
                lprof = strip_emojis(str(lang_item.get("proficiency") or "").strip())
                prof_str = f": {lprof}" if lprof else ""
                if lname:
                    md_lines.append(f"- **{lname}**{prof_str}")

        final_markdown = "\n".join(md_lines).strip()

        # Run deterministic ATSComplianceValidator
        emit_stream_status("validating_ats", "Đang kiểm định tiêu chuẩn ATS...")
        ats_report = validate_ats_compliance(
            markdown_content=final_markdown,
            allowed_owned_skills=ordered_owned_skills,
            jd_keywords=jd_keywords if job is not None else None,
            jd_only_skills=jd_only_skills if job is not None else None,
            has_experiences=bool(experiences),
            db=db,
        )

        highlights: List[str] = [
            f"Cấu trúc bản thảo chuẩn ATS 1 cột, 0 emoji tiêu đề (Điểm kiểm định ATS: {ats_report.overall_ats_score}/100)."
        ]
        if job is not None:
            highlights.append(
                f"Tối ưu hóa từ khóa hợp lệ theo vị trí '{job.title}' tại {job.company} (độ phủ: {ats_report.keyword_coverage_pct}%)."
            )
        if natural_language_input:
            highlights.append(
                "Đã trích xuất và kết hợp các thông tin bổ sung từ mô tả bằng ngôn ngữ tự nhiên của bạn."
            )
        if transferable_skills:
            highlights.append(
                f"Ghi nhận {len(transferable_skills)} kỹ năng tương đương cùng nhóm chuyên môn theo Open Taxonomy."
            )
        if missing_keywords_warnings:
            highlights.append(
                f"Từ khóa JD bạn chưa có trong hồ sơ (không tự chèn để giữ trung thực): {', '.join(missing_keywords_warnings[:6])}"
            )
        for hl in llm_tailoring_highlights[:2]:
            if hl not in highlights:
                highlights.append(hl)

        clean_name = re.sub(r"\W+", "_", user_name.strip()) or "Candidate"
        clean_role = re.sub(r"\W+", "_", target_role.strip()) or "Software_Engineer"
        doc_title = f"CV_{clean_name}_{clean_role}.md"

        structured_data = {
            "candidate_name": user_name,
            "target_role": target_role,
            "skills": ordered_owned_skills,
            "has_natural_language_input": bool(natural_language_input),
            "tailored_job_id": str(target_job_id) if target_job_id else None,
            "matched_jd_keywords": matched_jd_keywords,
            "missing_keywords_warnings": missing_keywords_warnings,
            "transferable_skills": transferable_skills,
            "ats_score": ats_report.overall_ats_score,
        }

        return CVDraftResponse(
            title=doc_title,
            markdown_content=final_markdown,
            target_job_title=job.title if job else None,
            target_company=job.company if job else None,
            highlights=highlights,
            structured_data=structured_data,
            ats_compliance_report=ats_report,
            missing_keywords_warnings=missing_keywords_warnings,
            transferable_skills=transferable_skills,
            analysis_tier=analysis_tier,
        )
