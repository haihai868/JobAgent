"""
Idempotent seeder for 4 full-profile demo/test personas in local development.
Skipped automatically during automated tests (TESTING=1) and production environments.
"""

import logging
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.security import get_password_hash
from app.models.profile import CandidateProfile
from app.models.user import User
from app.services.notification_service import NotificationService
from app.services.taxonomy_service import TaxonomyService

logger = logging.getLogger(__name__)

DEMO_PERSONAS: List[Dict[str, Any]] = [
    {
        "email": "senior.backend@jobagent.demo",
        "full_name": "Nguyễn Minh Tuấn",
        "password": "DemoPass123!",
        "profile": {
            "summary": (
                "Senior Backend & AI Engineer với 4 năm kinh nghiệm thiết kế hệ thống microservices chịu tải cao "
                "bằng Python, FastAPI, PostgreSQL, Redis, Kubernetes và xây dựng AI Agent với LangChain/LangGraph."
            ),
            "target_roles": ["Senior Backend Engineer", "AI Engineer", "Backend Software Engineer"],
            "skills": [
                {"name": "Python", "category": "technical", "level": "senior", "years": 4},
                {"name": "FastAPI", "category": "technical", "level": "senior", "years": 3},
                {"name": "Django", "category": "technical", "level": "intermediate", "years": 2},
                {"name": "PostgreSQL", "category": "technical", "level": "senior", "years": 4},
                {"name": "Redis", "category": "technical", "level": "intermediate", "years": 2},
                {"name": "Docker", "category": "technical", "level": "senior", "years": 3},
                {"name": "Kubernetes", "category": "technical", "level": "intermediate", "years": 2},
                {"name": "AWS", "category": "technical", "level": "intermediate", "years": 2},
                {"name": "LangChain", "category": "technical", "level": "intermediate", "years": 1},
                {"name": "LangGraph", "category": "technical", "level": "intermediate", "years": 1},
                {"name": "CI/CD", "category": "technical", "level": "intermediate", "years": 2},
                {"name": "Git", "category": "technical", "level": "senior", "years": 4},
            ],
            "experiences": [
                {
                    "company": "FinTech VN",
                    "role": "Senior Backend Engineer",
                    "position": "Senior Backend Engineer",
                    "start_date": "2023-03",
                    "end_date": "Present",
                    "description": "Thiết kế và vận hành cổng thanh toán API bằng FastAPI, PostgreSQL, Redis và Kubernetes xử lý 50.000+ giao dịch/ngày.",
                    "technologies": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "Kubernetes", "CI/CD"],
                },
                {
                    "company": "Digital Commerce Studio",
                    "role": "Backend Software Engineer",
                    "position": "Backend Software Engineer",
                    "start_date": "2021-01",
                    "end_date": "2023-02",
                    "description": "Phát triển hệ thống quản lý đơn hàng và đồng bộ kho bằng Django, PostgreSQL và AWS ECS.",
                    "technologies": ["Python", "Django", "PostgreSQL", "Docker", "AWS"],
                },
            ],
            "projects": [
                {
                    "name": "E-commerce Microservices Platform",
                    "role": "Lead Backend Developer",
                    "description": "Xây dựng kiến trúc microservices đặt hàng và cache tồn kho thời gian thực với FastAPI, PostgreSQL, Redis, Docker và GitHub Actions.",
                    "technologies": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "CI/CD"],
                    "url": "https://github.com/demo/ecommerce-microservices",
                },
                {
                    "name": "AI Career Assistant Backend",
                    "role": "AI System Architect",
                    "description": "Triển khai hệ thống Multi-Agent hỗ trợ tìm việc và phân tích hồ sơ bằng LangGraph, LangChain và FastAPI.",
                    "technologies": ["Python", "LangGraph", "LangChain", "FastAPI", "PostgreSQL"],
                    "url": "https://github.com/demo/ai-career-assistant",
                },
            ],
            "educations": [
                {
                    "school": "Đại học Bách khoa Hà Nội (HUST)",
                    "degree": "Kỹ sư",
                    "field_of_study": "Khoa học Máy tính",
                    "start_year": 2017,
                    "end_year": 2021,
                    "gpa": 3.65,
                }
            ],
            "certifications": [
                {"name": "AWS Certified Developer - Associate", "issuer": "Amazon Web Services", "issue_date": "2024-05"},
                {"name": "Certified Kubernetes Application Developer (CKAD)", "issuer": "CNCF", "issue_date": "2025-01"},
            ],
            "languages": [
                {"language": "Tiếng Việt", "proficiency": "Bản ngữ"},
                {"language": "Tiếng Anh", "proficiency": "IELTS 7.5"},
            ],
        },
    },
    {
        "email": "junior.python@jobagent.demo",
        "full_name": "Trần Thị Lan",
        "password": "DemoPass123!",
        "profile": {
            "summary": (
                "Lập trình viên Junior với 1 năm kinh nghiệm phát triển REST API và ứng dụng web bằng Python, "
                "JavaScript, MySQL và Git; định hướng nâng cao kỹ năng Backend & hệ thống phân tán."
            ),
            "target_roles": ["Junior Python Developer", "Junior Backend Developer"],
            "skills": [
                {"name": "Python", "category": "technical", "level": "junior", "years": 1},
                {"name": "JavaScript", "category": "technical", "level": "junior", "years": 1},
                {"name": "MySQL", "category": "technical", "level": "junior", "years": 1},
                {"name": "REST API", "category": "technical", "level": "junior", "years": 1},
                {"name": "Git", "category": "technical", "level": "junior", "years": 1},
            ],
            "experiences": [
                {
                    "company": "StartWeb Agency",
                    "role": "Junior Web Developer",
                    "position": "Junior Web Developer",
                    "start_date": "2025-02",
                    "end_date": "Present",
                    "description": "Phát triển các REST API quản lý nội dung và tối ưu truy vấn MySQL cho khách hàng doanh nghiệp vừa và nhỏ.",
                    "technologies": ["Python", "MySQL", "JavaScript", "REST API", "Git"],
                }
            ],
            "projects": [
                {
                    "name": "Student Task Tracker API",
                    "role": "Backend Developer",
                    "description": "Xây dựng ứng dụng quản lý công việc cá nhân với Python REST API, MySQL và giao diện JavaScript.",
                    "technologies": ["Python", "MySQL", "JavaScript", "REST API"],
                    "url": "https://github.com/demo/student-task-tracker",
                }
            ],
            "educations": [
                {
                    "school": "Đại học Công nghệ - ĐHQGHN (VNU-UET)",
                    "degree": "Cử nhân",
                    "field_of_study": "Công nghệ Thông tin",
                    "start_year": 2020,
                    "end_year": 2024,
                    "gpa": 3.35,
                }
            ],
            "certifications": [],
            "languages": [
                {"language": "Tiếng Việt", "proficiency": "Bản ngữ"},
                {"language": "Tiếng Anh", "proficiency": "TOEIC 680"},
            ],
        },
    },
    {
        "email": "frontend.react@jobagent.demo",
        "full_name": "Lê Hoàng Nam",
        "password": "DemoPass123!",
        "profile": {
            "summary": (
                "Frontend Engineer với 2.5 năm kinh nghiệm xây dựng ứng dụng web SaaS hiện đại bằng React, "
                "TypeScript, Next.js và TailwindCSS, chú trọng hiệu năng render và trải nghiệm người dùng."
            ),
            "target_roles": ["Frontend Developer", "React Developer", "Fullstack Developer"],
            "skills": [
                {"name": "TypeScript", "category": "technical", "level": "senior", "years": 2.5},
                {"name": "React", "category": "technical", "level": "senior", "years": 2.5},
                {"name": "Next.js", "category": "technical", "level": "intermediate", "years": 2},
                {"name": "JavaScript", "category": "technical", "level": "senior", "years": 3},
                {"name": "TailwindCSS", "category": "technical", "level": "intermediate", "years": 2},
                {"name": "Redux", "category": "technical", "level": "intermediate", "years": 1.5},
                {"name": "REST API", "category": "technical", "level": "intermediate", "years": 2},
                {"name": "Git", "category": "technical", "level": "senior", "years": 3},
            ],
            "experiences": [
                {
                    "company": "Creative Digital Studio",
                    "role": "Frontend Engineer",
                    "position": "Frontend Engineer",
                    "start_date": "2024-01",
                    "end_date": "Present",
                    "description": "Phát triển dashboard phân tích dữ liệu thời gian thực bằng React, TypeScript, Next.js và tối ưu LCP dưới 1.5s.",
                    "technologies": ["React", "TypeScript", "Next.js", "TailwindCSS", "Redux"],
                },
                {
                    "company": "VietWeb Solutions",
                    "role": "Junior Frontend Developer",
                    "position": "Junior Frontend Developer",
                    "start_date": "2022-07",
                    "end_date": "2023-12",
                    "description": "Xây dựng thư viện UI component tái sử dụng và tích hợp REST API cho cổng thương mại điện tử.",
                    "technologies": ["React", "JavaScript", "TypeScript", "Git"],
                },
            ],
            "projects": [
                {
                    "name": "SaaS Analytics Workspace",
                    "role": "Frontend Lead",
                    "description": "Ứng dụng quản trị đa bảng điều khiển hỗ trợ Light/Dark mode với React 19, TypeScript và TailwindCSS.",
                    "technologies": ["React", "TypeScript", "Next.js", "TailwindCSS"],
                    "url": "https://github.com/demo/saas-analytics-ui",
                }
            ],
            "educations": [
                {
                    "school": "Học viện Công nghệ Bưu chính Viễn thông (PTIT)",
                    "degree": "Kỹ sư",
                    "field_of_study": "Công nghệ Thông tin",
                    "start_year": 2018,
                    "end_year": 2022,
                    "gpa": 3.5,
                }
            ],
            "certifications": [
                {"name": "Meta Front-End Developer Professional Certificate", "issuer": "Coursera / Meta", "issue_date": "2023-08"}
            ],
            "languages": [
                {"language": "Tiếng Việt", "proficiency": "Bản ngữ"},
                {"language": "Tiếng Anh", "proficiency": "IELTS 7.0"},
            ],
        },
    },
    {
        "email": "ai.ml@jobagent.demo",
        "full_name": "Phạm Thu Hà",
        "password": "DemoPass123!",
        "profile": {
            "summary": (
                "AI / Machine Learning Engineer với 2 năm kinh nghiệm nghiên cứu NLP, triển khai hệ thống RAG "
                "và Multi-Agent bằng Python, PyTorch, LangChain, LangGraph và Docker."
            ),
            "target_roles": ["AI Engineer", "Machine Learning Engineer", "LLM Engineer"],
            "skills": [
                {"name": "Python", "category": "technical", "level": "senior", "years": 3},
                {"name": "PyTorch", "category": "technical", "level": "intermediate", "years": 2},
                {"name": "TensorFlow", "category": "technical", "level": "junior", "years": 1},
                {"name": "Machine Learning", "category": "technical", "level": "intermediate", "years": 2},
                {"name": "LangChain", "category": "technical", "level": "intermediate", "years": 1.5},
                {"name": "LangGraph", "category": "technical", "level": "intermediate", "years": 1},
                {"name": "RAG", "category": "technical", "level": "intermediate", "years": 1.5},
                {"name": "FastAPI", "category": "technical", "level": "intermediate", "years": 1.5},
                {"name": "Docker", "category": "technical", "level": "intermediate", "years": 1.5},
                {"name": "Linux", "category": "technical", "level": "intermediate", "years": 2},
            ],
            "experiences": [
                {
                    "company": "AI Labs Vietnam",
                    "role": "AI / ML Engineer",
                    "position": "AI / ML Engineer",
                    "start_date": "2024-06",
                    "end_date": "Present",
                    "description": "Huấn luyện mô hình phân loại văn bản tiếng Việt bằng PyTorch và triển khai dịch vụ RAG/Agent trên FastAPI + Docker.",
                    "technologies": ["Python", "PyTorch", "LangChain", "LangGraph", "RAG", "FastAPI", "Docker"],
                }
            ],
            "projects": [
                {
                    "name": "Vietnamese Legal RAG Assistant",
                    "role": "ML Engineer",
                    "description": "Hệ thống hỏi đáp văn bản pháp luật dùng hybrid retrieval, LangGraph và đánh giá chất lượng bằng Ragas.",
                    "technologies": ["Python", "LangGraph", "RAG", "FastAPI", "Docker"],
                    "url": "https://github.com/demo/vn-legal-rag",
                },
                {
                    "name": "Sentiment Analysis MLOps Pipeline",
                    "role": "AI Developer",
                    "description": "Pipeline phân loại cảm xúc tiếng Việt bằng PyTorch, xuất ONNX và đóng gói inference API bằng Docker.",
                    "technologies": ["Python", "PyTorch", "FastAPI", "Docker", "Linux"],
                    "url": "https://github.com/demo/sentiment-mlops",
                },
            ],
            "educations": [
                {
                    "school": "Đại học Bách khoa TP.HCM (HCMUT)",
                    "degree": "Kỹ sư",
                    "field_of_study": "Khoa học Máy tính",
                    "start_year": 2020,
                    "end_year": 2024,
                    "gpa": 3.72,
                }
            ],
            "certifications": [
                {"name": "Deep Learning Specialization", "issuer": "DeepLearning.AI", "issue_date": "2024-02"}
            ],
            "languages": [
                {"language": "Tiếng Việt", "proficiency": "Bản ngữ"},
                {"language": "Tiếng Anh", "proficiency": "IELTS 7.5"},
            ],
        },
    },
]


