import hashlib
import os
import re
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx

from app.core.config import settings
from app.integrations.search.base import BaseWebJobSearchProvider, RawWebJobHit
from app.models.profile import CandidateProfile
from app.schemas.job import JobSearchRequest

DEFAULT_JOB_DOMAINS: List[str] = [
    "itviec.com",
    "topdev.vn",
    "topcv.vn",
    "vietnamworks.com",
    "glints.com",
    "linkedin.com",
    "careerlink.vn",
    "careerviet.vn",
]

DOMAIN_SOURCE_LABELS: Dict[str, str] = {
    "itviec.com": "ITViec (Web)",
    "topdev.vn": "TopDev (Web)",
    "topcv.vn": "TopCV (Web)",
    "vietnamworks.com": "VietnamWorks (Web)",
    "glints.com": "Glints (Web)",
    "linkedin.com": "LinkedIn (Web)",
    "careerlink.vn": "CareerLink (Web)",
    "careerviet.vn": "CareerViet (Web)",
}

_TRACKING_PARAM_PREFIXES = ("utm_", "fbclid", "gclid", "ref", "source", "trk", "mc_")

_EXCLUDED_PATH_FRAGMENTS = (
    "/tim-viec",
    "/viec-lam-tai-",
    "/search",
    "/tag/",
    "/blog/",
    "/cam-nang/",
    "/career-advice",
    "/articles/",
    "/companies/",
    "/company/",
)

_LISTING_TITLE_RE = re.compile(
    r"^\s*(tuyển dụng\s+\d+|top\s+\d+|\d+\+?\s*(việc làm|cơ hội việc làm|jobs)|tìm việc làm|danh sách việc làm)",
    re.IGNORECASE,
)


def canonicalize_job_url(url: str) -> str:
    """Normalize a job posting URL by stripping tracking query parameters, fragment, and trailing slash."""
    if not url or not str(url).strip():
        return ""
    parsed = urlparse(str(url).strip())
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]

    clean_params = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if not k.lower().startswith(_TRACKING_PARAM_PREFIXES)
    ]
    clean_query = urlencode(clean_params)
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((scheme, netloc, path, "", clean_query, ""))


def compute_web_external_id(canonical_url: str) -> str:
    """Compute a stable deduplication external_id for a canonical web JD URL."""
    digest = hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()[:16]
    return f"web_{digest}"


def _extract_source_domain_and_label(canonical_url: str) -> tuple[str, str]:
    netloc = urlparse(canonical_url).netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    for domain, label in DOMAIN_SOURCE_LABELS.items():
        if netloc == domain or netloc.endswith(f".{domain}"):
            return domain, label
    return netloc or "web", "Web (Tavily)"


def is_single_jd_url(url: str, title: str = "") -> bool:
    """
    Filter out listing/search/category/blog pages so only candidate single-JD URLs proceed to parsing.
    """
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return False

    path_lower = parsed.path.lower().rstrip("/")
    full_lower = f"{path_lower}?{parsed.query.lower()}" if parsed.query else path_lower

    if not path_lower or path_lower in {"", "/jobs", "/it-jobs", "/viec-lam", "/viec-lam-it"}:
        return False

    if "/jobs?" in full_lower:
        return False

    for bad_frag in _EXCLUDED_PATH_FRAGMENTS:
        if bad_frag in path_lower:
            return False

    # ITViec root skill category pages (e.g. /it-jobs/python without company/role slug & id)
    if "itviec.com" in parsed.netloc.lower() and path_lower.startswith("/it-jobs/"):
        slug = path_lower.split("/it-jobs/", 1)[1].strip("/")
        if "-" not in slug:
            return False

    if title and _LISTING_TITLE_RE.search(title.strip()):
        return False

    return True


class TavilyJobQueryBuilder:
    """Compile unified structured fields, natural query, and CandidateProfile into a focused Tavily query."""

    @staticmethod
    def build(request: JobSearchRequest, profile: Optional[CandidateProfile] = None) -> str:
        role_or_query = (request.target_role or request.query or "").strip()
        skills: List[str] = [str(s).strip() for s in (request.skills or []) if str(s).strip()]

        if request.use_candidate_profile and profile is not None:
            if not role_or_query and profile.target_roles:
                role_or_query = str(profile.target_roles[0]).strip()
            if not skills and profile.skills:
                for item in profile.skills:
                    name = item.get("name") if isinstance(item, dict) else str(item)
                    if name and str(name).strip():
                        skills.append(str(name).strip())

        # Keep top 3 skills to preserve search recall on Tavily
        top_skills: List[str] = []
        seen_lower = set()
        role_lower = role_or_query.lower()
        for sk in skills:
            kl = sk.lower()
            if kl not in seen_lower and kl not in role_lower:
                seen_lower.add(kl)
                top_skills.append(sk)
            if len(top_skills) >= 3:
                break

        parts: List[str] = ["tuyển dụng"]
        if role_or_query:
            parts.append(role_or_query)
        else:
            parts.append("IT software developer")

        parts.extend(top_skills)

        if request.experience_level and request.experience_level.strip():
            parts.append(request.experience_level.strip())
        if request.employment_type and request.employment_type.strip():
            parts.append(request.employment_type.strip())
        if request.location and request.location.strip():
            parts.append(request.location.strip())
        if request.remote is True and "remote" not in " ".join(parts).lower():
            parts.append("remote")

        return " ".join(p for p in parts if p).strip()


