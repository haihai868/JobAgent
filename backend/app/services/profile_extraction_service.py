from app.schemas.profile import OutputProfile, EducationItem, SkillItem, ProjectItem, LanguageItem
from app.models.profile import CandidateProfile
from app.integrations.llm.llm import model
from app.services.taxonomy_service import TaxonomyService

import logging
import uuid
from typing import Any, Optional
from sqlalchemy.orm import Session
from langchain_core.prompts import PromptTemplate

logger = logging.getLogger(__name__)


prompt_text = """
You are a CV information extraction system.

Your task is to extract structured information from the
provided CV.

Rules:

1. Only extract information explicitly supported by the CV.
2. Do not invent missing information.
3. If a field is not available, return an empty list or null.
4. Preserve the original meaning of the candidate's information.
5. Normalize obvious variations of technology names when safe.
6. Keep project descriptions concise but faithful to the CV.

CV CONTENT:
{cv_text}
"""

prompt = PromptTemplate.from_template(prompt_text)

class ProfileExtractionService:
    """Business service extract CV text to candidate profile."""

    def __init__(self, llm_provider: Any = None):
        self.llm_provider = llm_provider
        self.last_used_fallback: bool = False
        self.last_error: Optional[str] = None
        if hasattr(llm_provider, "with_structured_output"):
            self.structured_llm = llm_provider.with_structured_output(OutputProfile)
        elif model and hasattr(model, "with_structured_output"):
            self.structured_llm = model.with_structured_output(OutputProfile)
        else:
            self.structured_llm = None

    def extract(
        self,
        user_id: uuid.UUID,
        cv_text: str,
        db: Optional[Session] = None,
        allow_ai_learning: bool = False,
    ) -> CandidateProfile:
        from app.services.ats_cv_engine import extract_skills_from_text

        self.last_used_fallback = False
        self.last_error = None
        result: Optional[OutputProfile] = None

        if self.structured_llm and cv_text and len(cv_text.strip()) > 10:
            try:
                result = self.structured_llm.invoke(prompt.format(cv_text=cv_text))
            except Exception as exc:
                self.last_used_fallback = True
                self.last_error = str(exc)
                logger.warning("Profile extraction LLM failed, falling back to grounded CV extraction: %s", exc)
        else:
            self.last_used_fallback = True
            self.last_error = "llm_not_configured" if not self.structured_llm else "empty_cv_text"

        if result is None:
            grounded_names = extract_skills_from_text(cv_text or "", db=db) if cv_text else []
            fallback_skills = [
                SkillItem(name=sk, category="technical", level=None)
                for sk in grounded_names
            ]
            fallback_roles = [] if (cv_text and cv_text.strip()) else ["Software Engineer"]
            result = OutputProfile(
                summary="Profile extracted from uploaded CV",
                target_roles=fallback_roles,
                skills=fallback_skills,
            )

        profile_data = result.model_dump()
        raw_skills = profile_data.get("skills") or []
        normalized_skills = TaxonomyService.normalize_skill_items(
            db=db,
            raw_skills=raw_skills,
            allow_ai_learning=allow_ai_learning,
            llm_provider=self.llm_provider,
        )

        new_profile = CandidateProfile(
            user_id=user_id,
            summary=profile_data["summary"],
            target_roles=profile_data["target_roles"] or [],
            educations=profile_data["educations"] or [],
            skills=normalized_skills,
            experiences=profile_data["experiences"] or [],
            projects=profile_data["projects"] or [],
            certifications=profile_data["certifications"] or [],
            languages=profile_data["languages"] or [],
        )
        return new_profile