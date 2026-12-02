import uuid
from datetime import datetime, timezone
from enum import Enum
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, Uuid
from sqlalchemy.orm import relationship
from app.core.database import Base


class CVErrorCode(str, Enum):
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    PDF_ENCRYPTED = "PDF_ENCRYPTED"
    CORRUPT_PDF = "CORRUPT_PDF"
    CORRUPT_DOCX = "CORRUPT_DOCX"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    EXTRACTION_ERROR = "EXTRACTION_ERROR"
    PARSE_ERROR = "PARSE_ERROR"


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
    error_code = Column(String(64), nullable=True, index=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, server_default="0", nullable=False)
    processing_duration_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    user = relationship("User", back_populates="cvs")
