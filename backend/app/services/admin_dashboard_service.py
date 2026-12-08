from datetime import datetime, timedelta, timezone
from typing import Dict, List
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.admin import SystemLog
from app.models.chat_history import ConversationMessage, ConversationThread
from app.models.cv import CV
from app.models.job import Job
from app.models.taxonomy import TaxonomySkill
from app.models.user import User, UserRole
from app.schemas.admin import (
    AdminAIActivityKPI,
    AdminCVsKPI,
    AdminDashboardKPIs,
    AdminDashboardOverviewResponse,
    AdminFailedCVPreview,
    AdminJobsKPI,
    AdminOperationalAlerts,
    AdminSystemErrorPreview,
    AdminTrendPoint,
    AdminUsersKPI,
)
from app.services.ai_telemetry_service import AITelemetryService


def _to_utc_date_key(dt: datetime) -> str:
    if dt.tzinfo is None:
        return dt.strftime("%Y-%m-%d")
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")


class AdminDashboardService:
    """Aggregates real-time operational KPIs, daily trends, and alerts from the 15 active tables."""

    @classmethod
    def get_overview(cls, db: Session, window_days: int = 7) -> AdminDashboardOverviewResponse:
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        window_start = today_start - timedelta(days=window_days - 1)

        # 1. Users KPIs
        total_users = db.query(func.count(User.id)).scalar() or 0
        new_users_in_window = (
            db.query(func.count(User.id)).filter(User.created_at >= window_start).scalar() or 0
        )
        active_users = (
            db.query(func.count(User.id)).filter(User.is_active.is_(True)).scalar() or 0
        )
        locked_users = total_users - active_users
        admin_users = (
            db.query(func.count(User.id)).filter(User.role == UserRole.ADMIN.value).scalar() or 0
        )

        # 2. CVs KPIs
        cv_status_rows = (
            db.query(CV.status, func.count(CV.id)).group_by(CV.status).all()
        )
        cv_by_status: Dict[str, int] = {(row[0] or "").upper(): int(row[1]) for row in cv_status_rows}
        total_cvs = sum(cv_by_status.values())
        completed_cvs = cv_by_status.get("COMPLETED", 0)
        failed_cvs = cv_by_status.get("FAILED", 0)
        processing_cvs = cv_by_status.get("PROCESSING", 0) + cv_by_status.get("UPLOADED", 0)
        completed_rate_pct = round((completed_cvs / total_cvs) * 100.0, 1) if total_cvs > 0 else 100.0

        # 3. Jobs KPIs (live lifecycle counts from IMP-37)
        job_status_rows = (
            db.query(Job.status, func.count(Job.id)).group_by(Job.status).all()
        )
        job_by_status: Dict[str, int] = {(row[0] or "ACTIVE").upper(): int(row[1]) for row in job_status_rows}
        total_jobs = sum(job_by_status.values())
        active_jobs = job_by_status.get("ACTIVE", 0)
        hidden_jobs = job_by_status.get("HIDDEN", 0)
        expired_jobs = job_by_status.get("EXPIRED", 0)
        salaried_jobs = (
            db.query(func.count(Job.id))
            .filter(or_(Job.salary_min.isnot(None), Job.salary_max.isnot(None)))
            .scalar()
            or 0
        )
        negotiable_jobs = max(0, total_jobs - salaried_jobs)
        remote_jobs = (
            db.query(func.count(Job.id)).filter(Job.is_remote.is_(True)).scalar() or 0
        )

        # 4. AI Conversation Activity KPIs (forward-compatible telemetry block for IMP-39)
        total_threads = db.query(func.count(ConversationThread.id)).scalar() or 0
        messages_in_window = (
            db.query(func.count(ConversationMessage.id))
            .filter(ConversationMessage.created_at >= window_start)
            .scalar()
            or 0
        )
        active_chat_users_in_window = (
            db.query(func.count(func.distinct(ConversationThread.user_id)))
            .join(ConversationMessage, ConversationMessage.thread_ref_id == ConversationThread.id)
            .filter(ConversationMessage.created_at >= window_start)
            .scalar()
            or 0
        )

        # 5. Daily Trend Series (guaranteed contiguous window_days points)
        day_keys: List[str] = [
            (window_start + timedelta(days=offset)).strftime("%Y-%m-%d")
            for offset in range(window_days)
        ]
        trends_map: Dict[str, Dict[str, int]] = {
            dk: {"new_users": 0, "cv_uploads": 0, "cv_failed": 0, "chat_messages": 0}
            for dk in day_keys
        }

        for (created_at,) in db.query(User.created_at).filter(User.created_at >= window_start).all():
            if created_at is not None:
                dk = _to_utc_date_key(created_at)
                if dk in trends_map:
                    trends_map[dk]["new_users"] += 1

        for created_at, status in (
            db.query(CV.created_at, CV.status).filter(CV.created_at >= window_start).all()
        ):
            if created_at is not None:
                dk = _to_utc_date_key(created_at)
                if dk in trends_map:
                    trends_map[dk]["cv_uploads"] += 1
                    if (status or "").upper() == "FAILED":
                        trends_map[dk]["cv_failed"] += 1

        for (created_at,) in (
            db.query(ConversationMessage.created_at)
            .filter(ConversationMessage.created_at >= window_start)
            .all()
        ):
            if created_at is not None:
                dk = _to_utc_date_key(created_at)
                if dk in trends_map:
                    trends_map[dk]["chat_messages"] += 1

        trends = [
            AdminTrendPoint(
                date=dk,
                new_users=trends_map[dk]["new_users"],
                cv_uploads=trends_map[dk]["cv_uploads"],
                cv_failed=trends_map[dk]["cv_failed"],
                chat_messages=trends_map[dk]["chat_messages"],
            )
            for dk in day_keys
        ]

        # 6. Operational Alerts
        pending_ai_skills_count = (
            db.query(func.count(TaxonomySkill.id))
            .filter(TaxonomySkill.source == "AI_EXTRACTED")
            .scalar()
            or 0
        )

        recent_errors = (
            db.query(SystemLog)
            .filter(SystemLog.level.in_(["ERROR", "CRITICAL"]))
            .order_by(SystemLog.created_at.desc())
            .limit(5)
            .all()
        )
        recent_error_items = [
            AdminSystemErrorPreview.model_validate(err) for err in recent_errors
        ]

        recent_failed_cv_rows = (
            db.query(CV, User.email)
            .outerjoin(User, User.id == CV.user_id)
            .filter(CV.status == "FAILED")
            .order_by(CV.created_at.desc())
            .limit(5)
            .all()
        )
        recent_failed_cv_items = [
            AdminFailedCVPreview(
                id=cv_obj.id,
                user_id=cv_obj.user_id,
                user_email=email,
                file_name=cv_obj.file_name,
                file_type=cv_obj.file_type,
                file_size=cv_obj.file_size,
                status=cv_obj.status,
                error_code=cv_obj.error_code,
                error_message=cv_obj.error_message,
                retry_count=int(cv_obj.retry_count or 0),
                created_at=cv_obj.created_at,
            )
            for cv_obj, email in recent_failed_cv_rows
        ]

        return AdminDashboardOverviewResponse(
            window_days=window_days,
            generated_at=now,
            kpis=AdminDashboardKPIs(
                users=AdminUsersKPI(
                    total_users=total_users,
                    new_users_in_window=new_users_in_window,
                    active_users=active_users,
                    locked_users=locked_users,
                    admin_users=admin_users,
                ),
                cvs=AdminCVsKPI(
                    total_cvs=total_cvs,
                    completed_cvs=completed_cvs,
                    failed_cvs=failed_cvs,
                    processing_cvs=processing_cvs,
                    completed_rate_pct=completed_rate_pct,
                ),
                jobs=AdminJobsKPI(
                    total_jobs=total_jobs,
                    active_jobs=active_jobs,
                    hidden_jobs=hidden_jobs,
                    expired_jobs=expired_jobs,
                    salaried_jobs=salaried_jobs,
                    negotiable_jobs=negotiable_jobs,
                    remote_jobs=remote_jobs,
                ),
                ai_activity=AdminAIActivityKPI(
                    total_threads=total_threads,
                    messages_in_window=messages_in_window,
                    active_chat_users_in_window=active_chat_users_in_window,
                    telemetry=AITelemetryService.get_dashboard_telemetry_summary(
                        db, window_start=window_start
                    ),
                ),
            ),
            trends=trends,
            alerts=AdminOperationalAlerts(
                pending_ai_skills_count=pending_ai_skills_count,
                recent_system_errors=recent_error_items,
                recent_failed_cvs=recent_failed_cv_items,
            ),
        )
