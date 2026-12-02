import csv
import io
import math
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Set

from pydantic import ValidationError
from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.job import Job, JobStatus, compute_job_canonical_hash
from app.models.saved_job import SavedJob
from app.models.user import User
from app.schemas.admin_job import (
    AdminJobBulkImportRequest,
    AdminJobBulkImportResponse,
    AdminJobBulkImportRowError,
    AdminJobCreateRequest,
    AdminJobDeleteResponse,
    AdminJobDuplicateGroup,
    AdminJobDuplicateGroupsResponse,
    AdminJobDuplicateMember,
    AdminJobExpireOverdueResponse,
    AdminJobItem,
    AdminJobListResponse,
    AdminJobMergeRequest,
    AdminJobMergeResponse,
    AdminJobUpdateRequest,
)
from app.services.audit_service import AuditService
from app.services.taxonomy_service import TaxonomyService

MAX_BULK_IMPORT_ROWS = 200


def _job_snapshot(job: Job) -> Dict[str, Any]:
    return {
        "id": str(job.id),
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "source": job.source,
        "external_id": job.external_id,
        "status": job.status,
        "is_remote": job.is_remote,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "expires_at": job.expires_at.isoformat() if job.expires_at else None,
        "duplicate_of_id": str(job.duplicate_of_id) if job.duplicate_of_id else None,
    }


