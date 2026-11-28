import logging
import uuid
from typing import Annotated, Optional, List
from pydantic import BaseModel, Field
from langchain_core.tools import tool

from app.core.database import acquire_db_session, release_db_session
from app.core.exceptions import AppError
from app.schemas.profile import (
    CandidateProfileUpdate,
    CandidateProfileResponse,
    SkillItem,
    EducationItem,
    ExperienceItem,
    ProjectItem,
    CertificationItem,
    LanguageItem,
)
from app.schemas.job import JobDetailResponse
from app.services.job_service import JobService
from app.services.profile_service import ProfileService
from agent.memory import invalidate_long_term_memory_cache

logger = logging.getLogger(__name__)


class UpdateProfileToolInput(BaseModel):
    user_id: str = Field(..., description="UUID of the user whose profile is to be updated")
    summary: Optional[str] = Field(None, description="Professional summary or bio")
    target_roles: Optional[List[str]] = Field(None, description="List of target roles or job titles")
    skills: Optional[List[str]] = Field(None, description="List of skill names (e.g. ['Python', 'FastAPI'])")
    educations: Optional[List[dict]] = Field(None, description="List of education items")
    experiences: Optional[List[dict]] = Field(None, description="List of work experience items")
    projects: Optional[List[dict]] = Field(None, description="List of personal or work projects")
    certifications: Optional[List[dict]] = Field(None, description="List of certifications")
    languages: Optional[List[dict]] = Field(None, description="List of spoken/written languages")


@tool(description="Retrieve the candidate profile for a given user ID.")
def get_user_profile_by_id(
    user_id: Annotated[str, Field(description="Valid UUID string of the candidate user from context. Never fabricate.")]
) -> dict:
    db, should_close = acquire_db_session()
    try:
        uid = uuid.UUID(str(user_id).strip())
        profile = ProfileService.get_or_create_profile(db, uid)
        if not profile:
            return {"error": "Không tìm thấy hồ sơ ứng viên."}
        return CandidateProfileResponse.model_validate(profile).model_dump(mode="json")
    except ValueError:
        return {"error": "Mã người dùng (user_id) không đúng định dạng UUID hợp lệ."}
    except Exception:
        logger.exception("get_user_profile_by_id_failed")
        return {"error": "Không thể tải hồ sơ ứng viên vào lúc này."}
    finally:
        release_db_session(db, should_close)


@tool(description="Retrieve full details for a specific job posting by valid job UUID.")
def get_job_by_id(
    job_id: Annotated[str, Field(description="Valid UUID string of the job posting from search_ctx or [job_id: ...] in context. Never invent slugs or names.")]
) -> dict:
    db, should_close = acquire_db_session()
    try:
        jid = uuid.UUID(str(job_id).strip())
        job = JobService.get_job_by_id(db, jid)
        if not job:
            return {"error": "Không tìm thấy công việc."}
        return JobDetailResponse.model_validate(job).model_dump(mode="json")
    except ValueError:
        return {"error": f"Mã công việc (job_id) '{job_id}' không đúng định dạng UUID hợp lệ."}
    except AppError:
        return {"error": f"Không tìm thấy công việc với mã '{job_id}'."}
    except Exception:
        logger.exception("get_job_by_id_failed")
        return {"error": "Không thể tải chi tiết công việc vào lúc này."}
    finally:
        release_db_session(db, should_close)


@tool(description="Save a job posting to the user's saved jobs list.")
def save_job(
    user_id: Annotated[str, Field(description="Valid UUID string of the candidate user from context.")],
    job_id: Annotated[str, Field(description="Valid UUID string of the job to save (from search_ctx or context). Never invent slugs or names.")],
) -> dict:
    db, should_close = acquire_db_session()
    try:
        uid = uuid.UUID(str(user_id).strip())
        jid = uuid.UUID(str(job_id).strip())
        result = JobService.save_job(db, uid, jid)
        invalidate_long_term_memory_cache(str(uid))
        return result.model_dump(mode="json")
    except ValueError:
        return {"error": "Mã người dùng hoặc mã công việc (job_id) không đúng định dạng UUID hợp lệ."}
    except AppError as exc:
        return {"error": exc.message}
    except Exception:
        logger.exception("save_job_failed")
        return {"error": "Không thể lưu công việc vào lúc này."}
    finally:
        release_db_session(db, should_close)


