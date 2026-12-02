import uuid
from datetime import datetime
from typing import Literal, Optional
from fastapi import APIRouter, Body, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.user import User
from app.schemas.admin_cv import (
    AdminCVBatchRetryRequest,
    AdminCVBatchRetryResponse,
    AdminCVListResponse,
    AdminCVRetryRequest,
    AdminCVRetryResponse,
)
from app.services.admin_cv_service import AdminCVService

router = APIRouter(prefix="/cvs", tags=["Admin CVs"])


def _extract_client_ip(request: Request) -> Optional[str]:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host[:64] if request.client and request.client.host else None


@router.get("", response_model=AdminCVListResponse)
def list_admin_cvs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = Query(default=None, max_length=120),
    cv_status: Optional[Literal["UPLOADED", "PROCESSING", "COMPLETED", "FAILED"]] = Query(
        default=None, alias="status"
    ),
    file_type: Optional[Literal["pdf", "docx"]] = Query(default=None),
    error_code: Optional[str] = Query(default=None, max_length=64),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    sort_by: Literal["created_at", "file_size", "processing_duration_ms", "retry_count"] = Query(
        default="created_at"
    ),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    db: Session = Depends(get_db),
):
    """List privacy-first CV processing metadata and diagnostics summary for admin monitoring."""
    return AdminCVService.list_cvs(
        db,
        page=page,
        page_size=page_size,
        search=search,
        status=cv_status,
        file_type=file_type,
        error_code=error_code,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.post("/retry-failed", response_model=AdminCVBatchRetryResponse)
def retry_failed_admin_cvs(
    request: Request,
    payload: Optional[AdminCVBatchRetryRequest] = Body(default=None),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Batch retry FAILED CVs (preserves CandidateProfile, records CV_RETRY_BATCH audit log)."""
    body = payload or AdminCVBatchRetryRequest()
    return AdminCVService.retry_failed_cvs(
        db,
        actor=current_admin,
        error_code=body.error_code,
        limit=body.limit,
        reason=body.reason,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{cv_id}/retry", response_model=AdminCVRetryResponse)
def retry_single_admin_cv(
    cv_id: uuid.UUID,
    request: Request,
    payload: Optional[AdminCVRetryRequest] = Body(default=None),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Retry parsing pipeline for a single non-completed CV without modifying CandidateProfile."""
    body = payload or AdminCVRetryRequest()
    return AdminCVService.retry_single_cv(
        db,
        cv_id=cv_id,
        actor=current_admin,
        reason=body.reason,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )
