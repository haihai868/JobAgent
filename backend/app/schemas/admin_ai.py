import uuid
from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class AgentFeedbackRequest(BaseModel):
    log_id: uuid.UUID
    rating: Literal["UP", "DOWN"]
    comment: Optional[str] = Field(None, max_length=500)


class AgentFeedbackResponse(BaseModel):
    log_id: uuid.UUID
    rating: Literal["UP", "DOWN"]
    comment: Optional[str] = None
    feedback_at: datetime
    message: str


class AIToolCallMetric(BaseModel):
    name: str
    status: Literal["ok", "error"] = "ok"
    duration_ms: int = 0


class AdminAIMetricsSummary(BaseModel):
    total_calls: int
    success_calls: int
    interrupted_calls: int
    error_calls: int
    cancelled_calls: int = 0
    error_rate_pct: float
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int
    avg_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    ttft_p50_ms: Optional[float] = None
    ttft_p95_ms: Optional[float] = None


class AdminAIProviderStat(BaseModel):
    provider: str
    calls: int
    error_calls: int
    total_tokens: int
    avg_latency_ms: float


class AdminAIRouteStat(BaseModel):
    route_type: str
    calls: int
    avg_latency_ms: float


class AdminAIErrorBreakdownItem(BaseModel):
    error_type: str
    count: int


class AdminAIHITLToolStat(BaseModel):
    tool_name: str
    approved: int
    cancelled: int


class AdminAIHITLAnalytics(BaseModel):
    total_decisions: int
    approved_count: int
    cancelled_count: int
    approval_rate_pct: float
    by_tool: List[AdminAIHITLToolStat] = Field(default_factory=list)


class AdminAIFeedbackAnalytics(BaseModel):
    total_feedback: int
    up_count: int
    down_count: int
    satisfaction_rate_pct: float


class AdminAIDailyTrendPoint(BaseModel):
    date: str  # YYYY-MM-DD (UTC)
    calls: int
    errors: int
    total_tokens: int
    avg_latency_ms: float


class AdminAIMetricsResponse(BaseModel):
    window_days: int
    provider_filter: Optional[str] = None
    generated_at: datetime
    summary: AdminAIMetricsSummary
    by_provider: List[AdminAIProviderStat] = Field(default_factory=list)
    by_route: List[AdminAIRouteStat] = Field(default_factory=list)
    error_breakdown: List[AdminAIErrorBreakdownItem] = Field(default_factory=list)
    hitl_analytics: AdminAIHITLAnalytics
    feedback_analytics: AdminAIFeedbackAnalytics
    daily_trends: List[AdminAIDailyTrendPoint] = Field(default_factory=list)


class AdminAILogItem(BaseModel):
    """Privacy-first AI telemetry log entry. Never exposes user query or assistant text."""

    id: uuid.UUID
    request_id: Optional[str] = None
    thread_id: Optional[str] = None
    user_id: Optional[uuid.UUID] = None
    user_email: Optional[str] = None
    route_type: str
    command_or_intent: Optional[str] = None
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    tool_calls: List[AIToolCallMetric] = Field(default_factory=list)
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    latency_ms: int
    ttft_ms: Optional[int] = None
    status: str
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    hitl_tool_name: Optional[str] = None
    hitl_decision: Optional[str] = None
    feedback_rating: Optional[str] = None
    feedback_comment: Optional[str] = None
    feedback_at: Optional[datetime] = None
    langsmith_run_url: Optional[str] = None
    created_at: datetime


class AdminAILogListResponse(BaseModel):
    items: List[AdminAILogItem]
    total_items: int
    page: int
    page_size: int
    total_pages: int
