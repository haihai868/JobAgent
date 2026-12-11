from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.services.smart_job_resolver import JobPickerOption, JobPickerPayload


class ChatRequest(BaseModel):
    query: str
    thread_id: Optional[str] = None


class ChatResponse(BaseModel):
    final_answer: str
    pending_action: Optional[Dict[str, Any]] = None
    clarify_data: Optional[Dict[str, Any]] = None
    fit_analysis: Optional[Dict[str, Any]] = None
    skill_gap_analysis: Optional[Dict[str, Any]] = None
    job_comparison: Optional[Dict[str, Any]] = None
    cv_draft: Optional[Dict[str, Any]] = None
    job_picker: Optional[JobPickerPayload] = None
    referenced_job_ids: Optional[List[str]] = None
    search_context_jobs: Optional[List[JobPickerOption]] = None
    search_context_source: Optional[str] = None
    log_id: Optional[str] = None
    ttft_ms: Optional[int] = None


class ResumeRequest(BaseModel):
    thread_id: str
    resume_value: Any


class ResumeResponse(BaseModel):
    final_answer: str
    log_id: Optional[str] = None


class ThreadSummaryItem(BaseModel):
    thread_id: str
    title: str
    message_count: int
    context_job_count: int
    last_message_preview: str
    updated_at: datetime
    created_at: datetime


class ThreadListResponse(BaseModel):
    threads: List[ThreadSummaryItem]


class HistoryMessageItem(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    payload: Optional[Dict[str, Any]] = None
    created_at: datetime


class ThreadDetailResponse(BaseModel):
    thread_id: str
    title: str
    messages: List[HistoryMessageItem]
    search_context_jobs: List[JobPickerOption] = Field(default_factory=list)
    search_context_source: Optional[str] = None
    updated_at: datetime


class PreferencesUpdateRequest(BaseModel):
    target_roles: Optional[List[str]] = None
    preferred_skills: Optional[List[str]] = None
    preferred_locations: Optional[List[str]] = None
    workplace_type: Optional[str] = None
    min_salary: Optional[int] = None
    career_notes: Optional[List[str]] = None
