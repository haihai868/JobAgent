from typing import Optional
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.services.admin_guards import AntiLockoutGuard

router = APIRouter()


class AdminHealthResponse(BaseModel):
    status: str
    admin_id: str
    admin_email: str
    role: str
    active_admin_count: int
    environment: str
    request_id: Optional[str] = None


@router.get("/health", response_model=AdminHealthResponse)
def admin_health(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Minimal RBAC-protected endpoint verifying Admin access and platform readiness."""
    return AdminHealthResponse(
        status="ok",
        admin_id=str(current_admin.id),
        admin_email=current_admin.email,
        role=current_admin.role,
        active_admin_count=AntiLockoutGuard.count_active_admins(db),
        environment=settings.ENVIRONMENT,
        request_id=getattr(request.state, "request_id", None),
    )
