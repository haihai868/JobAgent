import math
import os
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Tuple

from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.integrations.document.docx_parser import DocxParser
from app.integrations.document.pdf_parser import PDFParser
from app.models.cv import CV, CVErrorCode
from app.models.user import User
from app.schemas.admin_cv import (
    AdminCVBatchRetryItemResult,
    AdminCVBatchRetryResponse,
    AdminCVItem,
    AdminCVListResponse,
    AdminCVRetryResponse,
    AdminCVSummary,
)
from app.services.audit_service import AuditService
from app.services.cv_service import classify_cv_parse_exception
from app.services.system_log_service import SystemLogService

_NON_AUTO_RETRYABLE_CODES = {
    CVErrorCode.FILE_NOT_FOUND.value,
    CVErrorCode.UNSUPPORTED_FORMAT.value,
}


def _to_admin_cv_item(cv: CV, user_email: Optional[str]) -> AdminCVItem:
    return AdminCVItem(
        id=cv.id,
        user_id=cv.user_id,
        user_email=user_email,
        file_name=cv.file_name,
        file_type=cv.file_type,
        file_size=cv.file_size,
        status=cv.status,
        error_code=cv.error_code,
        error_message=cv.error_message,
        retry_count=int(cv.retry_count or 0),
        processing_duration_ms=cv.processing_duration_ms,
        created_at=cv.created_at,
        updated_at=cv.updated_at,
    )


def _cv_audit_snapshot(cv: CV) -> Dict[str, Any]:
    return {
        "status": cv.status,
        "error_code": cv.error_code,
        "retry_count": int(cv.retry_count or 0),
        "processing_duration_ms": cv.processing_duration_ms,
    }


