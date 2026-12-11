import uuid
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union
from sqlalchemy import func, String

from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, and_
from app.core.exceptions import NotFoundError
from app.core.config import settings
from app.core.stream_progress import emit_stream_status
from app.models.job import Job, JobStatus, compute_job_canonical_hash
from app.models.saved_job import SavedJob
from app.models.profile import CandidateProfile
from app.services.taxonomy_service import TaxonomyService, clean_lookup_key
from app.integrations.search.tavily_job_provider import TavilyJobProvider
from app.services.web_job_parser_service import WebJobExtractionService
from agent.memory import invalidate_long_term_memory_cache
from app.schemas.job import (
    JobSearchRequest,
    JobSearchResponse,
    JobItemResponse,
    JobDetailResponse,
    CompactJobItem,
    CompactJobSearchResponse,
)
from app.schemas.saved_job import SavedJobResponse, SavedJobListResponse, SaveJobActionResponse


class JobService:
    @staticmethod
    def _build_canonical_skills_clause(
        db: Session,
        canonical_skills: List[str],
        match_all: bool = False,
    ):
        """Build a Single-SQL JSON/JSONB predicate matching canonical skill names (`any` OR vs `all` AND)."""
        dialect_name = db.bind.dialect.name if db.bind else "sqlite"
        if dialect_name == "postgresql":
            from sqlalchemy.dialects.postgresql import array
            op_name = "?&" if match_all else "?|"
            return Job.canonical_skills.op(op_name)(array(canonical_skills))
        predicates = [
            func.cast(Job.canonical_skills, String).ilike(f'%"{c_skill}"%')
            for c_skill in canonical_skills
        ]
        return and_(*predicates) if match_all else or_(*predicates)

    @staticmethod
    def _score_job_relevance(
        job: Job,
        *,
        explicit_skills: List[str],
        inferred_skills: List[str],
        resolved_role_id: Optional[str],
        target_role: Optional[str],
        effective_remote: Optional[bool],
    ) -> int:
        """Compute deterministic relevance score so multi-skill and role matches rank ahead of single-skill hits."""
        job_canon = {str(s).strip().lower() for s in (job.canonical_skills or []) if s}
        explicit_set = {s.strip().lower() for s in explicit_skills if s}
        inferred_only = {s.strip().lower() for s in inferred_skills if s} - explicit_set

        score = 0
        score += 10 * sum(1 for s in explicit_set if s in job_canon)
        score += 4 * sum(1 for s in inferred_only if s in job_canon)
        if resolved_role_id and job.role_id == resolved_role_id:
            score += 15
        if target_role and target_role.strip().lower() in (job.title or "").lower():
            score += 8
        if effective_remote is True and job.is_remote:
            score += 5
        return score

    @staticmethod
    def _build_experience_level_clause(level_raw: str):
        """Normalize experience level queries to match JSON level strings, title keywords, and min_years."""
        lvl = level_raw.strip().lower()
        tier_map: Dict[str, tuple[tuple[str, ...], tuple[int, ...]]] = {
            "intern": (("intern", "thực tập"), (0,)),
            "internship": (("intern", "thực tập"), (0,)),
            "thực tập": (("intern", "thực tập"), (0,)),
            "fresher": (("fresher", "entry", "junior"), (0, 1)),
            "entry": (("fresher", "entry", "junior"), (0, 1)),
            "junior": (("junior", "entry", "fresher"), (1, 2)),
            "jr": (("junior", "entry", "fresher"), (1, 2)),
            "mid": (("mid", "middle", "intermediate"), (2, 3, 4)),
            "middle": (("mid", "middle", "intermediate"), (2, 3, 4)),
            "intermediate": (("mid", "middle", "intermediate"), (2, 3, 4)),
            "senior": (("senior", "lead", "staff", "principal"), (4, 5, 6, 7, 8)),
            "sr": (("senior", "lead", "staff", "principal"), (4, 5, 6, 7, 8)),
            "lead": (("lead", "principal", "staff", "architect", "senior"), (5, 6, 7, 8)),
            "principal": (("lead", "principal", "staff", "architect", "senior"), (5, 6, 7, 8)),
            "staff": (("lead", "principal", "staff", "architect", "senior"), (5, 6, 7, 8)),
        }
        keywords, years = tier_map.get(lvl, ((lvl,), ()))
        exp_text = func.cast(Job.experience_requirements, String)
        clauses = []
        for kw in keywords:
            clauses.append(exp_text.ilike(f"%{kw}%"))
            if len(kw) >= 3:
                clauses.append(Job.title.ilike(f"%{kw}%"))
        for y in years:
            clauses.append(exp_text.ilike(f'%"min_years": {y}%'))
            clauses.append(exp_text.ilike(f'%"min_years":{y}%'))
        return or_(*clauses)

    @classmethod
    def _apply_common_job_filters(
        cls,
        query: Any,
        request: JobSearchRequest,
        effective_location: Optional[str],
        effective_remote: Optional[bool],
    ) -> Any:
        """Apply location, experience_level, employment_type, remote, and salary filters to a Job query."""
        if effective_location:
            loc_term = f"%{effective_location}%"
            query = query.filter(Job.location.ilike(loc_term))

        if request.experience_level and request.experience_level.strip():
            query = query.filter(cls._build_experience_level_clause(request.experience_level))

        if request.employment_type:
            query = query.filter(Job.employment_type.ilike(f"%{request.employment_type.strip()}%"))

        if effective_remote is not None:
            query = query.filter(Job.is_remote == effective_remote)

        if request.min_salary is not None or request.max_salary is not None:
            effective_currency = (request.salary_currency or "VND").strip().upper()
            query = query.filter(
                func.upper(Job.salary_currency) == effective_currency,
                or_(Job.salary_min.is_not(None), Job.salary_max.is_not(None)),
            )
            if request.min_salary is not None:
                query = query.filter(
                    or_(
                        Job.salary_max >= request.min_salary,
                        and_(Job.salary_max.is_(None), Job.salary_min >= request.min_salary),
                    )
                )
            if request.max_salary is not None:
                query = query.filter(
                    or_(
                        Job.salary_min <= request.max_salary,
                        and_(Job.salary_min.is_(None), Job.salary_max <= request.max_salary),
                    )
                )
        elif request.salary_currency is not None:
            query = query.filter(
                func.upper(Job.salary_currency) == request.salary_currency.strip().upper(),
                or_(Job.salary_min.is_not(None), Job.salary_max.is_not(None)),
            )
        return query

    @classmethod
    def _backfill_jobs_taxonomy_if_needed(cls, db: Session) -> None:
        """Populate canonical_skills and role_id on any existing jobs missing taxonomy fields."""
        jobs_to_update = db.query(Job).all()
        updated = False
        for job in jobs_to_update:
            if not job.canonical_skills or job.role_id is None:
                role_id, canon_skills = TaxonomyService.compute_job_taxonomy_fields(
                    db=db,
                    title=job.title,
                    required_skills=job.required_skills,
                    preferred_skills=job.preferred_skills,
                )
                if not job.canonical_skills:
                    job.canonical_skills = canon_skills
                    updated = True
                if job.role_id is None and role_id is not None:
                    job.role_id = role_id
                    updated = True
        if updated:
            db.commit()

    @classmethod
    def _seed_initial_jobs_if_empty(cls, db: Session) -> None:
        """Seed initial sample jobs if the jobs table is empty and ensure taxonomy metadata."""
        TaxonomyService.ensure_initialized(db)
        if db.query(Job).count() > 0:
            return

        raw_samples = [
            dict(
                source="JSearch",
                external_id="ext_001",
                title="Junior Python/FastAPI Developer",
                company="SmartTech Vietnam",
                location="Hanoi",
                employment_type="Full-time",
                is_remote=False,
                salary_min=18_000_000,
                salary_max=25_000_000,
                salary_currency="VND",
                description="We are seeking a Junior Python Developer to work with FastAPI, PostgreSQL, and Docker. Opportunity to learn microservices architecture and develop production systems.",
                required_skills=["Python", "FastAPI", "PostgreSQL"],
                preferred_skills=["Docker", "Git", "Redis"],
                experience_requirements={"min_years": 1, "level": "junior"},
                url="https://example.com/jobs/junior-python-fastapi",
                published_at=datetime.now(timezone.utc),
            ),
            dict(
                source="JSearch",
                external_id="ext_002",
                title="Frontend Developer (React / Next.js)",
                company="Innovate Solutions",
                location="Ho Chi Minh City",
                employment_type="Full-time",
                is_remote=True,
                salary_min=1200,
                salary_max=1800,
                salary_currency="USD",
                description="Hiring Frontend Developer proficient in React, Next.js, and TailwindCSS. Fully remote position with flexible working hours.",
                required_skills=["React", "JavaScript", "TypeScript", "Next.js"],
                preferred_skills=["TailwindCSS", "Redux"],
                experience_requirements={"min_years": 1, "level": "junior"},
                url="https://example.com/jobs/frontend-react-remote",
                published_at=datetime.now(timezone.utc),
            ),
            dict(
                source="JSearch",
                external_id="ext_003",
                title="Machine Learning Engineer Intern",
                company="AI Labs Vietnam",
                location="Hanoi",
                employment_type="Internship",
                is_remote=False,
                salary_min=5_000_000,
                salary_max=8_000_000,
                salary_currency="VND",
                description="Internship program for AI/Machine Learning engineers. Participate in research and deployment of NLP and Computer Vision models using PyTorch and TensorFlow.",
                required_skills=["Python", "PyTorch", "Machine Learning"],
                preferred_skills=["Docker", "Linux"],
                experience_requirements={"min_years": 0, "level": "intern"},
                url="https://example.com/jobs/ml-intern-hanoi",
                published_at=datetime.now(timezone.utc),
            ),
            dict(
                source="JSearch",
                external_id="ext_004",
                title="Backend Node.js / Express Engineer",
                company="Fintech Asia",
                location="Da Nang",
                employment_type="Full-time",
                is_remote=False,
                salary_min=20_000_000,
                salary_max=30_000_000,
                salary_currency="VND",
                description="Develop digital payment systems using Node.js, Express, MongoDB, PostgreSQL, and Kubernetes.",
                required_skills=["Node.js", "Express", "PostgreSQL", "REST API"],
                preferred_skills=["Docker", "AWS", "Kubernetes"],
                experience_requirements={"min_years": 1, "level": "junior"},
                url="https://example.com/jobs/backend-nodejs-danang",
                published_at=datetime.now(timezone.utc),
            ),
        ]

        sample_jobs: List[Job] = []
        for s in raw_samples:
            role_id, canon_skills = TaxonomyService.compute_job_taxonomy_fields(
                db=db,
                title=s["title"],
                required_skills=s["required_skills"],
                preferred_skills=s["preferred_skills"],
            )
            c_hash = compute_job_canonical_hash(s.get("title"), s.get("company"), s.get("location"))
            sample_jobs.append(
                Job(**s, role_id=role_id, canonical_skills=canon_skills, canonical_hash=c_hash)
            )

        db.add_all(sample_jobs)
        db.commit()

    @classmethod
    def upsert_web_jobs(cls, db: Session, parsed_jobs: List[Dict[str, Any]]) -> List[Job]:
        """Idempotently insert or update parsed web jobs by external_id or canonical URL."""
        if not parsed_jobs:
            return []

        persisted: List[Job] = []
        seen_ext_ids = set()
        seen_urls = set()
        now = datetime.now(timezone.utc)

        for item in parsed_jobs:
            ext_id = str(item.get("external_id") or "").strip()
            url = str(item.get("url") or "").strip()
            url_key = url.lower() if url else ""
            if not ext_id or ext_id in seen_ext_ids or (url_key and url_key in seen_urls):
                continue
            seen_ext_ids.add(ext_id)
            if url_key:
                seen_urls.add(url_key)

            existing = (
                db.query(Job)
                .filter(or_(Job.external_id == ext_id, Job.url == url) if url else (Job.external_id == ext_id))
                .first()
            )
            if existing is not None:
                existing.retrieved_at = now
                if item.get("source"):
                    existing.source = item["source"]
                if item.get("title"):
                    existing.title = item["title"]
                if item.get("company") and existing.company == "Nhà tuyển dụng":
                    existing.company = item["company"]
                if item.get("location") and not existing.location:
                    existing.location = item["location"]
                if item.get("description") and len(item["description"]) > len(existing.description or ""):
                    existing.description = item["description"]
                if item.get("required_skills"):
                    existing.required_skills = item["required_skills"]
                if item.get("preferred_skills"):
                    existing.preferred_skills = item["preferred_skills"]
                if item.get("canonical_skills"):
                    existing.canonical_skills = item["canonical_skills"]
                if item.get("role_id") and not existing.role_id:
                    existing.role_id = item["role_id"]
                if item.get("salary_min") is not None and existing.salary_min is None:
                    existing.salary_min = item["salary_min"]
                if item.get("salary_max") is not None and existing.salary_max is None:
                    existing.salary_max = item["salary_max"]
                if item.get("salary_currency") and (existing.salary_min is not None or existing.salary_max is not None):
                    existing.salary_currency = item["salary_currency"]
                existing.canonical_hash = compute_job_canonical_hash(
                    existing.title, existing.company, existing.location
                )
                persisted.append(existing)
            else:
                title_val = item["title"]
                company_val = item.get("company") or "Nhà tuyển dụng"
                location_val = item.get("location")
                new_job = Job(
                    source=item.get("source") or "Web (Tavily)",
                    external_id=ext_id,
                    title=title_val,
                    company=company_val,
                    location=location_val,
                    employment_type=item.get("employment_type") or "Full-time",
                    is_remote=bool(item.get("is_remote", False)),
                    salary_min=item.get("salary_min"),
                    salary_max=item.get("salary_max"),
                    salary_currency=item.get("salary_currency"),
                    description=item.get("description"),
                    required_skills=item.get("required_skills") or [],
                    preferred_skills=item.get("preferred_skills") or [],
                    experience_requirements=item.get("experience_requirements") or {},
                    role_id=item.get("role_id"),
                    canonical_skills=item.get("canonical_skills") or [],
                    status=JobStatus.ACTIVE.value,
                    canonical_hash=compute_job_canonical_hash(title_val, company_val, location_val),
                    url=url or None,
                    published_at=now,
                    retrieved_at=now,
                )
                db.add(new_job)
                persisted.append(new_job)

        db.commit()
        for job_obj in persisted:
            db.refresh(job_obj)
        return persisted

    @classmethod
    def _format_search_response(
        cls,
        db: Session,
        user_id: uuid.UUID,
        jobs: List[Job],
        total_items: int,
        page: int,
        effective_page_size: int,
        compact: bool,
    ) -> Union[JobSearchResponse, CompactJobSearchResponse]:
        total_pages = math.ceil(total_items / effective_page_size) if total_items > 0 else 1

        if compact:
            compact_items = []
            for job in jobs:
                if job.description and len(job.description) > 150:
                    cut = job.description[:150].rsplit(" ", 1)[0].rstrip(" ,;:-")
                    snippet = (cut or job.description[:150]) + "..."
                else:
                    snippet = job.description
                compact_items.append(
                    CompactJobItem(
                        id=job.id,
                        title=job.title,
                        company=job.company,
                        location=job.location,
                        employment_type=job.employment_type,
                        is_remote=job.is_remote,
                        salary_range=job.salary_range,
                        required_skills=(job.required_skills or [])[:5],
                        description_snippet=snippet,
                    )
                )
            return CompactJobSearchResponse(
                items=compact_items,
                total_items=total_items,
                page=page,
                page_size=effective_page_size,
                total_pages=total_pages,
            )

        saved_job_ids = set(
            row[0]
            for row in db.query(SavedJob.job_id)
            .filter(SavedJob.user_id == user_id, SavedJob.job_id.in_([j.id for j in jobs]))
            .all()
        )
        items = []
        for job in jobs:
            snippet = (job.description[:180] + "...") if job.description and len(job.description) > 180 else job.description
            items.append(
                JobItemResponse(
                    id=job.id,
                    title=job.title,
                    company=job.company,
                    location=job.location,
                    employment_type=job.employment_type,
                    is_remote=job.is_remote,
                    salary_min=job.salary_min,
                    salary_max=job.salary_max,
                    salary_currency=job.salary_currency,
                    salary_range=job.salary_range,
                    description_snippet=snippet,
                    required_skills=job.required_skills or [],
                    preferred_skills=job.preferred_skills or [],
                    source=job.source,
                    url=job.url,
                    published_at=job.published_at,
                    expires_at=job.expires_at,
                    is_saved=(job.id in saved_job_ids),
                )
            )
        return JobSearchResponse(
            items=items,
            total_items=total_items,
            page=page,
            page_size=effective_page_size,
            total_pages=total_pages,
        )

    @classmethod
    def _discover_and_upsert_web_jobs(
        cls,
        db: Session,
        request: JobSearchRequest,
        profile: Optional[CandidateProfile],
        max_fetch: int,
        web_provider: Any = None,
        llm_provider: Any = None,
    ) -> List[Job]:
        active_provider = web_provider if web_provider is not None else TavilyJobProvider()
        if not active_provider.is_configured():
            return []

        emit_stream_status("searching_web", "Đang tìm kiếm việc làm trên web...")
        raw_hits = active_provider.search_raw_jobs(request, profile=profile, max_results=max_fetch)
        if not raw_hits:
            return []

        parsed_records = WebJobExtractionService.extract_batch(
            db=db,
            hits=raw_hits,
            llm_provider=llm_provider,
            max_items=max_fetch,
        )
        return cls.upsert_web_jobs(db, parsed_records)

    @classmethod
    def search_jobs(
        cls,
        db: Session,
        user_id: uuid.UUID,
        request: JobSearchRequest,
        compact: bool = False,
        web_provider: Any = None,
        llm_provider: Any = None,
    ) -> Union[JobSearchResponse, CompactJobSearchResponse]:
        """
        Search jobs across local DB ('db'), Tavily Web Discovery ('web'), or auto-expanding hybrid ('hybrid').
        Supports criteria autofill from Candidate Profile, pagination, saved status, and Tier-1 Compact projection.
        """
        cls._seed_initial_jobs_if_empty(db)
        effective_page_size = min(request.page_size, 5) if compact else request.page_size

        # 1. Resolve profile if requested
        target_role = request.target_role or request.query
        skills_filter = list(request.skills or [])
        profile: Optional[CandidateProfile] = None

        if request.use_candidate_profile:
            profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
            if profile:
                if not target_role and profile.target_roles and len(profile.target_roles) > 0:
                    target_role = profile.target_roles[0]
                if not skills_filter and profile.skills:
                    for s in profile.skills:
                        if isinstance(s, dict) and "name" in s:
                            skills_filter.append(s["name"])
                        elif isinstance(s, str):
                            skills_filter.append(s)

        # 2. Direct Web Mode ('web') when Tavily / injected provider is configured
        if request.search_mode == "web":
            active_provider = web_provider if web_provider is not None else TavilyJobProvider()
            if active_provider.is_configured():
                max_fetch = min(effective_page_size, settings.TAVILY_MAX_RESULTS)
                web_jobs = cls._discover_and_upsert_web_jobs(
                    db=db,
                    request=request,
                    profile=profile,
                    max_fetch=max_fetch,
                    web_provider=active_provider,
                    llm_provider=llm_provider,
                )
                return cls._format_search_response(
                    db=db,
                    user_id=user_id,
                    jobs=web_jobs[:effective_page_size],
                    total_items=len(web_jobs),
                    page=1,
                    effective_page_size=effective_page_size,
                    compact=compact,
                )
            # If Tavily is not configured (e.g. offline/TESTING without mock), gracefully fall back to DB search below

        # 3. Single-SQL Search on local `jobs` table via O(1) In-Memory Open Taxonomy Cache
        parsed = TaxonomyService.parse_search_criteria(
            db=db,
            target_role=target_role,
            raw_skills=skills_filter,
        )

        base_query = db.query(Job).filter(Job.status == JobStatus.ACTIVE.value)
        query = base_query

        role_clause = None
        if target_role and target_role.strip():
            raw_clean = clean_lookup_key(target_role)
            search_term = f"%{target_role.strip()}%"
            role_conditions = [Job.title.ilike(search_term)]
            if raw_clean not in {"java", "go", "c", "r", "js", "ts", "py"}:
                role_conditions.append(Job.description.ilike(search_term))
            if parsed.resolved_role_id:
                role_conditions.append(Job.role_id == parsed.resolved_role_id)
            if parsed.inferred_canonical_skills:
                role_conditions.append(
                    cls._build_canonical_skills_clause(db, parsed.inferred_canonical_skills)
                )
            role_clause = or_(*role_conditions)

        explicit_skills_clause = None
        use_match_all = (request.skills_match_mode == "all") and bool(request.skills)
        if parsed.explicit_canonical_skills:
            explicit_skills_clause = cls._build_canonical_skills_clause(
                db,
                parsed.explicit_canonical_skills,
                match_all=use_match_all,
            )

        if role_clause is not None and explicit_skills_clause is not None:
            if request.skills:
                query = query.filter(role_clause, explicit_skills_clause)
            else:
                query = query.filter(or_(role_clause, explicit_skills_clause))
        elif role_clause is not None:
            query = query.filter(role_clause)
        elif explicit_skills_clause is not None:
            query = query.filter(explicit_skills_clause)

        effective_remote = request.remote
        effective_location = request.location.strip() if request.location else None
        if effective_location and effective_location.lower() in {
            "remote",
            "full remote",
            "fully remote",
            "remote hoàn toàn",
            "làm từ xa",
            "từ xa",
            "wfh",
            "work from home",
        }:
            if effective_remote is None:
                effective_remote = True
            effective_location = None

        query = cls._apply_common_job_filters(query, request, effective_location, effective_remote)
        total_items = query.count()

        # AUD-09: Relax overly narrow target_role when role AND explicit skills yields 0 local DB items
        if total_items == 0 and role_clause is not None and explicit_skills_clause is not None and bool(request.skills):
            relaxed_query = cls._apply_common_job_filters(
                base_query.filter(explicit_skills_clause),
                request,
                effective_location,
                effective_remote,
            )
            relaxed_total = relaxed_query.count()
            if relaxed_total > 0:
                query = relaxed_query
                total_items = relaxed_total

        offset = (request.page - 1) * effective_page_size
        has_relevance_signals = bool(
            parsed.explicit_canonical_skills
            or parsed.inferred_canonical_skills
            or parsed.resolved_role_id
            or (target_role and target_role.strip())
            or (effective_remote is True)
        )
        if has_relevance_signals and 0 < total_items <= 200:
            candidates = query.all()
            candidates.sort(
                key=lambda j: (
                    -cls._score_job_relevance(
                        j,
                        explicit_skills=parsed.explicit_canonical_skills,
                        inferred_skills=parsed.inferred_canonical_skills,
                        resolved_role_id=parsed.resolved_role_id,
                        target_role=target_role,
                        effective_remote=effective_remote,
                    ),
                    -(j.created_at.timestamp() if j.created_at else 0.0),
                    str(j.id),
                )
            )
            jobs = candidates[offset : offset + effective_page_size]
        else:
            jobs = query.order_by(Job.created_at.desc()).offset(offset).limit(effective_page_size).all()

        # 4. Hybrid auto-expansion: when DB yields < 3 results on page 1, expand to Tavily Web Search
        if request.search_mode == "hybrid" and request.page == 1 and total_items < 3:
            max_fetch = min(effective_page_size, settings.TAVILY_MAX_RESULTS)
            web_jobs = cls._discover_and_upsert_web_jobs(
                db=db,
                request=request,
                profile=profile,
                max_fetch=max_fetch,
                web_provider=web_provider,
                llm_provider=llm_provider,
            )
            if web_jobs:
                seen_ids = {j.id for j in jobs}
                for wj in web_jobs:
                    if wj.id not in seen_ids:
                        jobs.append(wj)
                        seen_ids.add(wj.id)
                jobs = jobs[:effective_page_size]
                total_items = max(total_items, len(jobs))

        return cls._format_search_response(
            db=db,
            user_id=user_id,
            jobs=jobs,
            total_items=total_items,
            page=request.page,
            effective_page_size=effective_page_size,
            compact=compact,
        )

    @staticmethod
    def get_job_by_id(db: Session, job_id: uuid.UUID) -> Job:
        """Retrieve details of a job."""
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise NotFoundError("Job not found.")
        return job
    
    @staticmethod
    def get_job_detail(db: Session, job_id: uuid.UUID, user_id: uuid.UUID) -> JobDetailResponse:
        """Retrieve details of a job and whether it is saved by the user."""
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise NotFoundError("Job not found.")

        is_saved = db.query(SavedJob).filter(
            SavedJob.user_id == user_id,
            SavedJob.job_id == job_id
        ).first() is not None

        return JobDetailResponse(
            id=job.id,
            title=job.title,
            company=job.company,
            location=job.location,
            employment_type=job.employment_type,
            is_remote=job.is_remote,
            salary_min=job.salary_min,
            salary_max=job.salary_max,
            salary_currency=job.salary_currency,
            salary_range=job.salary_range,
            description=job.description,
            required_skills=job.required_skills or [],
            preferred_skills=job.preferred_skills or [],
            experience_requirements=job.experience_requirements or {},
            source=job.source,
            url=job.url,
            published_at=job.published_at,
            expires_at=job.expires_at,
            is_saved=is_saved
        )

    @classmethod
    def get_random_jobs(cls, db: Session, user_id: uuid.UUID, num_job: int) -> List[JobDetailResponse]:
        """Retrieve random jobs and check whether they are saved by the user."""
        cls._seed_initial_jobs_if_empty(db)
        
        jobs = (
            db.query(Job)
            .filter(Job.status == JobStatus.ACTIVE.value)
            .order_by(func.random())
            .limit(num_job)
            .all()
        )

        saved_job_ids = set(
            db.query(SavedJob.job_id).filter(
                SavedJob.user_id == user_id,
                SavedJob.job_id.in_([j.id for j in jobs])
            ).all()
        )
        saved_job_ids = {row[0] for row in saved_job_ids}

        return [JobDetailResponse(
            id=job.id,
            title=job.title,
            company=job.company,
            location=job.location,
            employment_type=job.employment_type,
            is_remote=job.is_remote,
            salary_min=job.salary_min,
            salary_max=job.salary_max,
            salary_currency=job.salary_currency,
            salary_range=job.salary_range,
            description=job.description,
            required_skills=job.required_skills or [],
            preferred_skills=job.preferred_skills or [],
            experience_requirements=job.experience_requirements or {},
            source=job.source,
            url=job.url,
            published_at=job.published_at,
            expires_at=job.expires_at,
            is_saved=(job.id in saved_job_ids)
        ) for job in jobs]

    @staticmethod
    def save_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID) -> SaveJobActionResponse:
        """Save a job to user's saved jobs list."""
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise NotFoundError("Job to save was not found.")

        # Check if already saved
        existing = db.query(SavedJob).filter(
            SavedJob.user_id == user_id,
            SavedJob.job_id == job_id
        ).first()

        if existing:
            return SaveJobActionResponse(
                id=existing.id,
                job_id=job_id,
                created_at=existing.created_at,
                message="This job is already in your saved list."
            )

        saved = SavedJob(user_id=user_id, job_id=job_id)
        db.add(saved)
        db.commit()
        db.refresh(saved)
        invalidate_long_term_memory_cache(str(user_id))

        try:
            from app.services.notification_service import NotificationService
            NotificationService.create_notification(
                db=db,
                user_id=user_id,
                title="Đã lưu việc làm mới",
                content=f"Bạn đã lưu công việc '{job.title}' tại {job.company} vào danh sách theo dõi.",
                type="JOB_ALERT",
                link="/saved",
                metadata={"job_id": str(job.id)},
            )
        except Exception:
            pass

        return SaveJobActionResponse(
            id=saved.id,
            job_id=job_id,
            created_at=saved.created_at,
            message="Job saved successfully."
        )

    @staticmethod
    def unsave_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID) -> dict:
        """Remove a job from user's saved jobs list."""
        saved = db.query(SavedJob).filter(
            SavedJob.user_id == user_id,
            SavedJob.job_id == job_id
        ).first()

        if not saved:
            raise NotFoundError("Job is not in your saved list.")

        db.delete(saved)
        db.commit()
        invalidate_long_term_memory_cache(str(user_id))
        return {"message": "Job removed from saved list successfully."}

    @staticmethod
    def list_saved_jobs(
        db: Session,
        user_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20
    ) -> SavedJobListResponse:
        """Retrieve paginated list of user's saved jobs (MVP Core)."""
        query = db.query(SavedJob).filter(SavedJob.user_id == user_id)
        total_items = query.count()
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 1

        offset = (page - 1) * page_size
        saved_records = (
            query.options(joinedload(SavedJob.job))
            .order_by(SavedJob.created_at.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        items = []
        for record in saved_records:
            job = record.job
            snippet = (job.description[:180] + "...") if job.description and len(job.description) > 180 else job.description
            job_item = JobItemResponse(
                id=job.id,
                title=job.title,
                company=job.company,
                location=job.location,
                employment_type=job.employment_type,
                is_remote=job.is_remote,
                salary_min=job.salary_min,
                salary_max=job.salary_max,
                salary_currency=job.salary_currency,
                salary_range=job.salary_range,
                description_snippet=snippet,
                required_skills=job.required_skills or [],
                preferred_skills=job.preferred_skills or [],
                source=job.source,
                url=job.url,
                published_at=job.published_at,
                expires_at=job.expires_at,
                is_saved=True
            )
            items.append(
                SavedJobResponse(
                    saved_id=record.id,
                    saved_at=record.created_at,
                    job=job_item
                )
            )

        return SavedJobListResponse(
            items=items,
            total_items=total_items,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
