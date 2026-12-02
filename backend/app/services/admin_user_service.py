import math
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Literal, Optional
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.admin import AuditLog
from app.models.chat_history import ConversationMessage, ConversationThread
from app.models.cv import CV
from app.models.profile import CandidateProfile
from app.models.refresh_token import RefreshToken
from app.models.saved_job import SavedJob
from app.models.user import User
from app.schemas.admin import (
    AdminAuditLogSummary,
    AdminUserDetailResponse,
    AdminUserListItem,
    AdminUserListResponse,
    AdminUserMetrics,
    AdminUserMutationResponse,
)
from app.services.admin_guards import AntiLockoutGuard
from app.services.audit_service import AuditService


class AdminUserService:
    """Privacy-first user listing, metadata inspection, and atomic RBAC/status administration."""

    @staticmethod
    def _aggregate_counts_for_users(
        db: Session,
        user_ids: List[uuid.UUID],
    ) -> tuple[Dict[uuid.UUID, int], Dict[uuid.UUID, int], Dict[uuid.UUID, int]]:
        if not user_ids:
            return {}, {}, {}

        cv_counts = {
            uid: int(cnt)
            for uid, cnt in (
                db.query(CV.user_id, func.count(CV.id))
                .filter(CV.user_id.in_(user_ids))
                .group_by(CV.user_id)
                .all()
            )
        }
        saved_counts = {
            uid: int(cnt)
            for uid, cnt in (
                db.query(SavedJob.user_id, func.count(SavedJob.id))
                .filter(SavedJob.user_id.in_(user_ids))
                .group_by(SavedJob.user_id)
                .all()
            )
        }
        thread_counts = {
            uid: int(cnt)
            for uid, cnt in (
                db.query(ConversationThread.user_id, func.count(ConversationThread.id))
                .filter(ConversationThread.user_id.in_(user_ids))
                .group_by(ConversationThread.user_id)
                .all()
            )
        }
        return cv_counts, saved_counts, thread_counts

    @classmethod
    def _to_list_item(
        cls,
        user: User,
        cv_count: int,
        saved_jobs_count: int,
        chat_threads_count: int,
    ) -> AdminUserListItem:
        return AdminUserListItem(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            created_at=user.created_at,
            updated_at=user.updated_at,
            cv_count=cv_count,
            saved_jobs_count=saved_jobs_count,
            chat_threads_count=chat_threads_count,
        )

    @classmethod
    def list_users(
        cls,
        db: Session,
        *,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        role: Optional[Literal["USER", "ADMIN"]] = None,
        is_active: Optional[bool] = None,
        sort_by: Literal["created_at", "email", "role"] = "created_at",
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> AdminUserListResponse:
        query = db.query(User)

        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(User.email.ilike(term), User.full_name.ilike(term))
            )
        if role:
            query = query.filter(User.role == role.strip().upper())
        if is_active is not None:
            query = query.filter(User.is_active.is_(is_active))

        total_items = query.count()
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 1

        sort_col = {
            "created_at": User.created_at,
            "email": User.email,
            "role": User.role,
        }.get(sort_by, User.created_at)
        order_expr = sort_col.asc() if sort_order == "asc" else sort_col.desc()

        users = (
            query.order_by(order_expr, User.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        user_ids = [u.id for u in users]
        cv_counts, saved_counts, thread_counts = cls._aggregate_counts_for_users(db, user_ids)

        items = [
            cls._to_list_item(
                u,
                cv_counts.get(u.id, 0),
                saved_counts.get(u.id, 0),
                thread_counts.get(u.id, 0),
            )
            for u in users
        ]
        return AdminUserListResponse(
            items=items,
            total_items=total_items,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @classmethod
    def get_user_detail(cls, db: Session, user_id: uuid.UUID) -> AdminUserDetailResponse:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise NotFoundError("Không tìm thấy tài khoản người dùng.")

        now = datetime.now(timezone.utc)
        thirty_days_ago = now - timedelta(days=30)

        cv_count = db.query(func.count(CV.id)).filter(CV.user_id == user.id).scalar() or 0
        failed_cv_count = (
            db.query(func.count(CV.id))
            .filter(CV.user_id == user.id, CV.status == "FAILED")
            .scalar()
            or 0
        )
        saved_jobs_count = (
            db.query(func.count(SavedJob.id)).filter(SavedJob.user_id == user.id).scalar() or 0
        )
        chat_threads_count = (
            db.query(func.count(ConversationThread.id))
            .filter(ConversationThread.user_id == user.id)
            .scalar()
            or 0
        )
        chat_messages_30d = (
            db.query(func.count(ConversationMessage.id))
            .join(ConversationThread, ConversationMessage.thread_ref_id == ConversationThread.id)
            .filter(
                ConversationThread.user_id == user.id,
                ConversationMessage.created_at >= thirty_days_ago,
            )
            .scalar()
            or 0
        )

        profile = (
            db.query(CandidateProfile.skills)
            .filter(CandidateProfile.user_id == user.id)
            .first()
        )
        has_profile_skills = bool(profile and profile[0])

        active_sessions_count = (
            db.query(func.count(RefreshToken.jti))
            .filter(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > now,
            )
            .scalar()
            or 0
        )

        audit_rows = (
            db.query(AuditLog, User.email)
            .outerjoin(User, User.id == AuditLog.admin_user_id)
            .filter(AuditLog.resource_type == "user", AuditLog.resource_id == str(user.id))
            .order_by(AuditLog.created_at.desc())
            .limit(5)
            .all()
        )
        recent_audit_logs = [
            AdminAuditLogSummary(
                id=log.id,
                admin_user_id=log.admin_user_id,
                admin_email=admin_email,
                action=log.action,
                before_state=log.before_state,
                after_state=log.after_state,
                ip_address=log.ip_address,
                request_id=log.request_id,
                created_at=log.created_at,
            )
            for log, admin_email in audit_rows
        ]

        return AdminUserDetailResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            created_at=user.created_at,
            updated_at=user.updated_at,
            metrics=AdminUserMetrics(
                cv_count=cv_count,
                failed_cv_count=failed_cv_count,
                saved_jobs_count=saved_jobs_count,
                chat_threads_count=chat_threads_count,
                chat_messages_30d=chat_messages_30d,
                has_profile_skills=has_profile_skills,
                active_sessions_count=active_sessions_count,
            ),
            recent_audit_logs=recent_audit_logs,
        )

    @classmethod
    def update_user_status(
        cls,
        db: Session,
        *,
        actor: User,
        target_user_id: uuid.UUID,
        is_active: bool,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminUserMutationResponse:
        target = db.query(User).filter(User.id == target_user_id).first()
        if not target:
            raise NotFoundError("Không tìm thấy tài khoản người dùng.")

        AntiLockoutGuard.assert_can_change_user_status(db, actor, target, is_active)

        cleaned_reason = reason.strip() if reason and reason.strip() else None
        revoked_count = 0

        if target.is_active != is_active:
            before_state = {"is_active": target.is_active}
            target.is_active = is_active

            if not is_active:
                now = datetime.now(timezone.utc)
                revoked_count = (
                    db.query(RefreshToken)
                    .filter(
                        RefreshToken.user_id == target.id,
                        RefreshToken.revoked_at.is_(None),
                    )
                    .update({"revoked_at": now}, synchronize_session=False)
                )

            after_state = {
                "is_active": is_active,
                "revoked_sessions_count": revoked_count,
            }
            if cleaned_reason:
                after_state["reason"] = cleaned_reason

            AuditService.record(
                db,
                admin_user_id=actor.id,
                action="USER_STATUS_UPDATE",
                resource_type="user",
                resource_id=str(target.id),
                before_state=before_state,
                after_state=after_state,
                ip_address=ip_address,
                request_id=request_id,
                commit=False,
            )
            db.commit()
            db.refresh(target)

        cv_c, saved_c, thread_c = cls._aggregate_counts_for_users(db, [target.id])
        msg = (
            f"Đã mở khóa tài khoản {target.email}."
            if is_active
            else f"Đã khóa tài khoản {target.email} và thu hồi {revoked_count} phiên đăng nhập."
        )
        return AdminUserMutationResponse(
            user=cls._to_list_item(
                target,
                cv_c.get(target.id, 0),
                saved_c.get(target.id, 0),
                thread_c.get(target.id, 0),
            ),
            message=msg,
            revoked_sessions_count=revoked_count,
        )

    @classmethod
    def update_user_role(
        cls,
        db: Session,
        *,
        actor: User,
        target_user_id: uuid.UUID,
        role: str,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminUserMutationResponse:
        target = db.query(User).filter(User.id == target_user_id).first()
        if not target:
            raise NotFoundError("Không tìm thấy tài khoản người dùng.")

        normalized_role = AntiLockoutGuard.assert_can_change_user_role(db, actor, target, role)
        cleaned_reason = reason.strip() if reason and reason.strip() else None

        if (target.role or "").upper() != normalized_role:
            before_state = {"role": target.role}
            target.role = normalized_role

            after_state = {"role": normalized_role}
            if cleaned_reason:
                after_state["reason"] = cleaned_reason

            AuditService.record(
                db,
                admin_user_id=actor.id,
                action="USER_ROLE_UPDATE",
                resource_type="user",
                resource_id=str(target.id),
                before_state=before_state,
                after_state=after_state,
                ip_address=ip_address,
                request_id=request_id,
                commit=False,
            )
            db.commit()
            db.refresh(target)

        cv_c, saved_c, thread_c = cls._aggregate_counts_for_users(db, [target.id])
        return AdminUserMutationResponse(
            user=cls._to_list_item(
                target,
                cv_c.get(target.id, 0),
                saved_c.get(target.id, 0),
                thread_c.get(target.id, 0),
            ),
            message=f"Đã cập nhật vai trò của {target.email} thành {normalized_role}.",
            revoked_sessions_count=0,
        )
