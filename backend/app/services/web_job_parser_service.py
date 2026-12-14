import logging
import re
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import Runnable
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.stream_progress import emit_stream_status
from app.integrations.llm import is_llm_configured, model as default_llm_model
from app.integrations.search.base import RawWebJobHit
from app.integrations.search.tavily_job_provider import compute_web_external_id
from app.services.taxonomy_service import TaxonomyService

NOISE_CUTOFF_MARKERS = (
    "việc làm tương tự",
    "việc làm liên quan",
    "công việc tương tự",
    "công việc cùng công ty",
    "các vị trí khác",
    "similar jobs",
    "related jobs",
    "more jobs from",
    "people also viewed",
)

_TITLE_BOARD_SUFFIX_RE = re.compile(
    r"\s*(?:\||–|-)\s*(?:itviec|topdev|topcv|vietnamworks|glints|linkedin|careerlink|careerviet).*$",
    re.IGNORECASE,
)


class ExtractedWebJobItem(BaseModel):
    source_url: str = Field(..., description="URL gốc của bài tuyển dụng tương ứng")
    is_valid_jd: bool = Field(
        ...,
        description="True chỉ khi đây là trang chi tiết của MỘT vị trí tuyển dụng cụ thể; False nếu là trang danh sách tổng hợp, blog hoặc tin tức",
    )
    title: str = Field("", description="Tên chức danh công việc chính xác, không kèm tên sàn")
    company: str = Field("Nhà tuyển dụng", description="Tên công ty tuyển dụng")
    location: Optional[str] = Field(None, description="Thành phố / khu vực làm việc")
    employment_type: Optional[str] = Field("Full-time", description="Full-time, Part-time, Internship hoặc Contract")
    is_remote: bool = Field(False, description="True nếu làm việc từ xa (Remote / WFH hoàn toàn)")
    salary_min: Optional[int] = Field(None, description="Mức lương tối thiểu theo tháng (VND nguyên số vd 25000000, hoặc USD vd 1500); None nếu thỏa thuận")
    salary_max: Optional[int] = Field(None, description="Mức lương tối đa theo tháng (VND hoặc USD); None nếu không nêu rõ")
    salary_currency: Optional[str] = Field(None, description="'VND' hoặc 'USD' nếu có thông tin lương; None nếu thỏa thuận")
    required_skills: List[str] = Field(default_factory=list, description="Kỹ năng bắt buộc được nêu rõ trong JD")
    preferred_skills: List[str] = Field(default_factory=list, description="Kỹ năng ưu tiên / điểm cộng được nêu rõ trong JD")
    experience_level: Optional[str] = Field(None, description="intern, fresher, junior, middle hoặc senior")
    min_years: Optional[int] = Field(None, description="Số năm kinh nghiệm tối thiểu (nếu có)")
    clean_description: str = Field("", description="Nội dung mô tả JD sạch đã bỏ rác điều hướng")


class BatchExtractedWebJobs(BaseModel):
    """Single batch LLM extraction response covering up to 5 candidate web job pages."""

    jobs: List[ExtractedWebJobItem] = Field(default_factory=list)


_US_STATE_CODES = (
    "AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|"
    "NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC"
)
_US_CITY_STATE_RE = re.compile(
    rf"\b([A-Z][A-Za-z.\-]+(?:[ \t]+[A-Z][A-Za-z.\-]+){{0,2}},[ \t]*(?:{_US_STATE_CODES}))\b"
)

logger = logging.getLogger(__name__)


