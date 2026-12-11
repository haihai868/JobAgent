import logging
import uuid
from typing import Annotated, Any, Literal, Optional, List
from pydantic import BaseModel, Field
from langchain_core.tools import InjectedToolArg, tool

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
from app.services.taxonomy_service import TaxonomyService, clean_lookup_key
from agent.memory import invalidate_long_term_memory_cache

logger = logging.getLogger(__name__)


class UpdateProfileToolInput(BaseModel):
    user_id: Annotated[Optional[str], InjectedToolArg] = None
    summary: Optional[str] = Field(None, description="Professional summary or bio")
    target_roles: Optional[List[str]] = Field(None, description="Target roles or job titles (merged with existing unless merge_mode='replace')")
    add_target_roles: Optional[List[str]] = Field(None, description="Target roles to ADD while preserving existing target_roles")
    remove_target_roles: Optional[List[str]] = Field(None, description="Target roles to REMOVE while keeping other roles intact")
    skills: Optional[List[str]] = Field(None, description="Skill names (merged with existing unless merge_mode='replace'; prefer add_skills for incremental additions)")
    add_skills: Optional[List[str]] = Field(None, description="Skills to ADD while preserving all existing skills and their metadata (level, years, taxonomy_id). Prefer this when adding skills.")
    remove_skills: Optional[List[str]] = Field(None, description="Skill names to REMOVE from existing skills while keeping all other skills intact.")
    merge_mode: Literal["merge", "replace"] = Field(
        "merge",
        description="Default 'merge' keeps existing skills/target_roles intact when skills/target_roles are provided; set 'replace' ONLY if the user explicitly asks to overwrite the entire list.",
    )
    educations: Optional[List[dict]] = Field(None, description="List of education items")
    experiences: Optional[List[dict]] = Field(None, description="List of work experience items")
    projects: Optional[List[dict]] = Field(None, description="List of personal or work projects")
    certifications: Optional[List[dict]] = Field(None, description="List of certifications")
    languages: Optional[List[dict]] = Field(None, description="List of spoken/written languages")


def _skill_lookup_key(db: Any, item: Any) -> str:
    """Resolve a canonical deduplication key for a string or dict skill item."""
    if isinstance(item, dict):
        canon = str(item.get("canonical_name") or "").strip()
        if canon:
            return clean_lookup_key(canon)
        raw_name = str(item.get("name") or "").strip()
    else:
        raw_name = str(item or "").strip()
    if not raw_name:
        return ""
    dto = TaxonomyService.resolve_skill(raw_name, db=db, allow_ai_learning=False)
    if dto is not None and dto.canonical_name:
        return clean_lookup_key(dto.canonical_name)
    return clean_lookup_key(raw_name)


def _to_skill_item(item: Any) -> Optional[SkillItem]:
    if isinstance(item, SkillItem):
        return item
    if isinstance(item, dict):
        name = str(item.get("name") or "").strip()
        if not name:
            return None
        return SkillItem(**{**item, "name": name})
    name = str(item or "").strip()
    return SkillItem(name=name) if name else None


def _merge_profile_skills(
    db: Any,
    existing_skills: Optional[List[Any]],
    *,
    skills: Optional[List[Any]] = None,
    add_skills: Optional[List[Any]] = None,
    remove_skills: Optional[List[Any]] = None,
    merge_mode: str = "merge",
) -> Optional[List[SkillItem]]:
    """Safely merge or replace candidate skills without dropping existing proficiency metadata."""
    if skills is None and add_skills is None and remove_skills is None:
        return None

    if merge_mode == "replace" and skills is not None and add_skills is None and remove_skills is None:
        replaced: List[SkillItem] = []
        seen_keys: set[str] = set()
        for raw in skills:
            si = _to_skill_item(raw)
            if si is None:
                continue
            key = _skill_lookup_key(db, si.model_dump())
            if key and key in seen_keys:
                continue
            if key:
                seen_keys.add(key)
            replaced.append(si)
        return replaced

    ordered: List[tuple[str, SkillItem]] = []
    index_by_key: dict[str, int] = {}
    for raw in existing_skills or []:
        si = _to_skill_item(raw)
        if si is None:
            continue
        key = _skill_lookup_key(db, si.model_dump())
        if key and key in index_by_key:
            continue
        if key:
            index_by_key[key] = len(ordered)
        ordered.append((key, si))

    if remove_skills:
        remove_keys = {_skill_lookup_key(db, s) for s in remove_skills if str(s or "").strip()}
        remove_keys.discard("")
        if remove_keys:
            ordered = [(k, si) for k, si in ordered if k not in remove_keys]
            index_by_key = {k: idx for idx, (k, _) in enumerate(ordered) if k}

    for raw in list(add_skills or []) + list(skills or []):
        si = _to_skill_item(raw)
        if si is None:
            continue
        key = _skill_lookup_key(db, si.model_dump())
        if key and key in index_by_key:
            if isinstance(raw, dict):
                idx = index_by_key[key]
                existing_dict = ordered[idx][1].model_dump()
                for meta_field in ("level", "years", "category"):
                    if raw.get(meta_field) is not None:
                        existing_dict[meta_field] = raw[meta_field]
                ordered[idx] = (key, SkillItem(**existing_dict))
            continue
        if key:
            index_by_key[key] = len(ordered)
        ordered.append((key, si))

    return [si for _, si in ordered]


