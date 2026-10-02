from app.schemas.profile import OutputProfile
from app.models.profile import CandidateProfile
import uuid
from typing import Any, Optional
from langchain.chat_models import BaseChatModel
from langchain_core.prompts import PromptTemplate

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

    def __init__(self, llm_provider: BaseChatModel):
        self.structured_llm = llm_provider.with_structured_output(OutputProfile)

    def extract(self, user_id: uuid.UUID, cv_text: str) -> OutputProfile:
        result = self.structured_llm.invoke(prompt.format(cv_text=cv_text))

        new_profile = CandidateProfile(
            user_id=user_id,
            summary=result.summary,
            target_roles=result.target_roles,
            educations=result.educations,
            skills=result.skills,
            experiences=result.experiences,
            projects=result.projects,
            certifications=result.certifications,
            languages=result.languages
        )
        return new_profile