import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, String, Text, Uuid
from app.core.database import Base, JsonType


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AuditLog(Base):
    """Immutable audit trail for administrative mutations and bootstrap events."""

    __tablename__ = "audit_logs"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    admin_user_id = Column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False, index=True)
    resource_id = Column(String(128), nullable=True, index=True)
    before_state = Column(JsonType, nullable=True)
    after_state = Column(JsonType, nullable=True)
    ip_address = Column(String(64), nullable=True)
    request_id = Column(String(64), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)


class SystemLog(Base):
    """Application runtime error and operational event log."""

    __tablename__ = "system_logs"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    level = Column(String(20), nullable=False, index=True)  # INFO | WARNING | ERROR | CRITICAL
    service = Column(String(64), nullable=False, index=True)
    message = Column(Text, nullable=False)
    context = Column(JsonType, default=dict, nullable=False)
    request_id = Column(String(64), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)


class SystemConfig(Base):
    """Non-secret runtime configuration overrides layered over .env defaults."""

    __tablename__ = "system_configs"

    key = Column(String(128), primary_key=True)
    value_json = Column(JsonType, nullable=False)
    value_type = Column(String(32), nullable=False)  # string | int | float | bool
    description = Column(Text, nullable=True)
    updated_by = Column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)
