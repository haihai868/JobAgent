import uuid
from typing import Optional, List, Any
from pydantic import BaseModel, Field
from langchain_core.tools import tool
from fastapi import HTTPException

from app.core.database import SessionLocal
from app.schemas.profile import (
    CandidateProfileUpdate,
    CandidateProfileResponse,
    SkillItem,
    EducationItem,
    ExperienceItem,
    ProjectItem,
    CertificationItem,
    LanguageItem,
)
from app.schemas.job import JobDetailResponse
from app.services.job_service import JobService
from app.services.profile_service import ProfileService


class UpdateProfileToolInput(BaseModel):
    user_id: str = Field(..., description="UUID of the user whose profile is to be updated")
    summary: Optional[str] = Field(None, description="Professional summary or bio")
    target_roles: Optional[List[str]] = Field(None, description="List of target roles or job titles")
    skills: Optional[List[str]] = Field(None, description="List of skill names (e.g. ['Python', 'FastAPI'])")
    educations: Optional[List[dict]] = Field(None, description="List of education items")
    experiences: Optional[List[dict]] = Field(None, description="List of work experience items")
    projects: Optional[List[dict]] = Field(None, description="List of personal or work projects")
    certifications: Optional[List[dict]] = Field(None, description="List of certifications")
    languages: Optional[List[dict]] = Field(None, description="List of spoken/written languages")


@tool(description="Retrieve the candidate profile for a given user ID.")
def get_user_profile_by_id(user_id: str) -> dict:
    db = SessionLocal()
    try:
        uid = uuid.UUID(str(user_id))
        profile = ProfileService.get_or_create_profile(db, uid)
        if not profile:
            return {"error": "User profile not found"}
        return CandidateProfileResponse.model_validate(profile).model_dump(mode="json")
    except Exception as exc:
        return {"error": f"Failed to retrieve profile: {exc}"}
    finally:
        db.close()


@tool(description="Retrieve full details for a specific job posting by job ID.")
def get_job_by_id(job_id: str) -> dict:
    db = SessionLocal()
    try:
        jid = uuid.UUID(str(job_id))
        job = JobService.get_job_by_id(db, jid)
        if not job:
            return {"error": "Job not found"}
        return JobDetailResponse.model_validate(job).model_dump(mode="json")
    except HTTPException:
        return {"error": f"Job with ID '{job_id}' not found"}
    except Exception as exc:
        return {"error": f"Failed to retrieve job: {exc}"}
    finally:
        db.close()


@tool(description="Save a job posting to the user's saved jobs list.")
def save_job(user_id: str, job_id: str) -> dict:
    db = SessionLocal()
    try:
        uid = uuid.UUID(str(user_id))
        jid = uuid.UUID(str(job_id))
        result = JobService.save_job(db, uid, jid)
        return result.model_dump(mode="json")
    except HTTPException as exc:
        return {"error": exc.detail}
    except Exception as exc:
        return {"error": f"Failed to save job: {exc}"}
    finally:
        db.close()


@tool(description="Remove a job posting from the user's saved jobs list.")
def unsave_job(user_id: str, job_id: str) -> dict:
    db = SessionLocal()
    try:
        uid = uuid.UUID(str(user_id))
        jid = uuid.UUID(str(job_id))
        result = JobService.unsave_job(db, uid, jid)
        return result
    except HTTPException as exc:
        return {"error": exc.detail}
    except Exception as exc:
        return {"error": f"Failed to unsave job: {exc}"}
    finally:
        db.close()


@tool(description="Retrieve list of jobs saved by the user.")
def get_saved_jobs(user_id: str, page: int = 1, page_size: int = 20) -> dict:
    db = SessionLocal()
    try:
        uid = uuid.UUID(str(user_id))
        result = JobService.list_saved_jobs(db, uid, page=page, page_size=page_size)
        return result.model_dump(mode="json")
    except Exception as exc:
        return {"error": f"Failed to get saved jobs: {exc}"}
    finally:
        db.close()


@tool(args_schema=UpdateProfileToolInput, description="Update candidate profile information for a user.")
def update_user_profile_by_id(
    user_id: str,
    summary: Optional[str] = None,
    target_roles: Optional[List[str]] = None,
    skills: Optional[List[str]] = None,
    educations: Optional[List[dict]] = None,
    experiences: Optional[List[dict]] = None,
    projects: Optional[List[dict]] = None,
    certifications: Optional[List[dict]] = None,
    languages: Optional[List[dict]] = None,
) -> dict:
    db = SessionLocal()
    try:
        uid = uuid.UUID(str(user_id))

        # Convert simple list of skill names to SkillItem models if strings provided
        converted_skills: Optional[List[SkillItem]] = None
        if skills is not None:
            converted_skills = []
            for s in skills:
                if isinstance(s, str):
                    converted_skills.append(SkillItem(name=s))
                elif isinstance(s, dict) and "name" in s:
                    converted_skills.append(SkillItem(**s))

        # Convert complex structures if provided
        converted_educations = [EducationItem(**item) for item in educations] if educations is not None else None
        converted_experiences = [ExperienceItem(**item) for item in experiences] if experiences is not None else None
        converted_projects = [ProjectItem(**item) for item in projects] if projects is not None else None
        converted_certifications = [CertificationItem(**item) for item in certifications] if certifications is not None else None
        converted_languages = [LanguageItem(**item) for item in languages] if languages is not None else None

        update_data = CandidateProfileUpdate(
            summary=summary,
            target_roles=target_roles,
            skills=converted_skills,
            educations=converted_educations,
            experiences=converted_experiences,
            projects=converted_projects,
            certifications=converted_certifications,
            languages=converted_languages,
        )

        profile = ProfileService.update_profile(db, uid, update_data)
        return CandidateProfileResponse.model_validate(profile).model_dump(mode="json")
    except Exception as exc:
        return {"error": f"Failed to update profile: {exc}"}
    finally:
        db.close()