import uuid
from typing import Optional, List
from langchain_core.tools import tool
from pydantic import BaseModel, Field, field_validator

from app.core.database import SessionLocal
from app.schemas.job import JobSearchRequest
from app.services.job_service import JobService


class JobSearchToolInput(BaseModel):
    target_role: Optional[str] = Field(None, description="Job title, role, or keyword to search for")
    location: Optional[str] = Field(None, description="City, country, or location filter")
    experience_level: Optional[str] = Field(None, description="Experience level (e.g., intern, junior, middle, senior)")
    employment_type: Optional[str] = Field(None, description="Employment type (e.g., Full-time, Part-time, Internship)")
    skills: Optional[List[str]] = Field(default=None, description="List of required/preferred skills")
    remote: Optional[bool] = Field(None, description="True to filter for remote positions only")
    use_candidate_profile: bool = Field(False, description="Set True to autofill criteria from candidate profile")
    page: int = Field(1, description="Page number for pagination (starts at 1)")
    page_size: int = Field(5, description="Number of results per page for Agent (default 5, capped at max 5)")
    user_id: Optional[str] = Field(None, description="Current user ID for profile lookup or saved jobs status")

    @field_validator("page_size", mode="before")
    @classmethod
    def clamp_page_size(cls, v):
        if v is not None:
            try:
                val = int(v)
                return max(1, min(val, 5))
            except (ValueError, TypeError):
                return 5
        return 5


@tool(
    args_schema=JobSearchToolInput,
    description="Search jobs in the database based on criteria or candidate profile."
)
def search_jobs_in_db(
    target_role: Optional[str] = None,
    location: Optional[str] = None,
    experience_level: Optional[str] = None,
    employment_type: Optional[str] = None,
    skills: Optional[List[str]] = None,
    remote: Optional[bool] = None,
    use_candidate_profile: bool = False,
    page: int = 1,
    page_size: int = 5,
    user_id: Optional[str] = None,
) -> dict:
    """
    Search jobs in the database matching given filters or candidate profile.
    Returns a compact dict with top 5 items, total_items, page, page_size, total_pages.
    """
    db = SessionLocal()
    try:
        req_user_id: uuid.UUID
        if user_id:
            try:
                req_user_id = uuid.UUID(str(user_id))
            except (ValueError, TypeError):
                req_user_id = uuid.uuid4()
        else:
            req_user_id = uuid.uuid4()

        effective_page_size = min(page_size, 5) if page_size else 5

        request = JobSearchRequest(
            target_role=target_role,
            location=location,
            experience_level=experience_level,
            employment_type=employment_type,
            skills=skills or [],
            remote=remote,
            use_candidate_profile=use_candidate_profile,
            page=page,
            page_size=effective_page_size,
        )

        response = JobService.search_jobs(
            db=db,
            user_id=req_user_id,
            request=request,
            compact=True,
        )
        return response.model_dump(mode="json")
    finally:
        db.close()


@tool(description="Search jobs on the internet based on user query (Placeholder for external search API).")
def search_jobs_in_internet(query: str) -> dict:
    """Placeholder for external search engines / internet search."""
    return {"message": "External job search is not yet configured for MVP.", "items": []}