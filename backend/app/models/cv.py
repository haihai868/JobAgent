import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Uuid
from sqlalchemy.orm import relationship
from app.core.database import Base


class CV(Base):
    """
    Model managing user CV files.
    DESIGN NOTES:
    - A user can upload multiple CVs (1 - N).
    - CV and CandidateProfile are independent entities with no direct relation in the database.
    - Deleting a CV does not affect or delete the user's CandidateProfile.
    """
    __tablename__ = "cvs"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(1024), nullable=False)
    file_type = Column(String(50), nullable=False)  # pdf, docx
    file_size = Column(Integer, nullable=False)     # bytes
    status = Column(String(50), default="UPLOADED", nullable=False)  # UPLOADED, PROCESSING, COMPLETED, FAILED
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    user = relationship("User", back_populates="cvs")
