import uuid
from typing import Annotated, Literal, Optional, List
from langchain_core.tools import InjectedToolArg, tool
from pydantic import BaseModel, Field, field_validator

from app.core.database import acquire_db_session, release_db_session
from app.schemas.job import JobSearchRequest
from app.services.job_service import JobService
from agent.security_context import get_active_agent_user_id, is_in_agent_execution


class JobSearchToolInput(BaseModel):
    target_role: Optional[str] = Field(None, description="Job title, role, or keyword to search for")
    location: Optional[str] = Field(None, description="City, country, or location filter")
    experience_level: Optional[str] = Field(None, description="Experience level (e.g., intern, junior, middle, senior)")
    employment_type: Optional[str] = Field(None, description="Employment type (e.g., Full-time, Part-time, Internship)")
    skills: Optional[List[str]] = Field(default=None, description="List of required/preferred skills")
    skills_match_mode: Literal["all", "any"] = Field(
        "any",
        description=(
            "Skill matching mode: set 'all' (AND) when the user requires ALL listed skills together "
            "(e.g., 'Docker and Kubernetes'); set 'any' (OR) for alternatives ('React or Vue'), "
            "mixed expressions ('Docker and Kubernetes or GCP'), or profile-based searches."
        ),
    )
    remote: Optional[bool] = Field(None, description="True to filter for remote positions only")
    min_salary: Optional[int] = Field(None, ge=0, description="Minimum monthly salary filter (e.g., 25000000 for 25M VND, or 2000 with salary_currency='USD')")
    max_salary: Optional[int] = Field(None, ge=0, description="Maximum monthly salary filter in salary_currency")
    salary_currency: Optional[Literal["VND", "USD"]] = Field(None, description="Currency unit for salary filter: 'VND' or 'USD'")
    use_candidate_profile: bool = Field(False, description="Set True to autofill criteria from candidate profile")
    search_mode: Literal["db", "web", "hybrid"] = Field(
        "db", description="Search mode: 'db' (database), 'web' (Tavily web discovery), or 'hybrid'"
    )
    page: int = Field(1, description="Page number for pagination (starts at 1)")
    page_size: int = Field(5, description="Number of results per page for Agent (default 5, capped at max 5)")
    user_id: Annotated[Optional[str], InjectedToolArg] = None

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


class WebJobSearchToolInput(BaseModel):
    target_role: Optional[str] = Field(None, description="Job title, role, or keyword to search for")
    location: Optional[str] = Field(None, description="City, country, or location filter")
    experience_level: Optional[str] = Field(None, description="Experience level (e.g., intern, junior, middle, senior)")
    employment_type: Optional[str] = Field(None, description="Employment type (e.g., Full-time, Part-time, Internship)")
    skills: Optional[List[str]] = Field(default=None, description="List of required/preferred skills")
    skills_match_mode: Literal["all", "any"] = Field(
        "any",
        description="Skill matching mode: 'all' (AND) when all skills are required, 'any' (OR) otherwise.",
    )
    remote: Optional[bool] = Field(None, description="True to filter for remote positions only")
    min_salary: Optional[int] = Field(None, ge=0, description="Minimum monthly salary filter in salary_currency")
    max_salary: Optional[int] = Field(None, ge=0, description="Maximum monthly salary filter in salary_currency")
    salary_currency: Optional[Literal["VND", "USD"]] = Field(None, description="Currency unit for salary filter: 'VND' or 'USD'")
    use_candidate_profile: bool = Field(False, description="Set True to autofill criteria from candidate profile")
    page: int = Field(1, description="Page number for pagination (starts at 1)")
    page_size: int = Field(5, description="Number of results per page for Agent (default 5, capped at max 5)")
    user_id: Annotated[Optional[str], InjectedToolArg] = None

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


