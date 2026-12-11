from enum import IntEnum
from typing import Literal, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.admin_ai import AdminAILogListResponse, AdminAIMetricsResponse
from app.services.ai_telemetry_service import AITelemetryService

router = APIRouter(prefix="/ai", tags=["Admin AI Monitoring"])


class AIMetricsWindowDays(IntEnum):
    SEVEN = 7
    THIRTY = 30


@router.get("/metrics", response_model=AdminAIMetricsResponse)
def get_admin_ai_metrics(
    days: AIMetricsWindowDays = Query(
        default=AIMetricsWindowDays.SEVEN,
        description="Rolling metrics window in days (7 or 30)",
    ),
    provider: Optional[str] = Query(
        default=None,
        max_length=32,
        description="Optional LLM provider filter (e.g. 9router, gemini, openai, deterministic)",
    ),
    db: Session = Depends(get_db),
):
    """Aggregate Chatbot AI calls, token usage, P50/P95 latency, errors, HITL, and feedback metrics."""
    return AITelemetryService.get_metrics(db, window_days=int(days), provider=provider)


@router.get("/logs", response_model=AdminAILogListResponse)
def list_admin_ai_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    days: Optional[int] = Query(default=None, ge=1, le=90),
    exec_status: Optional[Literal["SUCCESS", "INTERRUPTED", "ERROR", "CANCELLED"]] = Query(
        default=None, alias="status"
    ),
    route_type: Optional[Literal["slash", "graph_stateful", "graph_stateless", "hitl_resume"]] = Query(
        default=None
    ),
    llm_provider: Optional[str] = Query(default=None, max_length=32),
    error_type: Optional[str] = Query(default=None, max_length=64),
    hitl_decision: Optional[Literal["PENDING", "APPROVED", "CANCELLED"]] = Query(default=None),
    feedback_rating: Optional[Literal["UP", "DOWN"]] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    sort_by: Literal["created_at", "latency_ms", "total_tokens"] = Query(default="created_at"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    db: Session = Depends(get_db),
):
    """Paginated privacy-first query over ai_agent_logs (never exposes raw chat text)."""
    return AITelemetryService.list_logs(
        db,
        page=page,
        page_size=page_size,
        days=days,
        status=exec_status,
        route_type=route_type,
        llm_provider=llm_provider,
        error_type=error_type,
        hitl_decision=hitl_decision,
        feedback_rating=feedback_rating,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )
