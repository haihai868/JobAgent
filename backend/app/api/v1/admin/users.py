import uuid
from typing import Literal, Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.user import User
from app.schemas.admin import (
    AdminUpdateUserRoleRequest,
    AdminUpdateUserStatusRequest,
    AdminUserDetailResponse,
    AdminUserListResponse,
    AdminUserMutationResponse,
)
from app.services.admin_user_service import AdminUserService

router = APIRouter(prefix="/users", tags=["Admin Users"])


def _extract_client_ip(request: Request) -> Optional[str]:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host[:64] if request.client and request.client.host else None


@router.get("", response_model=AdminUserListResponse)
def list_admin_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = Query(default=None, max_length=120),
    role: Optional[Literal["USER", "ADMIN"]] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    sort_by: Literal["created_at", "email", "role"] = Query(default="created_at"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    db: Session = Depends(get_db),
):
    """List users with pagination, search, role/status filtering, and aggregated metadata counts."""
    return AdminUserService.list_users(
        db,
        page=page,
        page_size=page_size,
        search=search,
        role=role,
        is_active=is_active,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/{user_id}", response_model=AdminUserDetailResponse)
def get_admin_user_detail(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    """Return privacy-first user metadata and 5 most recent audit log entries targeting this user."""
    return AdminUserService.get_user_detail(db, user_id)


@router.patch("/{user_id}/status", response_model=AdminUserMutationResponse)
def update_admin_user_status(
    user_id: uuid.UUID,
    payload: AdminUpdateUserStatusRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Lock or unlock a user account (revokes active refresh tokens on lock, records audit log)."""
    return AdminUserService.update_user_status(
        db,
        actor=current_admin,
        target_user_id=user_id,
        is_active=payload.is_active,
        reason=payload.reason,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch("/{user_id}/role", response_model=AdminUserMutationResponse)
def update_admin_user_role(
    user_id: uuid.UUID,
    payload: AdminUpdateUserRoleRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Promote or demote a user role (enforces AntiLockoutGuard, records audit log)."""
    return AdminUserService.update_user_role(
        db,
        actor=current_admin,
        target_user_id=user_id,
        role=payload.role,
        reason=payload.reason,
        ip_address=_extract_client_ip(request),
        request_id=getattr(request.state, "request_id", None),
    )