def seed_demo_personas_if_missing(db: Session) -> int:
    """
    Idempotently seed the 4 demo personas (User + enriched CandidateProfile + default notifications).
    Existing accounts are never modified so manual testing changes persist across restarts.
    """
    TaxonomyService.ensure_initialized(db)
    created_count = 0

    for item in DEMO_PERSONAS:
        email = item["email"].lower().strip()
        existing = db.query(User).filter(User.email == email).first()
        if existing is not None:
            continue

        user = User(
            email=email,
            password_hash=get_password_hash(item["password"]),
            full_name=item["full_name"],
            is_active=True,
        )
        db.add(user)
        db.flush()

        p_cfg = item["profile"]
        enriched_skills = TaxonomyService.normalize_skill_items(
            db, p_cfg.get("skills") or [], allow_ai_learning=False
        )
        profile = CandidateProfile(
            user_id=user.id,
            summary=p_cfg.get("summary") or "",
            target_roles=p_cfg.get("target_roles") or [],
            skills=enriched_skills,
            experiences=p_cfg.get("experiences") or [],
            projects=p_cfg.get("projects") or [],
            educations=p_cfg.get("educations") or [],
            certifications=p_cfg.get("certifications") or [],
            languages=p_cfg.get("languages") or [],
        )
        db.add(profile)
        db.flush()
        NotificationService.seed_default_notifications_if_empty(db, user.id)
        created_count += 1

    if created_count > 0:
        db.commit()
        logger.info("Seeded %d demo persona account(s) for local testing.", created_count)

    return created_count