def _to_admin_job_item(job: Job, saved_count: int = 0) -> AdminJobItem:
    return AdminJobItem(
        id=job.id,
        source=job.source,
        external_id=job.external_id,
        title=job.title,
        company=job.company,
        location=job.location,
        employment_type=job.employment_type,
        is_remote=bool(job.is_remote),
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        salary_range=job.salary_range,
        description=job.description,
        required_skills=list(job.required_skills or []),
        preferred_skills=list(job.preferred_skills or []),
        experience_requirements=dict(job.experience_requirements or {}),
        role_id=job.role_id,
        canonical_skills=list(job.canonical_skills or []),
        status=job.status or JobStatus.ACTIVE.value,
        expires_at=job.expires_at,
        canonical_hash=job.canonical_hash,
        duplicate_of_id=job.duplicate_of_id,
        url=job.url,
        saved_count=saved_count,
        published_at=job.published_at,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def _parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    return str(val).strip().lower() in {"1", "true", "yes", "y", "remote"}


def _parse_optional_int(val: Any) -> Optional[int]:
    if val is None:
        return None
    s = str(val).strip().replace(",", "").replace("_", "")
    if not s:
        return None
    return int(float(s))


def _parse_skills_list(val: Any) -> List[str]:
    if val is None:
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    raw = str(val).strip()
    if not raw:
        return []
    sep = ";" if ";" in raw else ","
    return [part.strip() for part in raw.split(sep) if part.strip()]


def _parse_csv_rows(csv_content: str) -> List[Dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(csv_content.strip()))
    if not reader.fieldnames:
        raise BadRequestError("Nội dung CSV thiếu dòng tiêu đề cột.")
    rows: List[Dict[str, Any]] = []
    for raw_row in reader:
        cleaned = {(k or "").strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in raw_row.items()}
        if not any(cleaned.values()):
            continue
        row_dict: Dict[str, Any] = {
            "title": cleaned.get("title", ""),
            "company": cleaned.get("company", ""),
            "location": cleaned.get("location") or None,
            "employment_type": cleaned.get("employment_type") or "Full-time",
            "is_remote": _parse_bool(cleaned.get("is_remote")),
            "salary_min": cleaned.get("salary_min") or None,
            "salary_max": cleaned.get("salary_max") or None,
            "salary_currency": cleaned.get("salary_currency") or "VND",
            "description": cleaned.get("description") or None,
            "required_skills": _parse_skills_list(cleaned.get("required_skills")),
            "preferred_skills": _parse_skills_list(cleaned.get("preferred_skills")),
            "url": cleaned.get("url") or None,
            "source": cleaned.get("source") or "BulkImport",
            "external_id": cleaned.get("external_id") or None,
            "status": (cleaned.get("status") or "ACTIVE").upper(),
            "expires_at": cleaned.get("expires_at") or None,
        }
        # Pre-parse numeric fields safely (let Pydantic report invalid values if non-numeric)
        for num_field in ("salary_min", "salary_max"):
            if row_dict[num_field] is not None:
                try:
                    row_dict[num_field] = _parse_optional_int(row_dict[num_field])
                except ValueError:
                    pass
        rows.append(row_dict)
    return rows


class AdminJobService:
    """Admin job lifecycle CRUD, salary moderation, bulk import, and atomic deduplication."""

    @classmethod
    def _saved_counts_for(cls, db: Session, job_ids: List[uuid.UUID]) -> Dict[uuid.UUID, int]:
        if not job_ids:
            return {}
        rows = (
            db.query(SavedJob.job_id, func.count(SavedJob.id))
            .filter(SavedJob.job_id.in_(job_ids))
            .group_by(SavedJob.job_id)
            .all()
        )
        return {row[0]: int(row[1]) for row in rows}

    @classmethod
    def list_jobs(
        cls,
        db: Session,
        *,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        status: Optional[str] = None,
        source: Optional[str] = None,
        is_remote: Optional[bool] = None,
        salary_currency: Optional[str] = None,
        has_salary: Optional[bool] = None,
        sort_by: Literal["created_at", "title", "salary_max"] = "created_at",
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> AdminJobListResponse:
        query = db.query(Job)

        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    Job.title.ilike(term),
                    Job.company.ilike(term),
                    Job.location.ilike(term),
                )
            )
        if status and status.strip():
            query = query.filter(Job.status == status.strip().upper())
        if source and source.strip():
            query = query.filter(Job.source.ilike(f"%{source.strip()}%"))
        if is_remote is not None:
            query = query.filter(Job.is_remote.is_(is_remote))
        if has_salary is True:
            query = query.filter(or_(Job.salary_min.isnot(None), Job.salary_max.isnot(None)))
        elif has_salary is False:
            query = query.filter(Job.salary_min.is_(None), Job.salary_max.is_(None))
        if salary_currency and salary_currency.strip():
            query = query.filter(
                func.upper(Job.salary_currency) == salary_currency.strip().upper(),
                or_(Job.salary_min.isnot(None), Job.salary_max.isnot(None)),
            )

        total_items = query.count()
        total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1

        sort_col_map = {
            "created_at": Job.created_at,
            "title": Job.title,
            "salary_max": func.coalesce(Job.salary_max, Job.salary_min, -1),
        }
        sort_col = sort_col_map.get(sort_by, Job.created_at)
        order_fn = asc if sort_order == "asc" else desc

        jobs = (
            query.order_by(order_fn(sort_col), desc(Job.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        saved_counts = cls._saved_counts_for(db, [j.id for j in jobs])
        items = [_to_admin_job_item(j, saved_counts.get(j.id, 0)) for j in jobs]
        return AdminJobListResponse(
            items=items,
            total_items=total_items,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @classmethod
    def create_job(
        cls,
        db: Session,
        *,
        payload: AdminJobCreateRequest,
        actor: User,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminJobItem:
        TaxonomyService.ensure_initialized(db)
        role_id, canonical_skills = TaxonomyService.compute_job_taxonomy_fields(
            db=db,
            title=payload.title,
            required_skills=payload.required_skills,
            preferred_skills=payload.preferred_skills,
        )
        c_hash = compute_job_canonical_hash(payload.title, payload.company, payload.location)
        now = datetime.now(timezone.utc)

        job = Job(
            source=payload.source,
            external_id=payload.external_id.strip() if payload.external_id else None,
            title=payload.title,
            company=payload.company,
            location=payload.location.strip() if payload.location else None,
            employment_type=payload.employment_type,
            is_remote=payload.is_remote,
            salary_min=payload.salary_min,
            salary_max=payload.salary_max,
            salary_currency=payload.salary_currency or "VND",
            description=payload.description,
            required_skills=payload.required_skills,
            preferred_skills=payload.preferred_skills,
            experience_requirements=payload.experience_requirements,
            role_id=role_id,
            canonical_skills=canonical_skills,
            status=payload.status,
            expires_at=payload.expires_at,
            canonical_hash=c_hash,
            url=payload.url,
            published_at=now,
            retrieved_at=now,
        )
        db.add(job)
        db.flush()

        AuditService.record(
            db,
            admin_user_id=actor.id,
            action="JOB_CREATE",
            resource_type="job",
            resource_id=str(job.id),
            before_state=None,
            after_state=_job_snapshot(job),
            ip_address=ip_address,
            request_id=request_id,
            commit=False,
        )
        db.commit()
        db.refresh(job)
        return _to_admin_job_item(job, saved_count=0)

    @classmethod
    def update_job(
        cls,
        db: Session,
        *,
        job_id: uuid.UUID,
        payload: AdminJobUpdateRequest,
        actor: User,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminJobItem:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise NotFoundError("Không tìm thấy tin tuyển dụng.")

        TaxonomyService.ensure_initialized(db)
        before_state = _job_snapshot(job)

        role_id, canonical_skills = TaxonomyService.compute_job_taxonomy_fields(
            db=db,
            title=payload.title,
            required_skills=payload.required_skills,
            preferred_skills=payload.preferred_skills,
        )

        job.source = payload.source
        job.external_id = payload.external_id.strip() if payload.external_id else None
        job.title = payload.title
        job.company = payload.company
        job.location = payload.location.strip() if payload.location else None
        job.employment_type = payload.employment_type
        job.is_remote = payload.is_remote
        job.salary_min = payload.salary_min
        job.salary_max = payload.salary_max
        job.salary_currency = payload.salary_currency or "VND"
        job.description = payload.description
        job.required_skills = payload.required_skills
        job.preferred_skills = payload.preferred_skills
        job.experience_requirements = payload.experience_requirements
        job.role_id = role_id
        job.canonical_skills = canonical_skills
        job.status = payload.status
        job.expires_at = payload.expires_at
        job.canonical_hash = compute_job_canonical_hash(job.title, job.company, job.location)
        job.url = payload.url
        if job.status != JobStatus.DUPLICATE.value:
            job.duplicate_of_id = None

        AuditService.record(
            db,
            admin_user_id=actor.id,
            action="JOB_UPDATE",
            resource_type="job",
            resource_id=str(job.id),
            before_state=before_state,
            after_state=_job_snapshot(job),
            ip_address=ip_address,
            request_id=request_id,
            commit=False,
        )
        db.commit()
        db.refresh(job)
        saved_count = cls._saved_counts_for(db, [job.id]).get(job.id, 0)
        return _to_admin_job_item(job, saved_count=saved_count)

    @classmethod
    def update_job_status(
        cls,
        db: Session,
        *,
        job_id: uuid.UUID,
        status: Literal["ACTIVE", "HIDDEN", "EXPIRED"],
        reason: Optional[str],
        actor: User,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminJobItem:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise NotFoundError("Không tìm thấy tin tuyển dụng.")

        before_state = {"status": job.status, "duplicate_of_id": str(job.duplicate_of_id) if job.duplicate_of_id else None}
        job.status = status
        if status != JobStatus.DUPLICATE.value:
            job.duplicate_of_id = None

        after_state: Dict[str, Any] = {"status": job.status}
        if reason and reason.strip():
            after_state["reason"] = reason.strip()

        AuditService.record(
            db,
            admin_user_id=actor.id,
            action="JOB_STATUS_UPDATE",
            resource_type="job",
            resource_id=str(job.id),
            before_state=before_state,
            after_state=after_state,
            ip_address=ip_address,
            request_id=request_id,
            commit=False,
        )
        db.commit()
        db.refresh(job)
        saved_count = cls._saved_counts_for(db, [job.id]).get(job.id, 0)
        return _to_admin_job_item(job, saved_count=saved_count)

    @classmethod
    def delete_job(
        cls,
        db: Session,
        *,
        job_id: uuid.UUID,
        actor: User,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminJobDeleteResponse:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise NotFoundError("Không tìm thấy tin tuyển dụng.")

        affected_saved_jobs = (
            db.query(func.count(SavedJob.id)).filter(SavedJob.job_id == job.id).scalar() or 0
        )
        before_state = _job_snapshot(job)
        before_state["affected_saved_jobs"] = affected_saved_jobs

        # Clear any duplicate_of_id pointers to this job before deleting (safe across SQLite FK modes)
        db.query(Job).filter(Job.duplicate_of_id == job.id).update(
            {Job.duplicate_of_id: None}, synchronize_session=False
        )
        db.delete(job)

        AuditService.record(
            db,
            admin_user_id=actor.id,
            action="JOB_DELETE",
            resource_type="job",
            resource_id=str(job_id),
            before_state=before_state,
            after_state=None,
            ip_address=ip_address,
            request_id=request_id,
            commit=False,
        )
        db.commit()
        return AdminJobDeleteResponse(
            message="Đã xóa tin tuyển dụng khỏi hệ thống.",
            deleted_job_id=job_id,
            affected_saved_jobs=affected_saved_jobs,
        )

    @classmethod
    def expire_overdue_jobs(
        cls,
        db: Session,
        *,
        actor: User,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminJobExpireOverdueResponse:
        now = datetime.now(timezone.utc)
        candidates = (
            db.query(Job)
            .filter(
                Job.status == JobStatus.ACTIVE.value,
                Job.expires_at.isnot(None),
            )
            .all()
        )
        expired_ids: List[uuid.UUID] = []
        for job in candidates:
            exp = job.expires_at
            if exp is None:
                continue
            exp_utc = exp.replace(tzinfo=timezone.utc) if exp.tzinfo is None else exp.astimezone(timezone.utc)
            if exp_utc < now:
                job.status = JobStatus.EXPIRED.value
                expired_ids.append(job.id)

        AuditService.record(
            db,
            admin_user_id=actor.id,
            action="JOB_EXPIRE_OVERDUE",
            resource_type="job",
            resource_id=None,
            before_state=None,
            after_state={
                "expired_count": len(expired_ids),
                "expired_job_ids": [str(jid) for jid in expired_ids[:50]],
            },
            ip_address=ip_address,
            request_id=request_id,
            commit=False,
        )
        db.commit()
        return AdminJobExpireOverdueResponse(
            expired_count=len(expired_ids),
            expired_job_ids=expired_ids,
        )

    @classmethod
    def bulk_import_jobs(
        cls,
        db: Session,
        *,
        payload: AdminJobBulkImportRequest,
        actor: User,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminJobBulkImportResponse:
        raw_rows: List[Dict[str, Any]] = []
        if payload.items is not None:
            raw_rows = list(payload.items)
        elif payload.csv_content and payload.csv_content.strip():
            raw_rows = _parse_csv_rows(payload.csv_content)
        else:
            raise BadRequestError("Vui lòng cung cấp danh sách `items` (JSON) hoặc `csv_content`.")

        if len(raw_rows) == 0:
            raise BadRequestError("Không có dòng dữ liệu việc làm nào để nhập.")
        if len(raw_rows) > MAX_BULK_IMPORT_ROWS:
            raise BadRequestError(
                f"Mỗi lần nhập hàng loạt chỉ hỗ trợ tối đa {MAX_BULK_IMPORT_ROWS} việc làm (hiện gửi {len(raw_rows)})."
            )

        TaxonomyService.ensure_initialized(db)

        created_count = 0
        updated_count = 0
        skipped_count = 0
        errors: List[AdminJobBulkImportRowError] = []
        now = datetime.now(timezone.utc)

        for idx, raw_item in enumerate(raw_rows, start=1):
            raw_title = str(raw_item.get("title") or "").strip() if isinstance(raw_item, dict) else None
            try:
                validated = AdminJobCreateRequest.model_validate(raw_item)
            except ValidationError as exc:
                first_err = exc.errors()[0] if exc.errors() else {"msg": str(exc)}
                loc = ".".join(str(p) for p in first_err.get("loc", []))
                msg = f"{loc}: {first_err.get('msg')}" if loc else str(first_err.get("msg"))
                errors.append(AdminJobBulkImportRowError(row_index=idx, title=raw_title, error=msg))
                continue

            c_hash = compute_job_canonical_hash(validated.title, validated.company, validated.location)
            ext_id = validated.external_id.strip() if validated.external_id else None

            match_filters = [Job.canonical_hash == c_hash]
            if ext_id:
                match_filters.append(Job.external_id == ext_id)

            existing = (
                db.query(Job)
                .filter(Job.status != JobStatus.DUPLICATE.value, or_(*match_filters))
                .first()
            )

            role_id, canonical_skills = TaxonomyService.compute_job_taxonomy_fields(
                db=db,
                title=validated.title,
                required_skills=validated.required_skills,
                preferred_skills=validated.preferred_skills,
            )

            if existing is not None:
                if payload.on_duplicate == "skip":
                    skipped_count += 1
                    continue
                existing.source = validated.source
                if ext_id:
                    existing.external_id = ext_id
                existing.title = validated.title
                existing.company = validated.company
                existing.location = validated.location.strip() if validated.location else None
                existing.employment_type = validated.employment_type
                existing.is_remote = validated.is_remote
                existing.salary_min = validated.salary_min
                existing.salary_max = validated.salary_max
                existing.salary_currency = validated.salary_currency or "VND"
                existing.description = validated.description
                existing.required_skills = validated.required_skills
                existing.preferred_skills = validated.preferred_skills
                existing.experience_requirements = validated.experience_requirements
                existing.role_id = role_id
                existing.canonical_skills = canonical_skills
                existing.status = validated.status
                existing.expires_at = validated.expires_at
                existing.canonical_hash = c_hash
                existing.url = validated.url
                existing.retrieved_at = now
                updated_count += 1
            else:
                new_job = Job(
                    source=validated.source,
                    external_id=ext_id,
                    title=validated.title,
                    company=validated.company,
                    location=validated.location.strip() if validated.location else None,
                    employment_type=validated.employment_type,
                    is_remote=validated.is_remote,
                    salary_min=validated.salary_min,
                    salary_max=validated.salary_max,
                    salary_currency=validated.salary_currency or "VND",
                    description=validated.description,
                    required_skills=validated.required_skills,
                    preferred_skills=validated.preferred_skills,
                    experience_requirements=validated.experience_requirements,
                    role_id=role_id,
                    canonical_skills=canonical_skills,
                    status=validated.status,
                    expires_at=validated.expires_at,
                    canonical_hash=c_hash,
                    url=validated.url,
                    published_at=now,
                    retrieved_at=now,
                )
                db.add(new_job)
                db.flush()
                created_count += 1

        AuditService.record(
            db,
            admin_user_id=actor.id,
            action="JOB_BULK_IMPORT",
            resource_type="job",
            resource_id=None,
            before_state=None,
            after_state={
                "total_rows": len(raw_rows),
                "on_duplicate": payload.on_duplicate,
                "created_count": created_count,
                "updated_count": updated_count,
                "skipped_count": skipped_count,
                "error_count": len(errors),
            },
            ip_address=ip_address,
            request_id=request_id,
            commit=False,
        )
        db.commit()

        return AdminJobBulkImportResponse(
            total_rows=len(raw_rows),
            created_count=created_count,
            updated_count=updated_count,
            skipped_count=skipped_count,
            errors=errors,
        )

    @classmethod
    def find_duplicate_groups(cls, db: Session) -> AdminJobDuplicateGroupsResponse:
        # Backfill canonical_hash for legacy rows if needed
        missing_hash_jobs = (
            db.query(Job)
            .filter(Job.status != JobStatus.DUPLICATE.value, Job.canonical_hash.is_(None))
            .all()
        )
        if missing_hash_jobs:
            for job in missing_hash_jobs:
                job.canonical_hash = compute_job_canonical_hash(job.title, job.company, job.location)
            db.commit()

        active_pool = (
            db.query(Job)
            .filter(Job.status != JobStatus.DUPLICATE.value)
            .order_by(Job.created_at.asc())
            .all()
        )
        by_hash: Dict[str, List[Job]] = defaultdict(list)
        by_ext_id: Dict[str, List[Job]] = defaultdict(list)
        for job in active_pool:
            if job.canonical_hash:
                by_hash[job.canonical_hash].append(job)
            if job.external_id and job.external_id.strip():
                by_ext_id[job.external_id.strip()].append(job)

        candidate_groups: List[tuple[Literal["canonical_hash", "external_id"], str, List[Job]]] = []
        seen_job_sets: Set[frozenset] = set()

        for c_hash, members in by_hash.items():
            if len(members) >= 2:
                key_set = frozenset(j.id for j in members)
                seen_job_sets.add(key_set)
                candidate_groups.append(("canonical_hash", c_hash, members))

        for ext_id, members in by_ext_id.items():
            if len(members) >= 2:
                key_set = frozenset(j.id for j in members)
                if key_set not in seen_job_sets:
                    seen_job_sets.add(key_set)
                    candidate_groups.append(("external_id", ext_id, members))

        all_member_ids = list({j.id for _, _, members in candidate_groups for j in members})
        saved_counts = cls._saved_counts_for(db, all_member_ids)

        groups: List[AdminJobDuplicateGroup] = []
        for match_type, match_key, members in candidate_groups:
            member_items = [
                AdminJobDuplicateMember(
                    id=j.id,
                    title=j.title,
                    company=j.company,
                    location=j.location,
                    source=j.source,
                    external_id=j.external_id,
                    status=j.status or JobStatus.ACTIVE.value,
                    salary_range=j.salary_range,
                    has_salary=(j.salary_min is not None or j.salary_max is not None),
                    skills_count=len(j.required_skills or []) + len(j.preferred_skills or []),
                    description_length=len(j.description or ""),
                    saved_count=saved_counts.get(j.id, 0),
                    created_at=j.created_at,
                )
                for j in members
            ]
            # Sort richest / most-saved first as recommended primary
            member_items.sort(
                key=lambda m: (m.saved_count, int(m.has_salary), m.skills_count, m.description_length),
                reverse=True,
            )
            groups.append(
                AdminJobDuplicateGroup(
                    match_type=match_type,
                    match_key=match_key,
                    jobs=member_items,
                )
            )

        return AdminJobDuplicateGroupsResponse(total_groups=len(groups), groups=groups)

    @classmethod
    def merge_duplicates(
        cls,
        db: Session,
        *,
        payload: AdminJobMergeRequest,
        actor: User,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminJobMergeResponse:
        primary_id = payload.primary_job_id
        dup_ids = list(dict.fromkeys(payload.duplicate_job_ids))

        if not dup_ids:
            raise BadRequestError("Danh sách việc làm trùng lặp không được để trống.")
        if primary_id in dup_ids:
            raise BadRequestError("Bản ghi chính (primary_job_id) không được nằm trong danh sách trùng lặp.")

        primary_job = db.query(Job).filter(Job.id == primary_id).first()
        if not primary_job:
            raise NotFoundError("Không tìm thấy bản ghi việc làm chính.")
        if primary_job.status == JobStatus.DUPLICATE.value:
            raise BadRequestError("Không thể chọn một bản ghi đã ở trạng thái DUPLICATE làm bản ghi chính.")

        duplicate_jobs = db.query(Job).filter(Job.id.in_(dup_ids)).all()
        if len(duplicate_jobs) != len(dup_ids):
            raise NotFoundError("Một hoặc nhiều bản ghi việc làm trùng lặp không tồn tại.")

        # 1. Safely migrate SavedJob rows without violating uq_saved_jobs_user_job
        existing_primary_users: Set[uuid.UUID] = {
            row[0]
            for row in db.query(SavedJob.user_id).filter(SavedJob.job_id == primary_id).all()
        }
        dup_saved_rows = (
            db.query(SavedJob)
            .filter(SavedJob.job_id.in_(dup_ids))
            .order_by(SavedJob.created_at.asc())
            .all()
        )

        to_migrate: List[SavedJob] = []
        to_delete: List[SavedJob] = []
        for saved in dup_saved_rows:
            if saved.user_id in existing_primary_users:
                to_delete.append(saved)
            else:
                existing_primary_users.add(saved.user_id)
                to_migrate.append(saved)

        for saved in to_delete:
            db.delete(saved)
        if to_delete:
            db.flush()

        for saved in to_migrate:
            saved.job_id = primary_id

        # 2. Mark duplicate jobs with status='DUPLICATE' and duplicate_of_id=primary_id
        before_dups = [{"id": str(j.id), "status": j.status} for j in duplicate_jobs]
        for dup_job in duplicate_jobs:
            dup_job.status = JobStatus.DUPLICATE.value
            dup_job.duplicate_of_id = primary_id

        AuditService.record(
            db,
            admin_user_id=actor.id,
            action="JOB_MERGE_DUPLICATES",
            resource_type="job",
            resource_id=str(primary_id),
            before_state={"duplicates": before_dups},
            after_state={
                "primary_job_id": str(primary_id),
                "merged_job_ids": [str(j.id) for j in duplicate_jobs],
                "migrated_saved_jobs": len(to_migrate),
                "deduplicated_saved_jobs": len(to_delete),
                "reason": payload.reason.strip() if payload.reason and payload.reason.strip() else None,
            },
            ip_address=ip_address,
            request_id=request_id,
            commit=False,
        )
        db.commit()

        return AdminJobMergeResponse(
            primary_job_id=primary_id,
            merged_count=len(duplicate_jobs),
            migrated_saved_jobs=len(to_migrate),
            deduplicated_saved_jobs=len(to_delete),
            message=(
                f"Đã gộp {len(duplicate_jobs)} bản ghi trùng vào việc làm chính "
                f"(di chuyển {len(to_migrate)} lượt lưu, lọc trùng {len(to_delete)} lượt lưu)."
            ),
        )
