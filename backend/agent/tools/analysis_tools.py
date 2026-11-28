import logging
import uuid
from typing import Annotated, List, Dict, Any, Optional
from langchain_core.tools import tool
from pydantic import Field

from app.core.database import acquire_db_session, release_db_session
from app.core.exceptions import AppError
from app.services.analysis_service import AnalysisService

logger = logging.getLogger(__name__)


UUID_USER_DESC = "Valid UUID string of the candidate user (from Current user ID in context). Never fabricate."
UUID_JOB_DESC = (
    "Valid UUID string of the target job posting (from search_ctx, resolved jobs, or [job_id: ...] in context). "
    "NEVER invent slugs, job titles, or company names."
)


def _parse_uuid_or_error(raw_value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(raw_value).strip())
    except (ValueError, TypeError, AttributeError):
        raise ValueError(f"{label} không đúng định dạng UUID hợp lệ ('{raw_value}').")


@tool(description="Analyze the fit and match score between a candidate profile and a specific job posting by valid job UUID.")
def analyze_candidate_job_match(
    user_id: Annotated[str, Field(description=UUID_USER_DESC)],
    job_id: Annotated[str, Field(description=UUID_JOB_DESC)],
) -> dict:
    """
    AG-12: Evaluates Candidate-Job Match Score (0-100%), strengths, missing skills, and personalized advice.
    """
    db, should_close = acquire_db_session()
    try:
        uid = _parse_uuid_or_error(user_id, "Mã người dùng (user_id)")
        jid = _parse_uuid_or_error(job_id, "Mã công việc (job_id)")
        result = AnalysisService.analyze_match(db, uid, jid)
        return result.model_dump(mode="json")
    except ValueError as exc:
        return {"error": str(exc)}
    except AppError as exc:
        return {"error": exc.message}
    except Exception:
        logger.exception("analyze_candidate_job_match_failed")
        return {"error": "Không thể phân tích độ phù hợp công việc vào lúc này."}
    finally:
        release_db_session(db, should_close)


@tool(description="Perform a detailed skill gap analysis identifying critical, important, and nice-to-have gaps with an action plan.")
def analyze_job_skill_gap(
    user_id: Annotated[str, Field(description=UUID_USER_DESC)],
    job_id: Annotated[str, Field(description=UUID_JOB_DESC)],
) -> dict:
    """
    AG-13: Identifies missing skills categorized by criticality with recommended study/practice steps.
    """
    db, should_close = acquire_db_session()
    try:
        uid = _parse_uuid_or_error(user_id, "Mã người dùng (user_id)")
        jid = _parse_uuid_or_error(job_id, "Mã công việc (job_id)")
        result = AnalysisService.analyze_skill_gap(db, uid, jid)
        return result.model_dump(mode="json")
    except ValueError as exc:
        return {"error": str(exc)}
    except AppError as exc:
        return {"error": exc.message}
    except Exception:
        logger.exception("analyze_job_skill_gap_failed")
        return {"error": "Không thể phân tích lỗ hổng kỹ năng vào lúc này."}
    finally:
        release_db_session(db, should_close)


@tool(description="Compare 2 to 5 job postings side-by-side against the candidate profile to determine the best choice.")
def compare_jobs_for_candidate(
    user_id: Annotated[str, Field(description=UUID_USER_DESC)],
    job_ids: Annotated[List[str], Field(description="List of 2 to 5 valid job UUID strings from context. Never invent slugs or names.")],
) -> dict:
    """
    AG-14: Multi-job comparative matrix ranking jobs by suitability and providing strategic application order.
    """
    db, should_close = acquire_db_session()
    try:
        uid = _parse_uuid_or_error(user_id, "Mã người dùng (user_id)")
        parsed_jids = [_parse_uuid_or_error(jid, "Mã công việc (job_id)") for jid in job_ids]
        result = AnalysisService.compare_multiple_jobs(db, uid, parsed_jids)
        return result.model_dump(mode="json")
    except ValueError as exc:
        return {"error": str(exc)}
    except AppError as exc:
        return {"error": exc.message}
    except Exception:
        logger.exception("compare_jobs_for_candidate_failed")
        return {"error": "Không thể so sánh các công việc vào lúc này."}
    finally:
        release_db_session(db, should_close)


@tool(description="Generate an ATS-compliant Markdown CV draft from candidate profile and/or natural language descriptions, optionally tailored for a specific job.")
def generate_cv_draft_tool(
    user_id: Annotated[str, Field(description=UUID_USER_DESC)],
    target_job_id: Annotated[Optional[str], Field(description="Optional valid job UUID string to tailor the CV. Leave None unless targeting a specific job UUID.")] = None,
    natural_language_input: Annotated[Optional[str], Field(description="Optional free-text career background or customization notes.")] = None,
    language: str = "vi"
) -> dict:
    """
    AG-17: Generates a complete, structured Markdown CV.
    Can use existing Candidate Profile, natural language prompt, or both, tailored to a target job.
    """
    db, should_close = acquire_db_session()
    try:
        uid = _parse_uuid_or_error(user_id, "Mã người dùng (user_id)")
        jid = _parse_uuid_or_error(target_job_id, "Mã công việc mục tiêu (target_job_id)") if target_job_id else None
        result = AnalysisService.generate_cv_draft(
            db,
            uid,
            target_job_id=jid,
            natural_language_input=natural_language_input,
            language=language
        )
        return result.model_dump(mode="json")
    except ValueError as exc:
        return {"error": str(exc)}
    except AppError as exc:
        return {"error": exc.message}
    except Exception:
        logger.exception("generate_cv_draft_tool_failed")
        return {"error": "Không thể tạo bản thảo CV vào lúc này."}
    finally:
        release_db_session(db, should_close)