class AdminCVService:
    """
    Privacy-first CV pipeline observability and safe retry operations.

    INVARIANTS:
    1. Never expose `file_path`, raw file downloads, or extracted CV text to Admin.
    2. Retrying a CV ONLY validates/re-parses the CV file and updates CV diagnostics —
       it NEVER reads or mutates `CandidateProfile` (Profile Independence).
    """

    @classmethod
    def _build_summary(cls, db: Session) -> AdminCVSummary:
        status_rows = db.query(CV.status, func.count(CV.id)).group_by(CV.status).all()
        by_status: Dict[str, int] = {(row[0] or "").upper(): int(row[1]) for row in status_rows}
        total = sum(by_status.values())
        completed = by_status.get("COMPLETED", 0)
        failed = by_status.get("FAILED", 0)
        processing = by_status.get("PROCESSING", 0) + by_status.get("UPLOADED", 0)
        completed_rate_pct = round((completed / total) * 100.0, 1) if total > 0 else 100.0

        avg_ms_raw = (
            db.query(func.avg(CV.processing_duration_ms))
            .filter(CV.processing_duration_ms.isnot(None))
            .scalar()
        )
        avg_duration_ms = round(float(avg_ms_raw), 1) if avg_ms_raw is not None else None

        return AdminCVSummary(
            total=total,
            completed=completed,
            failed=failed,
            processing=processing,
            completed_rate_pct=completed_rate_pct,
            avg_duration_ms=avg_duration_ms,
        )

    @classmethod
    def list_cvs(
        cls,
        db: Session,
        *,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        status: Optional[str] = None,
        file_type: Optional[str] = None,
        error_code: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort_by: Literal["created_at", "file_size", "processing_duration_ms", "retry_count"] = "created_at",
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> AdminCVListResponse:
        query = db.query(CV, User.email).outerjoin(User, User.id == CV.user_id)

        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(or_(CV.file_name.ilike(term), User.email.ilike(term)))
        if status and status.strip():
            query = query.filter(CV.status == status.strip().upper())
        if file_type and file_type.strip():
            query = query.filter(func.lower(CV.file_type) == file_type.strip().lower().lstrip("."))
        if error_code and error_code.strip():
            query = query.filter(CV.error_code == error_code.strip().upper())
        if date_from is not None:
            query = query.filter(CV.created_at >= date_from)
        if date_to is not None:
            query = query.filter(CV.created_at <= date_to)

        total_items = query.count()
        total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1

        sort_col_map = {
            "created_at": CV.created_at,
            "file_size": CV.file_size,
            "processing_duration_ms": func.coalesce(CV.processing_duration_ms, -1),
            "retry_count": CV.retry_count,
        }
        sort_col = sort_col_map.get(sort_by, CV.created_at)
        order_fn = asc if sort_order == "asc" else desc

        rows = (
            query.order_by(order_fn(sort_col), desc(CV.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        items = [_to_admin_cv_item(cv_obj, email) for cv_obj, email in rows]

        return AdminCVListResponse(
            summary=cls._build_summary(db),
            items=items,
            total_items=total_items,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @classmethod
    def _execute_cv_retry(cls, cv: CV, *, request_id: Optional[str] = None) -> Tuple[bool, str]:
        """
        Re-verify physical file and parser readability ONLY.
        Strictly never reads or updates CandidateProfile.
        """
        started_at = time.perf_counter()
        cv.retry_count = int(cv.retry_count or 0) + 1
        ftype = (cv.file_type or "").strip().lower().lstrip(".")

        if not cv.file_path or not os.path.isfile(cv.file_path):
            cv.status = "FAILED"
            cv.error_code = CVErrorCode.FILE_NOT_FOUND.value
            cv.error_message = "Tệp CV vật lý không tồn tại trên hệ thống lưu trữ."
            cv.processing_duration_ms = max(1, int((time.perf_counter() - started_at) * 1000))
            SystemLogService.log_error(
                service="cv_parser",
                message=f"CV retry failed (FILE_NOT_FOUND) for cv_id={cv.id}",
                context={"cv_id": str(cv.id), "error_code": cv.error_code, "retry_count": cv.retry_count},
                request_id=request_id,
            )
            return False, "Không thể chạy lại: tệp CV vật lý không còn tồn tại trên máy chủ."

        if ftype == "pdf":
            parser = PDFParser()
        elif ftype == "docx":
            parser = DocxParser()
        else:
            cv.status = "FAILED"
            cv.error_code = CVErrorCode.UNSUPPORTED_FORMAT.value
            cv.error_message = f"Định dạng tệp '{cv.file_type}' không được hỗ trợ."
            cv.processing_duration_ms = max(1, int((time.perf_counter() - started_at) * 1000))
            return False, f"Định dạng tệp '{cv.file_type}' không được hỗ trợ."

        try:
            parser.parse(cv.file_path)
            cv.status = "COMPLETED"
            cv.error_code = None
            cv.error_message = None
            cv.processing_duration_ms = max(1, int((time.perf_counter() - started_at) * 1000))
            return True, "Đã chạy lại pipeline đọc CV thành công (Hồ sơ năng lực ứng viên giữ nguyên)."
        except Exception as exc:
            err_code, err_msg = classify_cv_parse_exception(exc, ftype)
            cv.status = "FAILED"
            cv.error_code = err_code
            cv.error_message = err_msg
            cv.processing_duration_ms = max(1, int((time.perf_counter() - started_at) * 1000))
            SystemLogService.log_error(
                service="cv_parser",
                message=f"CV retry failed ({err_code}): {err_msg}",
                context={"cv_id": str(cv.id), "error_code": err_code, "retry_count": cv.retry_count},
                request_id=request_id,
            )
            return False, f"Chạy lại thất bại ({err_code}): {err_msg}"

    @classmethod
    def retry_single_cv(
        cls,
        db: Session,
        *,
        cv_id: uuid.UUID,
        actor: User,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminCVRetryResponse:
        row = (
            db.query(CV, User.email)
            .outerjoin(User, User.id == CV.user_id)
            .filter(CV.id == cv_id)
            .first()
        )
        if not row:
            raise NotFoundError("Không tìm thấy bản ghi CV.")

        cv, user_email = row
        if (cv.status or "").upper() == "COMPLETED":
            raise BadRequestError("CV này đã xử lý thành công, không cần chạy lại.")

        before_state = _cv_audit_snapshot(cv)
        succeeded, message = cls._execute_cv_retry(cv, request_id=request_id)
        after_state = _cv_audit_snapshot(cv)
        if reason and reason.strip():
            after_state["reason"] = reason.strip()

        AuditService.record(
            db,
            admin_user_id=actor.id,
            action="CV_RETRY_SINGLE",
            resource_type="cv",
            resource_id=str(cv.id),
            before_state=before_state,
            after_state=after_state,
            ip_address=ip_address,
            request_id=request_id,
            commit=False,
        )
        db.commit()
        db.refresh(cv)

        return AdminCVRetryResponse(
            cv=_to_admin_cv_item(cv, user_email),
            succeeded=succeeded,
            message=message,
        )

    @classmethod
    def retry_failed_cvs(
        cls,
        db: Session,
        *,
        actor: User,
        error_code: Optional[str] = None,
        limit: int = 50,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AdminCVBatchRetryResponse:
        query = db.query(CV).filter(CV.status == "FAILED")
        normalized_code = error_code.strip().upper() if error_code and error_code.strip() else None
        if normalized_code:
            query = query.filter(CV.error_code == normalized_code)
        else:
            query = query.filter(
                or_(
                    CV.error_code.is_(None),
                    CV.error_code.notin_(list(_NON_AUTO_RETRYABLE_CODES)),
                )
            )

        candidates = query.order_by(CV.created_at.desc()).limit(limit).all()

        results: List[AdminCVBatchRetryItemResult] = []
        succeeded_count = 0
        still_failed_count = 0

        for cv in candidates:
            ok, _ = cls._execute_cv_retry(cv, request_id=request_id)
            if ok:
                succeeded_count += 1
            else:
                still_failed_count += 1
            results.append(
                AdminCVBatchRetryItemResult(
                    cv_id=cv.id,
                    file_name=cv.file_name,
                    succeeded=ok,
                    status=cv.status,
                    error_code=cv.error_code,
                )
            )

        AuditService.record(
            db,
            admin_user_id=actor.id,
            action="CV_RETRY_BATCH",
            resource_type="cv",
            resource_id=None,
            before_state={"filter_error_code": normalized_code, "limit": limit},
            after_state={
                "attempted_count": len(candidates),
                "succeeded_count": succeeded_count,
                "still_failed_count": still_failed_count,
                "reason": reason.strip() if reason and reason.strip() else None,
            },
            ip_address=ip_address,
            request_id=request_id,
            commit=False,
        )
        db.commit()

        return AdminCVBatchRetryResponse(
            attempted_count=len(candidates),
            succeeded_count=succeeded_count,
            still_failed_count=still_failed_count,
            results=results,
            message=(
                f"Đã thử lại {len(candidates)} CV lỗi: {succeeded_count} thành công, "
                f"{still_failed_count} vẫn lỗi."
            ),
        )
