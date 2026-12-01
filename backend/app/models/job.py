import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Uuid
from sqlalchemy.orm import relationship
from app.core.database import Base, JsonType


def format_salary_range(
    salary_min: Optional[int],
    salary_max: Optional[int],
    salary_currency: Optional[str] = "VND",
) -> Optional[str]:
    """Format numeric salary bounds into a clean human-readable range string."""
    if salary_min is None and salary_max is None:
        return None

    curr = (salary_currency or "VND").strip().upper()
    if curr == "VND":
        def _fmt_num(val: int) -> str:
            if val >= 1_000_000:
                millions = val / 1_000_000
                return f"{millions:.1f}".rstrip("0").rstrip(".")
            return f"{val:,}"

        both_millions = (
            (salary_min is None or salary_min >= 1_000_000)
            and (salary_max is None or salary_max >= 1_000_000)
        )
        unit = "triệu VND" if both_millions else "VND"
        if salary_min is not None and salary_max is not None:
            if salary_min == salary_max:
                return f"{_fmt_num(salary_min)} {unit}"
            return f"{_fmt_num(salary_min)} - {_fmt_num(salary_max)} {unit}"
        if salary_min is not None:
            return f"Từ {_fmt_num(salary_min)} {unit}"
        return f"Đến {_fmt_num(salary_max)} {unit}"

    if curr == "USD":
        if salary_min is not None and salary_max is not None:
            if salary_min == salary_max:
                return f"${salary_min:,}"
            return f"${salary_min:,} - ${salary_max:,}"
        if salary_min is not None:
            return f"Từ ${salary_min:,}"
        return f"Đến ${salary_max:,}"

    if salary_min is not None and salary_max is not None:
        if salary_min == salary_max:
            return f"{salary_min:,} {curr}"
        return f"{salary_min:,} - {salary_max:,} {curr}"
    if salary_min is not None:
        return f"Từ {salary_min:,} {curr}"
    return f"Đến {salary_max:,} {curr}"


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

    # Structured salary fields (formatted dynamically via `salary_range` property)
    salary_min = Column(Integer, nullable=True, index=True)
    salary_max = Column(Integer, nullable=True, index=True)
    salary_currency = Column(String(16), nullable=True, default="VND")
    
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

    @property
    def salary_range(self) -> Optional[str]:
        return format_salary_range(self.salary_min, self.salary_max, self.salary_currency)