@tool(description="Remove a job posting from the user's saved jobs list.")
def unsave_job(
    user_id: Annotated[str, Field(description="Valid UUID string of the candidate user from context.")],
    job_id: Annotated[str, Field(description="Valid UUID string of the job to remove (from saved jobs or search_ctx). Never invent slugs or names.")],
) -> dict:
    db, should_close = acquire_db_session()
    try:
        uid = uuid.UUID(str(user_id).strip())
        jid = uuid.UUID(str(job_id).strip())
        result = JobService.unsave_job(db, uid, jid)
        invalidate_long_term_memory_cache(str(uid))
        return result
    except ValueError:
        return {"error": "Mã người dùng hoặc mã công việc (job_id) không đúng định dạng UUID hợp lệ."}
    except AppError as exc:
        return {"error": exc.message}
    except Exception:
        logger.exception("unsave_job_failed")
        return {"error": "Không thể bỏ lưu công việc vào lúc này."}
    finally:
        release_db_session(db, should_close)


@tool(description="Retrieve list of jobs saved by the user.")
def get_saved_jobs(
    user_id: Annotated[str, Field(description="Valid UUID string of the candidate user from context.")],
    page: int = 1,
    page_size: int = 20,
) -> dict:
    db, should_close = acquire_db_session()
    try:
        uid = uuid.UUID(str(user_id))
        result = JobService.list_saved_jobs(db, uid, page=page, page_size=page_size)
        return result.model_dump(mode="json")
    except AppError as exc:
        return {"error": exc.message}
    except Exception:
        logger.exception("get_saved_jobs_failed")
        return {"error": "Không thể tải danh sách việc làm đã lưu."}
    finally:
        release_db_session(db, should_close)


@tool(args_schema=UpdateProfileToolInput, description="Update candidate profile information for a user.")
def update_user_profile_by_id(
    user_id: str,
    summary: Optional[str] = None,
    target_roles: Optional[List[str]] = None,
    skills: Optional[List[str]] = None,
    educations: Optional[List[dict]] = None,
    experiences: Optional[List[dict]] = None,
    projects: Optional[List[dict]] = None,
    certifications: Optional[List[dict]] = None,
    languages: Optional[List[dict]] = None,
) -> dict:
    db, should_close = acquire_db_session()
    try:
        uid = uuid.UUID(str(user_id))

        converted_skills: Optional[List[SkillItem]] = None
        if skills is not None:
            converted_skills = []
            for s in skills:
                if isinstance(s, str):
                    converted_skills.append(SkillItem(name=s))
                elif isinstance(s, dict) and "name" in s:
                    converted_skills.append(SkillItem(**s))

        converted_educations = [EducationItem(**item) for item in educations] if educations is not None else None
        converted_experiences = [ExperienceItem(**item) for item in experiences] if experiences is not None else None
        converted_projects = [ProjectItem(**item) for item in projects] if projects is not None else None
        converted_certifications = [CertificationItem(**item) for item in certifications] if certifications is not None else None
        converted_languages = [LanguageItem(**item) for item in languages] if languages is not None else None

        update_data = CandidateProfileUpdate(
            summary=summary,
            target_roles=target_roles,
            skills=converted_skills,
            educations=converted_educations,
            experiences=converted_experiences,
            projects=converted_projects,
            certifications=converted_certifications,
            languages=converted_languages,
        )

        profile = ProfileService.update_profile(db, uid, update_data)
        invalidate_long_term_memory_cache(str(uid))
        return CandidateProfileResponse.model_validate(profile).model_dump(mode="json")
    except ValueError:
        return {"error": "Mã người dùng (user_id) không đúng định dạng UUID hợp lệ."}
    except AppError as exc:
        return {"error": exc.message}
    except Exception:
        logger.exception("update_user_profile_by_id_failed")
        return {"error": "Không thể cập nhật hồ sơ ứng viên vào lúc này."}
    finally:
        release_db_session(db, should_close)