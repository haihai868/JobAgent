import uuid
from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, Form, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.cv import CVResponse, CVUploadResponse
from app.schemas.profile import CandidateProfileResponse
from app.services.cv_service import CVService

router = APIRouter(prefix="/cvs", tags=["CV Management"])


@router.post("", response_model=CVUploadResponse, status_code=status.HTTP_202_ACCEPTED)
def upload_cv(
    file: UploadFile = File(..., description="CV file in PDF or DOCX format"),
    update_profile: bool = Form(False, description="Option: Whether to update Candidate Profile from this CV"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Upload a new CV file.
    - A user can upload multiple CVs (1 - N).
    - update_profile = false: Only stores CV file; does not affect the current Profile.
    - update_profile = true: Stores CV file and triggers Profile update (placeholder for future extension).
    - CV and Profile remain completely independent in the database.
    """
    cv = CVService.upload_and_process_cv(
        db=db,
        user_id=current_user.id,
        # user_id=uuid.UUID("550e8400-e29b-41d4-a716-446655440000"),
        file=file,
        update_profile=update_profile
    )
    return CVUploadResponse(
        id=cv.id,
        file_name=cv.file_name,
        status=cv.status,
        update_profile_requested=update_profile,
        created_at=cv.created_at,
        message="CV uploaded and stored successfully."
    )


@router.get("", response_model=List[CVResponse])
def list_cvs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve all CVs uploaded by the current user.
    """
    return CVService.list_user_cvs(db, current_user.id)


@router.get("/{cv_id}", response_model=CVResponse)
def get_cv_detail(
    cv_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve details and processing status of a specific CV file.
    """
    return CVService.get_user_cv(db, cv_id, current_user.id)


@router.delete("/{cv_id}")
def delete_cv(
    cv_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete a CV file from the system.
    NOTE: Deleting a CV DOES NOT delete or modify Candidate Profile, as Profile is independent from CV.
    """
    CVService.delete_user_cv(db, cv_id, current_user.id)
    return {
        "message": "CV deleted successfully. Your Candidate Profile remains untouched."
    }


@router.post("/{cv_id}/extract-to-profile", response_model=CandidateProfileResponse)
def extract_cv_to_profile(
    cv_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Request extraction from an existing stored CV into Candidate Profile.
    """
    return CVService.trigger_profile_extraction_from_cv(db, cv_id, current_user.id)
