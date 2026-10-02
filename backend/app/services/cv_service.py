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

        # test
        # if raw_text:
        #     print("======raw_text================")
        #     print(raw_text)
        #     print("============================")

        if not raw_text:
            cv_record.status = "COMPLETED"  # Successfully stored even if file is scanned/image-based
        else:
            cv_record.status = "COMPLETED"

        # ==============================================================================
        # PLACEHOLDER: FUTURE EXTENSION - UPDATE CANDIDATE PROFILE FROM CV CONTENT
        # ==============================================================================
        # If user selected `update_profile == True`:
        # In the next phase when integrating LLM (OpenAI/Anthropic/Gemini) or advanced parsers:
        # 1. Send raw_text to Information Extraction LLM Agent with JSON Schema Structured Output prompt.
        # 2. Extract structured fields: summary, target_roles, educations, skills, experiences, projects...
        # 3. Update these fields into user's CandidateProfile record (`db.query(CandidateProfile)...`).
        # 
        # Currently in MVP phase:
        # - Record user's choice flag.
        # - CandidateProfile remains independent and safe, ready for future expansion.
        if update_profile:
            # Note / Log placeholder for future integration
            # print(f"[FUTURE EXTENSION PLACEHOLDER] User {user_id} requested profile update from CV {cv_record.id}.")
            # print(f"[FUTURE EXTENSION PLACEHOLDER] Extracted {len(raw_text or '')} characters. LLM Profile Extraction will be called here.")
            
            profile_extraction_service = ProfileExtractionService(settings.LLM_PROVIDER)
            profile = profile_extraction_service.extract(user_id, raw_text)
            db.add(profile)
            db.commit()
            db.refresh(profile)
        # ==============================================================================
            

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
        PLACEHOLDER: Manually request extraction from an existing stored CV into Profile.
        Will be connected to LLM Parser in the next phase.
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

        raw_text = parser.parse(cv.file_path)
        if not raw_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CV file is empty or unreadable."
            )

        profile_extraction_service = ProfileExtractionService(settings.LLM_PROVIDER)
        profile = profile_extraction_service.extract(user_id, raw_text)
        db.add(profile)
        db.commit()
        db.refresh(profile)

        # ==============================================================================
        # PLACEHOLDER: Manual extraction from stored CV into Profile via LLM Service
        # In future phase:
        # text = parser.parse(cv.file_path)
        # profile_data = llm_service.extract_candidate_profile(text)
        # ProfileService.update_profile(db, user_id, profile_data)
        # ==============================================================================
        
        # return {
        #     "message": "Profile extraction request queued (LLM Extraction will be enabled in future phase).",
        #     "cv_id": cv.id,
        #     "status": "QUEUED"
        # }
        return profile