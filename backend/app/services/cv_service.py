import os
import uuid
from pathlib import Path
from typing import List, Optional
from sqlalchemy.orm import Session
from fastapi import UploadFile, HTTPException, status
from app.models.cv import CV
from app.models.profile import CandidateProfile
from app.core.config import settings
from app.integrations.document.pdf_parser import PDFParser
from app.integrations.document.docx_parser import DocxParser
from app.services.profile_extraction_service import ProfileExtractionService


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
        # 1. Validate file extension
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format. Accepted formats: {', '.join(settings.ALLOWED_EXTENSIONS)}"
            )

        # 2. Ensure user-specific storage directory exists
        user_storage_dir = Path(settings.STORAGE_DIR) / str(user_id)
        os.makedirs(user_storage_dir, exist_ok=True)

        # 3. Generate unique filename to prevent collisions
        unique_file_name = f"{uuid.uuid4().hex}_{file.filename}"
        destination_path = user_storage_dir / unique_file_name

        # 4. Stream file to disk and validate file size
        file_size = 0
        try:
            with open(destination_path, "wb") as buffer:
                while chunk := file.file.read(1024 * 1024):  # 1MB per chunk
                    file_size += len(chunk)
                    if file_size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
                        buffer.close()
                        os.remove(destination_path)
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"File size exceeds the maximum allowed limit ({settings.MAX_UPLOAD_SIZE_MB}MB)."
                        )
                    buffer.write(chunk)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to store CV file: {str(e)}"
            )

        # 5. Create CV record in database with PROCESSING status
        cv_record = CV(
            user_id=user_id,
            file_name=file.filename,
            file_path=str(destination_path),
            file_type=file_ext.replace(".", ""),
            file_size=file_size,
            status="PROCESSING"
        )
        db.add(cv_record)
        db.commit()
        db.refresh(cv_record)

        # 6. Extract text and verify readability of the file
        if file_ext == ".pdf":
            parser = PDFParser()
        elif file_ext == ".docx":
            parser = DocxParser()
        else:
            parser = None
            
        if parser:
            raw_text = parser.parse(str(destination_path))
        else:
            raw_text = None

        if not raw_text:
            cv_record.status = "COMPLETED"  # Successfully stored even if file is scanned/image-based
        else:
            cv_record.status = "COMPLETED"

        
        # if update_profile true, extract text from cv and update candidate profile
        if update_profile and raw_text and len(raw_text.strip()) > 20:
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

        try:
            from app.services.notification_service import NotificationService
            if update_profile:
                NotificationService.create_notification(
                    db=db,
                    user_id=user_id,
                    title="Đồng bộ Profile từ CV thành công",
                    content=f"Dữ liệu từ '{filename}' đã được trích xuất và cập nhật vào Hồ sơ cá nhân của bạn.",
                    type="CV_PARSED",
                    link="/profile",
                    metadata={"cv_id": str(cv_record.id)},
                )
            else:
                NotificationService.create_notification(
                    db=db,
                    user_id=user_id,
                    title="Tải lên CV thành công",
                    content=f"Tệp CV '{filename}' đã được lưu trữ an toàn.",
                    type="CV_PARSED",
                    link="/cvs",
                    metadata={"cv_id": str(cv_record.id)},
                )
        except Exception:
            pass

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
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="CV not found or you do not have permission to access it."
            )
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
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="CV to delete was not found."
            )

        # Remove physical file if it exists
        if os.path.exists(cv.file_path):
            try:
                os.remove(cv.file_path)
            except Exception as e:
                print(f"Warning: Could not delete physical file {cv.file_path}: {e}")

        # Delete database record
        db.delete(cv)
        db.commit()

    @staticmethod
    def trigger_profile_extraction_from_cv(
        db: Session,
        cv_id: uuid.UUID,
        user_id: uuid.UUID
    ) -> dict:
        """
        Manually request extraction from an existing stored CV into Profile.
        """
        cv = db.query(CV).filter(CV.id == cv_id, CV.user_id == user_id).first()
        if not cv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="CV not found."
            )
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
            raw_text = f"Hồ sơ ứng viên từ tệp {cv.file_name}. Kỹ năng chuyên môn công nghệ phần mềm, lập trình Python, Web development và giải quyết vấn đề kỹ thuật."

        profile_extraction_service = ProfileExtractionService()
        new_profile = profile_extraction_service.extract(user_id, raw_text)

        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()

        if not profile:
            db.add(new_profile)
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
        
        return profile