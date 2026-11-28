import uuid
import re
from typing import List, Dict, Any, Optional, Set
from sqlalchemy.orm import Session
from app.core.exceptions import BadRequestError, NotFoundError
from langchain_core.messages import SystemMessage, HumanMessage

from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.user import User
from app.integrations.llm import model, is_llm_configured
from app.services.taxonomy_service import TaxonomyService
from app.schemas.analysis import (
    MatchAnalysisResponse,
    ProjectEvidenceItem,
    StructuredMatchInsight,
    SkillGapItem,
    StructuredSkillGapInsight,
    SkillGapAnalysisResponse,
    JobComparisonItem,
    CareerTradeoffInsight,
    StructuredComparisonInsight,
    JobComparisonResponse,
    CVDraftResponse,
)


SKILL_ALIAS_MAP: Dict[str, str] = {
    "ts": "typescript",
    "js": "javascript",
    "py": "python",
    "pg": "postgresql",
    "mongo": "mongodb",
    "aws": "aws",
    "gcp": "gcp",
    "azure": "azure",
    "cicd": "ci_cd",
    "ci/cd": "ci_cd",
    "githubactions": "ci_cd",
    "github actions": "ci_cd",
    "nextjs": "nextjs",
    "next.js": "nextjs",
    "fastapi": "fastapi",
    "rag": "rag",
    "langchain": "langchain",
    "langgraph": "langgraph",
    "rabbitmq": "rabbitmq",
    "graphql": "graphql",
    "grpc": "grpc",
    "pytest": "pytest",
    "k8s": "kubernetes",
}

EXTENDED_TECH_KEYWORDS: Dict[str, str] = {
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "redis": "Redis",
    "kafka": "Kafka",
    "rabbitmq": "RabbitMQ",
    "aws": "AWS",
    "gcp": "GCP",
    "azure": "Azure",
    "ci/cd": "CI/CD",
    "microservices": "Microservices",
    "unit test": "Unit Test",
    "pytest": "Pytest",
    "postgresql": "PostgreSQL",
    "mongodb": "MongoDB",
    "elasticsearch": "Elasticsearch",
    "graphql": "GraphQL",
    "grpc": "gRPC",
    "typescript": "TypeScript",
    "next.js": "Next.js",
    "tailwind": "Tailwind",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "langchain": "LangChain",
    "langgraph": "LangGraph",
    "rag": "RAG",
    "prometheus": "Prometheus",
    "grafana": "Grafana",
    "terraform": "Terraform",
    "linux": "Linux",
    "nginx": "Nginx",
}

SKILL_BRIDGE_KNOWLEDGE: Dict[str, Dict[str, Any]] = {
    "kubernetes": {
        "foundations": ["docker", "fastapi", "linux", "microservices"],
        "strategy": "Chuyển tiếp từ kinh nghiệm đóng gói container và triển khai dịch vụ sang điều phối pod, Deployment, Service và ConfigMap trên Minikube/Kind.",
        "upgrade": "Viết manifests Deployment và Service Kubernetes cho container của dự án {anchor_name} để chạy thử trên Kind/Minikube.",
    },
    "redis": {
        "foundations": ["postgresql", "mysql", "fastapi", "nodejs", "python"],
        "strategy": "Tận dụng tư duy tối ưu truy vấn CSDL và backend API để triển khai mô hình Cache-Aside với TTL và Rate Limiting.",
        "upgrade": "Tích hợp Redis Cache-Aside cho các endpoint đọc dữ liệu tần suất cao trong dự án {anchor_name}.",
    },
    "kafka": {
        "foundations": ["fastapi", "nodejs", "microservices", "python", "java", "rabbitmq"],
        "strategy": "Áp dụng kinh nghiệm xây dựng backend service để tách các tác vụ bất đồng bộ sang mô hình Event-Driven Producer/Consumer.",
        "upgrade": "Bổ sung luồng Producer/Consumer Kafka xử lý sự kiện nền cho dự án {anchor_name}.",
    },
    "rabbitmq": {
        "foundations": ["fastapi", "nodejs", "microservices", "python", "java", "kafka"],
        "strategy": "Chuyển hóa kiến thức API bất đồng bộ sang mô hình Message Queue (Exchange/Routing Key/DLQ) cho tác vụ nền.",
        "upgrade": "Tích hợp hàng đợi RabbitMQ xử lý công việc bất đồng bộ trong dự án {anchor_name}.",
    },
    "aws": {
        "foundations": ["docker", "nginx", "linux", "ci_cd", "gcp"],
        "strategy": "Dựa trên nền tảng Docker và Linux để triển khai dịch vụ container lên ECS/EC2 và kết nối Object Storage (S3).",
        "upgrade": "Đóng gói và triển khai dịch vụ từ dự án {anchor_name} lên AWS ECS/Fargate kèm S3.",
    },
    "gcp": {
        "foundations": ["docker", "nginx", "linux", "ci_cd", "aws"],
        "strategy": "Dựa trên nền tảng Docker/Linux để triển khai serverless container lên Cloud Run và quản lý dữ liệu trên Cloud SQL.",
        "upgrade": "Deploy dịch vụ Docker của dự án {anchor_name} lên Google Cloud Run kết nối Cloud SQL.",
    },
    "azure": {
        "foundations": ["docker", "linux", "ci_cd", "aws", "gcp"],
        "strategy": "Áp dụng nền tảng container/DevOps để vận hành ứng dụng trên Azure Container Apps.",
        "upgrade": "Triển khai thử nghiệm dịch vụ dự án {anchor_name} lên Azure Container Apps.",
    },
    "typescript": {
        "foundations": ["javascript", "react", "nodejs"],
        "strategy": "Nâng cấp trực tiếp từ JavaScript/React bằng cách áp dụng kiểu dữ liệu tĩnh, interface/generic và strict type-checking.",
        "upgrade": "Bật TypeScript strict mode và định nghĩa API types chuẩn cho dự án {anchor_name}.",
    },
    "nextjs": {
        "foundations": ["javascript", "react", "typescript"],
        "strategy": "Chuyển đổi từ SPA React thuần sang App Router, Server Components và cơ chế SSR/ISR để tối ưu hiệu năng và SEO.",
        "upgrade": "Chuyển một luồng giao diện chính của dự án {anchor_name} sang kiến trúc App Router của Next.js.",
    },
    "ci_cd": {
        "foundations": ["git", "pytest", "unit_testing", "docker"],
        "strategy": "Kết hợp quy trình Git và kiểm thử tự động thành pipeline build, test và kiểm tra chất lượng khi push code.",
        "upgrade": "Thêm workflow GitHub Actions tự động chạy unit test và build Docker image cho dự án {anchor_name}.",
    },
    "prometheus": {
        "foundations": ["docker", "fastapi", "linux", "nginx"],
        "strategy": "Bổ sung endpoint `/metrics` từ hệ thống API sẵn có để thu thập độ trễ, throughput và tỷ lệ lỗi theo thời gian thực.",
        "upgrade": "Tích hợp Prometheus exporter thu thập chỉ số latency API cho dự án {anchor_name}.",
    },
    "grafana": {
        "foundations": ["prometheus", "docker", "linux"],
        "strategy": "Xây dựng dashboard trực quan hóa các chỉ số hệ thống từ Prometheus và thiết lập cảnh báo ngưỡng lỗi.",
        "upgrade": "Dựng dashboard Grafana giám sát tình trạng dịch vụ cho dự án {anchor_name}.",
    },
    "terraform": {
        "foundations": ["aws", "gcp", "docker", "linux", "ci_cd"],
        "strategy": "Chuyển thao tác cấu hình hạ tầng thủ công sang mô tả Infrastructure as Code (IaC) có thể tái lập.",
        "upgrade": "Viết module Terraform khai báo tài nguyên mạng và container cho dự án {anchor_name}.",
    },
    "graphql": {
        "foundations": ["fastapi", "rest_api", "python", "typescript", "javascript"],
        "strategy": "Chuyển tiếp từ thiết kế REST endpoint sang Schema SDL, Query/Mutation resolver và tránh lỗi N+1 query.",
        "upgrade": "Bổ sung GraphQL endpoint phục vụ truy vấn dữ liệu linh hoạt cho dự án {anchor_name}.",
    },
    "grpc": {
        "foundations": ["fastapi", "microservices", "python", "golang"],
        "strategy": "Áp dụng kinh nghiệm thiết kế API sang định nghĩa `.proto` hợp đồng dữ liệu nhị phân hiệu năng cao giữa các service.",
        "upgrade": "Tách một giao tiếp nội bộ trong dự án {anchor_name} sang gRPC/Protobuf.",
    },
    "langgraph": {
        "foundations": ["python", "langchain", "fastapi", "rag"],
        "strategy": "Mở rộng từ chuỗi prompt tuyến tính sang đồ thị trạng thái đa tác tử (StateGraph, Checkpointer, HITL interrupt).",
        "upgrade": "Thiết kế lại luồng điều phối tác vụ AI trong dự án {anchor_name} bằng StateGraph.",
    },
}


