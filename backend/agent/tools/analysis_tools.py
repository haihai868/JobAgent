import uuid
from typing import List, Dict, Any, Optional
from langchain_core.tools import tool
from fastapi import HTTPException

from app.core.database import SessionLocal, get_db
from app.services.analysis_service import AnalysisService


def _get_db():
    try:
        from app.main import app
        if get_db in app.dependency_overrides:
            return next(app.dependency_overrides[get_db]())
    except Exception:
        pass
    return SessionLocal()


@tool(description="Analyze the fit and match score between a candidate profile and a specific job posting by job ID.")
def analyze_candidate_job_match(user_id: str, job_id: str) -> dict:
    """
    AG-12: Evaluates Candidate-Job Match Score (0-100%), strengths, missing skills, and personalized advice.
    """
    db = _get_db()
    try:
        uid = uuid.UUID(str(user_id))
        jid = uuid.UUID(str(job_id))
        result = AnalysisService.analyze_match(db, uid, jid)
        return result.model_dump(mode="json")
    except HTTPException as exc:
        return {"error": exc.detail}
    except Exception as exc:
        return {"error": f"Failed to analyze job match: {exc}"}
    finally:
        db.close()


@tool(description="Perform a detailed skill gap analysis identifying critical, important, and nice-to-have gaps with an action plan.")
def analyze_job_skill_gap(user_id: str, job_id: str) -> dict:
    """
    AG-13: Identifies missing skills categorized by criticality with recommended study/practice steps.
    """
    db = _get_db()
    try:
        uid = uuid.UUID(str(user_id))
        jid = uuid.UUID(str(job_id))
        result = AnalysisService.analyze_skill_gap(db, uid, jid)
        return result.model_dump(mode="json")
    except HTTPException as exc:
        return {"error": exc.detail}
    except Exception as exc:
        return {"error": f"Failed to analyze skill gaps: {exc}"}
    finally:
        db.close()


@tool(description="Compare 2 to 5 job postings side-by-side against the candidate profile to determine the best choice.")
def compare_jobs_for_candidate(user_id: str, job_ids: List[str]) -> dict:
    """
    AG-14: Multi-job comparative matrix ranking jobs by suitability and providing strategic application order.
    """
    db = _get_db()
    try:
        uid = uuid.UUID(str(user_id))
        parsed_jids = [uuid.UUID(str(jid)) for jid in job_ids]
        result = AnalysisService.compare_multiple_jobs(db, uid, parsed_jids)
        return result.model_dump(mode="json")
    except HTTPException as exc:
        return {"error": exc.detail}
    except Exception as exc:
        return {"error": f"Failed to compare jobs: {exc}"}
    finally:
        db.close()


@tool(description="Generate an ATS-compliant Markdown CV draft from candidate profile and/or natural language descriptions, optionally tailored for a specific job.")
def generate_cv_draft_tool(
    user_id: str,
    target_job_id: Optional[str] = None,
    natural_language_input: Optional[str] = None,
    language: str = "vi"
) -> dict:
    """
    AG-17: Generates a complete, structured Markdown CV.
    Can use existing Candidate Profile, natural language prompt, or both, tailored to a target job.
    """
    db = _get_db()
    try:
        uid = uuid.UUID(str(user_id))
        jid = uuid.UUID(str(target_job_id)) if target_job_id else None
        result = AnalysisService.generate_cv_draft(
            db,
            uid,
            target_job_id=jid,
            natural_language_input=natural_language_input,
            language=language
        )
        return result.model_dump(mode="json")
    except HTTPException as exc:
        return {"error": exc.detail}
    except Exception as exc:
        return {"error": f"Failed to generate CV draft: {exc}"}
    finally:
        db.close()

