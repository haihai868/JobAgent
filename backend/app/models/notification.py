import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, DateTime, JSON, Uuid, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base

JsonType = JSON().with_variant(JSONB(), "postgresql")


class Notification(Base):
    """
    Model representing user notifications (N - 1 with User).
    Stores notifications for CV parsing results, job alerts, analysis ready, or system announcements.
    """
    __tablename__ = "notifications"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    type = Column(String(50), default="SYSTEM", nullable=False, index=True)  # SYSTEM, JOB_ALERT, CV_PARSED, MATCH_READY
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    link = Column(String(1024), nullable=True)
    metadata_json = Column("metadata", JsonType, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    read_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    user = relationship("User", back_populates="notifications")

