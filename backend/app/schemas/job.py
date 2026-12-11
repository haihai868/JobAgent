import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class JobSearchRequest(BaseModel):
    query: Optional[str] = Field(None, description="Job title or search keyword alias")
    target_role: Optional[str] = Field(None, description="Job title or search keyword")
    location: Optional[str] = Field(None, description="Work location")
    experience_level: Optional[str] = Field(None, description="Experience level (intern, junior, etc.)")
    employment_type: Optional[str] = Field(None, description="Employment type (Full-time, Part-time, etc.)")
    skills: Optional[List[str]] = Field(default_factory=list, description="List of skills to filter by")
    skills_match_mode: Literal["all", "any"] = Field(
        default="any",
        description="How multiple skills are matched: 'all' requires every listed skill (AND), 'any' matches at least one skill (OR).",
    )
    remote: Optional[bool] = Field(None, description="Filter for remote jobs")
    min_salary: Optional[int] = Field(None, ge=0, description="Minimum monthly salary filter in salary_currency")
    max_salary: Optional[int] = Field(None, ge=0, description="Maximum monthly salary filter in salary_currency")
    salary_currency: Optional[Literal["VND", "USD"]] = Field(
        None,
        description="Currency unit for salary filter ('VND' or 'USD'; defaults to 'VND' when min/max salary is set)",
    )
    use_candidate_profile: bool = Field(False, description="Automatically apply criteria from Candidate Profile")
    search_mode: Literal["db", "web", "hybrid"] = Field(
        default="db",
        description="Search source mode: 'db' (local DB), 'web' (Tavily web discovery), or 'hybrid' (DB + auto web fallback)",
    )
    page: int = Field(1, ge=1, description="Page number (starting from 1)")
    page_size: int = Field(20, ge=1, le=100, description="Number of results per page")

    @field_validator("salary_currency", mode="before")
    @classmethod
    def normalize_salary_currency(cls, v: Any) -> Any:
        if isinstance(v, str):
            cleaned = v.strip().upper()
            return cleaned or None
        return v

    @model_validator(mode="after")
    def validate_salary_bounds(self) -> "JobSearchRequest":
        if self.min_salary is not None and self.max_salary is not None and self.min_salary > self.max_salary:
            raise ValueError("min_salary cannot be greater than max_salary.")
        return self


class JobItemResponse(BaseModel):
    id: uuid.UUID
    title: str
    company: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    is_remote: bool = False
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    salary_range: Optional[str] = None
    description_snippet: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    source: str
    url: Optional[str] = None
    published_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    is_saved: bool = False

    model_config = ConfigDict(from_attributes=True)


class JobSearchResponse(BaseModel):
    items: List[JobItemResponse]
    total_items: int
    page: int
    page_size: int
    total_pages: int


class CompactJobItem(BaseModel):
    """Compact job representation specifically projected for LLM ToolMessage (Tier-1 Payload)."""
    id: uuid.UUID
    title: str
    company: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    is_remote: bool = False
    salary_range: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    description_snippet: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class CompactJobSearchResponse(BaseModel):
    """Compact search response container for Agent Tool."""
    items: List[CompactJobItem]
    total_items: int
    page: int
    page_size: int
    total_pages: int


class JobDetailResponse(BaseModel):
    id: uuid.UUID
    title: str
    company: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    is_remote: bool = False
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    salary_range: Optional[str] = None
    description: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    experience_requirements: Dict[str, Any] = Field(default_factory=dict)
    source: str
    url: Optional[str] = None
    published_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    is_saved: bool = False

    model_config = ConfigDict(from_attributes=True)