class TavilyJobProvider(BaseWebJobSearchProvider):
    """Web job discovery adapter backed by Tavily Search API with offline/test safety."""

    TAVILY_SEARCH_URL = "https://api.tavily.com/search"

    def __init__(
        self,
        api_key: Optional[str] = None,
        search_depth: Optional[str] = None,
        tavily_client: Any = None,
        http_client: Optional[httpx.Client] = None,
        include_domains: Optional[List[str]] = None,
    ):
        self._explicit_client_or_key = bool(api_key or tavily_client is not None or http_client is not None)
        self.api_key = api_key if api_key is not None else (os.getenv("TAVILY_API_KEY") or settings.TAVILY_API_KEY)
        self.search_depth = search_depth or os.getenv("TAVILY_SEARCH_DEPTH") or settings.TAVILY_SEARCH_DEPTH or "advanced"
        self._tavily_client = tavily_client
        self._http_client = http_client
        self.include_domains = include_domains if include_domains is not None else list(DEFAULT_JOB_DOMAINS)

    def is_configured(self) -> bool:
        """Respect TESTING=1 offline isolation unless an explicit client or key was injected."""
        if not self._explicit_client_or_key and os.getenv("TESTING") == "1":
            return False
        return bool(self.api_key or self._tavily_client is not None or self._http_client is not None)

    def _call_tavily_api(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        if self._tavily_client is not None:
            try:
                resp = self._tavily_client.search(
                    query=query,
                    search_depth=self.search_depth,
                    max_results=max_results,
                    include_domains=self.include_domains,
                    include_raw_content=True,
                )
                return list((resp or {}).get("results", []))
            except Exception:
                return []

        # Try official tavily-python SDK if installed and no custom httpx client injected
        if self._http_client is None and self.api_key:
            try:
                from tavily import TavilyClient  # type: ignore

                client = TavilyClient(api_key=self.api_key)
                resp = client.search(
                    query=query,
                    search_depth=self.search_depth,
                    max_results=max_results,
                    include_domains=self.include_domains,
                    include_raw_content=True,
                )
                return list((resp or {}).get("results", []))
            except ImportError:
                pass
            except Exception:
                return []

        payload = {
            "api_key": self.api_key,
            "query": query,
            "search_depth": self.search_depth,
            "max_results": max_results,
            "include_domains": self.include_domains,
            "include_raw_content": True,
        }
        try:
            if self._http_client is not None:
                resp = self._http_client.post(self.TAVILY_SEARCH_URL, json=payload, timeout=20.0)
                resp.raise_for_status()
                return list(resp.json().get("results", []))
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(self.TAVILY_SEARCH_URL, json=payload)
                resp.raise_for_status()
                return list(resp.json().get("results", []))
        except Exception:
            return []

    def search_raw_jobs(
        self,
        request: JobSearchRequest,
        profile: Optional[CandidateProfile] = None,
        max_results: int = 8,
    ) -> List[RawWebJobHit]:
        if not self.is_configured():
            return []

        query = TavilyJobQueryBuilder.build(request, profile=profile)
        raw_results = self._call_tavily_api(query, max_results=max_results)

        hits: List[RawWebJobHit] = []
        seen_urls = set()

        for row in raw_results:
            if not isinstance(row, dict):
                continue
            raw_url = str(row.get("url") or "").strip()
            title = str(row.get("title") or "").strip()
            if not is_single_jd_url(raw_url, title):
                continue

            canon_url = canonicalize_job_url(raw_url)
            if not canon_url or canon_url in seen_urls:
                continue
            seen_urls.add(canon_url)

            domain, source_label = _extract_source_domain_and_label(canon_url)
            hits.append(
                RawWebJobHit(
                    url=raw_url,
                    canonical_url=canon_url,
                    title=title,
                    content=str(row.get("content") or "").strip(),
                    raw_content=str(row.get("raw_content") or "").strip(),
                    source_domain=domain,
                    source_label=source_label,
                    score=float(row.get("score") or 0.0),
                )
            )

        return hits
