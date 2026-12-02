from enum import IntEnum
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.admin import AdminDashboardOverviewResponse
from app.services.admin_dashboard_service import AdminDashboardService

router = APIRouter(prefix="/dashboard", tags=["Admin Dashboard"])


class DashboardWindowDays(IntEnum):
    SEVEN = 7
    THIRTY = 30


@router.get("/overview", response_model=AdminDashboardOverviewResponse)
def get_admin_dashboard_overview(
    days: DashboardWindowDays = Query(
        default=DashboardWindowDays.SEVEN,
        description="Trend window length in days (7 or 30)",
    ),
    db: Session = Depends(get_db),
):
    """Return real-time KPIs, daily trends (7/30 days), and operational alerts."""
    return AdminDashboardService.get_overview(db, window_days=int(days))
