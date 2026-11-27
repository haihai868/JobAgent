import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class JobSearchRequest(BaseModel):
    query: Optional[str] = Field(None, description="Job title or search keyword alias")
    target_role: Optional[str] = Field(None, description="Job title or search keyword")
    location: Optional[str] = Field(None, description="Work location")
    experience_level: Optional[str] = Field(None, description="Experience level (intern, junior, etc.)")
    employment_type: Optional[str] = Field(None, description="Employment type (Full-time, Part-time, etc.)")
    skills: Optional[List[str]] = Field(default_factory=list, description="List of skills to filter by")
    remote: Optional[bool] = Field(None, description="Filter for remote jobs")
    use_candidate_profile: bool = Field(False, description="Automatically apply criteria from Candidate Profile")
    search_mode: Literal["db", "web", "hybrid"] = Field(
        default="db",
        description="Search source mode: 'db' (local DB), 'web' (Tavily web discovery), or 'hybrid' (DB + auto web fallback)",
    )
    page: int = Field(1, ge=1, description="Page number (starting from 1)")
    page_size: int = Field(20, ge=1, le=100, description="Number of results per page")


class JobItemResponse(BaseModel):
    id: uuid.UUID
    title: str
    company: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    is_remote: bool = False
    description_snippet: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    source: str
    url: Optional[str] = None
    published_at: Optional[datetime] = None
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
    description: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    experience_requirements: Dict[str, Any] = Field(default_factory=dict)
    source: str
    url: Optional[str] = None
    published_at: Optional[datetime] = None
    is_saved: bool = False

    model_config = ConfigDict(from_attributes=True)
