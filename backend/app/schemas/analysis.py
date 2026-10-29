import uuid
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class MatchAnalysisRequest(BaseModel):
    job_id: uuid.UUID = Field(..., description="UUID of the job to analyze against profile")


class SkillGapAnalysisRequest(BaseModel):
    job_id: uuid.UUID = Field(..., description="UUID of the job to analyze skill gaps for")


class JobComparisonRequest(BaseModel):
    job_ids: List[uuid.UUID] = Field(..., min_length=2, max_length=5, description="List of 2 to 5 job UUIDs to compare")


class MatchAnalysisResponse(BaseModel):
    job_id: uuid.UUID
    job_title: str
    company: str
    location: Optional[str] = None
    score: int = Field(..., ge=0, le=100, description="Match score from 0 to 100")
    fit_level: str
    matched_skills: List[str]
    missing_skills: List[str]
    strengths: List[str]
    skill_gaps: List[str]
    advice: str


class SkillGapItem(BaseModel):
    skill: str
    importance: str  # Critical, Important, Nice-to-have
    reason: str
    recommendation: str


class SkillGapAnalysisResponse(BaseModel):
    job_id: uuid.UUID
    job_title: str
    company: str
    overall_score: int
    readiness_timeline: str
    critical_gaps: List[SkillGapItem]
    important_gaps: List[SkillGapItem]
    nice_to_have_gaps: List[SkillGapItem]
    action_plan: List[str]


class JobComparisonItem(BaseModel):
    rank: int
    job_id: uuid.UUID
    job_title: str
    company: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    is_remote: bool = False
    score: int
    fit_level: str
    key_strengths: List[str]
    key_gaps: List[str]


class JobComparisonResponse(BaseModel):
    total_jobs: int
    best_choice: JobComparisonItem
    ranking: List[JobComparisonItem]
    summary_advice: str


class CVDraftRequest(BaseModel):
    target_job_id: Optional[uuid.UUID] = Field(None, description="Optional UUID of target job to tailor CV for")
    natural_language_input: Optional[str] = Field(None, description="Natural language description of skills, experiences, and background")
    language: Optional[str] = Field("vi", description="Language for generated CV: 'vi' or 'en'")


class CVDraftResponse(BaseModel):
    title: str
    markdown_content: str
    target_job_title: Optional[str] = None
    target_company: Optional[str] = None
    highlights: List[str]
    structured_data: Optional[Dict[str, Any]] = None