def _normalize_skill(skill: str) -> str:
    """Normalize skill name via common alias map and O(1) In-Memory Open Taxonomy Cache."""
    raw_lower = str(skill or "").strip().lower()
    compact = re.sub(r"[\.\-\_\s]+", "", raw_lower)
    mapped = SKILL_ALIAS_MAP.get(raw_lower) or SKILL_ALIAS_MAP.get(compact) or skill
    return TaxonomyService.resolve_skill(mapped, allow_ai_learning=False).canonical_name


class AnalysisService:
    @staticmethod
    def _extract_profile_skills(profile: CandidateProfile) -> Set[str]:
        """Extract a normalized set of skill names from candidate profile."""
        skills = set()
        if not profile or not profile.skills:
            return skills

        for item in profile.skills:
            if isinstance(item, dict) and "name" in item:
                skills.add(_normalize_skill(str(item["name"])))
            elif isinstance(item, str):
                skills.add(_normalize_skill(item))
        return skills

    @staticmethod
    def _get_raw_profile_skills(profile: Optional[CandidateProfile]) -> List[str]:
        """Get original skill names from candidate profile."""
        raw_skills: List[str] = []
        if not profile or not profile.skills:
            return raw_skills

        for item in profile.skills:
            if isinstance(item, dict) and "name" in item:
                raw_skills.append(str(item["name"]))
            elif isinstance(item, str):
                raw_skills.append(item)
        return raw_skills

    @classmethod
    def _enrich_with_llm(
        cls,
        schema_cls: Any,
        system_prompt: str,
        user_prompt: str,
        llm_provider: Any = None,
    ) -> Optional[Any]:
        """Tier-2 helper: invoke structured LLM safely with graceful fallback to None."""
        active_llm = llm_provider if llm_provider is not None else (model if is_llm_configured() else None)
        if active_llm is None or not hasattr(active_llm, "with_structured_output"):
            return None

        try:
            structured_llm = active_llm.with_structured_output(schema_cls)
            result = structured_llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ])
            return result
        except Exception:
            return None

    @classmethod
    def _extract_deep_jd_skills(cls, job: Job, db: Optional[Session] = None) -> List[str]:
        """
        Scan job.description using word-boundary EXTENDED_TECH_KEYWORDS regex and Open Taxonomy Cache,
        deduplicating against required_skills and preferred_skills.
        """
        text_content = job.description or ""
        if not text_content.strip():
            return []

        existing_norm: Set[str] = {
            _normalize_skill(s)
            for s in ((job.required_skills or []) + (job.preferred_skills or []))
            if s
        }
        found: List[str] = []
        seen_norm: Set[str] = set()

        def _register_candidate(display_name: str) -> None:
            norm = _normalize_skill(display_name)
            if not norm or norm in existing_norm or norm in seen_norm:
                return
            seen_norm.add(norm)
            found.append(display_name)

        # 1. Word-boundary match for curated EXTENDED_TECH_KEYWORDS
        text_lower = text_content.lower()
        for kw, display_name in EXTENDED_TECH_KEYWORDS.items():
            pattern = rf"(?<![A-Za-z0-9]){re.escape(kw)}(?![A-Za-z0-9])"
            if re.search(pattern, text_lower):
                _register_candidate(display_name)

        # 2. Scan via In-Memory Open Taxonomy Cache
        for scanned_dto in TaxonomyService.scan_text_for_skills(text_content, db=db):
            _register_candidate(scanned_dto.display_name)

        return found

    @staticmethod
    def _match_record_skills(
        evidence_text: str,
        tech_list: List[str],
        jd_norm_to_display: Dict[str, str],
    ) -> tuple[List[str], Set[str]]:
        """Collect JD skills mentioned in a project or experience entry."""
        item_matched: List[str] = []
        seen_item_norm: Set[str] = set()

        for t in tech_list:
            tn = _normalize_skill(t)
            if tn in jd_norm_to_display and tn not in seen_item_norm:
                seen_item_norm.add(tn)
                item_matched.append(jd_norm_to_display[tn])

        for norm_s, disp_s in jd_norm_to_display.items():
            if norm_s in seen_item_norm:
                continue
            if re.search(rf"(?<![A-Za-z0-9]){re.escape(disp_s.lower())}(?![A-Za-z0-9])", evidence_text):
                seen_item_norm.add(norm_s)
                item_matched.append(disp_s)

        return item_matched, seen_item_norm

    @classmethod
    def _extract_evidence_from_profile(
        cls,
        profile: Optional[CandidateProfile],
        job: Job,
        matched_skills: List[str],
        db: Optional[Session] = None,
    ) -> List[ProjectEvidenceItem]:
        """
        Tier-1 Evidence Mapper: correlate candidate's actual projects and work experiences
        strictly against the job's required/preferred/extended skills.
        """
        if not profile:
            return []

        deep_skills = cls._extract_deep_jd_skills(job, db=db)
        jd_skills_all = list(dict.fromkeys((job.required_skills or []) + (job.preferred_skills or []) + deep_skills))
        req_norm_set = {_normalize_skill(s) for s in (job.required_skills or [])}

        jd_norm_to_display: Dict[str, str] = {}
        for s in jd_skills_all:
            n = _normalize_skill(s)
            if n and n not in jd_norm_to_display:
                jd_norm_to_display[n] = s
        matched_norm_set = {_normalize_skill(s) for s in matched_skills}

        records: List[Dict[str, Any]] = []
        for prj in (profile.projects or []):
            if not isinstance(prj, dict):
                continue
            pname = str(prj.get("name") or "").strip()
            if not pname:
                continue
            prole = str(prj.get("role") or "").strip()
            pdesc = str(prj.get("description") or "").strip()
            ptechs = prj.get("technologies") or []
            tech_list = [str(t).strip() for t in ptechs if t] if isinstance(ptechs, list) else []
            records.append({
                "source_type": "project",
                "source_name": pname,
                "evidence_text": f"{pname} {prole} {pdesc} {' '.join(tech_list)}".lower(),
                "tech_list": tech_list,
                "fallback_skills": tech_list[:3] if (matched_norm_set and tech_list) else [],
            })

        for exp in (profile.experiences or []):
            if not isinstance(exp, dict):
                continue
            company = str(exp.get("company") or "").strip()
            role = str(exp.get("role") or exp.get("position") or "").strip()
            if not company and not role:
                continue
            source_name = f"{role} @ {company}" if (role and company) else (role or company)
            edesc = str(exp.get("description") or "").strip()
            etechs = exp.get("technologies") or []
            tech_list = [str(t).strip() for t in etechs if t] if isinstance(etechs, list) else []
            records.append({
                "source_type": "experience",
                "source_name": source_name,
                "evidence_text": f"{role} {company} {edesc} {' '.join(tech_list)}".lower(),
                "tech_list": tech_list,
                "fallback_skills": matched_skills[:3] if (edesc and matched_skills) else [],
            })

        candidates: List[tuple[int, ProjectEvidenceItem]] = []
        for rec in records:
            item_matched, seen_item_norm = cls._match_record_skills(
                rec["evidence_text"], rec["tech_list"], jd_norm_to_display
            )
            if not item_matched and not rec["fallback_skills"]:
                continue

            overlap_skills = item_matched or rec["fallback_skills"]
            req_hits = sum(1 for n in seen_item_norm if n in req_norm_set)
            req_ref = ", ".join(overlap_skills[:3]) if overlap_skills else ", ".join((job.required_skills or [job.title])[:2])
            if rec["source_type"] == "project":
                explanation = (
                    f"Dự án '{rec['source_name']}' đã trực tiếp vận dụng {req_ref}, "
                    f"chứng minh năng lực triển khai thực tế sát với yêu cầu vị trí {job.title} tại {job.company}."
                )
            else:
                explanation = (
                    f"Kinh nghiệm ở vai trò {rec['source_name']} cung cấp nền tảng thực chiến về {req_ref}, "
                    f"phù hợp để đảm nhận công việc {job.title} tại {job.company}."
                )
            candidates.append((
                req_hits * 10 + len(item_matched),
                ProjectEvidenceItem(
                    source_type=rec["source_type"],
                    source_name=rec["source_name"],
                    matched_skills=overlap_skills[:6],
                    jd_requirement=req_ref,
                    alignment_explanation=explanation,
                ),
            ))

        candidates.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in candidates[:5]]

    @classmethod
    def _build_deterministic_talking_points(
        cls,
        profile: Optional[CandidateProfile],
        job: Job,
        matched_req: List[str],
        matched_pref: List[str],
        evidence_items: List[ProjectEvidenceItem],
    ) -> List[str]:
        """Generate 2–3 grounded interview talking points anchored to real projects/experiences."""
        points: List[str] = []
        for ev in evidence_items[:2]:
            skills_txt = ", ".join(ev.matched_skills[:3]) if ev.matched_skills else ev.jd_requirement
            if ev.source_type == "project":
                points.append(
                    f"Trình bày kiến trúc và các quyết định kỹ thuật trong dự án '{ev.source_name}' khi sử dụng {skills_txt} để giải quyết bài toán của {job.company}."
                )
            else:
                points.append(
                    f"Nhấn mạnh bài học thực tế từ vai trò '{ev.source_name}' với {skills_txt} và cách bạn áp dụng vào vị trí {job.title}."
                )

        strong_skills = (matched_req + matched_pref)[:4]
        if strong_skills and len(points) < 3:
            points.append(
                f"Chuẩn bị ví dụ cụ thể (tình huống - hành động - kết quả) cho các kỹ năng trọng tâm: {', '.join(strong_skills)}."
            )
        if len(points) < 2:
            points.append(
                f"Nêu rõ định hướng đóng góp nhanh trong 30-60 ngày đầu ở vị trí {job.title} tại {job.company}."
            )
        return points[:3]

    @classmethod
    def _build_bridge_for_skill(
        cls,
        missing_skill: str,
        user_skills_raw: List[str],
        profile: Optional[CandidateProfile],
        job: Job,
        sibling_user_skill: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Build personalized bridge learning path strictly grounded in candidate's existing skills."""
        norm_missing = _normalize_skill(missing_skill)
        knowledge = SKILL_BRIDGE_KNOWLEDGE.get(norm_missing)

        existing_foundation: List[str] = []
        seen_foundation_norm: Set[str] = set()

        if knowledge:
            foundation_norms = {_normalize_skill(f) for f in knowledge["foundations"]}
            for raw_s in user_skills_raw:
                rn = _normalize_skill(raw_s)
                if rn in foundation_norms and rn not in seen_foundation_norm:
                    seen_foundation_norm.add(rn)
                    existing_foundation.append(raw_s)

        if sibling_user_skill:
            sn = _normalize_skill(sibling_user_skill)
            if sn not in seen_foundation_norm:
                seen_foundation_norm.add(sn)
                existing_foundation.append(sibling_user_skill)

        if not existing_foundation and user_skills_raw:
            for raw_s in user_skills_raw[:2]:
                rn = _normalize_skill(raw_s)
                if rn not in seen_foundation_norm:
                    seen_foundation_norm.add(rn)
                    existing_foundation.append(raw_s)

        anchor_name = "dự án cá nhân hiện tại"
        if profile:
            if profile.projects and isinstance(profile.projects[0], dict) and profile.projects[0].get("name"):
                anchor_name = str(profile.projects[0]["name"]).strip()
            elif profile.experiences and isinstance(profile.experiences[0], dict):
                exp0 = profile.experiences[0]
                role0 = str(exp0.get("role") or exp0.get("position") or "vị trí gần nhất").strip()
                comp0 = str(exp0.get("company") or "").strip()
                anchor_name = f"{role0} tại {comp0}" if comp0 else role0

        foundation_str = ", ".join(existing_foundation) if existing_foundation else "nền tảng kỹ thuật hiện có"
        if knowledge:
            bridge_strategy = f"Từ nền tảng {foundation_str}: {knowledge['strategy']}"
            upgrade_suggestion = knowledge["upgrade"].format(anchor_name=anchor_name)
        else:
            bridge_strategy = (
                f"Kết nối tư duy từ {foundation_str} để nắm vững kiến trúc cốt lõi và thực hành {missing_skill} "
                f"theo bối cảnh bài toán của {job.company}."
            )
            upgrade_suggestion = (
                f"Bổ sung 1 module thử nghiệm áp dụng {missing_skill} trực tiếp vào '{anchor_name}'."
            )

        return {
            "existing_foundation": existing_foundation,
            "bridge_strategy": bridge_strategy,
            "project_upgrade_suggestion": upgrade_suggestion,
        }

    @classmethod
    def _build_capstone_project_idea(
        cls,
        profile: Optional[CandidateProfile],
        job: Job,
        critical_gaps: List[SkillGapItem],
        important_gaps: List[SkillGapItem],
    ) -> str:
        """Suggest a concrete capstone project or upgrade to existing project covering top 2–3 missing skills."""
        priority_skills = [g.skill for g in (critical_gaps + important_gaps)[:3]]
        skills_text = ", ".join(priority_skills) if priority_skills else ", ".join((job.required_skills or ["hệ thống"])[:2])

        if profile and profile.projects and isinstance(profile.projects[0], dict) and profile.projects[0].get("name"):
            anchor_project = str(profile.projects[0]["name"]).strip()
            return (
                f"Nâng cấp trực tiếp dự án '{anchor_project}' bằng cách tích hợp {skills_text} "
                f"kèm bộ kiểm thử tự động và tài liệu kiến trúc để đáp ứng bài toán thực tế cho vị trí {job.title} tại {job.company}."
            )

        role_ref = (
            profile.target_roles[0]
            if profile and profile.target_roles
            else job.title
        )
        return (
            f"Xây dựng dự án thực hành chuẩn production cho định hướng {role_ref}, tích hợp đồng bộ {skills_text} "
            f"để chứng minh năng lực sẵn sàng cho vị trí {job.title} tại {job.company}."
        )

    @classmethod
    def _compute_growth_skills(
        cls,
        job: Job,
        user_skill_dtos: Dict[str, Any],
        user_skills_raw: List[str],
        db: Optional[Session] = None,
    ) -> List[str]:
        """
        Determine growth_skills for a job:
          - job.preferred_skills (not already exact matched by user, or preferred bonus skills)
          - missing skills from required_skills & deep JD scan that can be bridged from user's foundation
            (via SKILL_BRIDGE_KNOWLEDGE or Tier-3 sibling match).
        """
        user_norm_set = set(user_skill_dtos.keys()) | {_normalize_skill(s) for s in user_skills_raw}
        growth: List[str] = []
        seen_norm: Set[str] = set()

        def _add_growth(skill_label: str) -> None:
            norm = _normalize_skill(skill_label)
            if norm and norm not in seen_norm:
                seen_norm.add(norm)
                growth.append(skill_label)

        # 1. Preferred skills from JD that offer skill expansion
        for s in (job.preferred_skills or []):
            m_res = TaxonomyService.match_skill_hierarchical(s, user_skill_dtos, db=db)
            if m_res.match_tier != "exact":
                _add_growth(s)

        # 2. Missing required skills & deep JD skills that are bridgeable from user's existing skills
        deep_skills = cls._extract_deep_jd_skills(job, db=db)
        candidate_missing = list(job.required_skills or []) + deep_skills
        for s in candidate_missing:
            m_res = TaxonomyService.match_skill_hierarchical(s, user_skill_dtos, db=db)
            if m_res.match_tier in {"exact", "umbrella"}:
                continue
            norm_s = _normalize_skill(s)
            knowledge = SKILL_BRIDGE_KNOWLEDGE.get(norm_s)
            has_bridge_foundation = bool(
                knowledge and any(_normalize_skill(f) in user_norm_set for f in knowledge["foundations"])
            )
            if m_res.match_tier == "sibling" or has_bridge_foundation:
                _add_growth(s)

        return growth

    @classmethod
    def _build_tradeoff_insight(
        cls,
        ranking: List[JobComparisonItem],
        missing_req_counts: Dict[uuid.UUID, int],
    ) -> CareerTradeoffInsight:
        """Construct strategic trade-off comparison between Best Immediate Fit and Best Long-Term Growth."""
        best_fit = max(
            ranking,
            key=lambda x: (x.score, -missing_req_counts.get(x.job_id, 0)),
        )
        best_growth = max(
            ranking,
            key=lambda x: (len(x.growth_skills) * 12 + x.score * 0.5, len(x.growth_skills), x.score),
        )

        fit_reason = (
            f"Vị trí {best_fit.job_title} tại {best_fit.company} đạt điểm phù hợp cao nhất ({best_fit.score}%) "
            f"với xác suất trúng tuyển ngắn hạn mức '{best_fit.immediate_win_probability}'."
        )
        if best_growth.growth_skills:
            growth_reason = (
                f"Vị trí {best_growth.job_title} tại {best_growth.company} mở ra cơ hội mở rộng {len(best_growth.growth_skills)} "
                f"kỹ năng phát triển ({', '.join(best_growth.growth_skills[:4])}), tạo đòn bẩy nâng tầm hồ sơ dài hạn."
            )
        else:
            growth_reason = (
                f"Vị trí {best_growth.job_title} tại {best_growth.company} mang lại sự cân bằng tốt nhất giữa mức độ phù hợp "
                f"({best_growth.score}%) và dư địa phát triển chuyên môn."
            )

        strategy: List[str] = [
            f"1. Nộp hồ sơ ngay cho vị trí '{best_fit.job_title}' tại {best_fit.company} để tối ưu cơ hội phỏng vấn sớm.",
        ]
        if best_growth.job_id != best_fit.job_id:
            target_growth = ", ".join(best_growth.growth_skills[:3]) or ", ".join(best_growth.key_gaps[:2]) or "kỹ năng mở rộng"
            strategy.append(
                f"2. Song song dành 1–2 tuần ôn tập và nâng cấp dự án mẫu với {target_growth} để bứt phá sang vị trí '{best_growth.job_title}' tại {best_growth.company}."
            )
        else:
            strategy.append(
                f"2. Tập trung hoàn thiện portfolio và chuẩn bị phỏng vấn chuyên sâu xoay quanh {best_fit.job_title} tại {best_fit.company}."
            )

        return CareerTradeoffInsight(
            best_immediate_fit_job_id=best_fit.job_id,
            best_immediate_fit_title=f"{best_fit.job_title} ({best_fit.company})",
            best_immediate_fit_reason=fit_reason,
            best_long_term_growth_job_id=best_growth.job_id,
            best_long_term_growth_title=f"{best_growth.job_title} ({best_growth.company})",
            best_long_term_growth_reason=growth_reason,
            application_strategy=strategy,
        )

    @classmethod
    def analyze_match(
        cls,
        db: Session,
        user_id: uuid.UUID,
        job_id: uuid.UUID,
        llm_provider: Any = None,
    ) -> MatchAnalysisResponse:
        """
        AG-12: Analyze match between candidate profile and a specific job.
        Calculates deterministic Match Score (0-100), extracts grounded Evidence Map,
        and optionally enriches semantic reasoning via Tier-2 Structured LLM.
        """
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise NotFoundError(f"Job with ID '{job_id}' not found.")

        TaxonomyService.ensure_initialized(db)
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        user_skill_dtos = TaxonomyService.build_user_skill_dtos(
            profile.skills if profile and profile.skills else [],
            db=db,
        )

        req_skills: List[str] = job.required_skills or []
        pref_skills: List[str] = job.preferred_skills or []

        matched_req: List[str] = []
        missing_req: List[str] = []
        matched_pref: List[str] = []
        missing_pref: List[str] = []

        req_weight_sum = 0.0
        pref_weight_sum = 0.0
        umbrella_notes: List[str] = []
        sibling_notes: List[str] = []

        for s in req_skills:
            m_res = TaxonomyService.match_skill_hierarchical(s, user_skill_dtos, db=db)
            if m_res.match_tier == "exact":
                req_weight_sum += 1.0
                matched_req.append(s)
            elif m_res.match_tier == "umbrella":
                req_weight_sum += 0.95
                matched_req.append(s)
                umbrella_notes.append(
                    f"Đáp ứng yêu cầu nhóm '{s}' thông qua kỹ năng chuyên sâu '{m_res.matched_user_skill}' (Hierarchical Match 95%)."
                )
            elif m_res.match_tier == "sibling":
                req_weight_sum += 0.70
                missing_req.append(s)
                sibling_notes.append(
                    f"Có nền tảng tương đương '{m_res.matched_user_skill}' giúp chuyển đổi nhanh sang '{s}' ({m_res.category_title}, trọng số 70%)."
                )
            else:
                missing_req.append(s)

        for s in pref_skills:
            m_res = TaxonomyService.match_skill_hierarchical(s, user_skill_dtos, db=db)
            if m_res.match_tier == "exact":
                pref_weight_sum += 1.0
                matched_pref.append(s)
            elif m_res.match_tier == "umbrella":
                pref_weight_sum += 0.95
                matched_pref.append(s)
                umbrella_notes.append(
                    f"Đáp ứng kỹ năng ưu tiên nhóm '{s}' qua '{m_res.matched_user_skill}' (95%)."
                )
            elif m_res.match_tier == "sibling":
                pref_weight_sum += 0.70
                missing_pref.append(s)
                sibling_notes.append(
                    f"Kỹ năng ưu tiên '{s}' tương đồng với '{m_res.matched_user_skill}' (70%)."
                )
            else:
                missing_pref.append(s)

        matched_skills = matched_req + matched_pref
        missing_skills = missing_req + missing_pref

        # 1. Scoring calculation (3-Tier Hierarchical Weighted Scoring)
        req_score = (req_weight_sum / len(req_skills) * 55) if req_skills else 55
        pref_score = (pref_weight_sum / len(pref_skills) * 20) if pref_skills else 15

        # Target role & experience alignment (max 15 pts)
        role_score = 0
        target_roles = [r.lower() for r in (profile.target_roles or []) if isinstance(r, str)] if profile else []
        job_title_lower = job.title.lower()
        title_tokens = set(re.findall(r'\w+', job_title_lower))
        job_role_dto = TaxonomyService.resolve_role(job.title, db=db)

        if target_roles:
            best_overlap = 0.0
            role_taxonomy_matched = False
            for r in target_roles:
                r_dto = TaxonomyService.resolve_role(r, db=db)
                if job_role_dto and r_dto and job_role_dto.role_id == r_dto.role_id:
                    role_taxonomy_matched = True
                r_tokens = set(re.findall(r'\w+', r))
                if r_tokens:
                    overlap = len(r_tokens & title_tokens) / len(r_tokens)
                    if overlap > best_overlap:
                        best_overlap = overlap
            role_score = int(best_overlap * 12) + (3 if any(t in title_tokens for t in ["developer", "engineer"]) else 0)
            if role_taxonomy_matched:
                role_score = max(role_score, 13)
        else:
            role_score = 5

        # Base candidate profile readiness bonus (max 10 pts)
        readiness_bonus = 0
        if profile:
            if profile.experiences and len(profile.experiences) > 0:
                readiness_bonus += 5
            if profile.projects and len(profile.projects) > 0:
                readiness_bonus += 3
            if profile.educations and len(profile.educations) > 0:
                readiness_bonus += 2

        raw_score = int(round(req_score + pref_score + role_score + readiness_bonus))
        final_score = max(15, min(98, raw_score))

        # 2. Fit Level
        if final_score >= 80:
            fit_level = "RẤT PHÙ HỢP"
        elif final_score >= 60:
            fit_level = "PHÙ HỢP"
        elif final_score >= 40:
            fit_level = "CẦN BỔ SUNG KỸ NĂNG"
        else:
            fit_level = "ÍT PHÙ HỢP"

        # 3. Grounded Evidence Mapping & Talking Points
        evidence_mappings = cls._extract_evidence_from_profile(profile, job, matched_skills, db=db)
        interview_talking_points = cls._build_deterministic_talking_points(
            profile, job, matched_req, matched_pref, evidence_mappings
        )

        # 4. Strengths highlights (referencing grounded projects/experiences when available)
        strengths: List[str] = []
        if matched_req:
            strengths.append(f"Kỹ năng bắt buộc đáp ứng tốt: {', '.join(matched_req[:4])}.")
        if matched_pref:
            strengths.append(f"Sở hữu các kỹ năng ưu tiên giá trị cao: {', '.join(matched_pref[:3])}.")
        strengths.extend(umbrella_notes[:2])
        if role_score >= 8:
            strengths.append(f"Định hướng chức danh '{job.title}' hoàn toàn trùng khớp với mục tiêu nghề nghiệp của bạn.")
        if evidence_mappings:
            strengths.append(
                f"Bằng chứng thực tế từ {evidence_mappings[0].source_name} chứng minh năng lực triển khai {', '.join(evidence_mappings[0].matched_skills[:3])}."
            )
        elif profile and profile.projects:
            strengths.append("Hồ sơ có dự án thực tế chứng minh năng lực triển khai sản phẩm.")
        if not strengths:
            strengths.append("Nền tảng học vấn và định hướng phù hợp để tiếp cận vị trí này.")

        # 5. Skill gaps summary
        skill_gaps: List[str] = []
        if missing_req:
            skill_gaps.append(f"Thiếu các kỹ năng bắt buộc: {', '.join(missing_req)}.")
        if missing_pref:
            skill_gaps.append(f"Chưa có các kỹ năng ưu tiên: {', '.join(missing_pref)}.")
        skill_gaps.extend(sibling_notes[:2])
        if not skill_gaps:
            skill_gaps.append("Hồ sơ đã đáp ứng đầy đủ các từ khóa kỹ năng chính trong bài đăng.")

        # 6. Tailored advice
        if final_score >= 80:
            advice = f"Bạn là ứng viên sáng giá cho vị trí {job.title} tại {job.company}! Hãy tự tin nộp đơn và làm nổi bật các dự án thực tế liên quan đến {', '.join(matched_req[:3])}."
        elif final_score >= 60:
            advice = f"Hồ sơ của bạn khá cạnh tranh. Để nâng cao tỷ lệ trúng tuyển, hãy bổ sung một dự án nhỏ thực hành với {', '.join(missing_req[:2]) or 'các công nghệ cốt lõi'} trước khi phỏng vấn."
        else:
            advice = f"Vị trí này đòi hỏi thêm kinh nghiệm về {', '.join(missing_req[:3])}. Khuyến nghị bạn dành thời gian ôn tập kỹ thuật hoặc lưu bài đăng để theo dõi trong tương lai."

        analysis_tier = "hybrid_deterministic"

        # Tier-2 Optional Grounded LLM Enrichment
        sys_prompt = (
            "Bạn là chuyên gia phân tích tuyển dụng kỹ thuật. Dựa STRICTLY vào hồ sơ ứng viên và kết quả khớp kỹ năng Tầng 1 dưới đây, "
            "hãy diễn giải sâu sự liên kết giữa dự án/kinh nghiệm thật của ứng viên với bài toán trong JD và gợi ý các điểm nhấn phỏng vấn. "
            "Tuyệt đối không bịa đặt kỹ năng, dự án hoặc công ty không có trong dữ liệu đầu vào."
        )
        user_prompt = (
            f"Công việc: {job.title} tại {job.company}\n"
            f"Mô tả JD: {job.description or ''}\n"
            f"Điểm phù hợp cố định: {final_score}% ({fit_level})\n"
            f"Kỹ năng khớp: {matched_skills}\n"
            f"Kỹ năng thiếu: {missing_skills}\n"
            f"Dự án thật trong hồ sơ: {profile.projects if profile else []}\n"
            f"Kinh nghiệm thật trong hồ sơ: {profile.experiences if profile else []}\n"
            f"Evidence baseline: {[e.model_dump() for e in evidence_mappings]}"
        )
        enriched = cls._enrich_with_llm(StructuredMatchInsight, sys_prompt, user_prompt, llm_provider=llm_provider)
        if enriched is not None:
            if getattr(enriched, "strengths", None):
                strengths = list(enriched.strengths)
            if getattr(enriched, "skill_gaps", None):
                skill_gaps = list(enriched.skill_gaps)
            if getattr(enriched, "advice", None):
                advice = str(enriched.advice)
            if getattr(enriched, "evidence_mappings", None):
                known_sources: set[str] = set()
                if profile:
                    for p in (profile.projects or []):
                        if isinstance(p, dict) and p.get("name"):
                            known_sources.add(str(p["name"]).strip().lower())
                    for exp in (profile.experiences or []):
                        if isinstance(exp, dict):
                            comp = str(exp.get("company") or "").strip().lower()
                            role = str(exp.get("role") or exp.get("position") or "").strip().lower()
                            if comp:
                                known_sources.add(comp)
                            if role:
                                known_sources.add(role)
                            if role and comp:
                                known_sources.add(f"{role} @ {comp}")
                known_skill_map = {
                    _normalize_skill(s): s
                    for s in (cls._get_raw_profile_skills(profile) + matched_skills)
                    if s
                }
                verified_evidence: List[ProjectEvidenceItem] = []
                for ev in enriched.evidence_mappings:
                    src = str(getattr(ev, "source_name", "") or "").strip()
                    src_lower = src.lower()
                    if not known_sources or not any(k in src_lower or src_lower in k for k in known_sources):
                        continue
                    filtered_skills = [
                        known_skill_map[_normalize_skill(sk)]
                        for sk in (getattr(ev, "matched_skills", None) or [])
                        if _normalize_skill(sk) in known_skill_map
                    ]
                    if not filtered_skills:
                        continue
                    ev.matched_skills = filtered_skills
                    verified_evidence.append(ev)
                if verified_evidence:
                    evidence_mappings = verified_evidence
            if getattr(enriched, "interview_talking_points", None):
                interview_talking_points = list(enriched.interview_talking_points)
            analysis_tier = "hybrid_llm"

        return MatchAnalysisResponse(
            job_id=job.id,
            job_title=job.title,
            company=job.company,
            location=job.location,
            score=final_score,
            fit_level=fit_level,
            matched_skills=matched_skills,
            missing_skills=missing_skills,
            strengths=strengths,
            skill_gaps=skill_gaps,
            advice=advice,
            evidence_mappings=evidence_mappings,
            interview_talking_points=interview_talking_points,
            analysis_tier=analysis_tier,
        )

    @classmethod
    def analyze_skill_gap(
        cls,
        db: Session,
        user_id: uuid.UUID,
        job_id: uuid.UUID,
        llm_provider: Any = None,
    ) -> SkillGapAnalysisResponse:
        """
        AG-13: Deep-dive Skill Gap Analysis with Personalized Bridge Learning Path & Capstone Idea.
        Categorizes missing skills into Critical, Important, and Nice-to-have gaps with concrete bridge strategies.
        """
        match_data = cls.analyze_match(db, user_id, job_id, llm_provider=None)
        job = db.query(Job).filter(Job.id == job_id).first()
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        TaxonomyService.ensure_initialized(db)
        user_skills_raw = cls._get_raw_profile_skills(profile)
        user_skill_dtos = TaxonomyService.build_user_skill_dtos(
            profile.skills if profile and profile.skills else [],
            db=db,
        )
        user_norm_to_raw = {_normalize_skill(s): s for s in user_skills_raw}

        req_skills = job.required_skills or []
        pref_skills = job.preferred_skills or []

        critical_gaps: List[SkillGapItem] = []
        important_gaps: List[SkillGapItem] = []
        nice_to_have_gaps: List[SkillGapItem] = []

        seen_canonical_in_req_or_pref: Set[str] = set()

        # 1. Analyze required skills with 3-Tier Hierarchical Taxonomy Matching
        for s in req_skills:
            m_res = TaxonomyService.match_skill_hierarchical(s, user_skill_dtos, db=db)
            seen_canonical_in_req_or_pref.add(m_res.jd_canonical)
            if m_res.match_tier in {"exact", "umbrella"}:
                continue
            elif m_res.match_tier == "sibling":
                bridge = cls._build_bridge_for_skill(
                    s, user_skills_raw, profile, job, sibling_user_skill=m_res.matched_user_skill
                )
                important_gaps.append(SkillGapItem(
                    skill=s,
                    importance=f"Important (Chuyển đổi nhanh từ {m_res.matched_user_skill})",
                    reason=(
                        f"Bạn đã sở hữu '{m_res.matched_user_skill}' thuộc cùng nhóm '{m_res.category_title}', "
                        f"giúp rút ngắn thời gian làm quen với {s}."
                    ),
                    recommendation=(
                        f"Áp dụng tư duy từ {m_res.matched_user_skill} để thực hành chuyển đổi sang {s} trong 2–3 ngày."
                    ),
                    existing_foundation=bridge["existing_foundation"],
                    bridge_strategy=bridge["bridge_strategy"],
                    project_upgrade_suggestion=bridge["project_upgrade_suggestion"],
                ))
            else:
                bridge = cls._build_bridge_for_skill(s, user_skills_raw, profile, job)
                critical_gaps.append(SkillGapItem(
                    skill=s,
                    importance="Critical (Bắt buộc)",
                    reason=f"Nhà tuyển dụng {job.company} yêu cầu bắt buộc kỹ năng này trong vòng sơ loại CV.",
                    recommendation=f"Học nhanh cú pháp/kiến trúc cốt lõi của {s} và xây dựng 1 module bài tập thực hành.",
                    existing_foundation=bridge["existing_foundation"],
                    bridge_strategy=bridge["bridge_strategy"],
                    project_upgrade_suggestion=bridge["project_upgrade_suggestion"],
                ))

        # 2. Deep scan job description prose using EXTENDED_TECH_KEYWORDS & Open Taxonomy Cache
        for scanned_skill in cls._extract_deep_jd_skills(job, db=db):
            scanned_norm = _normalize_skill(scanned_skill)
            if scanned_norm in seen_canonical_in_req_or_pref:
                continue
            m_res = TaxonomyService.match_skill_hierarchical(scanned_skill, user_skill_dtos, db=db)
            if m_res.match_tier in {"exact", "umbrella"}:
                continue
            seen_canonical_in_req_or_pref.add(scanned_norm)
            bridge = cls._build_bridge_for_skill(
                scanned_skill,
                user_skills_raw,
                profile,
                job,
                sibling_user_skill=m_res.matched_user_skill if m_res.match_tier == "sibling" else None,
            )
            important_gaps.append(SkillGapItem(
                skill=scanned_skill,
                importance="Important (Quan trọng)",
                reason=f"Công nghệ '{scanned_skill}' ({m_res.category_title}) được đề cập trực tiếp trong phần mô tả công việc (JD).",
                recommendation=f"Tìm hiểu cách tích hợp {scanned_skill} vào dự án hiện tại của bạn.",
                existing_foundation=bridge["existing_foundation"],
                bridge_strategy=bridge["bridge_strategy"],
                project_upgrade_suggestion=bridge["project_upgrade_suggestion"],
            ))

        # 3. Analyze preferred skills
        recorded_skills_norm = {
            _normalize_skill(g.skill)
            for g in (critical_gaps + important_gaps)
        }
        for s in pref_skills:
            m_res = TaxonomyService.match_skill_hierarchical(s, user_skill_dtos, db=db)
            seen_canonical_in_req_or_pref.add(m_res.jd_canonical)
            if m_res.match_tier in {"exact", "umbrella"}:
                continue
            if _normalize_skill(s) not in recorded_skills_norm and m_res.jd_canonical not in recorded_skills_norm:
                bridge = cls._build_bridge_for_skill(s, user_skills_raw, profile, job)
                nice_to_have_gaps.append(SkillGapItem(
                    skill=s,
                    importance="Nice-to-have (Điểm cộng)",
                    reason="Kỹ năng ưu tiên giúp hồ sơ của bạn nổi bật hơn so với các ứng viên khác.",
                    recommendation=f"Xem qua tài liệu chính thức và nắm các khái niệm cơ bản của {s}.",
                    existing_foundation=bridge["existing_foundation"],
                    bridge_strategy=bridge["bridge_strategy"],
                    project_upgrade_suggestion=bridge["project_upgrade_suggestion"],
                ))

        # Estimate readiness timeline
        total_missing = len(critical_gaps) + len(important_gaps)
        if total_missing == 0:
            readiness_timeline = "Sẵn sàng ứng tuyển ngay hôm nay"
        elif total_missing <= 2:
            readiness_timeline = "Cần khoảng 1 - 2 tuần bổ sung và ôn tập kiến thức"
        elif total_missing <= 4:
            readiness_timeline = "Cần khoảng 3 - 4 tuần thực hành dự án mẫu"
        else:
            readiness_timeline = "Lộ trình đào tạo dài hạn (1 - 2 tháng)"

        # Action plan steps & capstone project idea
        action_plan: List[str] = []
        if critical_gaps:
            skills_str = ", ".join([g.skill for g in critical_gaps[:3]])
            action_plan.append(f"1. Tập trung tối đa vào kỹ năng cốt lõi: {skills_str}.")
        if important_gaps:
            imp_str = ", ".join([g.skill for g in important_gaps[:3]])
            action_plan.append(f"2. Học bắc cầu các công cụ mở rộng ({imp_str}) dựa trên kỹ năng nền tảng hiện có.")
        action_plan.append("3. Cập nhật CV với các từ khóa kỹ năng đã thực hành và đồng bộ lại vào Candidate Profile.")
        action_plan.append(f"4. Nộp đơn ứng tuyển tại {job.company} và chuẩn bị câu chuyện nâng cấp dự án khi phỏng vấn.")

        capstone_project_idea = cls._build_capstone_project_idea(profile, job, critical_gaps, important_gaps)
        analysis_tier = "hybrid_deterministic"

        # Tier-2 Optional Grounded LLM Enrichment
        sys_prompt = (
            "Bạn là cố vấn lộ trình nghề nghiệp kỹ thuật. Dựa vào danh sách kỹ năng hiện có và dự án thật của ứng viên, "
            "hãy tinh chỉnh chiến lược học bắc cầu (bridge_strategy), gợi ý nâng cấp dự án hiện có và capstone_project_idea. "
            "Tuyệt đối chỉ đưa kỹ năng thật sự tồn tại trong danh sách kỹ năng ứng viên vào existing_foundation."
        )
        all_gaps_summary = [
            {"skill": g.skill, "importance": g.importance, "existing_foundation": g.existing_foundation}
            for g in (critical_gaps + important_gaps + nice_to_have_gaps)
        ]
        user_prompt = (
            f"Công việc: {job.title} tại {job.company}\n"
            f"Kỹ năng ứng viên sở hữu: {user_skills_raw}\n"
            f"Dự án thật trong hồ sơ: {profile.projects if profile else []}\n"
            f"Danh sách khoảng cách kỹ năng: {all_gaps_summary}\n"
            f"Ý tưởng Capstone nền tảng: {capstone_project_idea}"
        )
        enriched = cls._enrich_with_llm(StructuredSkillGapInsight, sys_prompt, user_prompt, llm_provider=llm_provider)
        if enriched is not None:
            bridge_map = {
                _normalize_skill(b.skill): b
                for b in (getattr(enriched, "bridge_items", None) or [])
                if getattr(b, "skill", None)
            }
            for gap_item in (critical_gaps + important_gaps + nice_to_have_gaps):
                b = bridge_map.get(_normalize_skill(gap_item.skill))
                if not b:
                    continue
                if getattr(b, "reason", None):
                    gap_item.reason = b.reason
                if getattr(b, "recommendation", None):
                    gap_item.recommendation = b.recommendation
                if getattr(b, "bridge_strategy", None):
                    gap_item.bridge_strategy = b.bridge_strategy
                if getattr(b, "project_upgrade_suggestion", None):
                    gap_item.project_upgrade_suggestion = b.project_upgrade_suggestion
                # Grounded guard: only retain LLM-returned foundations that exist in candidate's profile
                if getattr(b, "existing_foundation", None):
                    verified_foundations = [
                        user_norm_to_raw[_normalize_skill(f)]
                        for f in b.existing_foundation
                        if _normalize_skill(f) in user_norm_to_raw
                    ]
                    if verified_foundations:
                        gap_item.existing_foundation = verified_foundations

            if getattr(enriched, "capstone_project_idea", None):
                capstone_project_idea = str(enriched.capstone_project_idea)
            if getattr(enriched, "action_plan", None):
                action_plan = list(enriched.action_plan)
            analysis_tier = "hybrid_llm"

        return SkillGapAnalysisResponse(
            job_id=job.id,
            job_title=job.title,
            company=job.company,
            overall_score=match_data.score,
            readiness_timeline=readiness_timeline,
            critical_gaps=critical_gaps,
            important_gaps=important_gaps,
            nice_to_have_gaps=nice_to_have_gaps,
            action_plan=action_plan,
            capstone_project_idea=capstone_project_idea,
            analysis_tier=analysis_tier,
        )

    @classmethod
    def compare_multiple_jobs(
        cls,
        db: Session,
        user_id: uuid.UUID,
        job_ids: List[uuid.UUID],
        llm_provider: Any = None,
    ) -> JobComparisonResponse:
        """
        AG-14: Multi-Job Comparative Evaluation with Career Trade-off Matrix.
        Compares 2 to 5 job postings side-by-side evaluating Immediate Fit vs Long-Term Growth.
        """
        unique_job_ids = list(dict.fromkeys(job_ids))
        if len(unique_job_ids) < 2:
            raise BadRequestError("Vui lòng cung cấp ít nhất 2 công việc khác nhau để so sánh.")
        if len(unique_job_ids) > 5:
            raise BadRequestError("Hệ thống chỉ hỗ trợ so sánh tối đa 5 công việc cùng lúc.")

        TaxonomyService.ensure_initialized(db)
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        user_skills_raw = cls._get_raw_profile_skills(profile)
        user_skill_dtos = TaxonomyService.build_user_skill_dtos(
            profile.skills if profile and profile.skills else [],
            db=db,
        )

        items: List[JobComparisonItem] = []
        missing_req_counts: Dict[uuid.UUID, int] = {}

        for jid in unique_job_ids:
            job = db.query(Job).filter(Job.id == jid).first()
            if not job:
                continue
            match_res = cls.analyze_match(db, user_id, jid, llm_provider=None)
            growth_skills = cls._compute_growth_skills(job, user_skill_dtos, user_skills_raw, db=db)

            req_set = set(job.required_skills or [])
            missing_req_counts[job.id] = sum(1 for ms in match_res.missing_skills if ms in req_set)

            if match_res.score >= 80:
                win_prob = "Cao"
            elif match_res.score >= 60:
                win_prob = "Khá cao"
            elif match_res.score >= 45:
                win_prob = "Trung bình"
            else:
                win_prob = "Thấp"

            leverage_note = (
                f"Mở rộng thêm {len(growth_skills)} kỹ năng phát triển ({', '.join(growth_skills[:3])})."
                if growth_skills
                else f"Phù hợp triển khai nhanh với nền tảng hiện có ({match_res.score}% match)."
            )

            items.append(JobComparisonItem(
                rank=0,  # Will be assigned after sorting
                job_id=job.id,
                job_title=job.title,
                company=job.company,
                location=job.location,
                employment_type=job.employment_type,
                is_remote=job.is_remote,
                score=match_res.score,
                fit_level=match_res.fit_level,
                key_strengths=match_res.strengths[:2],
                key_gaps=match_res.skill_gaps[:2],
                growth_skills=growth_skills,
                immediate_win_probability=win_prob,
                career_leverage_note=leverage_note,
            ))

        if not items:
            raise NotFoundError("Không tìm thấy thông tin các công việc được chỉ định.")

        # Sort descending by deterministic match score
        items.sort(key=lambda x: x.score, reverse=True)
        for idx, item in enumerate(items, 1):
            item.rank = idx

        best_choice = items[0]
        tradeoff_analysis = cls._build_tradeoff_insight(items, missing_req_counts)

        summary_advice = (
            f"Dựa trên hồ sơ năng lực của bạn, vị trí **#{best_choice.rank} - {best_choice.job_title}** tại **{best_choice.company}** "
            f"là lựa chọn phù hợp ngắn hạn tối ưu nhất (**{best_choice.score}%**, {best_choice.fit_level}). "
            f"Bạn nên ưu tiên nộp hồ sơ cho vị trí này trước, đồng thời cân nhắc đầu tư bổ sung kỹ năng cho vị trí "
            f"**{tradeoff_analysis.best_long_term_growth_title}** để mở rộng năng lực dài hạn."
        )
        analysis_tier = "hybrid_deterministic"

        # Tier-2 Optional Grounded LLM Enrichment (ranking & job_id selections stay locked)
        sys_prompt = (
            "Bạn là chuyên gia hoạch định chiến lược ứng tuyển. Dựa trên bảng xếp hạng Tầng 1 và lựa chọn "
            "best_immediate_fit / best_long_term_growth cố định dưới đây, hãy viết phân tích đánh đổi sắc sảo và chiến lược nộp đơn."
        )
        user_prompt = (
            f"Bảng xếp hạng: {[i.model_dump(mode='json') for i in items]}\n"
            f"Best Immediate Fit (cố định): {tradeoff_analysis.best_immediate_fit_title}\n"
            f"Best Long-Term Growth (cố định): {tradeoff_analysis.best_long_term_growth_title}\n"
            f"Kỹ năng ứng viên: {user_skills_raw}"
        )
        enriched = cls._enrich_with_llm(StructuredComparisonInsight, sys_prompt, user_prompt, llm_provider=llm_provider)
        if enriched is not None:
            if getattr(enriched, "best_immediate_fit_reason", None):
                tradeoff_analysis.best_immediate_fit_reason = str(enriched.best_immediate_fit_reason)
            if getattr(enriched, "best_long_term_growth_reason", None):
                tradeoff_analysis.best_long_term_growth_reason = str(enriched.best_long_term_growth_reason)
            if getattr(enriched, "application_strategy", None):
                tradeoff_analysis.application_strategy = list(enriched.application_strategy)
            if getattr(enriched, "summary_advice", None):
                summary_advice = str(enriched.summary_advice)
            analysis_tier = "hybrid_llm"

        return JobComparisonResponse(
            total_jobs=len(items),
            best_choice=best_choice,
            ranking=items,
            summary_advice=summary_advice,
            tradeoff_analysis=tradeoff_analysis,
            analysis_tier=analysis_tier,
        )

    @classmethod
    def generate_cv_draft(
        cls,
        db: Session,
        user_id: uuid.UUID,
        target_job_id: Optional[uuid.UUID] = None,
        natural_language_input: Optional[str] = None,
        language: str = "vi",
    ) -> CVDraftResponse:
        """
        AG-17: Generate a tailored, ATS-compliant Markdown CV draft.
        Can be generated from Candidate Profile data, from natural language descriptions,
        or a hybrid combination of both, optionally tailored for a target job.
        """
        user = db.query(User).filter(User.id == user_id).first()
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        job = db.query(Job).filter(Job.id == target_job_id).first() if target_job_id else None

        user_name = user.full_name if user and user.full_name else "Ứng viên"
        user_email = user.email if user and user.email else "candidate@example.com"

        # Gather base information from profile
        skills = cls._get_raw_profile_skills(profile) if profile else []
        target_roles = profile.target_roles if profile and profile.target_roles else []
        summary = profile.summary if profile and profile.summary else ""
        experiences = profile.experiences if profile and profile.experiences else []
        projects = profile.projects if profile and profile.projects else []
        educations = profile.educations if profile and profile.educations else []
        certifications = profile.certifications if profile and profile.certifications else []
        languages = profile.languages if profile and profile.languages else []

        # Determine primary target role
        target_role = (
            job.title if job else
            (target_roles[0] if target_roles else "Software Engineer")
        )

        highlights: List[str] = []
        highlights.append("Cấu trúc bản thảo CV được chuẩn hóa theo tiêu chuẩn hệ thống quét hồ sơ tự động (ATS).")

        if job:
            highlights.append(f"Tối ưu hóa từ khóa và kỹ năng mục tiêu theo vị trí '{job.title}' tại {job.company}.")
        if natural_language_input:
            highlights.append("Đã trích xuất và kết hợp các thông tin bổ sung từ mô tả bằng ngôn ngữ tự nhiên của bạn.")

        # Try generating via LLM if available, not in test mode, and API key present
        llm_markdown: Optional[str] = None
        is_testing = not is_llm_configured()
        if not is_testing:
            try:
                if model:
                    from langchain_core.messages import SystemMessage, HumanMessage
                    sys_prompt = (
                        "Bạn là chuyên gia tư vấn viết CV và tối ưu hồ sơ nghề nghiệp hàng đầu. "
                        "Hãy sinh một bản thảo CV đầy đủ, ấn tượng, chuyên nghiệp bằng định dạng Markdown chuẩn ATS. "
                        f"Ngôn ngữ trình bày: {'Tiếng Việt' if language == 'vi' else 'English'}.\n\n"
                        "Yêu cầu:\n"
                        "1. Bố cục đầy đủ: Header liên hệ, Tóm tắt mục tiêu (Professional Summary), Kỹ năng chuyên môn (Technical Skills), "
                        "Kinh nghiệm làm việc (viết theo mô hình STAR có số liệu định lượng), Dự án nổi bật, Học vấn & Chứng chỉ, Ngoại ngữ.\n"
                        "2. Nếu có mô tả ngôn ngữ tự nhiên từ người dùng, hãy tích hợp một cách trung thực và làm nổi bật các chi tiết đó.\n"
                        "3. Nếu có vị trí mục tiêu, hãy điều chỉnh tiêu đề và từ khóa để làm nổi bật sự phù hợp tối đa."
                    )

                    user_context = [
                        f"Họ tên: {user_name}",
                        f"Email: {user_email}",
                        f"Vị trí mục tiêu: {target_role}",
                    ]
                    if summary:
                        user_context.append(f"Tóm tắt hiện tại: {summary}")
                    if skills:
                        user_context.append(f"Kỹ năng hiện có: {', '.join(skills)}")
                    if experiences:
                        user_context.append(f"Kinh nghiệm làm việc: {experiences}")
                    if projects:
                        user_context.append(f"Dự án nổi bật: {projects}")
                    if educations:
                        user_context.append(f"Học vấn: {educations}")
                    if job:
                        user_context.append(
                            f"Công việc mục tiêu: {job.title} tại {job.company}\n"
                            f"Mô tả JD: {job.description}\n"
                            f"Kỹ năng yêu cầu: {job.required_skills}\n"
                            f"Kỹ năng ưu tiên: {job.preferred_skills}"
                        )
                    if natural_language_input:
                        user_context.append(f"Yêu cầu / Mô tả bổ sung bằng ngôn ngữ tự nhiên của ứng viên:\n{natural_language_input}")

                    prompt_content = "\n\n".join(user_context)
                    response = model.invoke([
                        SystemMessage(content=sys_prompt),
                        HumanMessage(content=prompt_content)
                    ])
                    if response and response.content:
                        llm_markdown = response.content if isinstance(response.content, str) else str(response.content)
            except Exception:
                llm_markdown = None

        # Robust Fallback Markdown Template Builder
        if not llm_markdown or len(llm_markdown.strip()) < 50:
            md_lines = []
            md_lines.append(f"# {user_name.upper()}")
            md_lines.append(f"**{target_role}**")
            md_lines.append(f"📧 {user_email} | 📍 Việt Nam | 💼 LinkedIn / GitHub\n")
            md_lines.append("---\n")

            # Summary
            md_lines.append("## 🎯 TÓM TẮT CHUYÊN MÔN (PROFESSIONAL SUMMARY)")
            if natural_language_input and not summary:
                md_lines.append(f"{natural_language_input.strip()}\n")
            elif natural_language_input and summary:
                md_lines.append(f"{summary.strip()} {natural_language_input.strip()}\n")
            elif summary:
                md_lines.append(f"{summary.strip()}\n")
            else:
                md_lines.append(
                    f"Kỹ sư phần mềm nhiệt huyết với nền tảng kỹ thuật vững chắc, định hướng phát triển chuyên sâu "
                    f"ở vai trò {target_role}. Có khả năng làm việc độc lập và phối hợp nhóm hiệu quả, sẵn sàng đóng góp "
                    f"vào các dự án phát triển sản phẩm công nghệ cao.\n"
                )

            # Skills (Zero-fabrication: never inject unowned JD required skills or placeholder tech stacks)
            md_lines.append("## 🛠️ KỸ NĂNG CHUYÊN MÔN (TECHNICAL SKILLS)")
            merged_skills = list(skills)
            if job and job.required_skills:
                owned_norm = {_normalize_skill(s) for s in merged_skills}
                missing_jd_skills = [
                    req_s for req_s in job.required_skills if _normalize_skill(req_s) not in owned_norm
                ]
                if missing_jd_skills:
                    highlights.append(
                        f"Từ khóa JD bạn chưa có trong hồ sơ (không tự chèn vào CV để tránh sai lệch): {', '.join(missing_jd_skills[:6])}"
                    )

            if merged_skills:
                md_lines.append(f"- **Kỹ năng cốt lõi:** {', '.join(merged_skills[:8])}")
                if len(merged_skills) > 8:
                    md_lines.append(f"- **Công cụ & Kỹ thuật bổ trợ:** {', '.join(merged_skills[8:])}")
            else:
                md_lines.append("- *Chưa cập nhật danh sách kỹ năng trong hồ sơ ứng viên.*")
            md_lines.append("")

            # Experience (Zero-fabrication: render only grounded profile experiences)
            md_lines.append("## 💼 KINH NGHIỆM LÀM VIỆC (PROFESSIONAL EXPERIENCE)")
            if experiences:
                for exp in experiences:
                    cname = exp.get("company", "Doanh nghiệp")
                    crole = exp.get("role") or exp.get("position") or target_role
                    sdate = exp.get("start_date", "")
                    edate = exp.get("end_date", "Hiện tại")
                    period = f" *({sdate} – {edate})*" if (sdate or edate) else ""
                    desc = exp.get("description", "")
                    md_lines.append(f"### {crole} — **{cname}**{period}")
                    if desc:
                        md_lines.append(f"- {desc}\n")
                    else:
                        md_lines.append("")
            else:
                md_lines.append("*(Chưa có dữ liệu kinh nghiệm làm việc trong hồ sơ — hãy bổ sung kinh nghiệm hoặc mô tả trực tiếp để AI định dạng giúp bạn.)*\n")

            # Projects (Zero-fabrication: render only grounded profile projects)
            md_lines.append("## 🚀 DỰ ÁN NỔI BẬT (KEY PROJECTS)")
            if projects:
                for prj in projects:
                    pname = prj.get("name", "Dự án")
                    ptech = prj.get("technologies") or []
                    tech_str = ", ".join(ptech) if isinstance(ptech, list) else str(ptech)
                    pdesc = prj.get("description", "")
                    md_lines.append(f"### Dự án: **{pname}**")
                    if tech_str:
                        md_lines.append(f"- **Công nghệ:** {tech_str}")
                    if pdesc:
                        md_lines.append(f"- **Mô tả:** {pdesc}\n")
                    else:
                        md_lines.append("")
            else:
                md_lines.append("*(Chưa có dữ liệu dự án trong hồ sơ.)*\n")

            # Education (Zero-fabrication: omit fake university entries)
            md_lines.append("## 🎓 HỌC VẤN (EDUCATION)")
            if educations:
                for edu in educations:
                    school = edu.get("school", "Trường học")
                    field = edu.get("field_of_study", "")
                    syr = edu.get("start_year", "")
                    eyr = edu.get("end_year", "")
                    gpa = edu.get("gpa", "")
                    field_str = f" — Chuyên ngành {field}" if field else ""
                    yr_str = f" *({syr} – {eyr})*" if (syr or eyr) else ""
                    gpa_str = f" | GPA: {gpa}" if gpa else ""
                    md_lines.append(f"- **{school}**{field_str}{yr_str}{gpa_str}")
            else:
                md_lines.append("*(Chưa có dữ liệu học vấn trong hồ sơ.)*")

            # Certifications & Languages
            if certifications:
                md_lines.append("\n## 📜 CHỨNG CHỈ (CERTIFICATIONS)")
                for cert in certifications:
                    cname = cert.get("name", "")
                    corg = cert.get("issuer") or cert.get("issuing_organization") or ""
                    org_str = f" — {corg}" if corg else ""
                    md_lines.append(f"- {cname}{org_str}")

            if languages:
                md_lines.append("\n## 🌐 NGOẠI NGỮ (LANGUAGES)")
                for lang in languages:
                    lname = lang.get("language", "")
                    lprof = lang.get("proficiency", "")
                    prof_str = f": {lprof}" if lprof else ""
                    md_lines.append(f"- **{lname}**{prof_str}")

            final_markdown = "\n".join(md_lines)
        else:
            final_markdown = llm_markdown

        clean_filename_name = re.sub(r'\W+', '_', user_name.strip())
        clean_filename_role = re.sub(r'\W+', '_', target_role.strip())
        doc_title = f"CV_{clean_filename_name}_{clean_filename_role}.md"

        structured_data = {
            "candidate_name": user_name,
            "target_role": target_role,
            "skills": merged_skills if 'merged_skills' in locals() else skills,
            "has_natural_language_input": bool(natural_language_input),
            "tailored_job_id": str(target_job_id) if target_job_id else None,
        }

        return CVDraftResponse(
            title=doc_title,
            markdown_content=final_markdown,
            target_job_title=job.title if job else None,
            target_company=job.company if job else None,
            highlights=highlights,
            structured_data=structured_data,
        )

