from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.profile import CandidateProfileResponse, CandidateProfileUpdate
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/candidate-profile", tags=["Candidate Profile"])


@router.get("", response_model=CandidateProfileResponse)
def get_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve Candidate Profile of the current user.
    Each user has exactly one independent Profile.
    """
    return ProfileService.get_or_create_profile(db, current_user.id)


@router.put("", response_model=CandidateProfileResponse)
def update_profile(
    update_data: CandidateProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Manually update information in Candidate Profile.
    Allows user to directly edit any section (summary, target_roles, skills, educations, experiences, projects, etc.).
    """
    return ProfileService.update_profile(db, current_user.id, update_data)
