import uuid
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from app.models.profile import CandidateProfile
from app.schemas.profile import CandidateProfileUpdate
from app.services.taxonomy_service import TaxonomyService


class ProfileService:
    @staticmethod
    def get_or_create_profile(db: Session, user_id: uuid.UUID) -> CandidateProfile:
        """Get candidate profile for user. If not found, automatically initialize an empty profile."""
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        if not profile:
            profile = CandidateProfile(
                user_id=user_id,
                summary="",
                target_roles=[],
                educations=[],
                skills=[],
                experiences=[],
                projects=[],
                certifications=[],
                languages=[]
            )
            db.add(profile)
            db.commit()
            db.refresh(profile)
        return profile

    @staticmethod
    def update_profile(
        db: Session,
        user_id: uuid.UUID,
        update_data: CandidateProfileUpdate
    ) -> CandidateProfile:
        """Update candidate profile information for user."""
        profile = ProfileService.get_or_create_profile(db, user_id)

        # Update provided fields (ignore None so existing data is preserved)
        data_dict = update_data.model_dump(exclude_none=True)
        if "skills" in data_dict and isinstance(data_dict["skills"], list):
            data_dict["skills"] = TaxonomyService.normalize_skill_items(
                db=db,
                raw_skills=data_dict["skills"],
                allow_ai_learning=True,
            )

        for field, value in data_dict.items():
            setattr(profile, field, value)

        db.commit()
        db.refresh(profile)
        return profile
