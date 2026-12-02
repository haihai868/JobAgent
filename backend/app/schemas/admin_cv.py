import uuid
from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


CVStatusLiteral = Literal["UPLOADED", "PROCESSING", "COMPLETED", "FAILED"]


class AdminCVSummary(BaseModel):
    total: int
    completed: int
    failed: int
    processing: int
    completed_rate_pct: float
    avg_duration_ms: Optional[float] = None


class AdminCVItem(BaseModel):
    """Privacy-First CV technical diagnostics metadata. Never exposes file_path or CV text."""
    id: uuid.UUID
    user_id: uuid.UUID
    user_email: Optional[str] = None
    file_name: str
    file_type: str
    file_size: int
    status: str
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    processing_duration_ms: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class AdminCVListResponse(BaseModel):
    summary: AdminCVSummary
    items: List[AdminCVItem]
    total_items: int
    page: int
    page_size: int
    total_pages: int


class AdminCVRetryRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=500)


class AdminCVRetryResponse(BaseModel):
    cv: AdminCVItem
    succeeded: bool
    message: str


class AdminCVBatchRetryRequest(BaseModel):
    error_code: Optional[str] = Field(None, max_length=64)
    limit: int = Field(default=50, ge=1, le=100)
    reason: Optional[str] = Field(None, max_length=500)


class AdminCVBatchRetryItemResult(BaseModel):
    cv_id: uuid.UUID
    file_name: str
    succeeded: bool
    status: str
    error_code: Optional[str] = None


class AdminCVBatchRetryResponse(BaseModel):
    attempted_count: int
    succeeded_count: int
    still_failed_count: int
    results: List[AdminCVBatchRetryItemResult] = Field(default_factory=list)
    message: str
