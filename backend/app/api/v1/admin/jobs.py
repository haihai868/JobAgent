import uuid
from typing import Literal, Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.user import User
from app.schemas.admin_job import (
    AdminJobBulkImportRequest,
    AdminJobBulkImportResponse,
    AdminJobCreateRequest,
    AdminJobDeleteResponse,
    AdminJobDuplicateGroupsResponse,
    AdminJobExpireOverdueResponse,
    AdminJobItem,
    AdminJobListResponse,
    AdminJobMergeRequest,
    AdminJobMergeResponse,
    AdminJobStatusUpdateRequest,
    AdminJobUpdateRequest,
)
from app.services.admin_job_service import AdminJobService

router = APIRouter(prefix="/jobs", tags=["Admin Jobs"])


def _extract_client_ip(request: Request) -> Optional[str]:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host[:64] if request.client and request.client.host else None


@router.get("", response_model=AdminJobListResponse)
def list_admin_jobs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = Query(default=None, max_length=120),
    job_status: Optional[Literal["ACTIVE", "HIDDEN", "EXPIRED", "DUPLICATE"]] = Query(
        default=None, alias="status"
    ),
    source: Optional[str] = Query(default=None, max_length=100),
    is_remote: Optional[bool] = Query(default=None),
    salary_currency: Optional[Literal["VND", "USD"]] = Query(default=None),
    has_salary: Optional[bool] = Query(default=None),
    sort_by: Literal["created_at", "title", "salary_max"] = Query(default="created_at"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    db: Session = Depends(get_db),
):
    """List jobs for admin moderation with status, salary, remote, and source filters."""
    return AdminJobService.list_jobs(
        db,
        page=page,
        page_size=page_size,
        search=search,
        status=job_status,
        source=source,
        is_remote=is_remote,
        salary_currency=salary_currency,
        has_salary=has_salary,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.post("", response_model=AdminJobItem, status_code=status.HTTP_201_CREATED)
def create_admin_job(
    payload: AdminJobCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Manually create a job posting with salary validation, taxonomy sync, and audit logging."""
    return AdminJobService.create_job(
        db,
        payload=payload,
        actor=current_admin,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/expire-overdue", response_model=AdminJobExpireOverdueResponse)
def expire_overdue_admin_jobs(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Sweep ACTIVE jobs with expires_at < now UTC into EXPIRED status."""
    return AdminJobService.expire_overdue_jobs(
        db,
        actor=current_admin,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/bulk-import", response_model=AdminJobBulkImportResponse)
def bulk_import_admin_jobs(
    payload: AdminJobBulkImportRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Bulk import up to 200 jobs via JSON list or CSV text with duplicate skip/update policy."""
    return AdminJobService.bulk_import_jobs(
        db,
        payload=payload,
        actor=current_admin,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get("/duplicates", response_model=AdminJobDuplicateGroupsResponse)
def list_duplicate_admin_jobs(
    db: Session = Depends(get_db),
):
    """Detect duplicate job clusters by canonical_hash or external_id."""
    return AdminJobService.find_duplicate_groups(db)


@router.post("/merge-duplicates", response_model=AdminJobMergeResponse)
def merge_duplicate_admin_jobs(
    payload: AdminJobMergeRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Atomically merge duplicate jobs into a primary job while preserving user saved_jobs."""
    return AdminJobService.merge_duplicates(
        db,
        payload=payload,
        actor=current_admin,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )


@router.put("/{job_id}", response_model=AdminJobItem)
def update_admin_job(
    job_id: uuid.UUID,
    payload: AdminJobUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Update a job posting and recompute taxonomy fields and canonical_hash."""
    return AdminJobService.update_job(
        db,
        job_id=job_id,
        payload=payload,
        actor=current_admin,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch("/{job_id}/status", response_model=AdminJobItem)
def update_admin_job_status(
    job_id: uuid.UUID,
    payload: AdminJobStatusUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Toggle job visibility/lifecycle status (ACTIVE, HIDDEN, EXPIRED)."""
    return AdminJobService.update_job_status(
        db,
        job_id=job_id,
        status=payload.status,
        reason=payload.reason,
        actor=current_admin,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )


@router.delete("/{job_id}", response_model=AdminJobDeleteResponse)
def delete_admin_job(
    job_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Delete a job posting and record its full before_state in audit_logs."""
    return AdminJobService.delete_job(
        db,
        job_id=job_id,
        actor=current_admin,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )
