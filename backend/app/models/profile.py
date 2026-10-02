import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, JSON, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base

# Support JSONB on PostgreSQL and standard JSON on SQLite
JsonType = JSON().with_variant(JSONB(), "postgresql")


class CandidateProfile(Base):
    """
    Model managing standardized candidate profile.
    DESIGN NOTES:
    - Each user has EXACTLY ONE Profile (user_id is UNIQUE).
    - Profile is completely independent from CVs, with no direct relationship or foreign key to CVs.
    - User can manually edit or choose to update Profile from a CV upon upload.
    - Deleting a CV does not affect this Profile.
    """
    __tablename__ = "candidate_profiles"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    summary = Column(Text, nullable=True)
    
    # Structured fields stored as JSON / JSONB
    target_roles = Column(JsonType, default=list, nullable=False)
    educations = Column(JsonType, default=list, nullable=False)
    skills = Column(JsonType, default=list, nullable=False)
    experiences = Column(JsonType, default=list, nullable=False)
    projects = Column(JsonType, default=list, nullable=False)
    certifications = Column(JsonType, default=list, nullable=False)
    languages = Column(JsonType, default=list, nullable=False)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # 1 - 1 relationship with User
    user = relationship("User", back_populates="profile")