def sanitize_raw_jd_content(raw_text: str, max_chars: int = 8000) -> str:
    """
    Strip HTML clutter, truncate trailing 'Similar Jobs / Việc làm tương tự' noise sections
    so skills from unrelated footer jobs do not bleed into the parsed JD, and cap at max_chars.
    """
    if not raw_text:
        return ""

    text = re.sub(r"<script[^>]*>.*?</script>", " ", str(raw_text), flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    lowered = text.lower()
    # Guard prefix (>= 80 chars) so header mentions aren't accidentally clipped
    search_start = min(80, max(0, len(lowered) // 4))
    earliest_cutoff: Optional[int] = None
    for marker in NOISE_CUTOFF_MARKERS:
        idx = lowered.find(marker, search_start)
        if idx != -1 and (earliest_cutoff is None or idx < earliest_cutoff):
            earliest_cutoff = idx

    if earliest_cutoff is not None:
        text = text[:earliest_cutoff].strip()

    if len(text) > max_chars:
        text = text[:max_chars].rsplit(" ", 1)[0].strip()

    return text


def _split_title_and_company(raw_title: str) -> tuple[str, str]:
    cleaned = _TITLE_BOARD_SUFFIX_RE.sub("", str(raw_title or "")).strip()
    if not cleaned:
        return "Software Engineer", "Nhà tuyển dụng"

    for sep in (" - ", " tại ", " @ ", " | ", " – "):
        if sep in cleaned:
            left, right = cleaned.split(sep, 1)
            left = left.strip()
            right = right.strip()
            if left and right:
                return left[:255], right[:255]

    return cleaned[:255], "Nhà tuyển dụng"


def _infer_location(text: str) -> Optional[str]:
    lowered = text.lower()
    if any(k in lowered for k in ("hà nội", "ha noi", "hanoi")):
        return "Hanoi"
    if any(k in lowered for k in ("hồ chí minh", "ho chi minh", "tp.hcm", "hcm", "saigon", "sài gòn")):
        return "Ho Chi Minh City"
    if any(k in lowered for k in ("đà nẵng", "da nang", "danang")):
        return "Da Nang"
    us_match = _US_CITY_STATE_RE.search(text)
    if us_match:
        return us_match.group(1).strip()
    if "singapore" in lowered:
        return "Singapore"
    if re.search(r"\bunited states\b", lowered):
        return "United States"
    if re.search(r"\b(remote|work from home|wfh)\b", lowered) or "làm việc từ xa" in lowered:
        return "Remote"
    return None


def _infer_employment_type(text: str) -> str:
    lowered = text.lower()
    if any(k in lowered for k in ("intern", "thực tập")):
        return "Internship"
    if "part-time" in lowered or "bán thời gian" in lowered:
        return "Part-time"
    if "contract" in lowered or "freelance" in lowered:
        return "Contract"
    return "Full-time"


def _infer_experience_requirements(text: str) -> Dict[str, Any]:
    lowered = text.lower()
    level: Optional[str] = None
    for lvl in ("intern", "fresher", "junior", "middle", "senior", "lead"):
        if re.search(rf"\b{lvl}\b", lowered):
            level = lvl
            break

    years: Optional[int] = None
    m = re.search(r"(\d+)\s*\+?\s*(?:năm|years?|yrs?)\s*(?:kinh nghiệm|experience)?", lowered)
    if m:
        try:
            years = int(m.group(1))
        except ValueError:
            years = None

    req: Dict[str, Any] = {}
    if years is not None:
        req["min_years"] = years
    if level:
        req["level"] = level
    return req


def _infer_salary(text: str) -> tuple[Optional[int], Optional[int], Optional[str]]:
    """Deterministically extract monthly (salary_min, salary_max, salary_currency) from JD prose."""
    if not text:
        return None, None, None

    # 1. USD range: "$1,500 - $2,500", "1500 - 2500 USD"
    usd_range = re.search(
        r"(?:\$\s*(\d[\d,]*)\s*(?:-|–|to|đến)\s*\$?\s*(\d[\d,]*)|(\d[\d,]*)\s*(?:-|–|to|đến)\s*(\d[\d,]*)\s*usd\b)",
        text,
        flags=re.IGNORECASE,
    )
    if usd_range:
        raw_lo = usd_range.group(1) or usd_range.group(3)
        raw_hi = usd_range.group(2) or usd_range.group(4)
        lo, hi = int(raw_lo.replace(",", "")), int(raw_hi.replace(",", ""))
        if 100 <= lo <= 50_000 and lo <= hi <= 50_000:
            return lo, hi, "USD"

    # 2. USD single bound: "up to $3,000", "from $2,000", "$2,500 USD"
    usd_up = re.search(r"(?:up\s*to|tới|đến)\s*\$?\s*(\d[\d,]*)\s*(?:usd)?\b", text, flags=re.IGNORECASE)
    if usd_up and ("$" in usd_up.group(0) or "usd" in usd_up.group(0).lower()):
        hi = int(usd_up.group(1).replace(",", ""))
        if 100 <= hi <= 50_000:
            return None, hi, "USD"
    usd_from = re.search(r"(?:from|từ|>=)\s*\$?\s*(\d[\d,]*)\s*(?:usd)?\b", text, flags=re.IGNORECASE)
    if usd_from and ("$" in usd_from.group(0) or "usd" in usd_from.group(0).lower()):
        lo = int(usd_from.group(1).replace(",", ""))
        if 100 <= lo <= 50_000:
            return lo, None, "USD"

    # 3. VND millions range: "20 - 35 triệu", "20-35tr", "20 - 35M VND"
    vnd_m_range = re.search(
        r"\b(\d+(?:[.,]\d+)?)\s*(?:-|–|to|đến)\s*(\d+(?:[.,]\d+)?)\s*(?:triệu|tr\b|m\s*vnd\b)",
        text,
        flags=re.IGNORECASE,
    )
    if vnd_m_range:
        lo_m = float(vnd_m_range.group(1).replace(",", "."))
        hi_m = float(vnd_m_range.group(2).replace(",", "."))
        if 1 <= lo_m <= 500 and lo_m <= hi_m <= 500:
            return int(round(lo_m * 1_000_000)), int(round(hi_m * 1_000_000)), "VND"

    # 4. VND millions single bound: "từ 25 triệu", "lên tới 40 triệu"
    vnd_m_up = re.search(r"(?:up\s*to|lên\s*tới|tới|đến)\s*(\d+(?:[.,]\d+)?)\s*(?:triệu|tr\b)", text, flags=re.IGNORECASE)
    if vnd_m_up:
        hi_m = float(vnd_m_up.group(1).replace(",", "."))
        if 1 <= hi_m <= 500:
            return None, int(round(hi_m * 1_000_000)), "VND"
    vnd_m_from = re.search(r"(?:từ|from)\s*(\d+(?:[.,]\d+)?)\s*(?:triệu|tr\b)", text, flags=re.IGNORECASE)
    if vnd_m_from:
        lo_m = float(vnd_m_from.group(1).replace(",", "."))
        if 1 <= lo_m <= 500:
            return int(round(lo_m * 1_000_000)), None, "VND"

    return None, None, None


class WebJobExtractionService:
    """
    3-Step Hybrid Web JD Parser:
      1. Content Sanitizer (strip footer 'Similar Jobs' noise)
      2. Batch Structured LLM Extraction (single batch call with is_valid_jd gate)
      3. Deterministic Fallback & Open AI/IT Taxonomy Normalization (IMP-27)
    """

    @classmethod
    def _deterministic_parse_hit(
        cls,
        hit: RawWebJobHit,
        sanitized_text: str,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        title, company = _split_title_and_company(hit.title)
        combined = f"{hit.title}\n{sanitized_text}"
        lowered = combined.lower()

        is_remote = bool(
            re.search(r"\b(remote|work from home|wfh)\b", lowered) or "làm việc từ xa" in lowered
        )
        location = _infer_location(combined)
        employment_type = _infer_employment_type(combined)
        exp_req = _infer_experience_requirements(combined)
        salary_min, salary_max, salary_currency = _infer_salary(combined)

        scanned_input = re.sub(r"[,;:()\[\]{}•|!?\"']+", " ", combined)
        scanned_dtos = TaxonomyService.scan_text_for_skills(scanned_input, db=db)
        req_skills = [d.display_name for d in scanned_dtos[:8]]
        pref_skills = [d.display_name for d in scanned_dtos[8:13]]

        return {
            "source": hit.source_label,
            "external_id": compute_web_external_id(hit.canonical_url),
            "title": title,
            "company": company,
            "location": location,
            "employment_type": employment_type,
            "is_remote": is_remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "description": sanitized_text or hit.content or hit.title,
            "required_skills": req_skills,
            "preferred_skills": pref_skills,
            "experience_requirements": exp_req,
            "url": hit.canonical_url,
        }

    @classmethod
    def _invoke_batch_llm(
        cls,
        sanitized_hits: List[tuple[RawWebJobHit, str]],
        llm_provider: Any = None,
    ) -> Optional[BatchExtractedWebJobs]:
        active_llm = llm_provider if llm_provider is not None else (default_llm_model if is_llm_configured() else None)
        if active_llm is None or not hasattr(active_llm, "with_structured_output"):
            return None

        docs_payload = []
        for idx, (hit, clean_text) in enumerate(sanitized_hits, 1):
            docs_payload.append(
                f"--- DOCUMENT #{idx} ---\n"
                f"URL: {hit.canonical_url}\n"
                f"RAW_TITLE: {hit.title}\n"
                f"CONTENT:\n{clean_text}"
            )

        sys_prompt = (
            "Bạn là hệ thống trích xuất dữ liệu tuyển dụng chuẩn xác. "
            "Nhiệm vụ: Đọc các tài liệu sau và bóc tách từng tài liệu thành đối tượng ExtractedWebJobItem.\n"
            "Quy tắc bắt buộc:\n"
            "1. Gán is_valid_jd=True cho mọi bài mô tả chi tiết MỘT vị trí tuyển dụng cụ thể (kể cả JD quốc tế hoặc URL dataset/markdown); "
            "chỉ gán is_valid_jd=False nếu trang là danh sách tổng hợp nhiều vị trí ('Top 10...', '100 việc làm...') hoặc bài blog không phải tin tuyển dụng.\n"
            "2. Chỉ trích xuất kỹ năng thực sự xuất hiện trong nội dung tài liệu đó; tuyệt đối không tự bịa thêm.\n"
            "3. Giữ nguyên `source_url` khớp đúng URL đầu vào của mỗi tài liệu."
        )
        user_prompt = "\n\n".join(docs_payload)

        try:
            structured_llm = active_llm.with_structured_output(BatchExtractedWebJobs)
            if isinstance(structured_llm, Runnable):
                structured_llm = structured_llm.with_config(tags=["internal_structured"])
            return structured_llm.invoke([
                SystemMessage(content=sys_prompt),
                HumanMessage(content=user_prompt),
            ])
        except Exception:
            return None

    @classmethod
    def extract_batch(
        cls,
        db: Optional[Session],
        hits: List[RawWebJobHit],
        llm_provider: Any = None,
        max_items: int = 5,
        fallback_invalid_as_deterministic: bool = False,
    ) -> List[Dict[str, Any]]:
        """Sanitize, parse (LLM batch + deterministic fallback), and taxonomy-enrich candidate web hits."""
        if not hits:
            return []

        emit_stream_status("extracting_jobs", "Đang chuẩn hóa danh sách việc làm...")
        TaxonomyService.ensure_initialized(db)
        selected_hits = hits[:max_items]
        sanitized_pairs: List[tuple[RawWebJobHit, str]] = []
        for hit in selected_hits:
            raw_source = hit.raw_content if len(hit.raw_content) >= len(hit.content) else hit.content
            clean_text = sanitize_raw_jd_content(raw_source)
            sanitized_pairs.append((hit, clean_text))

        llm_batch = cls._invoke_batch_llm(sanitized_pairs, llm_provider=llm_provider)

        extracted_records: List[Dict[str, Any]] = []
        if llm_batch is not None and getattr(llm_batch, "jobs", None):
            hit_by_url = {hit.canonical_url: (hit, clean_text) for hit, clean_text in sanitized_pairs}
            matched_urls = set()

            for item in llm_batch.jobs:
                item_url = (item.source_url or "").strip()
                pair = hit_by_url.get(item_url)
                if pair is None:
                    # Match loosely by prefix if LLM normalized slightly
                    for k_url, k_pair in hit_by_url.items():
                        if k_url not in matched_urls and (k_url in item_url or item_url in k_url):
                            pair = k_pair
                            item_url = k_url
                            break
                if pair is None:
                    continue
                matched_urls.add(item_url)

                if not item.is_valid_jd:
                    if fallback_invalid_as_deterministic:
                        hit, clean_text = pair
                        logger.warning("LLM marked '%s' as invalid JD; falling back to deterministic parser.", item_url)
                        extracted_records.append(cls._deterministic_parse_hit(hit, clean_text, db=db))
                    continue

                hit, clean_text = pair
                fallback_title, fallback_company = _split_title_and_company(hit.title)
                exp_req: Dict[str, Any] = {}
                if item.min_years is not None:
                    exp_req["min_years"] = item.min_years
                if item.experience_level:
                    exp_req["level"] = item.experience_level

                s_min = item.salary_min
                s_max = item.salary_max
                s_curr = (item.salary_currency or "").strip().upper() or None
                if s_min is None and s_max is None:
                    s_min, s_max, s_curr = _infer_salary(clean_text)
                elif s_curr not in {"VND", "USD"}:
                    s_curr = "VND"

                extracted_records.append({
                    "source": hit.source_label,
                    "external_id": compute_web_external_id(hit.canonical_url),
                    "title": (item.title or fallback_title).strip()[:255],
                    "company": (item.company or fallback_company).strip()[:255],
                    "location": item.location or _infer_location(clean_text),
                    "employment_type": item.employment_type or _infer_employment_type(clean_text),
                    "is_remote": bool(item.is_remote),
                    "salary_min": s_min,
                    "salary_max": s_max,
                    "salary_currency": s_curr,
                    "description": (item.clean_description or clean_text or hit.content).strip(),
                    "required_skills": list(dict.fromkeys(s.strip() for s in item.required_skills if s and s.strip())),
                    "preferred_skills": list(dict.fromkeys(s.strip() for s in item.preferred_skills if s and s.strip())),
                    "experience_requirements": exp_req,
                    "url": hit.canonical_url,
                })

            if fallback_invalid_as_deterministic:
                for hit, clean_text in sanitized_pairs:
                    if hit.canonical_url not in matched_urls:
                        logger.warning("LLM omitted '%s' from batch; falling back to deterministic parser.", hit.canonical_url)
                        extracted_records.append(cls._deterministic_parse_hit(hit, clean_text, db=db))
        else:
            # Deterministic fallback for every candidate hit
            for hit, clean_text in sanitized_pairs:
                extracted_records.append(cls._deterministic_parse_hit(hit, clean_text, db=db))

        # Step 3: Enrich every valid web job with Open AI/IT Taxonomy fields (`role_id`, `canonical_skills`)
        for rec in extracted_records:
            role_id, canon_skills = TaxonomyService.compute_job_taxonomy_fields(
                db=db,
                title=rec["title"],
                required_skills=rec["required_skills"],
                preferred_skills=rec["preferred_skills"],
            )
            rec["role_id"] = role_id
            rec["canonical_skills"] = canon_skills

        return extracted_records
