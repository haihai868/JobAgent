import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, DateTime, JSON, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base

JsonType = JSON().with_variant(JSONB(), "postgresql")


class Job(Base):
    """
    Model storing and caching job postings retrieved from external sources.
    """
    __tablename__ = "jobs"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    source = Column(String(255), nullable=False, default="external")
    external_id = Column(String(255), nullable=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    company = Column(String(255), nullable=False, index=True)
    location = Column(String(255), nullable=True, index=True)
    employment_type = Column(String(100), nullable=True)  # Full-time, Internship, Part-time
    is_remote = Column(Boolean, default=False, nullable=False)
    description = Column(Text, nullable=True)
    
    # Skills & Requirements
    required_skills = Column(JsonType, default=list, nullable=False)
    preferred_skills = Column(JsonType, default=list, nullable=False)
    experience_requirements = Column(JsonType, default=dict, nullable=False)

    # Pre-normalized Open AI/IT Taxonomy fields for Single-SQL search
    role_id = Column(String(100), nullable=True, index=True)
    canonical_skills = Column(JsonType, default=list, nullable=False)

    url = Column(String(1024), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    retrieved_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    saved_records = relationship("SavedJob", back_populates="job", cascade="all, delete-orphan")
