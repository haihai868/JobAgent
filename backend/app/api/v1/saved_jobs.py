import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.saved_job import SavedJobListResponse, SaveJobActionResponse
from app.services.job_service import JobService

router = APIRouter(prefix="/saved-jobs", tags=["Saved Jobs"])


@router.post("/{job_id}", response_model=SaveJobActionResponse, status_code=status.HTTP_201_CREATED)
def save_job(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Save a job to user's personal tracking list.
    - Prevents duplicate saving of the same job for a user.
    """
    return JobService.save_job(db, current_user.id, job_id)


@router.delete("/{job_id}")
def unsave_job(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Remove a job from user's personal tracking list.
    """
    return JobService.unsave_job(db, current_user.id, job_id)


@router.get("", response_model=SavedJobListResponse)
def list_saved_jobs(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Number of items per page"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve paginated list of jobs saved by the current user.
    """
    return JobService.list_saved_jobs(db, current_user.id, page, page_size)
