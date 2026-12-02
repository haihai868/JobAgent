from enum import Enum
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime, Uuid
from sqlalchemy.orm import relationship
from app.core.database import Base


class UserRole(str, Enum):
    USER = "USER"
    ADMIN = "ADMIN"


class User(Base):
    __tablename__ = "users"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=True)
    role = Column(
        String(32),
        default=UserRole.USER.value,
        server_default=UserRole.USER.value,
        nullable=False,
        index=True,
    )
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    # A user can upload multiple CVs (1 - N)
    cvs = relationship("CV", back_populates="user", cascade="all, delete-orphan")
    # Each user has exactly one CandidateProfile (1 - 1)
    profile = relationship("CandidateProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    # User can save multiple jobs (1 - N)
    saved_jobs = relationship("SavedJob", back_populates="user", cascade="all, delete-orphan")
    # User can receive multiple notifications (1 - N / N - 1 with User)
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
