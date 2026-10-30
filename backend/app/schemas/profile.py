import uuid
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


class EducationItem(BaseModel):
    school: str = Field(..., description="Institution / School name")
    degree: Optional[str] = Field(None, description="Degree / Qualification")
    field_of_study: Optional[str] = Field(None, description="Major / Field of study")
    start_year: Optional[int] = None
    end_year: Optional[int] = None
    gpa: Optional[float] = None


class SkillItem(BaseModel):
    name: str = Field(..., description="Skill name (e.g. Python, Docker)")
    category: Optional[str] = Field("technical", description="technical / soft")
    level: Optional[str] = Field(None, description="junior / intermediate / senior / basic")


class ExperienceItem(BaseModel):
    company: str
    role: Optional[str] = None
    position: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)


class ProjectItem(BaseModel):
    name: str
    role: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)
    url: Optional[str] = None


class CertificationItem(BaseModel):
    name: str
    issuer: Optional[str] = None
    issue_date: Optional[str] = None


class LanguageItem(BaseModel):
    language: str
    proficiency: Optional[str] = None


class CandidateProfileUpdate(BaseModel):
    summary: Optional[str] = None
    target_roles: Optional[List[str]] = None
    educations: Optional[List[EducationItem]] = None
    skills: Optional[List[SkillItem]] = None
    experiences: Optional[List[ExperienceItem]] = None
    projects: Optional[List[ProjectItem]] = None
    certifications: Optional[List[CertificationItem]] = None
    languages: Optional[List[LanguageItem]] = None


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