def _merge_target_roles(
    existing_roles: Optional[List[str]],
    *,
    target_roles: Optional[List[str]] = None,
    add_target_roles: Optional[List[str]] = None,
    remove_target_roles: Optional[List[str]] = None,
    merge_mode: str = "merge",
) -> Optional[List[str]]:
    """Safely merge or replace target_roles case-insensitively while preserving order."""
    if target_roles is None and add_target_roles is None and remove_target_roles is None:
        return None

    def _dedupe(items: List[str]) -> List[str]:
        out: List[str] = []
        seen: set[str] = set()
        for raw in items:
            cleaned = str(raw or "").strip()
            norm = cleaned.lower()
            if not cleaned or norm in seen:
                continue
            seen.add(norm)
            out.append(cleaned)
        return out

    if merge_mode == "replace" and target_roles is not None and add_target_roles is None and remove_target_roles is None:
        return _dedupe(target_roles)

    remove_norms = {str(r or "").strip().lower() for r in (remove_target_roles or []) if str(r or "").strip()}
    retained = [
        str(r).strip()
        for r in (existing_roles or [])
        if str(r or "").strip() and str(r).strip().lower() not in remove_norms
    ]
    return _dedupe(retained + list(add_target_roles or []) + list(target_roles or []))


@tool(description="Retrieve the candidate profile for a given user ID.")
def get_user_profile_by_id(
    user_id: Annotated[str, InjectedToolArg]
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
    user_id: Annotated[str, InjectedToolArg],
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
    user_id: Annotated[str, InjectedToolArg],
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
    user_id: Annotated[str, InjectedToolArg],
    page: int = 1,
    page_size: int = 20,
) -> dict:
    db, should_close = acquire_db_session()
    try:
        uid = uuid.UUID(str(user_id).strip())
        result = JobService.list_saved_jobs(db, uid, page=page, page_size=page_size)
        return result.model_dump(mode="json")
    except ValueError:
        return {"error": "Mã người dùng (user_id) không đúng định dạng UUID hợp lệ."}
    except AppError as exc:
        return {"error": exc.message}
    except Exception:
        logger.exception("get_saved_jobs_failed")
        return {"error": "Không thể tải danh sách việc làm đã lưu."}
    finally:
        release_db_session(db, should_close)


@tool(args_schema=UpdateProfileToolInput, description="Update candidate profile information for a user (safely merges skills and target_roles by default).")
def update_user_profile_by_id(
    user_id: str,
    summary: Optional[str] = None,
    target_roles: Optional[List[str]] = None,
    add_target_roles: Optional[List[str]] = None,
    remove_target_roles: Optional[List[str]] = None,
    skills: Optional[List[str]] = None,
    add_skills: Optional[List[str]] = None,
    remove_skills: Optional[List[str]] = None,
    merge_mode: Literal["merge", "replace"] = "merge",
    educations: Optional[List[dict]] = None,
    experiences: Optional[List[dict]] = None,
    projects: Optional[List[dict]] = None,
    certifications: Optional[List[dict]] = None,
    languages: Optional[List[dict]] = None,
) -> dict:
    db, should_close = acquire_db_session()
    try:
        uid = uuid.UUID(str(user_id).strip())
        existing = ProfileService.get_or_create_profile(db, uid)

        converted_skills = _merge_profile_skills(
            db,
            existing.skills,
            skills=skills,
            add_skills=add_skills,
            remove_skills=remove_skills,
            merge_mode=merge_mode,
        )
        merged_roles = _merge_target_roles(
            existing.target_roles,
            target_roles=target_roles,
            add_target_roles=add_target_roles,
            remove_target_roles=remove_target_roles,
            merge_mode=merge_mode,
        )

        converted_educations = [EducationItem(**item) for item in educations] if educations is not None else None
        converted_experiences = [ExperienceItem(**item) for item in experiences] if experiences is not None else None
        converted_projects = [ProjectItem(**item) for item in projects] if projects is not None else None
        converted_certifications = [CertificationItem(**item) for item in certifications] if certifications is not None else None
        converted_languages = [LanguageItem(**item) for item in languages] if languages is not None else None

        update_data = CandidateProfileUpdate(
            summary=summary,
            target_roles=merged_roles,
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