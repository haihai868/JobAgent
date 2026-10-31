import uuid
import math
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import func

from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from fastapi import HTTPException, status
from app.models.job import Job
from app.models.saved_job import SavedJob
from app.models.profile import CandidateProfile
from app.schemas.job import JobSearchRequest, JobSearchResponse, JobItemResponse, JobDetailResponse
from app.schemas.saved_job import SavedJobResponse, SavedJobListResponse, SaveJobActionResponse


class JobService:
    @classmethod
    def _seed_initial_jobs_if_empty(cls, db: Session) -> None:
        """Seed initial sample jobs if the jobs table is empty to allow immediate testing."""
        if db.query(Job).count() > 0:
            return

        sample_jobs = [
            Job(
                source="JSearch",
                external_id="ext_001",
                title="Junior Python/FastAPI Developer",
                company="SmartTech Vietnam",
                location="Hanoi",
                employment_type="Full-time",
                is_remote=False,
                description="We are seeking a Junior Python Developer to work with FastAPI, PostgreSQL, and Docker. Opportunity to learn microservices architecture and develop production systems.",
                required_skills=["Python", "FastAPI", "PostgreSQL"],
                preferred_skills=["Docker", "Git", "Redis"],
                experience_requirements={"min_years": 1, "level": "junior"},
                url="https://example.com/jobs/junior-python-fastapi",
                published_at=datetime.now(timezone.utc)
            ),
            Job(
                source="JSearch",
                external_id="ext_002",
                title="Frontend Developer (React / Next.js)",
                company="Innovate Solutions",
                location="Ho Chi Minh City",
                employment_type="Full-time",
                is_remote=True,
                description="Hiring Frontend Developer proficient in React, Next.js, and TailwindCSS. Fully remote position with flexible working hours.",
                required_skills=["React", "JavaScript", "TypeScript", "Next.js"],
                preferred_skills=["TailwindCSS", "Redux"],
                experience_requirements={"min_years": 1, "level": "junior"},
                url="https://example.com/jobs/frontend-react-remote",
                published_at=datetime.now(timezone.utc)
            ),
            Job(
                source="JSearch",
                external_id="ext_003",
                title="Machine Learning Engineer Intern",
                company="AI Labs Vietnam",
                location="Hanoi",
                employment_type="Internship",
                is_remote=False,
                description="Internship program for AI/Machine Learning engineers. Participate in research and deployment of NLP and Computer Vision models using PyTorch and TensorFlow.",
                required_skills=["Python", "PyTorch", "Machine Learning"],
                preferred_skills=["Docker", "Linux"],
                experience_requirements={"min_years": 0, "level": "intern"},
                url="https://example.com/jobs/ml-intern-hanoi",
                published_at=datetime.now(timezone.utc)
            ),
            Job(
                source="JSearch",
                external_id="ext_004",
                title="Backend Node.js / Express Engineer",
                company="Fintech Asia",
                location="Da Nang",
                employment_type="Full-time",
                is_remote=False,
                description="Develop digital payment systems using Node.js, Express, MongoDB, and PostgreSQL.",
                required_skills=["Node.js", "Express", "PostgreSQL", "REST API"],
                preferred_skills=["Docker", "AWS"],
                experience_requirements={"min_years": 1, "level": "junior"},
                url="https://example.com/jobs/backend-nodejs-danang",
                published_at=datetime.now(timezone.utc)
            ),
        ]
        db.add_all(sample_jobs)
        db.commit()

    @classmethod
    def search_jobs(
        cls,
        db: Session,
        user_id: uuid.UUID,
        request: JobSearchRequest
    ) -> JobSearchResponse:
        """
        Search jobs based on criteria or criteria derived from Candidate Profile.
        Supports pagination and checks the is_saved status for each job.
        """
        # Ensure sample data exists for testing
        cls._seed_initial_jobs_if_empty(db)

        # 1. If user opted to use profile, autofill search criteria from Profile when omitted
        target_role = request.target_role or request.query
        skills_filter = list(request.skills or [])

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

        # ==============================================================================
        # PLACEHOLDER: FUTURE EXTENSION - CALL EXTERNAL JOB PROVIDER API
        # ==============================================================================
        # In the future phase when integrating real job APIs (e.g. JSearch RapidAPI, Adzuna, SerpApi):
        # 1. Call external API with target_role, location, remote, page...
        # 2. Normalize response payload into Job model instances
        # 3. Upsert into `jobs` table as cache and manage internal IDs
        # 
        # Currently in MVP phase:
        # - System queries directly from `jobs` table (normalized and cached in database).
        # ==============================================================================

        # 2. Build filtering query for jobs table
        query = db.query(Job)

        if target_role:
            search_term = f"%{target_role.strip()}%"
            query = query.filter(
                or_(
                    Job.title.ilike(search_term),
                    Job.description.ilike(search_term)
                )
            )

        if request.location:
            loc_term = f"%{request.location.strip()}%"
            query = query.filter(Job.location.ilike(loc_term))

        if request.experience_level:
            query = query.filter(Job.experience_requirements.ilike(f"%{request.experience_level.strip()}%"))
        
        if request.skills:
            pass

        if request.employment_type:
            query = query.filter(Job.employment_type.ilike(f"%{request.employment_type.strip()}%"))

        if request.remote is not None:
            query = query.filter(Job.is_remote == request.remote)

        total_items = query.count()
        total_pages = math.ceil(total_items / request.page_size) if total_items > 0 else 1

        # Pagination
        offset = (request.page - 1) * request.page_size
        jobs = query.order_by(Job.created_at.desc()).offset(offset).limit(request.page_size).all()

        # 3. Retrieve list of job_ids saved by this user to set is_saved flag for each job in search result
        saved_job_ids = set(
            db.query(SavedJob.job_id).filter(
                SavedJob.user_id == user_id,
                SavedJob.job_id.in_([j.id for j in jobs])
            ).all()
        )
        saved_job_ids = {row[0] for row in saved_job_ids}

        # 4. Map to response schema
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
                    description_snippet=snippet,
                    required_skills=job.required_skills or [],
                    preferred_skills=job.preferred_skills or [],
                    source=job.source,
                    url=job.url,
                    published_at=job.published_at,
                    is_saved=(job.id in saved_job_ids)
                )
            )

        return JobSearchResponse(
            items=items,
            total_items=total_items,
            page=request.page,
            page_size=request.page_size,
            total_pages=total_pages
        )

    @staticmethod
    def get_job_by_id(db: Session, job_id: uuid.UUID) -> Job:
        """Retrieve details of a job."""
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job not found."
            )
        return job
    
    @staticmethod
    def get_job_detail(db: Session, job_id: uuid.UUID, user_id: uuid.UUID) -> JobDetailResponse:
        """Retrieve details of a job and whether it is saved by the user."""
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job not found."
            )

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
            description=job.description,
            required_skills=job.required_skills or [],
            preferred_skills=job.preferred_skills or [],
            experience_requirements=job.experience_requirements or {},
            source=job.source,
            url=job.url,
            published_at=job.published_at,
            is_saved=is_saved
        )

    @classmethod
    def get_random_jobs(cls, db: Session, user_id: uuid.UUID, num_job: int) -> List[JobDetailResponse]:
        """Retrieve random jobs and check whether they are saved by the user."""
        cls._seed_initial_jobs_if_empty(db)
        
        jobs = db.query(Job).order_by(func.random()).limit(num_job).all()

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
            description=job.description,
            required_skills=job.required_skills or [],
            preferred_skills=job.preferred_skills or [],
            experience_requirements=job.experience_requirements or {},
            source=job.source,
            url=job.url,
            published_at=job.published_at,
            is_saved=(job.id in saved_job_ids)
        ) for job in jobs]

    @staticmethod
    def save_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID) -> SaveJobActionResponse:
        """Save a job to user's saved jobs list."""
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job to save was not found."
            )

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
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job is not in your saved list."
            )

        db.delete(saved)
        db.commit()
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
        saved_records = query.order_by(SavedJob.created_at.desc()).offset(offset).limit(page_size).all()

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
                description_snippet=snippet,
                required_skills=job.required_skills or [],
                preferred_skills=job.preferred_skills or [],
                source=job.source,
                url=job.url,
                published_at=job.published_at,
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
