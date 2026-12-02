import uuid
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


JobStatusLiteral = Literal["ACTIVE", "HIDDEN", "EXPIRED", "DUPLICATE"]
MutableJobStatusLiteral = Literal["ACTIVE", "HIDDEN", "EXPIRED"]


def _normalize_currency(val: Optional[str]) -> Optional[str]:
    if val is None:
        return "VND"
    cleaned = str(val).strip().upper()
    if not cleaned:
        return "VND"
    if cleaned not in {"VND", "USD"}:
        raise ValueError("salary_currency must be 'VND' or 'USD'.")
    return cleaned


class AdminJobBaseRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    company: str = Field(..., min_length=1, max_length=255)
    location: Optional[str] = Field(None, max_length=255)
    employment_type: Optional[str] = Field("Full-time", max_length=100)
    is_remote: bool = False
    salary_min: Optional[int] = Field(None, ge=0)
    salary_max: Optional[int] = Field(None, ge=0)
    salary_currency: Optional[Literal["VND", "USD"]] = "VND"
    description: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    experience_requirements: Dict[str, Any] = Field(default_factory=dict)
    url: Optional[str] = Field(None, max_length=1024)
    source: str = Field("Admin", min_length=1, max_length=255)
    external_id: Optional[str] = Field(None, max_length=255)
    status: MutableJobStatusLiteral = "ACTIVE"
    expires_at: Optional[datetime] = None

    @field_validator("salary_currency", mode="before")
    @classmethod
    def normalize_salary_currency(cls, v: Any) -> Optional[str]:
        return _normalize_currency(v)

    @field_validator("title", "company", "source", mode="before")
    @classmethod
    def strip_required_text(cls, v: Any) -> str:
        if v is None:
            return ""
        return str(v).strip()

    @model_validator(mode="after")
    def validate_salary_bounds(self) -> "AdminJobBaseRequest":
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_min > self.salary_max
        ):
            raise ValueError("salary_min must be less than or equal to salary_max.")
        return self


class AdminJobCreateRequest(AdminJobBaseRequest):
    pass


class AdminJobUpdateRequest(AdminJobBaseRequest):
    pass


class AdminJobStatusUpdateRequest(BaseModel):
    status: MutableJobStatusLiteral
    reason: Optional[str] = Field(None, max_length=500)


class AdminJobItem(BaseModel):
    id: uuid.UUID
    source: str
    external_id: Optional[str] = None
    title: str
    company: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    is_remote: bool
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    salary_range: Optional[str] = None
    description: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    experience_requirements: Dict[str, Any] = Field(default_factory=dict)
    role_id: Optional[str] = None
    canonical_skills: List[str] = Field(default_factory=list)
    status: str
    expires_at: Optional[datetime] = None
    canonical_hash: Optional[str] = None
    duplicate_of_id: Optional[uuid.UUID] = None
    url: Optional[str] = None
    saved_count: int = 0
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class AdminJobListResponse(BaseModel):
    items: List[AdminJobItem]
    total_items: int
    page: int
    page_size: int
    total_pages: int


class AdminJobDeleteResponse(BaseModel):
    message: str
    deleted_job_id: uuid.UUID
    affected_saved_jobs: int = 0


class AdminJobExpireOverdueResponse(BaseModel):
    expired_count: int
    expired_job_ids: List[uuid.UUID] = Field(default_factory=list)


class AdminJobBulkImportRequest(BaseModel):
    items: Optional[List[Dict[str, Any]]] = None
    csv_content: Optional[str] = None
    on_duplicate: Literal["skip", "update"] = "skip"


class AdminJobBulkImportRowError(BaseModel):
    row_index: int
    title: Optional[str] = None
    error: str


class AdminJobBulkImportResponse(BaseModel):
    total_rows: int
    created_count: int
    updated_count: int
    skipped_count: int
    errors: List[AdminJobBulkImportRowError] = Field(default_factory=list)


class AdminJobDuplicateMember(BaseModel):
    id: uuid.UUID
    title: str
    company: str
    location: Optional[str] = None
    source: str
    external_id: Optional[str] = None
    status: str
    salary_range: Optional[str] = None
    has_salary: bool
    skills_count: int
    description_length: int
    saved_count: int
    created_at: datetime


class AdminJobDuplicateGroup(BaseModel):
    match_type: Literal["canonical_hash", "external_id"]
    match_key: str
    jobs: List[AdminJobDuplicateMember]


class AdminJobDuplicateGroupsResponse(BaseModel):
    total_groups: int
    groups: List[AdminJobDuplicateGroup] = Field(default_factory=list)


class AdminJobMergeRequest(BaseModel):
    primary_job_id: uuid.UUID
    duplicate_job_ids: List[uuid.UUID] = Field(..., min_length=1)
    reason: Optional[str] = Field(None, max_length=500)


class AdminJobMergeResponse(BaseModel):
    primary_job_id: uuid.UUID
    merged_count: int
    migrated_saved_jobs: int
    deduplicated_saved_jobs: int
    message: str
