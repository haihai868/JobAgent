from langchain_core.tools import tool
from app.schemas.profile import CandidateProfileUpdate
from app.services.job_service import JobService
import uuid

from app.core.database import SessionLocal
from typing import Optional, List
from app.services.profile_service import ProfileService

@tool(description="Get user profile by user id.")
def get_user_profile_by_id(user_id: uuid.UUID):
    db = SessionLocal()
    try:
        profile = ProfileService.get_or_create_profile(db, user_id)
        if not profile:
            return {"error": "user not found"}
        return profile
    finally:
        db.close()

@tool(description="Get job by job id.")
def get_job_by_id(job_id: uuid.UUID):
    db = SessionLocal()
    try:
        job = JobService.get_job_by_id(db, job_id)
        if not job:
            return {"error": "job not found"}
        return job
    finally:
        db.close()

@tool(description="Save job for user.")
def save_job(user_id: uuid.UUID, job_id: uuid.UUID):
    db = SessionLocal()
    try:
        job = JobService.save_job(db, user_id, job_id)
        if not job:
            return {"error": "job not found"}
        return job
    finally:
        db.close()

@tool(description="Unsave job for user.")
def unsave_job(user_id: uuid.UUID, job_id: uuid.UUID):
    db = SessionLocal()
    try:
        job = JobService.unsave_job(db, user_id, job_id)
        if not job:
            return {"error": "job not found"}
        return job
    finally:
        db.close()

@tool(description="Get list of saved jobs by user id.")
def get_saved_jobs(user_id: uuid.UUID):
    db = SessionLocal()
    try:
        jobs = JobService.get_saved_jobs(db, user_id)
        return jobs
    finally:
        db.close()

@tool(args_schema=CandidateProfileUpdate, description="Update an user's profile")
def update_user_profile_by_id(user_id: uuid.UUID,
            target_role: Optional[str] = None,
            current_role: Optional[str] = None,
            experience_level: Optional[str] = None,
            skills: Optional[List[str]] = None,
            location: Optional[str] = None,
            remote: Optional[bool] = None,
            employment_type: Optional[str] = None,
            ):
    db = SessionLocal()
    try:
        new_profile = CandidateProfileUpdate(
            target_role=target_role,
            current_role=current_role,
            experience_level=experience_level,
            skills=skills or [],
            location=location,
            remote=remote,
            employment_type=employment_type,
        )
        profile = ProfileService.update_profile(db, user_id, new_profile)
        return profile
    finally:
        db.close()