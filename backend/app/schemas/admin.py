import uuid
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


# ==============================================================================
# Dashboard Overview Schemas (UC-14 / FR-045)
# ==============================================================================


class AdminUsersKPI(BaseModel):
    total_users: int
    new_users_in_window: int
    active_users: int
    locked_users: int
    admin_users: int


class AdminCVsKPI(BaseModel):
    total_cvs: int
    completed_cvs: int
    failed_cvs: int
    processing_cvs: int
    completed_rate_pct: float


class AdminJobsKPI(BaseModel):
    total_jobs: int
    active_jobs: int
    hidden_jobs: int = 0
    expired_jobs: int = 0
    salaried_jobs: int
    negotiable_jobs: int
    remote_jobs: int


class AdminAITelemetrySummary(BaseModel):
    enabled: bool = False
    total_tokens: Optional[int] = None
    avg_latency_ms: Optional[float] = None
    p95_latency_ms: Optional[float] = None
    error_rate_pct: Optional[float] = None


class AdminAIActivityKPI(BaseModel):
    total_threads: int
    messages_in_window: int
    active_chat_users_in_window: int
    telemetry: AdminAITelemetrySummary = Field(default_factory=AdminAITelemetrySummary)


class AdminDashboardKPIs(BaseModel):
    users: AdminUsersKPI
    cvs: AdminCVsKPI
    jobs: AdminJobsKPI
    ai_activity: AdminAIActivityKPI


class AdminTrendPoint(BaseModel):
    date: str  # YYYY-MM-DD (UTC)
    new_users: int
    cv_uploads: int
    cv_failed: int
    chat_messages: int


class AdminSystemErrorPreview(BaseModel):
    id: uuid.UUID
    level: str
    service: str
    message: str
    request_id: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminFailedCVPreview(BaseModel):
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
    created_at: datetime


class AdminOperationalAlerts(BaseModel):
    pending_ai_skills_count: int
    recent_system_errors: List[AdminSystemErrorPreview] = Field(default_factory=list)
    recent_failed_cvs: List[AdminFailedCVPreview] = Field(default_factory=list)


class AdminDashboardOverviewResponse(BaseModel):
    window_days: int
    generated_at: datetime
    kpis: AdminDashboardKPIs
    trends: List[AdminTrendPoint]
    alerts: AdminOperationalAlerts


# ==============================================================================
# User Management Schemas (UC-15 / FR-046)
# ==============================================================================


class AdminUserListItem(BaseModel):
    id: uuid.UUID
    email: str
    full_name: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    cv_count: int = 0
    saved_jobs_count: int = 0
    chat_threads_count: int = 0


class AdminUserListResponse(BaseModel):
    items: List[AdminUserListItem]
    total_items: int
    page: int
    page_size: int
    total_pages: int


class AdminUserMetrics(BaseModel):
    cv_count: int
    failed_cv_count: int
    saved_jobs_count: int
    chat_threads_count: int
    chat_messages_30d: int
    has_profile_skills: bool
    active_sessions_count: int


class AdminAuditLogSummary(BaseModel):
    id: uuid.UUID
    admin_user_id: Optional[uuid.UUID] = None
    admin_email: Optional[str] = None
    action: str
    before_state: Optional[Dict[str, Any]] = None
    after_state: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    request_id: Optional[str] = None
    created_at: datetime


class AdminUserDetailResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    metrics: AdminUserMetrics
    recent_audit_logs: List[AdminAuditLogSummary] = Field(default_factory=list)


class AdminUpdateUserStatusRequest(BaseModel):
    is_active: bool
    reason: Optional[str] = Field(None, max_length=500)


class AdminUpdateUserRoleRequest(BaseModel):
    role: Literal["USER", "ADMIN"]
    reason: Optional[str] = Field(None, max_length=500)


class AdminUserMutationResponse(BaseModel):
    user: AdminUserListItem
    message: str
    revoked_sessions_count: int = 0
