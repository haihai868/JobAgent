from langchain_core.tools import tool
from app.schemas.job import JobSearchRequest
from app.services.job_service import JobService
import uuid

from app.core.database import SessionLocal
from typing import Optional, List


@tool(
    args_schema=JobSearchRequest,
    description="Search jobs in the saved database based on the user's query."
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
    page_size: int = 20,
):
    db = SessionLocal()

    try:
        request = JobSearchRequest(
            target_role=target_role,
            location=location,
            experience_level=experience_level,
            employment_type=employment_type,
            skills=skills or [],
            remote=remote,
            use_candidate_profile=use_candidate_profile,
            page=page,
            page_size=page_size,
        )

        return JobService.search_jobs(
            db=db,
            user_id=uuid.uuid4(),
            request=request,
        )
    finally:
        db.close()

@tool(args_schema=JobSearchRequest, description="Search jobs in the internet based on the user's query.")
def search_jobs_in_internet(request: JobSearchRequest):
    pass