def _execute_job_search_tool(
    target_role: Optional[str] = None,
    location: Optional[str] = None,
    experience_level: Optional[str] = None,
    employment_type: Optional[str] = None,
    skills: Optional[List[str]] = None,
    skills_match_mode: Literal["all", "any"] = "any",
    remote: Optional[bool] = None,
    min_salary: Optional[int] = None,
    max_salary: Optional[int] = None,
    salary_currency: Optional[Literal["VND", "USD"]] = None,
    use_candidate_profile: bool = False,
    search_mode: Literal["db", "web", "hybrid"] = "db",
    page: int = 1,
    page_size: int = 5,
    user_id: Optional[str] = None,
) -> dict:
    if is_in_agent_execution():
        state_uid = get_active_agent_user_id()
        if not state_uid:
            if use_candidate_profile:
                return {"error": "Vui lòng đăng nhập để tìm kiếm việc làm dựa trên hồ sơ cá nhân."}
            user_id = None
        else:
            user_id = state_uid

    db, should_close = acquire_db_session()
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
            skills_match_mode=skills_match_mode,
            remote=remote,
            min_salary=min_salary,
            max_salary=max_salary,
            salary_currency=salary_currency,
            use_candidate_profile=use_candidate_profile,
            search_mode=search_mode,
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
        release_db_session(db, should_close)


@tool(
    args_schema=JobSearchToolInput,
    description="Search jobs in the database based on criteria or candidate profile (supports search_mode='db' or 'hybrid')."
)
def search_jobs_in_db(
    target_role: Optional[str] = None,
    location: Optional[str] = None,
    experience_level: Optional[str] = None,
    employment_type: Optional[str] = None,
    skills: Optional[List[str]] = None,
    skills_match_mode: Literal["all", "any"] = "any",
    remote: Optional[bool] = None,
    min_salary: Optional[int] = None,
    max_salary: Optional[int] = None,
    salary_currency: Optional[Literal["VND", "USD"]] = None,
    use_candidate_profile: bool = False,
    search_mode: Literal["db", "web", "hybrid"] = "db",
    page: int = 1,
    page_size: int = 5,
    user_id: Optional[str] = None,
) -> dict:
    """
    Search jobs matching given filters or candidate profile.
    Returns a compact dict with top 5 items, total_items, page, page_size, total_pages.
    """
    return _execute_job_search_tool(
        target_role=target_role,
        location=location,
        experience_level=experience_level,
        employment_type=employment_type,
        skills=skills,
        skills_match_mode=skills_match_mode,
        remote=remote,
        min_salary=min_salary,
        max_salary=max_salary,
        salary_currency=salary_currency,
        use_candidate_profile=use_candidate_profile,
        search_mode=search_mode,
        page=page,
        page_size=page_size,
        user_id=user_id,
    )


@tool(
    args_schema=WebJobSearchToolInput,
    description="Search live job postings directly on the web via Tavily, extract structured JD requirements, and persist them with UUIDs."
)
def search_jobs_on_web(
    target_role: Optional[str] = None,
    location: Optional[str] = None,
    experience_level: Optional[str] = None,
    employment_type: Optional[str] = None,
    skills: Optional[List[str]] = None,
    skills_match_mode: Literal["all", "any"] = "any",
    remote: Optional[bool] = None,
    min_salary: Optional[int] = None,
    max_salary: Optional[int] = None,
    salary_currency: Optional[Literal["VND", "USD"]] = None,
    use_candidate_profile: bool = False,
    search_mode: Literal["db", "web", "hybrid"] = "web",
    page: int = 1,
    page_size: int = 5,
    user_id: Optional[str] = None,
) -> dict:
    """
    Search live job postings across recruitment boards via Tavily Web Search and upsert parsed JDs into DB.
    Returns a compact dict with discovered job items and persisted UUIDs.
    """
    return _execute_job_search_tool(
        target_role=target_role,
        location=location,
        experience_level=experience_level,
        employment_type=employment_type,
        skills=skills,
        skills_match_mode=skills_match_mode,
        remote=remote,
        min_salary=min_salary,
        max_salary=max_salary,
        salary_currency=salary_currency,
        use_candidate_profile=use_candidate_profile,
        search_mode="web",
        page=page,
        page_size=page_size,
        user_id=user_id,
    )
