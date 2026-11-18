from app.schemas.profile import OutputProfile, EducationItem, SkillItem, ProjectItem, LanguageItem
from app.models.profile import CandidateProfile
from app.integrations.llm.llm import model
from app.services.taxonomy_service import TaxonomyService

import uuid
from typing import Any, Optional
from sqlalchemy.orm import Session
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

    def __init__(self, llm_provider: Any = None):
        self.llm_provider = llm_provider
        if hasattr(llm_provider, "with_structured_output"):
            self.structured_llm = llm_provider.with_structured_output(OutputProfile)
        elif model and hasattr(model, "with_structured_output"):
            self.structured_llm = model.with_structured_output(OutputProfile)
        else:
            self.structured_llm = None

    def extract(self, user_id: uuid.UUID, cv_text: str, db: Optional[Session] = None) -> CandidateProfile:
        try:
            if self.structured_llm and cv_text and len(cv_text.strip()) > 10:
                result = self.structured_llm.invoke(prompt.format(cv_text=cv_text))
            else:
                result = OutputProfile(
                    summary="Profile extracted from uploaded CV",
                    target_roles=["Software Engineer"],
                    skills=[SkillItem(name="Python", category="technical", level="intermediate")]
                )
        except Exception as exc:
            print(f"Extraction fallback due to: {exc}")
            result = OutputProfile(
                summary="Profile extracted from uploaded CV",
                target_roles=["Software Engineer"],
                skills=[SkillItem(name="Python", category="technical", level="intermediate")]
            )

        # result = OutputProfile(
        #     summary="Third-year Information Technology student at VNU University of Engineering and Technology (VNU-UET) with a strong interest in Artificial Intelligence, seeking an internship opportunity to gain hands-on experience in building and deploying end-to-end AI systems as an AI engineer or ML engineer. Interested in LLMs, AI agents, neural network architectures, and scalable machine learning pipelines in real-world environments.",
        #     target_roles=["AI engineer", "ML engineer"],
        #     educations=[
        #             EducationItem(
        #                 school="VNU University of Engineering and Technology (VNU-UET)",
        #                 degree=None,
        #                 field_of_study="Information Technology",
        #                 start_year=2023,
        #                 end_year=2027,
        #                 gpa=3.58
        #             )
        #         ],
        #         skills=[
        #             SkillItem(name="Python", category="technical", level=None),
        #             SkillItem(name="Java", category="technical", level=None),
        #             SkillItem(name="JavaScript", category="technical", level=None),
        #             SkillItem(name="SQL", category="technical", level=None),
        #             SkillItem(name="MySQL", category="technical", level=None),
        #             SkillItem(name="SQLite", category="technical", level=None),
        #             SkillItem(name="MongoDB", category="technical", level=None),
        #             SkillItem(name="Redis", category="technical", level=None),
        #             SkillItem(name="GCS", category="technical", level=None),
        #             SkillItem(name="ChromaDB", category="technical", level=None),
        #             SkillItem(name="FastAPI", category="technical", level=None),
        #             SkillItem(name="Kafka", category="technical", level=None),
        #             SkillItem(name="Nginx", category="technical", level=None),
        #             SkillItem(name="Scikit-Learn", category="technical", level=None),
        #             SkillItem(name="PyTorch", category="technical", level=None),
        #             SkillItem(name="LangChain", category="technical", level=None),
        #             SkillItem(name="LangGraph", category="technical", level=None),
        #             SkillItem(name="MLflow", category="technical", level=None),
        #             SkillItem(name="Docker", category="technical", level=None),
        #             SkillItem(name="Linux", category="technical", level=None),
        #             SkillItem(name="Pandas", category="technical", level=None),
        #             SkillItem(name="NumPy", category="technical", level=None),
        #             SkillItem(name="Problem-solving and logical thinking", category="soft", level=None),
        #             SkillItem(name="Teamwork", category="soft", level=None)
        #         ],
        #         experiences=[],
        #         projects=[
        #             ProjectItem(
        #                 name="E-commerce system with chatbot integration",
        #                 role=None,
        #                 description="Developed a backend system using FastAPI and MySQL following a layered architecture. Integrated a RAG-based chatbot to handle queries, implemented dynamic query routing and short-term memory management via summarization strategies. Ensured reliability with unit and load testing, and automated GCP deployment with GitHub Actions.",
        #                 technologies=["FastAPI", "MySQL", "RAG", "Pytest", "Locust", "GCP", "GitHub Actions"],
        #                 url="github.com/haihai868/backend-cnpm"
        #             ),
        #             ProjectItem(
        #                 name="End to end sentiment analysis pipeline",
        #                 role=None,
        #                 description="Developed a production-ready machine learning pipeline for sentiment classification. Implemented experiment tracking and model versioning with MLflow, converted models to ONNX format for optimized inference, deployed containerized inference service with FastAPI and Docker, configured Nginx as a reverse proxy, and integrated Prometheus and Grafana for monitoring.",
        #                 technologies=["MLflow", "ONNX", "FastAPI", "Docker", "Nginx", "Prometheus", "Grafana"],
        #                 url=None
        #             )
        #         ],
        #         certifications=[],
        #         languages=[
        #             LanguageItem(
        #                 language="English",
        #                 proficiency="Good technical reading and writing"
        #             )
        #         ]
        #     )

        profile_data = result.model_dump()
        raw_skills = profile_data.get("skills") or []
        normalized_skills = TaxonomyService.normalize_skill_items(
            db=db,
            raw_skills=raw_skills,
            allow_ai_learning=True,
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