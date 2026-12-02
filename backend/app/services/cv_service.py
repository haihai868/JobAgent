import logging
import os
import time
import uuid
from pathlib import Path
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from fastapi import UploadFile
from app.core.exceptions import AppError, BadRequestError, InternalServerError, NotFoundError
from app.models.cv import CV, CVErrorCode
from app.models.profile import CandidateProfile
from app.core.config import settings
from app.integrations.document.pdf_parser import PDFParser
from app.integrations.document.docx_parser import DocxParser
from app.services.profile_extraction_service import ProfileExtractionService
from app.services.system_log_service import SystemLogService
from agent.memory import invalidate_long_term_memory_cache

logger = logging.getLogger(__name__)


def classify_cv_parse_exception(exc: Exception, file_type: str) -> Tuple[str, str]:
    """Map parser runtime exceptions into normalized CVErrorCode + safe technical message."""
    raw_msg = str(exc).strip() or exc.__class__.__name__
    lowered = f"{exc.__class__.__name__} {raw_msg}".lower()
    ftype = (file_type or "").strip().lower().lstrip(".")

    if "encrypt" in lowered or "password" in lowered:
        code = CVErrorCode.PDF_ENCRYPTED.value
    elif ftype == "pdf":
        code = CVErrorCode.CORRUPT_PDF.value
    elif ftype == "docx":
        code = CVErrorCode.CORRUPT_DOCX.value
    else:
        code = CVErrorCode.PARSE_ERROR.value
    return code, raw_msg[:1000]


def classify_cv_extraction_exception(exc: Exception) -> Tuple[str, str]:
    """Map LLM/profile extraction exceptions into normalized CVErrorCode + safe message."""
    raw_msg = str(exc).strip() or exc.__class__.__name__
    lowered = f"{exc.__class__.__name__} {raw_msg}".lower()
    if "timeout" in lowered or "timed out" in lowered or "deadline" in lowered:
        code = CVErrorCode.LLM_TIMEOUT.value
    else:
        code = CVErrorCode.EXTRACTION_ERROR.value
    return code, raw_msg[:1000]


def _has_valid_magic_bytes(file_ext: str, header: bytes) -> bool:
    """Validate uploaded file signature matches its extension."""
    if file_ext == ".pdf":
        return header.lstrip().startswith(b"%PDF")
    if file_ext == ".docx":
        return header.startswith((b"PK\x03\x04", b"PK\x05\x06"))
    return True


