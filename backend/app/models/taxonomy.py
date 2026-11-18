import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, DateTime, ForeignKey, JSON, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base

JsonType = JSON().with_variant(JSONB(), "postgresql")


class TaxonomySkill(Base):
    """
    Model storing normalized skills following Lightcast Open Skills & AI/IT Taxonomy.
    """
    __tablename__ = "taxonomy_skills"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    canonical_name = Column(String(255), unique=True, nullable=False, index=True)
    display_name = Column(String(255), nullable=False)
    taxonomy_id = Column(String(100), nullable=True, index=True)
    skill_type = Column(String(20), nullable=False, default="ST1")
    category_id = Column(String(100), nullable=True, index=True)
    category_title = Column(String(255), nullable=True)
    category = Column(String(50), nullable=False, default="technical")
    is_umbrella = Column(Boolean, default=False, nullable=False)
    is_hot_tech = Column(Boolean, default=False, nullable=False)
    source = Column(String(50), nullable=False, default="LIGHTCAST_OPEN")
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    aliases = relationship("TaxonomyAlias", back_populates="skill", cascade="all, delete-orphan")


class TaxonomyAlias(Base):
    """
    Model storing synonyms, abbreviations, and variations mapping to a TaxonomySkill.
    """
    __tablename__ = "taxonomy_aliases"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    alias_name = Column(String(255), unique=True, nullable=False, index=True)
    raw_alias = Column(String(255), nullable=True)
    skill_id = Column(Uuid, ForeignKey("taxonomy_skills.id", ondelete="CASCADE"), nullable=False, index=True)

    skill = relationship("TaxonomySkill", back_populates="aliases")


class TaxonomyRole(Base):
    """
    Model storing normalized Modern AI & IT Roles Taxonomy.
    """
    __tablename__ = "taxonomy_roles"

    role_id = Column(String(100), primary_key=True)
    title = Column(String(255), nullable=False)
    domain = Column(String(100), nullable=False, index=True)
    alternate_titles = Column(JsonType, default=list, nullable=False)
    core_category_ids = Column(JsonType, default=list, nullable=False)
    source = Column(String(50), nullable=False, default="COMMUNITY")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
