import uuid
from datetime import datetime
from typing import Optional, List, Union, Any
from pydantic import BaseModel, ConfigDict, Field, field_validator


class EducationItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    school: str = Field(..., description="Institution / School name")
    degree: Optional[str] = Field(None, description="Degree / Qualification")
    field_of_study: Optional[str] = Field(None, description="Major / Field of study")
    start_year: Optional[int] = None
    end_year: Optional[int] = None
    gpa: Optional[float] = None

    @field_validator("start_year", "end_year", mode="before")
    @classmethod
    def parse_year(cls, v: Any) -> Optional[int]:
        if v == "" or v is None:
            return None
        try:
            return int(v)
        except (ValueError, TypeError):
            return None

    @field_validator("gpa", mode="before")
    @classmethod
    def parse_gpa(cls, v: Any) -> Optional[float]:
        if v == "" or v is None:
            return None
        try:
            return float(v)
        except (ValueError, TypeError):
            return None


class SkillItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = Field(..., description="Original skill display name (e.g. React.js, K8s)")
    canonical_name: Optional[str] = Field(None, description="Normalized canonical name (e.g. react, kubernetes)")
    taxonomy_id: Optional[str] = Field(None, description="Lightcast Open Skill ID (e.g. KS1200364C9C1544)")
    category_id: Optional[str] = Field(None, description="Hierarchical category ID (e.g. frontend_frameworks)")
    category_title: Optional[str] = Field(None, description="Human-readable category title")
    is_hot_tech: bool = Field(False, description="Flag indicating high market demand technology")
    category: Optional[str] = Field("technical", description="technical / soft")
    level: Optional[str] = Field(None, description="junior / intermediate / senior / basic")
    years: Optional[Union[int, float, str]] = None
    source: Optional[str] = Field("LIGHTCAST_OPEN", description="LIGHTCAST_OPEN | COMMUNITY | AI_EXTRACTED")


class ExperienceItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    company: str
    role: Optional[str] = None
    position: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)

    @field_validator("position", mode="before")
    @classmethod
    def parse_position(cls, v: Any, info) -> Optional[str]:
        return str(v) if v is not None else None


class ProjectItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    role: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)
    url: Optional[str] = None


class CertificationItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    issuer: Optional[str] = None
    issue_date: Optional[str] = None


class LanguageItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    language: str
    proficiency: Optional[str] = None


class CandidateProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="allow")

    summary: Optional[str] = None
    target_roles: Optional[List[str]] = None
    educations: Optional[List[Union[EducationItem, dict]]] = None
    skills: Optional[List[Union[SkillItem, dict]]] = None
    experiences: Optional[List[Union[ExperienceItem, dict]]] = None
    projects: Optional[List[Union[ProjectItem, dict]]] = None
    certifications: Optional[List[Union[CertificationItem, dict]]] = None
    languages: Optional[List[Union[LanguageItem, dict]]] = None


class CandidateProfileResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    summary: Optional[str] = None
    target_roles: Optional[List[str]] = Field(default_factory=list)
    educations: Optional[List[dict]] = Field(default_factory=list)
    skills: Optional[List[dict]] = Field(default_factory=list)
    experiences: Optional[List[dict]] = Field(default_factory=list)
    projects: Optional[List[dict]] = Field(default_factory=list)
    certifications: Optional[List[dict]] = Field(default_factory=list)
    languages: Optional[List[dict]] = Field(default_factory=list)
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class OutputProfile(BaseModel):
    summary: Optional[str] = None
    target_roles: Optional[List[str]] = None
    educations: Optional[List[EducationItem]] = None
    skills: Optional[List[SkillItem]] = None
    experiences: Optional[List[ExperienceItem]] = None
    projects: Optional[List[ProjectItem]] = None
    certifications: Optional[List[CertificationItem]] = None
    languages: Optional[List[LanguageItem]] = None
