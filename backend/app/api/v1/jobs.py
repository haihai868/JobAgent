import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.job import JobSearchRequest, JobSearchResponse, JobDetailResponse
from app.services.job_service import JobService

from typing import List

router = APIRouter(prefix="/jobs", tags=["Job Search & Discovery"])


@router.post("/search", response_model=JobSearchResponse)
def search_jobs(
    request: JobSearchRequest,
    db: Session = Depends(get_db),
    # current_user: User = Depends(get_current_user)
):
    """
    Search job opportunities.
    - Supports criteria filters: Job title, location, experience level, employment type, skills, remote.
    - use_candidate_profile = true: Automatically pulls skills and target roles from user's Profile for searching.
    - Returns paginated list (page, page_size, total_items, total_pages) with is_saved flag for each job.
    """
    # return JobService.search_jobs(db, current_user.id, request)
    return JobService.search_jobs(db, uuid.uuid4(), request)


@router.get("/{job_id}", response_model=JobDetailResponse)
def get_job_detail(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    # current_user: User = Depends(get_current_user)
):
    """
    Retrieve full details of a specific job and check whether it is currently saved by user.
    """
    # return JobService.get_job_detail(db, job_id, current_user.id)
    return JobService.get_job_detail(db, job_id, uuid.uuid4())


@router.get("/random/{num_job}", response_model=List[JobDetailResponse])
def get_random_jobs(
    num_job: int,
    db: Session = Depends(get_db),
    # current_user: User = Depends(get_current_user)
):
    """
    Retrieve random jobs.
    """
    return JobService.get_random_jobs(db, uuid.uuid4(), num_job)
