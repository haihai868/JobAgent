import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.deps import get_current_user_optional, get_current_user
from app.models.user import User
from app.schemas.analysis import (
    MatchAnalysisRequest,
    MatchAnalysisResponse,
    SkillGapAnalysisRequest,
    SkillGapAnalysisResponse,
    JobComparisonRequest,
    JobComparisonResponse,
    CVDraftRequest,
    CVDraftResponse,
)
from app.services.analysis_service import AnalysisService

router = APIRouter(prefix="/analysis", tags=["AI Job Analysis & Comparison"])


@router.post("/match", response_model=MatchAnalysisResponse)
def analyze_candidate_job_match(
    request: MatchAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    AG-12: Analyze Candidate–Job Match.
    Calculates overall Match Score (%), matched and missing skills, key strengths, and tailored advice.
    """
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để phân tích mức độ phù hợp với hồ sơ của bạn."
        )
    return AnalysisService.analyze_match(db, current_user.id, request.job_id)


@router.post("/skill-gap", response_model=SkillGapAnalysisResponse)
def analyze_job_skill_gap(
    request: SkillGapAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    AG-13: Deep-dive Skill Gap Analysis.
    Identifies missing required and preferred skills, categorizes them by importance, and proposes an actionable learning plan.
    """
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để phân tích lỗ hổng kỹ năng."
        )
    return AnalysisService.analyze_skill_gap(db, current_user.id, request.job_id)


@router.post("/compare", response_model=JobComparisonResponse)
def compare_multiple_jobs(
    request: JobComparisonRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    AG-14: Multi-Job Comparative Evaluation.
    Evaluates 2 to 5 job postings side-by-side against candidate profile, ranking them by match score.
    """
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để thực hiện so sánh nhiều công việc."
        )
    return AnalysisService.compare_multiple_jobs(db, current_user.id, request.job_ids)


@router.post("/generate-cv", response_model=CVDraftResponse)
def generate_cv_draft(
    request: CVDraftRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    AG-17: Generate a structured and ATS-compliant CV draft.
    Supports generating from Candidate Profile, from natural language descriptions,
    or a combination of both, optionally tailored for a specific job.
    """
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để sinh bản thảo CV cá nhân."
        )
    return AnalysisService.generate_cv_draft(
        db,
        current_user.id,
        target_job_id=request.target_job_id,
        natural_language_input=request.natural_language_input,
        language=request.language or "vi",
    )

