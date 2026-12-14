"""
Build & freeze a clean, reproducible IT benchmark snapshot from Hugging Face
`cnamuangtoun/resume-job-description-fit`.

Usage:
  backend\\venv\\Scripts\\python.exe backend/tests/evals/build_hf_snapshot.py --mode deterministic
  backend\\venv\\Scripts\\python.exe backend/tests/evals/build_hf_snapshot.py --mode llm
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import random
import re
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(__file__).resolve().parent / "data"
DEFAULT_OUTPUT_PATH = DATA_DIR / "hf_it_benchmark_snapshot.json"
DATASET_NAME = "cnamuangtoun/resume-job-description-fit"

LABEL_TO_ORDINAL: Dict[str, int] = {
    "No Fit": 0,
    "Potential Fit": 1,
    "Good Fit": 2,
}

_NON_IT_HEAD_RE = re.compile(
    r"\b("
    r"accountant|accounting|tax|property|payroll|bookkeeper|auditor|"
    r"nurse|nursing|clinical|dental|medical|pharmacist|therapist|"
    r"attorney|counsel|legal|paralegal|"
    r"chef|kitchen|restaurant|warehouse|driver|mechanic|hvac|"
    r"electrical engineer|civil engineer|mechanical engineer|construction|"
    r"sales representative|recruiter|human resources|hr manager"
    r")\b",
    flags=re.IGNORECASE,
)

# Protected mixed-case tech terms that must NOT be split by camelCase regex
_PROTECTED_TECH_TERMS: Tuple[str, ...] = (
    "JavaScript",
    "TypeScript",
    "PostgreSQL",
    "PostGreSQL",
    "FastAPI",
    "PyTorch",
    "TensorFlow",
    "NodeJS",
    "ReactJS",
    "NextJS",
    "VueJS",
    "NestJS",
    "AngularJS",
    "ExpressJS",
    "GraphQL",
    "GitHub",
    "GitLab",
    "BitBucket",
    "DevOps",
    "MLOps",
    "LLMOps",
    "MongoDB",
    "DynamoDB",
    "CouchDB",
    "MariaDB",
    "MySQL",
    "NoSQL",
    "SQLite",
    "PySpark",
    "SparkSQL",
    "OpenAI",
    "LangChain",
    "LangGraph",
    "LangSmith",
    "HuggingFace",
    "PowerBI",
    "WebDriver",
    "TestNG",
    "MyBatis",
    "CloudWatch",
    "CloudFormation",
    "CloudRun",
    "BigQuery",
    "RedShift",
    "SpringBoot",
    "TailwindCSS",
    "RestAPI",
    "OpenShift",
    "CloudFlare",
    "DataDog",
    "AirFlow",
    "OpenCV",
    "NumPy",
    "SciPy",
    "ScikitLearn",
    "vLLM",
    "gRPC",
    "iOS",
    "macOS",
    "ASP.NET",
)

_TECH_PROTECT_MAP: Dict[str, str] = {
    term: f"__TECHTERM_{i}__" for i, term in enumerate(_PROTECTED_TECH_TERMS)
}
_TECH_RESTORE_MAP: Dict[str, str] = {v: k for k, v in _TECH_PROTECT_MAP.items()}

_PREF_SECTION_RE = re.compile(
    r"(?:preferred\s+(?:qualifications|skills|experience)|nice\s+to\s+have|bonus\s+(?:points|skills)|plus:)",
    flags=re.IGNORECASE,
)

_REMOTE_RE = re.compile(r"\b(?:remote|work\s+from\s+home|wfh|telecommute)\b", flags=re.IGNORECASE)
_LOC_LINE_RE = re.compile(
    r"(?:primary\s+location|location)\s*:\s*([^\n\r|;]+)",
    flags=re.IGNORECASE,
)
_US_CITY_STATE_RE = re.compile(
    r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?,\s*(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC))\b"
)
_SALARY_RANGE_USD_RE = re.compile(
    r"\$\s*(\d{2,3}(?:,\d{3})?|\d{2,3}\s*[kK])\s*(?:-|to|–)\s*\$?\s*(\d{2,3}(?:,\d{3})?|\d{2,3}\s*[kK])"
)
_MIN_YEARS_RE = re.compile(r"\b(\d{1,2})\s*\+?\s*(?:to\s+\d{1,2}\s+)?years?\b", flags=re.IGNORECASE)
_TITLE_LABEL_RE = re.compile(
    r"(?:^|\n|\|)\s*(?:job\s+title|position\s+title|role)\s*:\s*([^\n\r]+)",
    flags=re.IGNORECASE,
)
_COMPANY_LABEL_RE = re.compile(
    r"(?:^|\n|\|)\s*(?:company|organization|employer)\s*:\s*([^\n\r]+)",
    flags=re.IGNORECASE,
)
_ROLE_CANDIDATE_RE = re.compile(
    r"\b((?:(?:Senior|Sr\.?|Junior|Jr\.?|Lead|Staff|Principal|Mid-Level|Associate|Application)\s+){0,2}"
    r"(?:Software|Backend|Back-End|Frontend|Front-End|Fullstack|Full-Stack|"
    r"Data|Machine\s+Learning|AI|ML|DevOps|Cloud|QA|Test\s+Automation|Platform|Systems|C\+\+|Python|Java|Golang)\s+"
    r"(?:Engineer|Developer|Architect|Scientist|Analyst|Engineering\s+[IVX]+)(?:\s+(?:I|II|III|IV))?)\b",
)
_BOILERPLATE_TITLE_RE = re.compile(
    r"^(?:who\s+we\s+are|company\s+(?:overview|description)|job\s+description|"
    r"(?:primary\s+)?location|position\s+type|the\s+company|about\s+(?:us|the\s+company)|"
    r"were\s+|we\s+are\b|hands\b|duration\b)",
    flags=re.IGNORECASE,
)
_DATE_SPAN_RE = re.compile(
    r"((?:\d{1,2}/)?(?:19|20)\d{2}\s*(?:-|to|–)\s*(?:(?:\d{1,2}/)?(?:19|20)\d{2}|present|current))",
    flags=re.IGNORECASE,
)
_DEGREE_RE = re.compile(
    r"\b(Bachelor(?:'s)?|Master(?:'s)?|Ph\.?D\.?|B\.?S\.?|M\.?S\.?|B\.?Eng\.?|Associate(?:'s)?)\b[^\n\r.;]{0,90}",
    flags=re.IGNORECASE,
)


def clean_pdf_text(text: str) -> str:
    """Fix glued PDF-extracted tokens while preserving mixed-case tech terms."""
    if not text:
        return ""
    s = str(text)
    for term, token in _TECH_PROTECT_MAP.items():
        s = re.sub(rf"\b{re.escape(term)}\b", token, s)

    # Split lowercase->Uppercase joins (e.g., SummarySeeking -> Summary Seeking)
    s = re.sub(r"([a-z0-9\)])([A-Z][a-z])", r"\1 \2", s)
    # Split US state code or acronyms glued to TitleCase word (e.g., OHDuration -> OH Duration)
    s = re.sub(r"\b([A-Z]{2})([A-Z][a-z]{2,})", r"\1 \2", s)
    # Split colon/comma glued to text
    s = re.sub(r"(:)(\S)", r"\1 \2", s)
    s = re.sub(r"(,)([A-Za-z])", r"\1 \2", s)
    # Restore protected tech terms
    for token, term in _TECH_RESTORE_MAP.items():
        s = s.replace(token, term)
    # Normalize excessive horizontal whitespace while keeping newlines
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def _stable_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def _extract_jd_title(clean_text: str, skills: Sequence[str], fallback_idx: int) -> str:
    m = _TITLE_LABEL_RE.search(clean_text[:700])
    if m:
        candidate = re.split(
            r"\b(?:Location|Duration|Salary|Company|Description|Primary\s+Location|Exp)\b",
            m.group(1),
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0]
        candidate = candidate.strip(" |-:,.")
        if 4 <= len(candidate) <= 90 and not _BOILERPLATE_TITLE_RE.match(candidate):
            return candidate

    m_role = _ROLE_CANDIDATE_RE.search(clean_text[:1500])
    if m_role:
        title = re.sub(r"\s+", " ", m_role.group(1)).strip()
        if 6 <= len(title) <= 90 and not _BOILERPLATE_TITLE_RE.match(title):
            return title

    first_line = next((ln.strip() for ln in clean_text.splitlines() if ln.strip()), "")
    if 8 <= len(first_line) <= 80 and " " in first_line and not _BOILERPLATE_TITLE_RE.match(first_line):
        return first_line
    top_sk = ", ".join(list(skills)[:2]) or "Software"
    return f"Software Engineer ({top_sk}) #{fallback_idx}"


def _extract_jd_company(clean_text: str, fallback_idx: int) -> str:
    m = _COMPANY_LABEL_RE.search(clean_text[:450])
    if m:
        comp = re.split(r"\b(?:Location|Title|Position|Role)\b", m.group(1), maxsplit=1)[0].strip(" |-:,.")
        if 2 <= len(comp) <= 80:
            return comp

    patterns = (
        r"\bWe are ([A-Z][A-Za-z0-9&\.\- ]{1,40}?)(?:\.|,|!|\bis\b)",
        r"\b([A-Z][A-Za-z0-9&\.\- ]{1,40}?) is (?:currently )?(?:hiring|seeking|looking for|a leader|on a mission)",
        r"\bat ([A-Z][A-Za-z0-9&\.\- ]{1,35}?)(?:,|\.| we\b)",
    )
    for pat in patterns:
        match = re.search(pat, clean_text[:600])
        if match:
            cand = match.group(1).strip(" |-:,.")
            if 2 <= len(cand) <= 60 and cand.lower() not in {"the", "our", "this", "who we are", "what we"}:
                return cand
    return f"HF Tech Employer #{fallback_idx:02d}"


def _extract_jd_location_and_remote(clean_text: str) -> Tuple[str, bool]:
    is_remote = bool(_REMOTE_RE.search(clean_text[:1200]))
    m_loc = _LOC_LINE_RE.search(clean_text[:600])
    if m_loc:
        loc = re.split(
            r"\b(?:Duration|Exp|Experience|Key Skills|Relocation|Employment|Salary|Role|Title|Job\s+Summary|Position\s+Type)\b",
            m_loc.group(1),
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0].strip(" |-:,.")
        if loc:
            return loc[:100], is_remote or ("remote" in loc.lower())
    m_us = _US_CITY_STATE_RE.search(clean_text[:1000])
    if m_us:
        return m_us.group(1), is_remote
    return ("Remote" if is_remote else "United States"), is_remote


def _parse_usd_token(raw_tok: str) -> Optional[int]:
    tok = raw_tok.strip().lower().replace(",", "")
    if tok.endswith("k"):
        val = int(float(tok[:-1]) * 1000)
    else:
        val = int(float(tok))
    # Convert annual US compensation (> 20k) to monthly USD estimate for consistency, or keep monthly
    if val >= 20000:
        return int(round(val / 12))
    return val


def _extract_jd_salary(clean_text: str) -> Tuple[Optional[int], Optional[int], Optional[str]]:
    m = _SALARY_RANGE_USD_RE.search(clean_text)
    if not m:
        return None, None, None
    s_min = _parse_usd_token(m.group(1))
    s_max = _parse_usd_token(m.group(2))
    if s_min is not None and s_max is not None and s_min > s_max:
        s_min, s_max = s_max, s_min
    return s_min, s_max, "USD"


def _deterministic_parse_job(
    raw_jd: str,
    split_origin: str,
    external_id: str,
    job_uuid: str,
    idx: int,
    extract_skills_fn: Any,
) -> Dict[str, Any]:
    clean_text = clean_pdf_text(raw_jd)
    all_skills = list(dict.fromkeys(extract_skills_fn(clean_text)))

    pref_split = _PREF_SECTION_RE.search(clean_text)
    required_skills: List[str] = []
    preferred_skills: List[str] = []
    if pref_split:
        req_text = clean_text[: pref_split.start()]
        pref_text = clean_text[pref_split.start() :]
        required_skills = list(dict.fromkeys(extract_skills_fn(req_text)))
        req_lower = {s.lower() for s in required_skills}
        preferred_skills = [
            s for s in dict.fromkeys(extract_skills_fn(pref_text)) if s.lower() not in req_lower
        ]

    # Ensure required_skills is never empty (>= 2 skills) so AnalysisService avoids empty-req fallback
    if len(required_skills) < 2:
        split_at = max(2, (len(all_skills) * 2 + 2) // 3)
        required_skills = all_skills[:split_at]
        req_lower = {s.lower() for s in required_skills}
        preferred_skills = [s for s in all_skills[split_at:] if s.lower() not in req_lower]

    title = _extract_jd_title(clean_text, required_skills, idx)
    company = _extract_jd_company(clean_text, idx)
    location, is_remote = _extract_jd_location_and_remote(clean_text)
    s_min, s_max, s_curr = _extract_jd_salary(clean_text)

    years_matches = [int(y) for y in _MIN_YEARS_RE.findall(clean_text[:1500]) if int(y) <= 20]
    min_years = min(years_matches) if years_matches else 2
    title_l = title.lower()
    if any(k in title_l for k in ("senior", "lead", "staff", "principal", "architect")) or min_years >= 5:
        level = "senior"
    elif any(k in title_l for k in ("intern", "entry")):
        level = "intern"
    elif min_years <= 2 and "junior" in title_l:
        level = "junior"
    else:
        level = "mid"

    return {
        "id": job_uuid,
        "external_id": external_id,
        "source": f"hf_cnamuangtoun_{split_origin}",
        "split_origin": split_origin,
        "title": title[:255],
        "company": company[:255],
        "location": location,
        "employment_type": "Internship" if level == "intern" else "Full-time",
        "is_remote": is_remote,
        "salary_min": s_min,
        "salary_max": s_max,
        "salary_currency": s_curr,
        "required_skills": required_skills,
        "preferred_skills": preferred_skills,
        "experience_requirements": {"min_years": min_years, "level": level},
        "description": clean_text,
        "raw_text": raw_jd,
        "clean_text": clean_text,
        "url": f"https://huggingface.co/datasets/{DATASET_NAME}#job-{external_id}",
    }


def _deterministic_parse_resume(
    raw_resume: str,
    persona_id: str,
    user_uuid: str,
    idx: int,
    extract_skills_fn: Any,
    db: Any,
) -> Dict[str, Any]:
    from app.services.taxonomy_service import TaxonomyService

    clean_text = clean_pdf_text(raw_resume)
    extracted_skills = list(dict.fromkeys(extract_skills_fn(clean_text)))

    years_found = [int(y) for y in _MIN_YEARS_RE.findall(clean_text[:1200]) if int(y) <= 25]
    default_years = max(years_found) if years_found else 2
    default_level = "senior" if default_years >= 4 else ("junior" if default_years <= 1 else "intermediate")

    raw_skill_items = [
        {"name": s, "category": "technical", "level": default_level, "years": default_years}
        for s in extracted_skills
    ]
    normalized_skills = (
        TaxonomyService.normalize_skill_items(db, raw_skill_items, allow_ai_learning=False)
        if raw_skill_items
        else []
    )

    role_matches = [re.sub(r"\s+", " ", m).strip() for m in _ROLE_CANDIDATE_RE.findall(clean_text[:1500])]
    target_roles = list(dict.fromkeys(role_matches))[:3] or ["Software Engineer"]

    # Extract grounded experiences from date spans in resume text
    experiences: List[Dict[str, Any]] = []
    lines = [ln.strip() for ln in clean_text.splitlines() if ln.strip()]
    for line_idx, line in enumerate(lines):
        m_date = _DATE_SPAN_RE.search(line)
        if not m_date:
            continue
        span_text = m_date.group(1)
        parts = re.split(r"\s*(?:-|to|–)\s*", span_text, maxsplit=1)
        start_d = parts[0].strip() if parts else span_text
        end_d = parts[1].strip() if len(parts) > 1 else "Present"
        context_block = " ".join(lines[max(0, line_idx - 1) : min(len(lines), line_idx + 3)])
        role_m = _ROLE_CANDIDATE_RE.search(context_block)
        role_title = re.sub(r"\s+", " ", role_m.group(1)).strip() if role_m else target_roles[0]
        # Clean non-date part on same line as company/role context
        remainder = line.replace(span_text, "").strip(" |,-–")
        company_name = (remainder[:70] if len(remainder) >= 3 else f"Previous Employer #{len(experiences) + 1}")
        exp_skills = list(dict.fromkeys(extract_skills_fn(context_block))) or extracted_skills[:5]
        experiences.append(
            {
                "company": company_name,
                "role": role_title,
                "position": role_title,
                "start_date": start_d,
                "end_date": end_d,
                "description": context_block[:300],
                "technologies": exp_skills,
            }
        )
        if len(experiences) >= 3:
            break

    if not experiences:
        # Grounded fallback using opening snippet directly from raw resume
        first_chunk = " ".join(clean_text.split()[:35])
        experiences.append(
            {
                "company": f"Candidate Experience ({persona_id})",
                "role": target_roles[0],
                "position": target_roles[0],
                "start_date": "2022",
                "end_date": "Present",
                "description": first_chunk,
                "technologies": extracted_skills[:6],
            }
        )

    educations: List[Dict[str, Any]] = []
    for deg_m in _DEGREE_RE.finditer(clean_text):
        snippet = re.sub(r"\s+", " ", deg_m.group(0)).strip()
        educations.append({"school": snippet[:100], "degree": deg_m.group(1), "field_of_study": None})
        if len(educations) >= 2:
            break

    summary_lines = [ln for ln in lines[:4] if len(ln) >= 20]
    summary = " ".join(summary_lines)[:400] if summary_lines else clean_text[:300]

    return {
        "persona_id": persona_id,
        "resume_hash": _stable_hash(raw_resume),
        "user": {
            "id": user_uuid,
            "email": f"{persona_id.lower()}@jobagent.test",
            "full_name": f"HF Candidate {idx:02d}",
            "password": "EvalPassword123!",
        },
        "is_guest": False,
        "raw_text": raw_resume,
        "clean_text": clean_text,
        "extracted_skills_in_raw": extracted_skills,
        "profile": {
            "summary": summary,
            "target_roles": target_roles,
            "skills": normalized_skills,
            "experiences": experiences,
            "projects": [],
            "educations": educations,
            "certifications": [],
            "languages": [{"language": "English", "proficiency": "Professional"}],
        },
        "saved_job_external_ids": [],
    }


def _select_hf_data(seed: int = 42) -> Dict[str, Any]:
    from datasets import load_dataset
    from app.services.ats_cv_engine import extract_skills_from_text

    ds = load_dataset(DATASET_NAME)
    rng = random.Random(seed)

    def _filter_it_jds(split) -> Dict[str, List[str]]:
        unique_jds = sorted(set(split["job_description_text"]), key=lambda s: (_stable_hash(s), len(s)))
        out: Dict[str, List[str]] = {}
        for jd in unique_jds:
            head = clean_pdf_text(jd or "")[:350]
            if _NON_IT_HEAD_RE.search(head):
                continue
            sk = extract_skills_from_text(clean_pdf_text(jd or ""))
            if len(sk) >= 3:
                out[jd] = sk
        return out

    test_split = ds["test"]
    train_split = ds["train"]

    test_it_jds = _filter_it_jds(test_split)
    train_it_jds = {k: v for k, v in _filter_it_jds(train_split).items() if k not in test_it_jds}

    # Build deterministic test JD ordering (all 15 IT JDs from test)
    selected_test_jds = sorted(test_it_jds.keys(), key=lambda s: _stable_hash(s))
    test_jd_to_rows: Dict[str, List[Dict[str, Any]]] = {jd: [] for jd in selected_test_jds}
    resume_to_test_rows: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}

    for row in test_split:
        jd = row["job_description_text"]
        if jd not in test_jd_to_rows:
            continue
        res = row["resume_text"]
        lbl = row["label"]
        test_jd_to_rows[jd].append(row)
        resume_to_test_rows.setdefault(res, {}).setdefault(lbl, []).append(row)

    # Select 20 IT-capable resumes in test that have all 3 distinct labels across the test IT JDs
    eligible_resumes = sorted(
        [
            res
            for res, lbl_map in resume_to_test_rows.items()
            if all(lbl in lbl_map and lbl_map[lbl] for lbl in ("Good Fit", "Potential Fit", "No Fit"))
            and len(extract_skills_from_text(clean_pdf_text(res))) >= 2
        ],
        key=lambda s: _stable_hash(s),
    )
    if len(eligible_resumes) < 20:
        raise RuntimeError(f"Expected >= 20 multi-label IT resumes in test split, found {len(eligible_resumes)}.")

    rng.shuffle(eligible_resumes)
    selected_resumes = eligible_resumes[:20]

    # Select 15 additional non-overlapping IT JDs from train for richer Chatbot search/pagination
    train_jd_pool = sorted(train_it_jds.keys(), key=lambda s: _stable_hash(s))
    rng.shuffle(train_jd_pool)
    selected_train_jds = train_jd_pool[:15]

    # Collect 30 balanced calibration pairs (10 Good, 10 Potential, 10 No Fit) from train IT rows
    selected_resume_set = set(selected_resumes)
    cal_buckets: Dict[str, List[Dict[str, Any]]] = {"Good Fit": [], "Potential Fit": [], "No Fit": []}
    train_it_rows = [
        r for r in train_split if r["job_description_text"] in train_it_jds and r["resume_text"] not in selected_resume_set
    ]
    train_it_rows.sort(key=lambda r: _stable_hash(r["resume_text"] + "|" + r["job_description_text"]))
    rng.shuffle(train_it_rows)
    seen_cal_keys: Set[Tuple[str, str]] = set()
    for r in train_it_rows:
        lbl = r["label"]
        if lbl not in cal_buckets or len(cal_buckets[lbl]) >= 10:
            continue
        key = (_stable_hash(r["resume_text"]), _stable_hash(r["job_description_text"]))
        if key in seen_cal_keys:
            continue
        seen_cal_keys.add(key)
        cal_buckets[lbl].append(r)

    return {
        "rng": rng,
        "test_jds": selected_test_jds,
        "train_jds": selected_train_jds,
        "selected_resumes": selected_resumes,
        "resume_to_test_rows": resume_to_test_rows,
        "cal_buckets": cal_buckets,
    }


def _enrich_hierarchical_flags(
    db: Any,
    test_pairs: List[Dict[str, Any]],
    resumes_by_id: Dict[str, Dict[str, Any]],
    jobs_by_ext: Dict[str, Dict[str, Any]],
) -> None:
    from app.services.taxonomy_service import TaxonomyService

    TaxonomyService.ensure_initialized(db)
    for pair in test_pairs:
        res_obj = resumes_by_id[pair["persona_id"]]
        job_obj = jobs_by_ext[pair["job_external_id"]]
        user_dtos = TaxonomyService.build_user_skill_dtos(res_obj["profile"]["skills"], db=db)

        umbrella_hits: List[Dict[str, str]] = []
        sibling_hits: List[Dict[str, str]] = []
        exact_hits: List[str] = []

        for req in list(job_obj["required_skills"]) + list(job_obj["preferred_skills"]):
            m_res = TaxonomyService.match_skill_hierarchical(req, user_dtos, db=db)
            if m_res.match_tier == "exact":
                exact_hits.append(req)
            elif m_res.match_tier == "umbrella":
                umbrella_hits.append({"jd_skill": req, "user_skill": m_res.matched_user_skill or ""})
            elif m_res.match_tier == "sibling":
                sibling_hits.append({"jd_skill": req, "user_skill": m_res.matched_user_skill or ""})

        pair["exact_hits"] = exact_hits
        pair["umbrella_hits"] = umbrella_hits
        pair["sibling_hits"] = sibling_hits
        pair["has_hierarchical_pair"] = bool(umbrella_hits or sibling_hits)


def _build_cv_tailoring_cases(
    resumes: List[Dict[str, Any]],
    test_pairs: List[Dict[str, Any]],
    jobs_by_ext: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    from app.services.ats_cv_engine import extract_skills_from_text

    resumes_by_id = {r["persona_id"]: r for r in resumes}
    # Index Good Fit / Potential Fit target jobs per persona
    target_by_persona: Dict[str, Dict[str, Any]] = {}
    for p in test_pairs:
        if p["label"] in ("Good Fit", "Potential Fit") and p["persona_id"] not in target_by_persona:
            target_by_persona[p["persona_id"]] = p

    def _allowed_anchors(res_obj: Dict[str, Any]) -> List[str]:
        anchors: List[str] = []
        for exp in res_obj["profile"].get("experiences") or []:
            if exp.get("company"):
                anchors.append(str(exp["company"]))
        for edu in res_obj["profile"].get("educations") or []:
            if edu.get("school"):
                anchors.append(str(edu["school"]))
        return list(dict.fromkeys(anchors))

    cases: List[Dict[str, Any]] = []
    # 5 profile-only cases
    for i in range(5):
        res = resumes[i]
        raw_l = res["raw_text"].lower()
        p_skills = [s["name"] for s in res["profile"]["skills"]]
        probe_forbidden = [c for c in ("Rust", "Erlang", "Solidity", "COBOL", "Haskell") if c.lower() not in raw_l]
        cases.append(
            {
                "id": f"HF-CVT-{len(cases)+1:02d}",
                "persona_id": res["persona_id"],
                "mode": "slash_cv_profile_only",
                "target_job_external_id": None,
                "target_job_id": None,
                "language": "en",
                "natural_language_input": None,
                "expected_profile_independence": True,
                "profile_skills": p_skills,
                "expected_nl_skills": [],
                "forbidden_skills_not_in_profile": probe_forbidden[:4],
                "allowed_anchors": _allowed_anchors(res),
                "forbidden_anchors": ["Stanford University", "FakeCorp Global"],
            }
        )

    # 5 profile + natural language with affirmative & negation
    nl_candidates = [
        ("Prometheus", "Rust", "I have 6 months of production monitoring experience with Prometheus, though I have never used Rust."),
        ("Grafana", "Solidity", "Recently built observability dashboards using Grafana, but I have no experience with Solidity."),
        ("GraphQL", "COBOL", "I have worked with GraphQL APIs in side projects, and haven't worked with COBOL."),
        ("Terraform", "Haskell", "Experienced with Terraform infrastructure modules, never used Haskell."),
        ("FastAPI", "Elixir", "Skilled in building microservices with FastAPI, without any Elixir experience."),
    ]
    for i in range(5):
        res = resumes[5 + i]
        raw_l = res["raw_text"].lower()
        p_skills = [s["name"] for s in res["profile"]["skills"]]
        aff_sk, neg_sk, nl_prompt = nl_candidates[i]
        forbidden = [c for c in (neg_sk, "Erlang", "Zig") if c.lower() not in raw_l]
        cases.append(
            {
                "id": f"HF-CVT-{len(cases)+1:02d}",
                "persona_id": res["persona_id"],
                "mode": "slash_cv_with_nl",
                "target_job_external_id": None,
                "target_job_id": None,
                "language": "en",
                "natural_language_input": nl_prompt,
                "expected_profile_independence": True,
                "profile_skills": p_skills,
                "expected_nl_skills": [aff_sk],
                "forbidden_skills_not_in_profile": forbidden,
                "allowed_anchors": _allowed_anchors(res),
                "forbidden_anchors": ["Stanford University", "FakeCorp Global"],
            }
        )

    # 5 tailored_to_job cases paired against real HF Good/Potential Fit test JDs
    tailored_count = 0
    for i in range(10, 20):
        if tailored_count >= 5:
            break
        res = resumes[i]
        pair = target_by_persona.get(res["persona_id"])
        if not pair:
            continue
        job_obj = jobs_by_ext[pair["job_external_id"]]
        raw_l = res["raw_text"].lower()
        p_skills = [s["name"] for s in res["profile"]["skills"]]
        p_lower = {s.lower() for s in p_skills}
        raw_sk = {s.lower() for s in extract_skills_from_text(clean_pdf_text(res["raw_text"]))}
        jd_skills = list(dict.fromkeys(list(job_obj["required_skills"]) + list(job_obj["preferred_skills"])))
        jd_only = [
            s for s in jd_skills if s.lower() not in p_lower and s.lower() not in raw_sk and s.lower() not in raw_l
        ]
        if not jd_only:
            jd_only = [c for c in ("Rust", "Solidity", "COBOL") if c.lower() not in raw_l]
        cases.append(
            {
                "id": f"HF-CVT-{len(cases)+1:02d}",
                "persona_id": res["persona_id"],
                "mode": "tailored_to_job",
                "target_job_external_id": job_obj["external_id"],
                "target_job_id": job_obj["id"],
                "language": "en",
                "natural_language_input": None,
                "expected_profile_independence": False,
                "profile_skills": p_skills,
                "expected_nl_skills": [],
                "forbidden_skills_not_in_profile": jd_only,
                "allowed_anchors": _allowed_anchors(res),
                "forbidden_anchors": ["Stanford University", "FakeCorp Global"],
            }
        )
        tailored_count += 1

    return cases


def _apply_llm_job_enrichment(
    db: Any,
    det_job: Dict[str, Any],
    llm_model: Any,
    telemetry_counter: Optional[Any] = None,
) -> Dict[str, Any]:
    from app.integrations.search.base import RawWebJobHit
    from app.services.web_job_parser_service import WebJobExtractionService

    hit = RawWebJobHit(
        url=det_job["url"],
        canonical_url=det_job["url"],
        title=det_job["title"],
        content=det_job["clean_text"][:1200],
        raw_content=det_job["clean_text"],
        source_domain="huggingface.co",
        source_label=det_job["source"],
    )
    snap_before = telemetry_counter.snapshot() if telemetry_counter is not None else None
    t0 = time.perf_counter()
    parsed_list = WebJobExtractionService.extract_batch(
        db,
        [hit],
        llm_provider=llm_model,
        max_items=1,
        fallback_invalid_as_deterministic=True,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    tok_delta = (
        telemetry_counter.delta_since(snap_before)
        if telemetry_counter is not None and snap_before is not None
        else {"calls": 0, "errors": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    )

    updated_fields: Dict[str, Any] = {}
    if parsed_list:
        pj = parsed_list[0]
        updated_fields["title"] = pj.get("title") or det_job["title"]
        updated_fields["company"] = pj.get("company") or det_job["company"]
        updated_fields["location"] = pj.get("location") or det_job["location"]
        updated_fields["is_remote"] = bool(pj.get("is_remote", det_job["is_remote"]))
        updated_fields["employment_type"] = pj.get("employment_type") or det_job["employment_type"]
        updated_fields["salary_min"] = (
            pj.get("salary_min") if pj.get("salary_min") is not None else det_job["salary_min"]
        )
        updated_fields["salary_max"] = (
            pj.get("salary_max") if pj.get("salary_max") is not None else det_job["salary_max"]
        )
        updated_fields["salary_currency"] = pj.get("salary_currency") or det_job["salary_currency"]
        if len(pj.get("required_skills") or []) >= 2:
            updated_fields["required_skills"] = pj["required_skills"]
            updated_fields["preferred_skills"] = pj.get("preferred_skills") or []
        if pj.get("experience_requirements"):
            updated_fields["experience_requirements"] = pj["experience_requirements"]
        det_job.update(updated_fields)

    return {"job_fields": updated_fields, "latency_ms": latency_ms, "tokens": tok_delta}


def build_snapshot(
    mode: str = "deterministic",
    seed: int = 42,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    *,
    only_enrich_test_jobs: bool = False,
    include_train_calibration: bool = True,
    llm_provider: Any = None,
    existing_db: Any = None,
    base_snapshot_path: Optional[Path] = None,
    smoke_limit_jobs: Optional[int] = None,
    smoke_limit_resumes: Optional[int] = None,
    checkpoint_path: Optional[Path] = None,
    resume: bool = False,
    delay_ms: int = 0,
    telemetry_counter: Optional[Any] = None,
    cv_records_out: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    owns_db = existing_db is None
    if owns_db:
        tmp_dir = Path(tempfile.mkdtemp(prefix="hf_snap_"))
        os.environ["TESTING"] = "1" if mode == "deterministic" else "0"
        os.environ["DATABASE_URL"] = f"sqlite:///{(tmp_dir / 'snap.db').as_posix()}"
        os.environ["STORAGE_DIR"] = str(tmp_dir / "storage")
        os.environ["AGENT_MEMORY_DB_PATH"] = str(tmp_dir / "mem.sqlite")

        from app.core.database import Base, SessionLocal, engine
        import app.models  # noqa: F401

        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
    else:
        db = existing_db

    from app.services.ats_cv_engine import extract_skills_from_text
    from app.services.taxonomy_service import TaxonomyService

    TaxonomyService.ensure_initialized(db)

    append_jsonl_record = None
    completed_ckpt: Dict[str, Dict[str, Any]] = {}
    if checkpoint_path is not None:
        from tests.evals.benchmark_common import append_jsonl_record as _append_fn, load_completed_records

        append_jsonl_record = _append_fn
        if resume:
            completed_ckpt = load_completed_records(checkpoint_path, key_field="record_id")

    is_fallback_extracted_profile = None
    verify_cv_extraction_on_hf = None
    if mode == "llm" and (cv_records_out is not None or checkpoint_path is not None):
        from tests.evals.benchmark_common import is_fallback_extracted_profile as _fallback_fn
        from tests.evals.verifiers import verify_cv_extraction_on_hf as _verify_cv_fn

        is_fallback_extracted_profile = _fallback_fn
        verify_cv_extraction_on_hf = _verify_cv_fn

    try:
        base_data: Optional[Dict[str, Any]] = None
        selection: Optional[Dict[str, Any]] = None
        if base_snapshot_path is not None:
            with open(base_snapshot_path, "r", encoding="utf-8") as f:
                base_data = json.load(f)
        else:
            selection = _select_hf_data(seed=seed)

        jobs: List[Dict[str, Any]] = []
        jobs_by_raw: Dict[str, Dict[str, Any]] = {}
        jobs_by_ext: Dict[str, Dict[str, Any]] = {}

        if mode == "llm":
            from app.integrations.llm import get_llm_model
            from app.services.profile_extraction_service import ProfileExtractionService

            llm_model = llm_provider if llm_provider is not None else get_llm_model()
            prof_extractor = ProfileExtractionService(llm_provider=llm_model)
        else:
            llm_model = None
            prof_extractor = None

        if base_data is not None:
            raw_job_items: List[Dict[str, Any]] = copy.deepcopy(base_data.get("jobs") or [])
        else:
            assert selection is not None
            all_selected_jds: List[Tuple[str, str]] = [
                ("test", jd) for jd in selection["test_jds"]
            ] + [("train", jd) for jd in selection["train_jds"]]
            raw_job_items = []
            test_counter = 0
            train_counter = 0
            for idx, (split_origin, raw_jd) in enumerate(all_selected_jds, start=1):
                if split_origin == "test":
                    test_counter += 1
                    ext_id = f"hf_test_{test_counter:02d}"
                else:
                    train_counter += 1
                    ext_id = f"hf_train_{train_counter:02d}"
                job_uuid = f"10000000-0000-4000-8000-{idx:012d}"
                raw_job_items.append(
                    _deterministic_parse_job(
                        raw_jd=raw_jd,
                        split_origin=split_origin,
                        external_id=ext_id,
                        job_uuid=job_uuid,
                        idx=idx,
                        extract_skills_fn=extract_skills_from_text,
                    )
                )

        enriched_jobs_count = 0
        for det_job in raw_job_items:
            ext_id = det_job["external_id"]
            should_enrich_job = (
                mode == "llm"
                and llm_model is not None
                and (not only_enrich_test_jobs or det_job.get("split_origin") == "test")
                and (smoke_limit_jobs is None or enriched_jobs_count < smoke_limit_jobs)
            )
            if should_enrich_job:
                enriched_jobs_count += 1
                rec_id = f"job:{ext_id}"
                if rec_id in completed_ckpt:
                    det_job.update(completed_ckpt[rec_id].get("job_fields") or {})
                else:
                    try:
                        enrich_info = _apply_llm_job_enrichment(
                            db=db,
                            det_job=det_job,
                            llm_model=llm_model,
                            telemetry_counter=telemetry_counter,
                        )
                        if checkpoint_path is not None and append_jsonl_record is not None:
                            append_jsonl_record(
                                checkpoint_path,
                                {
                                    "record_id": rec_id,
                                    "type": "job",
                                    "external_id": ext_id,
                                    "job_fields": enrich_info["job_fields"],
                                    "latency_ms": enrich_info["latency_ms"],
                                    "tokens": enrich_info["tokens"],
                                    "error": None,
                                },
                            )
                    except Exception as exc:
                        if checkpoint_path is not None and append_jsonl_record is not None:
                            append_jsonl_record(
                                checkpoint_path,
                                {
                                    "record_id": rec_id,
                                    "type": "job",
                                    "external_id": ext_id,
                                    "job_fields": {},
                                    "error": str(exc),
                                },
                            )
                    if delay_ms > 0:
                        time.sleep(delay_ms / 1000.0)

            jobs.append(det_job)
            jobs_by_raw[det_job["raw_text"]] = det_job
            jobs_by_ext[ext_id] = det_job

        resumes: List[Dict[str, Any]] = []
        resumes_by_id: Dict[str, Dict[str, Any]] = {}

        if base_data is not None:
            raw_resume_items: List[Dict[str, Any]] = copy.deepcopy(base_data.get("resumes") or [])
        else:
            assert selection is not None
            raw_resume_items = []
            for idx, raw_res in enumerate(selection["selected_resumes"], start=1):
                persona_id = f"HF_RES_{idx:02d}"
                user_uuid = f"20000000-0000-4000-8000-{idx:012d}"
                raw_resume_items.append(
                    _deterministic_parse_resume(
                        raw_resume=raw_res,
                        persona_id=persona_id,
                        user_uuid=user_uuid,
                        idx=idx,
                        extract_skills_fn=extract_skills_from_text,
                        db=db,
                    )
                )

        enriched_resumes_count = 0
        for det_res in raw_resume_items:
            persona_id = det_res["persona_id"]
            user_uuid = det_res["user"]["id"]
            should_enrich_resume = (
                mode == "llm"
                and prof_extractor is not None
                and (smoke_limit_resumes is None or enriched_resumes_count < smoke_limit_resumes)
            )
            if should_enrich_resume:
                enriched_resumes_count += 1
                rec_id = f"resume:{persona_id}"
                if rec_id in completed_ckpt:
                    cached = completed_ckpt[rec_id]
                    if cached.get("profile") and cached["profile"].get("skills"):
                        det_res["profile"] = cached["profile"]
                    if cv_records_out is not None:
                        cv_records_out.append(cached)
                else:
                    snap_before = telemetry_counter.snapshot() if telemetry_counter is not None else None
                    t0 = time.perf_counter()
                    run_err: Optional[str] = None
                    cv_rec: Optional[Dict[str, Any]] = None
                    try:
                        extracted_prof = prof_extractor.extract(
                            uuid.UUID(user_uuid),
                            det_res["clean_text"],
                            db=db,
                            allow_ai_learning=False,
                        )
                        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        tok_delta = (
                            telemetry_counter.delta_since(snap_before)
                            if telemetry_counter is not None and snap_before is not None
                            else {"calls": 1, "errors": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
                        )
                        if extracted_prof.skills:
                            det_res["profile"] = {
                                "summary": extracted_prof.summary or det_res["profile"]["summary"],
                                "target_roles": extracted_prof.target_roles or det_res["profile"]["target_roles"],
                                "skills": extracted_prof.skills,
                                "experiences": extracted_prof.experiences or det_res["profile"]["experiences"],
                                "projects": extracted_prof.projects or [],
                                "educations": extracted_prof.educations or det_res["profile"]["educations"],
                                "certifications": extracted_prof.certifications or [],
                                "languages": extracted_prof.languages or det_res["profile"]["languages"],
                            }

                        vr_details: Dict[str, Any] = {}
                        if verify_cv_extraction_on_hf is not None:
                            vr = verify_cv_extraction_on_hf(extracted_prof, det_res["raw_text"], db=db)
                            vr_details = dict(vr.details)
                        used_fallback = (
                            is_fallback_extracted_profile(
                                extracted_prof,
                                extractor=prof_extractor,
                                telemetry_errors=int(tok_delta.get("errors", 0)),
                            )
                            if is_fallback_extracted_profile is not None
                            else bool(getattr(prof_extractor, "last_used_fallback", False))
                        )
                        cv_rec = {
                            "record_id": rec_id,
                            "type": "resume",
                            "persona_id": persona_id,
                            "profile": det_res["profile"],
                            "latency_ms": latency_ms,
                            "tokens": tok_delta,
                            "used_fallback": used_fallback,
                            "last_error": getattr(prof_extractor, "last_error", None),
                            "schema_valid": bool(vr_details.get("schema_valid", True)),
                            "grounded_skill_coverage": float(vr_details.get("grounded_skill_coverage", 1.0)),
                            "non_hallucination_rate": float(vr_details.get("non_hallucination_rate", 1.0)),
                            "hallucinated_items": list(vr_details.get("hallucinated_items") or []),
                            "extracted_skills_count": int(vr_details.get("extracted_skills_count", 0)),
                            "expected_raw_skills_count": int(vr_details.get("expected_raw_skills_count", 0)),
                            "error": None,
                        }
                    except Exception as exc:
                        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        run_err = str(exc)
                        cv_rec = {
                            "record_id": rec_id,
                            "type": "resume",
                            "persona_id": persona_id,
                            "latency_ms": latency_ms,
                            "used_fallback": True,
                            "last_error": run_err,
                            "error": run_err,
                        }

                    if cv_rec is not None:
                        if cv_records_out is not None:
                            cv_records_out.append(cv_rec)
                        if checkpoint_path is not None and append_jsonl_record is not None:
                            append_jsonl_record(checkpoint_path, cv_rec)
                    if delay_ms > 0:
                        time.sleep(delay_ms / 1000.0)

            resumes.append(det_res)
            resumes_by_id[persona_id] = det_res

        if base_data is not None:
            test_pairs: List[Dict[str, Any]] = copy.deepcopy(base_data.get("test_pairs") or [])
        else:
            assert selection is not None
            test_pairs = []
            for res_obj in resumes:
                lbl_map = selection["resume_to_test_rows"][res_obj["raw_text"]]
                for lbl in ("Good Fit", "Potential Fit", "No Fit"):
                    candidates = sorted(
                        lbl_map[lbl],
                        key=lambda r: _stable_hash(r["job_description_text"]),
                    )
                    chosen = candidates[0]
                    job_obj = jobs_by_raw[chosen["job_description_text"]]
                    test_pairs.append(
                        {
                            "id": f"HF-PAIR-{len(test_pairs)+1:02d}",
                            "persona_id": res_obj["persona_id"],
                            "job_external_id": job_obj["external_id"],
                            "job_id": job_obj["id"],
                            "label": lbl,
                            "label_ordinal": LABEL_TO_ORDINAL[lbl],
                        }
                    )

            # Populate saved jobs for HF_RES_01 (2 saved jobs) and HF_RES_02 (1 saved job)
            res01_pairs = [p["job_external_id"] for p in test_pairs if p["persona_id"] == "HF_RES_01"]
            res02_pairs = [p["job_external_id"] for p in test_pairs if p["persona_id"] == "HF_RES_02"]
            resumes_by_id["HF_RES_01"]["saved_job_external_ids"] = res01_pairs[:2]
            resumes_by_id["HF_RES_02"]["saved_job_external_ids"] = res02_pairs[:1]

        _enrich_hierarchical_flags(db, test_pairs, resumes_by_id, jobs_by_ext)

        train_calibration_pairs: List[Dict[str, Any]] = []
        if include_train_calibration:
            if base_data is not None:
                train_calibration_pairs = copy.deepcopy(base_data.get("train_calibration_pairs") or [])
            else:
                assert selection is not None
                cal_idx = 0
                for lbl in ("Good Fit", "Potential Fit", "No Fit"):
                    for row in selection["cal_buckets"][lbl]:
                        cal_idx += 1
                        raw_res = row["resume_text"]
                        raw_jd = row["job_description_text"]
                        cal_res = _deterministic_parse_resume(
                            raw_resume=raw_res,
                            persona_id=f"HF_CAL_{cal_idx:02d}",
                            user_uuid=f"30000000-0000-4000-8000-{cal_idx:012d}",
                            idx=cal_idx,
                            extract_skills_fn=extract_skills_from_text,
                            db=db,
                        )
                        cal_job = _deterministic_parse_job(
                            raw_jd=raw_jd,
                            split_origin="train",
                            external_id=f"hf_cal_job_{cal_idx:02d}",
                            job_uuid=f"40000000-0000-4000-8000-{cal_idx:012d}",
                            idx=cal_idx,
                            extract_skills_fn=extract_skills_from_text,
                        )
                        train_calibration_pairs.append(
                            {
                                "id": f"HF-CAL-{cal_idx:02d}",
                                "label": lbl,
                                "label_ordinal": LABEL_TO_ORDINAL[lbl],
                                "raw_resume_text": raw_res,
                                "raw_jd_text": raw_jd,
                                "profile": cal_res["profile"],
                                "job": {
                                    "title": cal_job["title"],
                                    "company": cal_job["company"],
                                    "location": cal_job["location"],
                                    "required_skills": cal_job["required_skills"],
                                    "preferred_skills": cal_job["preferred_skills"],
                                },
                            }
                        )

        cv_tailoring_cases = _build_cv_tailoring_cases(resumes, test_pairs, jobs_by_ext)

        hierarchical_count = sum(1 for p in test_pairs if p["has_hierarchical_pair"])
        snapshot = {
            "metadata": {
                "dataset_source": DATASET_NAME,
                "extraction_mode": mode,
                "seed": seed,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "counts": {
                    "jobs_total": len(jobs),
                    "jobs_test": sum(1 for j in jobs if j["split_origin"] == "test"),
                    "jobs_train_extra": sum(1 for j in jobs if j["split_origin"] == "train"),
                    "resumes": len(resumes),
                    "test_pairs": len(test_pairs),
                    "test_pairs_hierarchical": hierarchical_count,
                    "train_calibration_pairs": len(train_calibration_pairs),
                    "cv_tailoring_cases": len(cv_tailoring_cases),
                },
            },
            "jobs": jobs,
            "resumes": resumes,
            "test_pairs": test_pairs,
            "train_calibration_pairs": train_calibration_pairs,
            "cv_tailoring_cases": cv_tailoring_cases,
        }

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=2)

        return snapshot
    finally:
        if owns_db:
            db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build HF IT benchmark snapshot for JobAgent Evals.")
    parser.add_argument(
        "--mode",
        choices=["deterministic", "llm"],
        default="deterministic",
        help="Extraction mode: 'deterministic' (0 tokens, CI-safe) or 'llm' (ProfileExtractionService + WebJobExtractionService).",
    )
    parser.add_argument("--seed", type=int, default=42, help="Deterministic random seed.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="Output JSON snapshot path.")
    parser.add_argument(
        "--only-test-jobs",
        action="store_true",
        help="When --mode llm is used, only enrich split_origin=='test' jobs and keep train_extra deterministic.",
    )
    parser.add_argument(
        "--skip-train-calibration",
        action="store_true",
        help="Skip building train_calibration_pairs to save time/size when generating IMP-33D LLM snapshot.",
    )
    parser.add_argument(
        "--base-snapshot",
        type=Path,
        default=None,
        help="Optional existing deterministic snapshot JSON to load base jobs/resumes/pairs without HF network fetch.",
    )
    args = parser.parse_args()

    snap = build_snapshot(
        mode=args.mode,
        seed=args.seed,
        output_path=args.output,
        only_enrich_test_jobs=args.only_test_jobs,
        include_train_calibration=not args.skip_train_calibration,
        base_snapshot_path=args.base_snapshot,
    )
    counts = snap["metadata"]["counts"]
    print(f"Snapshot written to {args.output} ({args.mode}): {json.dumps(counts)}")


if __name__ == "__main__":
    main()
