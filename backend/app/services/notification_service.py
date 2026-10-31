import math
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.notification import Notification
from app.schemas.notification import (
    NotificationResponse,
    NotificationListResponse,
    MarkReadResponse,
    MarkAllReadResponse,
)


class NotificationService:
    @classmethod
    def seed_default_notifications_if_empty(cls, db: Session, user_id: uuid.UUID) -> None:
        """Seed sample notifications for newly created or active users to explore the UI immediately."""
        existing_count = db.query(Notification).filter(Notification.user_id == user_id).count()
        if existing_count > 0:
            return

        sample_notifications = [
            Notification(
                user_id=user_id,
                title="Chào mừng bạn đến với JobAgent!",
                content="Hệ thống trợ lý nghề nghiệp thông minh đã sẵn sàng. Hãy bắt đầu bằng cách tải lên CV hoặc hoàn thiện hồ sơ ứng viên của bạn.",
                type="SYSTEM",
                is_read=False,
                link="/profile",
                metadata_json={"source": "onboarding"},
                created_at=datetime.now(timezone.utc),
            ),
            Notification(
                user_id=user_id,
                title="Gợi ý việc làm mới phù hợp",
                content="Phát hiện vị trí 'Junior Python/FastAPI Developer' tại SmartTech Vietnam phù hợp với hồ sơ kỹ năng của bạn.",
                type="JOB_ALERT",
                is_read=False,
                link="/jobs",
                metadata_json={"target": "job_recommendation"},
                created_at=datetime.now(timezone.utc),
            ),
            Notification(
                user_id=user_id,
                title="Trợ lý AI đã sẵn sàng",
                content="Bạn có thể sử dụng các lệnh nhanh như /match, /gap, /compare hoặc /cv để chuẩn bị phỏng vấn tốt nhất.",
                type="MATCH_READY",
                is_read=True,
                read_at=datetime.now(timezone.utc),
                link="/assistant",
                metadata_json={"feature": "ai_assistant"},
                created_at=datetime.now(timezone.utc),
            ),
        ]
        db.add_all(sample_notifications)
        db.commit()

    @classmethod
    def create_notification(
        cls,
        db: Session,
        user_id: uuid.UUID,
        title: str,
        content: str,
        type: str = "SYSTEM",
        link: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Notification:
        """Create and store a new notification for a specific user (N - 1 relationship)."""
        notification = Notification(
            user_id=user_id,
            title=title,
            content=content,
            type=type,
            link=link,
            metadata_json=metadata or {},
            is_read=False,
            created_at=datetime.now(timezone.utc),
        )
        db.add(notification)
        db.commit()
        db.refresh(notification)
        return notification

    @classmethod
    def list_user_notifications(
        cls,
        db: Session,
        user_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        unread_only: bool = False,
    ) -> NotificationListResponse:
        """Retrieve paginated notifications for the current user."""
        cls.seed_default_notifications_if_empty(db, user_id)

        query = db.query(Notification).filter(Notification.user_id == user_id)
        if unread_only:
            query = query.filter(Notification.is_read.is_(False))

        total_items = query.count()
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 1

        offset = (page - 1) * page_size
        records = (
            query.order_by(Notification.created_at.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        unread_count = (
            db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
            .count()
        )

        return NotificationListResponse(
            items=[NotificationResponse.model_validate(r) for r in records],
            total_items=total_items,
            unread_count=unread_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @classmethod
    def get_unread_count(cls, db: Session, user_id: uuid.UUID) -> int:
        """Count unread notifications for notification bell badge."""
        cls.seed_default_notifications_if_empty(db, user_id)
        return (
            db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
            .count()
        )

    @classmethod
    def mark_as_read(
        cls,
        db: Session,
        user_id: uuid.UUID,
        notification_id: uuid.UUID,
    ) -> Notification:
        """Mark a specific notification as read."""
        notif = (
            db.query(Notification)
            .filter(Notification.id == notification_id, Notification.user_id == user_id)
            .first()
        )
        if not notif:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Thông báo không tồn tại hoặc bạn không có quyền truy cập.",
            )

        if not notif.is_read:
            notif.is_read = True
            notif.read_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(notif)

        return notif

    @classmethod
    def mark_all_as_read(cls, db: Session, user_id: uuid.UUID) -> int:
        """Mark all notifications of the current user as read."""
        unread_records = (
            db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
            .all()
        )
        now = datetime.now(timezone.utc)
        for r in unread_records:
            r.is_read = True
            r.read_at = now

        db.commit()
        return len(unread_records)

    @classmethod
    def delete_notification(
        cls,
        db: Session,
        user_id: uuid.UUID,
        notification_id: uuid.UUID,
    ) -> bool:
        """Delete a notification belonging to the current user."""
        notif = (
            db.query(Notification)
            .filter(Notification.id == notification_id, Notification.user_id == user_id)
            .first()
        )
        if not notif:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Thông báo không tồn tại.",
            )

        db.delete(notif)
        db.commit()
        return True