class CVService:
    @classmethod
    def upload_and_process_cv(
        cls,
        db: Session,
        user_id: uuid.UUID,
        file: UploadFile,
        update_profile: bool = False
    ) -> CV:
        """
        Handle user CV upload.
        - A user can upload multiple CVs (1 - N).
        - CV and CandidateProfile are stored independently.
        - update_profile: optional flag indicating whether to update CandidateProfile from this CV.
        """
        # 1. Validate filename & file extension against path traversal
        if not file or not file.filename or not str(file.filename).strip():
            raise BadRequestError("Missing uploaded file name.")
        safe_filename = Path(str(file.filename)).name
        if not safe_filename:
            raise BadRequestError("Invalid uploaded file name.")

        file_ext = Path(safe_filename).suffix.lower()
        if file_ext not in settings.ALLOWED_EXTENSIONS:
            raise BadRequestError(
                f"Unsupported file format. Accepted formats: {', '.join(settings.ALLOWED_EXTENSIONS)}"
            )

        # 2. Ensure user-specific storage directory exists and confine destination path
        user_storage_dir = (Path(settings.STORAGE_DIR) / str(user_id)).resolve()
        os.makedirs(user_storage_dir, exist_ok=True)

        # 3. Generate unique filename to prevent collisions
        unique_file_name = f"{uuid.uuid4().hex}_{safe_filename}"
        destination_path = (user_storage_dir / unique_file_name).resolve()
        if not destination_path.is_relative_to(user_storage_dir):
            raise BadRequestError("Invalid destination path.")

        # 4. Stream file to disk, verify magic bytes and validate file size
        file_size = 0
        try:
            with open(destination_path, "wb") as buffer:
                while chunk := file.file.read(1024 * 1024):  # 1MB per chunk
                    if file_size == 0 and not _has_valid_magic_bytes(file_ext, chunk[:16]):
                        buffer.close()
                        os.remove(destination_path)
                        raise BadRequestError(f"Invalid file content for {file_ext} format.")
                    file_size += len(chunk)
                    if file_size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
                        buffer.close()
                        os.remove(destination_path)
                        raise BadRequestError(
                            f"File size exceeds the maximum allowed limit ({settings.MAX_UPLOAD_SIZE_MB}MB)."
                        )
                    buffer.write(chunk)
            if file_size == 0:
                if destination_path.exists():
                    os.remove(destination_path)
                raise BadRequestError("Uploaded file is empty.")
        except AppError:
            raise
        except Exception as e:
            if destination_path.exists():
                try:
                    os.remove(destination_path)
                except OSError:
                    pass
            raise InternalServerError("Failed to store CV file.") from e

        # 5. Create CV record in database (clean up physical file if DB fails)
        cv_record = CV(
            user_id=user_id,
            file_name=safe_filename,
            file_path=str(destination_path),
            file_type=file_ext.replace(".", ""),
            file_size=file_size,
            status="PROCESSING"
        )
        try:
            db.add(cv_record)
            db.commit()
            db.refresh(cv_record)
        except Exception:
            db.rollback()
            if destination_path.exists():
                try:
                    os.remove(destination_path)
                except OSError:
                    pass
            raise

        # 6. Extract text and verify readability of the file (instrumented for IMP-38)
        started_at = time.perf_counter()
        if file_ext == ".pdf":
            parser = PDFParser()
        elif file_ext == ".docx":
            parser = DocxParser()
        else:
            parser = None

        raw_text: Optional[str] = None
        parse_failed = False

        if parser:
            try:
                raw_text = parser.parse(str(destination_path))
                cv_record.status = "COMPLETED"
                cv_record.error_code = None
                cv_record.error_message = None
            except Exception as exc:
                parse_failed = True
                err_code, err_msg = classify_cv_parse_exception(exc, cv_record.file_type)
                cv_record.status = "FAILED"
                cv_record.error_code = err_code
                cv_record.error_message = err_msg
                SystemLogService.log_error(
                    service="cv_parser",
                    message=f"CV parse failed ({err_code}): {err_msg}",
                    context={
                        "cv_id": str(cv_record.id),
                        "file_type": cv_record.file_type,
                        "error_code": err_code,
                    },
                )
        else:
            cv_record.status = "COMPLETED"
            cv_record.error_code = None
            cv_record.error_message = None

        # if update_profile true, extract text from cv and update candidate profile
        if not parse_failed and update_profile and raw_text and len(raw_text.strip()) > 20:
            try:
                profile_extraction_service = ProfileExtractionService()
                extracted = profile_extraction_service.extract(user_id, raw_text, db=db)
                existing_profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
                if existing_profile:
                    if extracted.summary:
                        existing_profile.summary = extracted.summary
                    if extracted.target_roles:
                        existing_profile.target_roles = extracted.target_roles
                    if extracted.skills:
                        existing_profile.skills = extracted.skills
                    if extracted.educations:
                        existing_profile.educations = extracted.educations
                    if extracted.experiences:
                        existing_profile.experiences = extracted.experiences
                    if extracted.projects:
                        existing_profile.projects = extracted.projects
                    if extracted.certifications:
                        existing_profile.certifications = extracted.certifications
                    if extracted.languages:
                        existing_profile.languages = extracted.languages
                else:
                    db.add(extracted)
                db.commit()
                invalidate_long_term_memory_cache(str(user_id))
            except Exception as exc:
                db.rollback()
                err_code, err_msg = classify_cv_extraction_exception(exc)
                cv_record = db.query(CV).filter(CV.id == cv_record.id).first() or cv_record
                cv_record.status = "FAILED"
                cv_record.error_code = err_code
                cv_record.error_message = err_msg
                SystemLogService.log_error(
                    service="cv_parser",
                    message=f"CV profile extraction failed ({err_code}): {err_msg}",
                    context={
                        "cv_id": str(cv_record.id),
                        "file_type": cv_record.file_type,
                        "error_code": err_code,
                    },
                )

        cv_record.processing_duration_ms = max(1, int((time.perf_counter() - started_at) * 1000))

        try:
            from app.services.notification_service import NotificationService
            if update_profile:
                NotificationService.create_notification(
                    db=db,
                    user_id=user_id,
                    title="Đồng bộ Profile từ CV thành công",
                    content=f"Dữ liệu từ '{cv_record.file_name}' đã được trích xuất và cập nhật vào Hồ sơ cá nhân của bạn.",
                    type="CV_PARSED",
                    link="/profile",
                    metadata={"cv_id": str(cv_record.id)},
                )
            else:
                NotificationService.create_notification(
                    db=db,
                    user_id=user_id,
                    title="Tải lên CV thành công",
                    content=f"Tệp CV '{cv_record.file_name}' đã được lưu trữ an toàn.",
                    type="CV_PARSED",
                    link="/cvs",
                    metadata={"cv_id": str(cv_record.id)},
                )
        except Exception as exc:
            logger.warning("cv_upload_notification_failed user_id=%s cv_id=%s err=%s", user_id, cv_record.id, exc)

        db.commit()
        db.refresh(cv_record)
        return cv_record

    @staticmethod
    def list_user_cvs(db: Session, user_id: uuid.UUID) -> List[CV]:
        """Retrieve all CVs uploaded by the user."""
        return db.query(CV).filter(CV.user_id == user_id).order_by(CV.created_at.desc()).all()

    @staticmethod
    def get_user_cv(db: Session, cv_id: uuid.UUID, user_id: uuid.UUID) -> CV:
        """Retrieve details of a specific CV belonging to the user."""
        cv = db.query(CV).filter(CV.id == cv_id, CV.user_id == user_id).first()
        if not cv:
            raise NotFoundError("CV not found or you do not have permission to access it.")
        return cv

    @staticmethod
    def delete_user_cv(db: Session, cv_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """
        Delete a CV from the system.
        IMPORTANT DESIGN RULE:
        - Deletes physical file in storage and database record in `cvs`.
        - DOES NOT affect or delete user's CandidateProfile,
          as CandidateProfile is completely independent from CVs.
        """
        cv = db.query(CV).filter(CV.id == cv_id, CV.user_id == user_id).first()
        if not cv:
            raise NotFoundError("CV to delete was not found.")

        # Remove physical file if it exists
        if os.path.exists(cv.file_path):
            try:
                os.remove(cv.file_path)
            except Exception as e:
                logger.warning("Could not delete physical file %s: %s", cv.file_path, e)

        # Delete database record
        db.delete(cv)
        db.commit()

    @staticmethod
    def trigger_profile_extraction_from_cv(
        db: Session,
        cv_id: uuid.UUID,
        user_id: uuid.UUID
    ) -> CandidateProfile:
        """
        Manually request extraction from an existing stored CV into Profile.
        """
        cv = db.query(CV).filter(CV.id == cv_id, CV.user_id == user_id).first()
        if not cv:
            raise NotFoundError("CV not found.")
        if cv.file_type == "pdf":
            parser = PDFParser()
        elif cv.file_type == "docx":
            parser = DocxParser()
        else:
            parser = None

        raw_text = ""
        if cv.file_path and os.path.exists(cv.file_path) and parser:
            raw_text = parser.parse(cv.file_path) or ""

        if not raw_text or len(raw_text.strip()) < 10:
            raw_text = f"Hồ sơ ứng viên từ tệp {cv.file_name}."

        profile_extraction_service = ProfileExtractionService()
        new_profile = profile_extraction_service.extract(user_id, raw_text, db=db)

        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()

        if not profile:
            db.add(new_profile)
            profile = new_profile
        else:
            profile.summary = new_profile.summary
            profile.target_roles = new_profile.target_roles
            profile.educations = new_profile.educations
            profile.skills = new_profile.skills
            profile.experiences = new_profile.experiences
            profile.projects = new_profile.projects
            profile.certifications = new_profile.certifications
            profile.languages = new_profile.languages
        db.commit()
        db.refresh(profile)
        invalidate_long_term_memory_cache(str(user_id))

        return profile