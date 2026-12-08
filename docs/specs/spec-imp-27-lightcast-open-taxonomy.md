# Đặc Tả Kỹ Thuật: Chuẩn Hóa Open AI/IT Taxonomy (Lightcast Open Skills Free), In-Memory Cache, Tự Học On-the-Fly & Single-SQL Search (`IMP-27`)

- **Mã kế hoạch (Spec ID):** `SPEC-IMP-27-LIGHTCAST-OPEN-TAXONOMY`
- **Hạng mục liên quan:**
  - `IMP-27` trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
  - Mục 2.8 trong [Database & API Design.md](file:///d:/JobAgent/docs/Database%20&%20API%20Design.md)
  - `FR-014`, `FR-015`, `FR-027`, `FR-043` trong [Functional Requirements.md](file:///d:/JobAgent/docs/Functional%20Requirements.md)
  - Mục 2.9 trong [Architecture Review & Optimization.md](file:///d:/JobAgent/docs/Architecture%20Review%20&%20Optimization.md)
- **Files mục tiêu cần tạo mới / cập nhật:**
  - `[NEW]` `backend/app/models/taxonomy.py` *(3 ORM models: `TaxonomySkill`, `TaxonomyAlias`, `TaxonomyRole`)*
  - `[NEW]` `backend/app/data/lightcast_open_skills_seed.json` *(Bộ dữ liệu chuẩn Lightcast Open Skills IT/AI & Soft Skills)*
  - `[NEW]` `backend/app/data/modern_it_roles_seed.json` *(Bộ dữ liệu Modern AI & IT Roles Taxonomy)*
  - `[NEW]` `backend/app/integrations/taxonomy/lightcast_client.py` *(Client OAuth2 `emsi_open` đồng bộ từ Lightcast Open Skills Free API)*
  - `[NEW]` `backend/app/services/taxonomy_service.py` *(In-Memory Cache $O(1)$, On-the-fly Self-Learning, Query Parser & Hierarchical Matcher)*
  - `[MODIFY]` [backend/app/models/job.py](file:///d:/JobAgent/backend/app/models/job.py) *(Bổ sung `canonical_skills` và `role_id`)*
  - `[MODIFY]` [backend/app/schemas/profile.py](file:///d:/JobAgent/backend/app/schemas/profile.py) *(Mở rộng `SkillItem` với `canonical_name`, `taxonomy_id`, `category_id`, `is_hot_tech`)*
  - `[MODIFY]` [backend/app/services/job_service.py](file:///d:/JobAgent/backend/app/services/job_service.py) *(Hoàn thiện Single-SQL Search kết hợp Pre-parsed Taxonomy)*
  - `[MODIFY]` [backend/app/services/analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py) *(Tích hợp Hierarchical Matching 3 cấp độ `1.0` / `0.95` / `0.70`)*
  - `[MODIFY]` [backend/app/services/profile_extraction_service.py](file:///d:/JobAgent/backend/app/services/profile_extraction_service.py) & [profile_service.py](file:///d:/JobAgent/backend/app/services/profile_service.py) *(Tự động chuẩn hóa kỹ năng & vai trò khi trích xuất/cập nhật Profile)*
  - `[NEW]` `backend/tests/test_taxonomy_and_search.py` *(Bộ unit & integration tests kiểm định toàn diện)*
- **Trạng thái:** `READY FOR IMPLEMENTATION`

---

## 1. Tổng Quan & Vấn Đề Cần Giải Quyết (Context & Problem Statement)

### 1.1. Các hạn chế hiện tại trong Codebase
Qua rà soát mã nguồn thực tế, hệ thống hiện đang tồn tại **4 điểm nghẽn lớn** liên quan đến chuẩn hóa kỹ năng, chức danh và tìm kiếm:

1. **Bộ lọc kỹ năng trong `JobService.search_jobs` chưa được cài đặt:**
   - Tại [backend/app/services/job_service.py](file:///d:/JobAgent/backend/app/services/job_service.py#L159-L160), đoạn code xử lý `request.skills` hiện đang để trống:
     ```python
     if request.skills:
         pass
     ```
   - Khi người dùng hoặc Agent tìm kiếm theo kỹ năng (ví dụ: `skills=["Python", "K8s"]`), cơ sở dữ liệu hoàn toàn bỏ qua điều kiện lọc kỹ năng này.
2. **Tìm kiếm văn bản thô không hiểu từ đồng nghĩa và phân cấp chức danh:**
   - Khi người dùng nhập `"tìm cho tôi job backend k8s"`, câu lệnh `Job.title.ilike("%backend k8s%")` trả về `0` kết quả nếu bài đăng tuyển dụng ghi tiêu đề là `"Junior Python/FastAPI Developer"` và yêu cầu kỹ năng `"Kubernetes"`.
3. **Từ điển chuẩn hóa kỹ năng hiện tại quá nhỏ và cứng nhắc:**
   - Hàm `_normalize_skill()` trong [backend/app/services/analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py#L22-L39) chỉ chứa một `dict` cố định gồm 10 từ viết tắt (`reactjs`, `nodejs`, `vuejs`, `golang`, `k8s`, `postgres`...).
   - Không có mã định danh chuẩn quốc tế (`taxonomy_id`), không có phân nhóm công nghệ (`category_id`), không phân biệt công nghệ xu hướng (`is_hot_tech`), và không thể tự học các công nghệ AI/IT mới (như `LangGraph`, `vLLM`, `Qdrant`, `DeepSeek-R1`).
4. **Chấm điểm Match Score & Skill Gap chỉ so khớp chuỗi 1-1 (Literal Match):**
   - Trong `AnalysisService.analyze_match`, nếu JD yêu cầu `"SQL Database"` hoặc `"Relational Database"` (khái niệm nhóm cha) hoặc `"MySQL"`, ứng viên có `"PostgreSQL"` bị tính là **0 điểm (thiếu kỹ năng)** dù trên thực tế hoàn toàn đáp ứng hoặc chuyển đổi được ngay.

### 1.2. Mục tiêu kỹ thuật cần đạt được (Target Metrics)

| Chỉ số / Tính năng | Hiện trạng | Mục tiêu sau khi triển khai `IMP-27` |
| :--- | :--- | :--- |
| **Bộ dữ liệu chuẩn (Taxonomy Standard)** | 10 alias cứng trong code | **Lightcast Open Skills (Free)** (`KS...` IDs, 15+ nhóm công nghệ IT/AI/Soft skills) + **Modern AI/IT Roles** |
| **Chế độ vận hành (Operational Mode)** | Phụ thuộc code cứng | **Offline-First 100%** (tự nạp từ JSON seed vào DB & RAM) + **Live OAuth2 Sync** (`emsi_open`) khi có API key |
| **Tốc độ tra cứu chuẩn hóa (Lookup Latency)** | Regex từng chuỗi | **$O(1)$ In-Memory Hash Map (`< 0.05 ms` / tra cứu)** |
| **Khả năng tự mở rộng (Self-Learning)** | Không có | **On-the-fly Self-Learning (`source='AI_EXTRACTED'`)**: Lưu DB & hot-update RAM Cache an toàn đa luồng (`RLock`) |
| **Thực thi tìm kiếm việc làm (SQL Execution)** | `if request.skills: pass` | **Pre-parse Query + Single-SQL Execution** (1 câu SQL duy nhất, hỗ trợ cả PostgreSQL JSONB `@>`/`?|` và SQLite) |
| **Độ chính xác đối sánh (Matching Engine)** | Khớp chuỗi 1-1 (`0` hoặc `1`) | **Hierarchical Matching 3 cấp độ:** Exact (`1.0`), Parent/Umbrella Category (`0.95`), Sibling Tech (`0.70`) |

---

## 2. Kiến Trúc Tổng Thể Hệ Thống Open AI/IT Taxonomy

```mermaid
flowchart TD
    subgraph DATA_SOURCES ["1. NGUỒN DỮ LIỆU CHUẨN MỞ (HYBRID OFFLINE + LIVE API)"]
        SEED_SKILL["lightcast_open_skills_seed.json\n(Lightcast ID 'KS...', Category, Aliases, Hot Tech)"]
        SEED_ROLE["modern_it_roles_seed.json\n(AI Engineer, MLOps, Backend, Fullstack...)"]
        LC_API["Lightcast Open Skills Free API\n(OAuth2 scope='emsi_open' — Optional Sync)"]
    end

    subgraph DB_LAYER ["2. CƠ SỞ DỮ LIỆU QUAN HỆ (PERSISTENCE LAYER)"]
        T_SKILL[("taxonomy_skills\n(source: LIGHTCAST_OPEN | COMMUNITY | AI_EXTRACTED)")]
        T_ALIAS[("taxonomy_aliases\n(alias_name -> skill_id)")]
        T_ROLE[("taxonomy_roles\n(role_id, alternate_titles, core_categories)")]
    end

    subgraph RAM_CACHE ["3. IN-MEMORY TAXONOMY CACHE (O(1)SINGLETON + RLOCK)"]
        MAP_ALIAS["_alias_to_canonical: Dict[str, str]\n('k8s' -> 'kubernetes', 'reactjs' -> 'react')"]
        MAP_SKILL["_skills_by_canonical: Dict[str, TaxonomySkillDTO]\n(taxonomy_id, category_id, is_umbrella, is_hot_tech)"]
        MAP_CAT["_skills_by_category: Dict[str, Set[str]]\n('relational_databases' -> {'postgresql', 'mysql'...})"]
        MAP_ROLE["_role_alias_map & _roles_by_id\n('be dev' -> 'backend_developer')"]
    end

    subgraph WORKFLOWS ["4. BA LUỒNG NGHIỆP VỤ CỐT LÕI"]
        W1["Luồng A: CV & Profile Normalization\n+ On-the-fly Self-Learning (AI_EXTRACTED)"]
        W2["Luồng B: Query Pre-Parser\n+ Dialect-Aware Single-SQL Job Search"]
        W3["Luồng C: 3-Tier Hierarchical Matching\n(Exact 1.0 | Umbrella 0.95 | Sibling 0.70)"]
    end

    SEED_SKILL & SEED_ROLE -->|"Auto-Seed on Startup"| DB_LAYER
    LC_API -.->|"Sync CLI / Service"| DB_LAYER
    DB_LAYER -->|"Load once at Startup"| RAM_CACHE
    RAM_CACHE <-->|"Hot-Update (RLock) & Persist"| W1
    RAM_CACHE --> W2
    RAM_CACHE --> W3
```

---

## 3. Thiết Kế Chi Tiết Cơ Sở Dữ Liệu & Models (`backend/app/models/`)

### 3.1. Tạo mới `backend/app/models/taxonomy.py`
Định nghĩa 3 bảng chuẩn hóa theo đúng đặc tả tại Mục 2.8 của [Database & API Design.md](file:///d:/JobAgent/docs/Database%20&%20API%20Design.md#L251-L282), bổ sung thêm cờ `is_umbrella` và `skill_type` chuẩn Lightcast (`ST1`, `ST2`, `ST3`):

```python
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, DateTime, ForeignKey, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import JSON
from sqlalchemy.orm import relationship
from app.core.database import Base

JsonType = JSON().with_variant(JSONB(), "postgresql")


class TaxonomySkill(Base):
    """
    Bảng lưu trữ danh mục kỹ năng chuẩn hóa theo Lightcast Open Skills & AI/IT Taxonomy.
    """
    __tablename__ = "taxonomy_skills"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    canonical_name = Column(String(255), unique=True, nullable=False, index=True)
    display_name = Column(String(255), nullable=False)
    taxonomy_id = Column(String(100), nullable=True, index=True)  # VD: Lightcast ID 'KS125LS6N7WP4S6SFTCK'
    skill_type = Column(String(20), nullable=False, default="ST1")  # ST1: Specialized, ST2: Common/Soft, ST3: Certification
    category_id = Column(String(100), nullable=True, index=True)   # VD: 'relational_databases', 'llm_genai_agentic'
    category_title = Column(String(255), nullable=True)            # VD: 'Relational Database Management Systems'
    category = Column(String(50), nullable=False, default="technical")  # 'technical' | 'soft'
    is_umbrella = Column(Boolean, default=False, nullable=False)   # True nếu là khái niệm nhóm cha (vd: 'sql database', 'cloud computing')
    is_hot_tech = Column(Boolean, default=False, nullable=False)   # True nếu là công nghệ đang có nhu cầu cao
    source = Column(String(50), nullable=False, default="LIGHTCAST_OPEN")  # 'LIGHTCAST_OPEN' | 'COMMUNITY' | 'AI_EXTRACTED'
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    aliases = relationship("TaxonomyAlias", back_populates="skill", cascade="all, delete-orphan")


class TaxonomyAlias(Base):
    """
    Bảng lưu trữ các từ đồng nghĩa, từ viết tắt và biến thể tên kỹ năng (O(1) mapping).
    """
    __tablename__ = "taxonomy_aliases"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    alias_name = Column(String(255), unique=True, nullable=False, index=True)  # Luôn lưu dạng normalized key (lowercase, trimmed)
    raw_alias = Column(String(255), nullable=True)                            # Dạng nguyên bản (vd: 'React.js', 'K8s')
    skill_id = Column(Uuid, ForeignKey("taxonomy_skills.id", ondelete="CASCADE"), nullable=False, index=True)

    skill = relationship("TaxonomySkill", back_populates="aliases")


class TaxonomyRole(Base):
    """
    Bảng lưu trữ danh mục chức danh công việc chuẩn hóa (Modern AI & IT Roles Taxonomy).
    """
    __tablename__ = "taxonomy_roles"

    role_id = Column(String(100), primary_key=True)  # VD: 'backend_developer', 'ai_engineer', 'mlops_engineer'
    title = Column(String(255), nullable=False)      # VD: 'Backend Software Engineer', 'AI / LLM Engineer'
    domain = Column(String(100), nullable=False, index=True)  # VD: 'software_engineering', 'artificial_intelligence'
    alternate_titles = Column(JsonType, default=list, nullable=False)  # VD: ['Backend Dev', 'Server-side Developer', 'Kỹ sư Backend']
    core_category_ids = Column(JsonType, default=list, nullable=False) # Nhóm kỹ năng đặc trưng của vị trí
    source = Column(String(50), nullable=False, default="COMMUNITY")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
```

### 3.2. Mở rộng Model `Job` (`backend/app/models/job.py`)
Bổ sung 2 cột đã chuẩn hóa sẵn trên bảng `jobs` để phục vụ truy vấn **Single-SQL** tốc độ cao mà không cần chuẩn hóa lại khi `SELECT`:
* `role_id = Column(String(100), nullable=True, index=True)`: Mã vị trí chuẩn hóa (ví dụ: `"backend_developer"`, `"frontend_developer"`, `"ai_ml_engineer"`).
* `canonical_skills = Column(JsonType, default=list, nullable=False)`: Mảng chứa tất cả `canonical_name` đã hợp nhất từ `required_skills` và `preferred_skills` (ví dụ: `["python", "fastapi", "postgresql", "docker"]`).

### 3.3. Mở rộng Schema `SkillItem` (`backend/app/schemas/profile.py`)
Cập nhật `SkillItem` tương thích ngược 100% (các trường mới đều có giá trị mặc định):
```python
class SkillItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = Field(..., description="Tên hiển thị nguyên bản (vd: React.js, K8s)")
    canonical_name: Optional[str] = Field(None, description="Tên chuẩn hóa theo Open Taxonomy (vd: react, kubernetes)")
    taxonomy_id: Optional[str] = Field(None, description="Mã Lightcast Open Skill ID (vd: KS1200364C9C1544)")
    category_id: Optional[str] = Field(None, description="Mã nhóm phân cấp công nghệ (vd: frontend_frameworks)")
    category_title: Optional[str] = Field(None, description="Tên hiển thị nhóm công nghệ")
    is_hot_tech: bool = Field(False, description="Cờ đánh dấu công nghệ xu hướng đang có nhu cầu cao")
    category: Optional[str] = Field("technical", description="technical / soft")
    level: Optional[str] = Field(None, description="beginner / intermediate / advanced / junior / senior")
    years: Optional[Union[int, float, str]] = None
    source: Optional[str] = Field("LIGHTCAST_OPEN", description="LIGHTCAST_OPEN | COMMUNITY | AI_EXTRACTED")
```

---

## 4. Bộ Dữ Liệu Chuẩn Lightcast Open Skills Free & Client Đồng Bộ

### 4.1. Cấu trúc Phân cấp 15 Nhóm Công nghệ Chuẩn (`STANDARD_TAXONOMY_CATEGORIES`)
Để thuật toán **Hierarchical Matching** hoạt động chính xác, hệ thống quy định 15 nhóm `category_id` chuẩn bao phủ toàn diện ngành IT & AI hiện đại:

| Mã nhóm (`category_id`) | Tên nhóm (`category_title`) | Kỹ năng đại diện (Umbrella = `*`) |
| :--- | :--- | :--- |
| `programming_languages` | Programming Languages | `python`, `javascript`, `typescript`, `golang`, `java`, `rust`, `c++`, `sql` |
| `backend_frameworks` | Backend & API Frameworks | `backend_development*`, `rest_api*`, `graphql`, `grpc`, `fastapi`, `django`, `flask`, `nodejs`, `express`, `spring_boot`, `nestjs` |
| `frontend_frameworks` | Frontend & Web UI Frameworks | `frontend_development*`, `react`, `nextjs`, `vuejs`, `angular`, `tailwindcss`, `html_css`, `redux` |
| `mobile_development` | Mobile Application Development | `mobile_development*`, `react_native`, `flutter`, `swift`, `kotlin` |
| `relational_databases` | Relational Database Management Systems | `relational_database*` *(alias: sql database, rdbms)*, `postgresql`, `mysql`, `sql_server`, `oracle_db`, `sqlite` |
| `nosql_key_value_databases`| NoSQL, Document & Caching Databases | `nosql_database*`, `mongodb`, `redis`, `cassandra`, `dynamodb`, `elasticsearch` |
| `vector_databases` | Vector Databases & Semantic Search | `vector_database*`, `qdrant`, `milvus`, `pinecone`, `pgvector`, `chromadb`, `weaviate`, `faiss` |
| `cloud_platforms` | Cloud Computing Platforms | `cloud_computing*` *(alias: cloud platform)*, `aws`, `google_cloud_platform`, `microsoft_azure`, `cloudflare` |
| `containers_orchestration`| Containerization & Orchestration | `containerization*`, `docker`, `kubernetes`, `helm`, `docker_compose`, `podman` |
| `ci_cd_devops` | CI/CD, IaC & DevOps Automation | `ci_cd*`, `devops*`, `github_actions`, `gitlab_ci`, `jenkins`, `terraform`, `ansible`, `linux`, `nginx`, `git` |
| `messaging_streaming` | Message Brokers & Event Streaming | `message_queue*`, `event_driven_architecture*`, `kafka`, `rabbitmq`, `celery`, `nats` |
| `ai_ml_dl_core` | Machine Learning & Deep Learning Core | `machine_learning*`, `deep_learning*`, `natural_language_processing*`, `computer_vision*`, `pytorch`, `tensorflow`, `scikit_learn`, `pandas`, `numpy`, `opencv` |
| `llm_genai_agentic` | Large Language Models, RAG & Agentic AI | `generative_ai*`, `large_language_models*`, `rag_architecture*`, `ai_agents*`, `langchain`, `langgraph`, `llamaindex`, `prompt_engineering`, `vllm`, `huggingface_transformers`, `openai_api` |
| `mlops_data_engineering` | MLOps, LLMOps & Data Pipelines | `mlops*`, `data_engineering*`, `langsmith`, `mlflow`, `airflow`, `spark`, `dbt`, `feast` |
| `testing_qa_security` | Software Testing, Architecture & Security| `unit_testing*`, `test_automation*`, `microservices*`, `system_design`, `pytest`, `jest`, `playwright`, `oauth2_jwt`, `cybersecurity` |
| `soft_leadership_skills` | Professional, Agile & Leadership Skills | `communication`, `teamwork`, `problem_solving`, `agile_scrum`, `technical_leadership`, `english_proficiency` |

*(Ghi chú: Các kỹ năng có dấu `*` có `is_umbrella = True` — đại diện cho yêu cầu cấp nhóm ngành trong JD).*

### 4.2. Định dạng File Seed `backend/app/data/lightcast_open_skills_seed.json`
Mỗi phần tử trong file JSON tuân theo chuẩn Lightcast Open Skills:
```json
[
  {
    "taxonomy_id": "KS125LS6N7WP4S6SFTCK",
    "canonical_name": "python",
    "display_name": "Python (Programming Language)",
    "skill_type": "ST1",
    "category_id": "programming_languages",
    "category_title": "Programming Languages",
    "category": "technical",
    "is_umbrella": false,
    "is_hot_tech": true,
    "source": "LIGHTCAST_OPEN",
    "aliases": ["python", "python3", "python 3", "py", "lập trình python"]
  },
  {
    "taxonomy_id": "KS125SO6K9Z2M4T8R1LP",
    "canonical_name": "kubernetes",
    "display_name": "Kubernetes",
    "skill_type": "ST1",
    "category_id": "containers_orchestration",
    "category_title": "Containerization & Orchestration",
    "category": "technical",
    "is_umbrella": false,
    "is_hot_tech": true,
    "source": "LIGHTCAST_OPEN",
    "aliases": ["kubernetes", "k8s", "kube", "eks", "gke", "aks"]
  },
  {
    "taxonomy_id": "KS1284L6H2J9P1Q5W3ER",
    "canonical_name": "relational_database",
    "display_name": "Relational Database Management Systems (RDBMS / SQL)",
    "skill_type": "ST1",
    "category_id": "relational_databases",
    "category_title": "Relational Database Management Systems",
    "category": "technical",
    "is_umbrella": true,
    "is_hot_tech": false,
    "source": "LIGHTCAST_OPEN",
    "aliases": ["relational database", "relational databases", "sql database", "sql databases", "rdbms", "cơ sở dữ liệu quan hệ", "hệ quản trị csdl"]
  }
]
```

### 4.3. Thiết kế `LightcastOpenSkillClient` (`backend/app/integrations/taxonomy/lightcast_client.py`)
Cho phép đồng bộ trực tiếp với **Lightcast Open Skills Free API** khi người quản trị cấu hình `LIGHTCAST_CLIENT_ID` và `LIGHTCAST_CLIENT_SECRET` trong `.env`:
1. **Lấy Access Token (OAuth2 Client Credentials):**
   - Endpoint: `POST https://auth.emsicloud.com/connect/token`
   - Payload (`application/x-www-form-urlencoded`):
     `client_id=<LIGHTCAST_CLIENT_ID>&client_secret=<LIGHTCAST_CLIENT_SECRET>&grant_type=client_credentials&scope=emsi_open`
   - Cache token trong bộ nhớ theo `expires_in` (thường là 3600 giây).
2. **Truy vấn & Đồng bộ Danh mục Kỹ năng (`fetch_skills`):**
   - Endpoint: `GET https://emsiservices.com/skills/versions/latest/skills?q={query}&limit={limit}&fields=id,name,type,infoUrl,category,subcategory`
   - Map `type.id` (`ST1` $\rightarrow$ `technical`, `ST2` $\rightarrow$ `soft`) và lưu vào bảng `taxonomy_skills` với `source="LIGHTCAST_OPEN"`.
3. **Graceful Offline Mode:**
   - Nếu biến môi trường `LIGHTCAST_CLIENT_ID` trống hoặc `TESTING=1`, client tự động trả về trạng thái `offline_seed_mode` mà không phát sinh bất kỳ kết nối mạng nào.

---

## 5. Thiết Kế `TaxonomyService` & Bộ Đệm In-Memory Cache ($O(1)$) (`backend/app/services/taxonomy_service.py`)

### 5.1. Kiến trúc Singleton Cache & Đồng bộ Đa luồng (`threading.RLock`)
`TaxonomyService` duy trì một bộ đệm trong RAM được khởi tạo tự động ngay lần gọi đầu tiên (Lazy Singleton Initialization) và bảo vệ bởi `RLock`:

```python
@dataclass(frozen=True)
class TaxonomySkillDTO:
    id: str
    canonical_name: str
    display_name: str
    taxonomy_id: Optional[str]
    skill_type: str
    category_id: str
    category_title: str
    category: str          # 'technical' | 'soft'
    is_umbrella: bool
    is_hot_tech: bool
    source: str
```

Các bảng băm (Hash Maps) trong RAM:
1. `_alias_to_canonical: Dict[str, str]`: Ánh xạ khóa đã chuẩn hóa (`_clean_key(raw_str)`) sang `canonical_name` với độ phức tạp **$O(1)$**.
2. `_skills_by_canonical: Dict[str, TaxonomySkillDTO]`: Tra cứu toàn bộ metadata của một kỹ năng từ `canonical_name` với độ phức tạp **$O(1)$**.
3. `_skills_by_category: Dict[str, Set[str]]`: Ánh xạ `category_id` $\rightarrow$ tập hợp các `canonical_name` con thuộc nhóm đó (phục vụ kiểm tra nhanh Hierarchical Matching trong **$O(1)$**).
4. `_umbrella_by_category: Dict[str, str]`: Ánh xạ `category_id` $\rightarrow$ `canonical_name` của kỹ năng nhóm cha (`is_umbrella=True`).
5. `_role_alias_to_id: Dict[str, str]` & `_roles_by_id: Dict[str, TaxonomyRoleDTO]`: Ánh xạ mọi chức danh thay thế (`"be developer"`, `"server-side engineer"`, `"kỹ sư trí tuệ nhân tạo"`) sang `role_id` chuẩn.

### 5.2. Hàm Chuẩn Hóa Khóa Tra Cứu (`clean_lookup_key`)
Để bắt được mọi biến thể viết hoa/thường, dấu chấm, gạch ngang, khoảng trắng mà vẫn giữ nguyên các ký tự đặc biệt mang ý nghĩa ngôn ngữ lập trình (`c++`, `c#`, `.net`):
```python
def clean_lookup_key(raw: str) -> str:
    s = raw.lower().strip()
    # Bảo toàn c++, c#, f#, .net
    s = s.replace("c++", "cplusplus").replace("c#", "csharp").replace("f#", "fsharp").replace(".net", "dotnet")
    # Loại bỏ các hậu tố phiên bản phổ biến như 'react 18', 'python 3.11' -> 'react', 'python'
    s = re.sub(r'\s+v?\d+(\.\d+)*$', '', s)
    # Chuẩn hóa ký tự phân cách (. - _ / khoảng trắng) về khoảng trắng đơn
    s = re.sub(r'[\.\-\_\/]+', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s
```
Đồng thời lưu cả phiên bản xóa hết khoảng trắng (`s.replace(" ", "")`) vào `_alias_to_canonical` để `"React.js"`, `"React JS"`, `"reactjs"` đều quy về cùng 1 khóa `"reactjs"` $\rightarrow$ `"react"`.

### 5.3. Cơ Chế Tự Học On-the-Fly (`source = 'AI_EXTRACTED'`)
Khi người dùng tải lên CV (`ProfileExtractionService`), cập nhật Profile (`ProfileService`) hoặc hệ thống tiếp nhận danh sách kỹ năng mới thông qua `TaxonomyService.normalize_skill_items(db, raw_skills, allow_ai_learning=True)`:

```mermaid
sequenceDiagram
    autonumber
    participant Caller as Profile / CV / Job Service
    participant Cache as In-Memory Taxonomy Cache (RAM)
    participant Classifier as Batch LLM / Heuristic Classifier
    participant DB as SQLite / PostgreSQL (taxonomy_skills)

    Caller->>Cache: normalize_skill_items(["React.js", "K8s", "DeepSeek-R1"])
    Cache->>Cache: O(1) Lookup: "React.js" -> "react", "K8s" -> "kubernetes"
    Cache-->>Cache: Phát hiện unknown_terms = ["DeepSeek-R1"]
    alt allow_ai_learning == True
        Cache->>Classifier: Phân loại "DeepSeek-R1" (LLM Structured Output hoặc Heuristic Fallback)
        Classifier-->>Cache: {canonical_name: "deepseek_r1", category_id: "llm_genai_agentic", is_hot_tech: True, source: "AI_EXTRACTED"}
        Cache->>DB: INSERT INTO taxonomy_skills & taxonomy_aliases (source='AI_EXTRACTED')
        Cache->>Cache: RLock Hot-Update vào _alias_to_canonical & _skills_by_canonical
    end
    Cache-->>Caller: Trả về danh sách SkillItem đầy đủ (taxonomy_id, canonical_name, category_id, is_hot_tech)
```

* **Chi tiết bộ phân loại tự học 2 chế độ:**
  1. **Chế độ LLM (`is_llm_configured() == True` hoặc truyền `llm_provider`):** Gọi `with_structured_output(BatchDiscoveredSkills)` chỉ 1 lần cho toàn bộ mảng `unknown_terms` để suy luận `canonical_name`, `display_name`, chọn `category_id` từ danh sách 16 nhóm chuẩn, xác định `category` (`technical`/`soft`) và `is_hot_tech`.
  2. **Chế độ Heuristic Fallback (khi chạy Offline / Unit Test):** Tự động chuẩn hóa chuỗi (`deepseek_r1`), suy đoán `category_id` qua từ khóa gốc (ví dụ chứa `llm`, `gpt`, `deepseek`, `qwen`, `agent`, `rag` $\rightarrow$ `llm_genai_agentic`; chứa `db`, `sql` $\rightarrow$ `relational_databases`; chứa `js`, `css`, `ui` $\rightarrow$ `frontend_frameworks`; mặc định $\rightarrow$ `backend_frameworks`) và lưu với `source="AI_EXTRACTED"`.
  3. **Idempotent Persistence:** Kiểm tra trùng `canonical_name` và `alias_name` trước khi `db.add()` để tuyệt đối không bao giờ gây lỗi `IntegrityError` khi nhiều request chạy song song.

---

## 6. Tiền Xử Lý Truy Vấn & Thực Thi Single-SQL Search (`backend/app/services/job_service.py`)

### 6.1. Bộ Tiền Xử Lý Truy Vấn (`TaxonomyService.parse_search_criteria`)
Khi nhận `JobSearchRequest(query, target_role, skills, ...)`:
1. **Chuẩn hóa danh sách `request.skills`:** Chuyển toàn bộ `request.skills` (ví dụ `["ReactJS", "k8s"]`) qua Cache thành `canonical_skills = ["react", "kubernetes"]`.
2. **Bóc tách thông minh chuỗi `target_role` / `query`:**
   - Ví dụ người dùng hoặc Agent truyền `target_role="Backend Python K8s"` hoặc `"Kỹ sư AI LangGraph"`:
   - `parse_search_criteria` quét qua `_role_alias_to_id` và `_alias_to_canonical` để tách thành:
     * `resolved_role_id`: `"backend_developer"` (hoặc `"ai_engineer"`)
     * `role_title_keywords`: `["backend", "python"]`
     * `inferred_canonical_skills`: `["python", "kubernetes"]` (tự động nhận diện các tên công nghệ nằm lẫn trong câu tìm kiếm!).

### 6.2. Thực Thi Duy Nhất 1 Câu Truy Vấn SQL (Dialect-Aware Single-SQL)
Thay thế đoạn `if request.skills: pass` tại dòng 159 của [backend/app/services/job_service.py](file:///d:/JobAgent/backend/app/services/job_service.py#L140-L168) bằng bộ lọc SQL đơn câu tương thích cả **PostgreSQL** và **SQLite**:

```python
# 1. Lọc theo Role / Title (kết hợp role_id chuẩn hóa và từ khóa tiêu đề)
if parsed.resolved_role_id:
    role_conditions = [Job.role_id == parsed.resolved_role_id]
    if target_role:
        role_conditions.append(Job.title.ilike(f"%{target_role.strip()}%"))
    query = query.filter(or_(*role_conditions))
elif target_role:
    search_term = f"%{target_role.strip()}%"
    query = query.filter(or_(Job.title.ilike(search_term), Job.description.ilike(search_term)))

# 2. Lọc theo Canonical Skills trong DUY NHẤT 1 câu SQL (Thay thế 'if request.skills: pass')
if canonical_skills_filter:
    dialect_name = db.bind.dialect.name if db.bind else "sqlite"
    if dialect_name == "postgresql":
        # Sử dụng toán tử JSONB native trên PostgreSQL
        from sqlalchemy.dialects.postgresql import array
        query = query.filter(Job.canonical_skills.op("?|")(array(canonical_skills_filter)))
    else:
        # Trên SQLite: khớp chính xác phần tử JSON '"<canonical_name>"' trong 1 câu SQL duy nhất
        # Tránh hoàn toàn lỗi 'java' khớp nhầm 'javascript' nhờ cặp dấu nháy kép JSON
        skill_clauses = [
            func.cast(Job.canonical_skills, String).ilike(f'%"{c_skill}"%')
            for c_skill in canonical_skills_filter
        ]
        query = query.filter(or_(*skill_clauses))
```

> [!TIP]
> Nhờ kiểm tra chuỗi JSON có cặp dấu nháy kép `f'%"{c_skill}"%'` trên cột `Job.canonical_skills`, truy vấn trên SQLite vừa thực thi gọn trong **1 câu SQL duy nhất**, vừa đạt độ chính xác tuyệt đối của tập hợp phần tử (tìm `"java"` chỉ khớp `"java"`, không bao giờ khớp nhầm `"javascript"`).

---

## 7. Thuật Toán Chấm Điểm Phân Cấp 3 Tầng (`3-Tier Hierarchical Taxonomy Matching`)

Nâng cấp trực tiếp Tầng 1 của [backend/app/services/analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py) để hỗ trợ đối sánh phân cấp theo `category_id` của Open Taxonomy:

### 7.1. Quy tắc Đối sánh 3 Cấp độ (`TaxonomyService.match_skill_against_profile`)
Giả sử bài đăng tuyển dụng (JD) yêu cầu một kỹ năng $S_{\text{JD}}$ và hồ sơ ứng viên có tập kỹ năng $P = \{S_1, S_2, \dots, S_k\}$:

| Cấp độ khớp | Điều kiện kỹ thuật trong Open Taxonomy | Trọng số điểm (`match_weight`) | Ví dụ thực tế | Hành vi trong `analyze_skill_gap` (`AG-13`) |
| :--- | :--- | :---: | :--- | :--- |
| **Cấp 1: Exact Canonical Match** | $\text{canonical}(S_{\text{JD}}) \in \text{canonical}(P)$ hoặc cùng `taxonomy_id` | **`1.00` (100%)** | JD yêu cầu `"K8s"`, ứng viên có `"Kubernetes"` (`canonical="kubernetes"`). | Không bị coi là thiếu (Đã đáp ứng hoàn toàn). |
| **Cấp 2: Umbrella / Parent Category Match** | $S_{\text{JD}}$ là kỹ năng khái niệm nhóm cha (`is_umbrella == True`) VÀ ứng viên có ít nhất 1 kỹ năng $S_i \in P$ có cùng `category_id` với $S_{\text{JD}}$ | **`0.95` (95%)** | JD yêu cầu `"Relational Database"` hoặc `"SQL Database"` (`category_id="relational_databases"`), ứng viên có `"PostgreSQL"`. | **Được tính vào `matched_skills`** (ghi chú: *"PostgreSQL đáp ứng yêu cầu Relational Database"*), không đưa vào `critical_gaps`. |
| **Cấp 3: Sibling Tech Equivalence** | $S_{\text{JD}}$ là công cụ cụ thể (`is_umbrella == False`), ứng viên chưa có $S_{\text{JD}}$ nhưng có kỹ năng anh em $S_i \in P$ thuộc cùng `category_id` (với các nhóm công cụ tương đương như Database, Cloud, Vector DB, CI/CD, Messaging) | **`0.70` (70%)** *(Cho phần điểm kỹ năng đó)* | JD yêu cầu `"MySQL"`, ứng viên chưa có `"MySQL"` nhưng đã thành thạo `"PostgreSQL"` (cùng nhóm `relational_databases`). | Đưa vào danh sách cần chuyển đổi nhưng **hạ mức độ nghiêm trọng từ `Critical` xuống `Important (Chuyển đổi nhanh từ PostgreSQL)`** kèm `bridge_strategy` tận dụng kiến thức sẵn có. |
| **Không khớp (Missing)** | Không thỏa mãn cả 3 cấp độ trên | **`0.00` (0%)** | JD yêu cầu `"Kubernetes"`, ứng viên chỉ biết `"HTML/CSS"`. | Đưa vào `critical_gaps` (nếu là `required_skills`) hoặc `nice_to_have_gaps` (nếu là `preferred_skills`). |

### 7.2. Ưu tiên Công nghệ Xu hướng (`is_hot_tech = True`)
* Khi trích xuất kỹ năng thiếu trong `analyze_skill_gap` (`AG-13`), `TaxonomyService.scan_text_for_skills(job.description)` tự động quét toàn bộ từ điển `In-memory Taxonomy Cache` trên văn bản JD (thay thế hoàn toàn danh sách 8 từ khóa cứng trước đây).
* Các kỹ năng có cờ `is_hot_tech == True` từ bộ dữ liệu Lightcast được tự động gắn cờ `is_trending=True` và ưu tiên đưa lên đầu lộ trình hành động (`action_plan`).

---

## 8. Kế Hoạch Triển Khai Tuần Tự 7 Bước (Implementation Steps)

| Bước | Hạng mục công việc | File tác động | Kết quả đầu ra |
| :---: | :--- | :--- | :--- |
| **Bước 1** | Tạo 3 ORM models `TaxonomySkill`, `TaxonomyAlias`, `TaxonomyRole` và mở rộng `Job` (`canonical_skills`, `role_id`) | • `backend/app/models/taxonomy.py`<br>• `backend/app/models/job.py`<br>• `backend/app/models/__init__.py` | Bảng dữ liệu tự động khởi tạo qua `Base.metadata.create_all` & tương thích SQLite/PostgreSQL |
| **Bước 2** | Xây dựng bộ dữ liệu seed chuẩn Lightcast Open Skills (~150+ kỹ năng IT/AI cốt lõi, 500+ aliases, 16 nhóm `category_id`) & Modern IT/AI Roles (~25 roles) | • `backend/app/data/lightcast_open_skills_seed.json`<br>• `backend/app/data/modern_it_roles_seed.json` | Dữ liệu chuẩn `KS...` IDs sẵn sàng hoạt động Offline 100% |
| **Bước 3** | Xây dựng `LightcastOpenSkillClient` hỗ trợ OAuth2 `emsi_open` và đồng bộ kỹ năng từ Lightcast API Free | • `backend/app/integrations/taxonomy/lightcast_client.py`<br>• `backend/app/core/config.py` | Hỗ trợ cấu hình `LIGHTCAST_CLIENT_ID` & `LIGHTCAST_CLIENT_SECRET` tùy chọn |
| **Bước 4** | Xây dựng `TaxonomyService` với `InMemoryTaxonomyCache` ($O(1)$ lookup), On-the-fly Self-Learning (`AI_EXTRACTED`), Query Parser & Hierarchical Matcher | • `backend/app/services/taxonomy_service.py` | Tra cứu alias $< 0.05\text{ms}$, tự học kỹ năng mới vào DB & RAM Cache an toàn đa luồng |
| **Bước 5** | Cập nhật `SkillItem` schema, `ProfileService`, `ProfileExtractionService` để tự động chuẩn hóa `skills` và `target_roles` khi lưu/trích xuất Profile | • `backend/app/schemas/profile.py`<br>• `backend/app/services/profile_service.py`<br>• `backend/app/services/profile_extraction_service.py` | Mọi kỹ năng trong Profile đều có `canonical_name`, `taxonomy_id`, `category_id`, `is_hot_tech` |
| **Bước 6** | Nâng cấp `JobService.search_jobs` (Single-SQL Search) và `AnalysisService` (3-Tier Hierarchical Matching `1.0 / 0.95 / 0.70`) | • `backend/app/services/job_service.py`<br>• `backend/app/services/analysis_service.py` | Tìm kiếm theo biến thể kỹ năng/role chỉ với 1 câu SQL; chấm điểm phân cấp chính xác |
| **Bước 7** | Viết bộ kiểm thử tự động `test_taxonomy_and_search.py` và chạy toàn bộ regression test suite | • `backend/tests/test_taxonomy_and_search.py` | 100% tests pass, không làm hỏng bất kỳ test hiện hữu nào |

---

## 9. Tiêu Chí Nghiệm Thu Kỹ Thuật (Acceptance Criteria)

1. **AC-1 (In-Memory $O(1)$ Normalization):** Tra cứu các biến thể phức tạp như `"K8s"`, `"React.js 18"`, `"Postgres"`, `"Golang"`, `"Lang-Graph"` trả về đúng `canonical_name` (`"kubernetes"`, `"react"`, `"postgresql"`, `"golang"`, `"langgraph"`), kèm mã `taxonomy_id` (`KS...`) và `category_id` trong thời gian $< 1\text{ms}$.
2. **AC-2 (On-the-fly Self-Learning `AI_EXTRACTED`):** Khi chuẩn hóa một kỹ năng mới chưa từng có trong từ điển (ví dụ: `"DeepSeek-R1"` hoặc `"AstroJS"`), hệ thống tự động tạo bản ghi trong bảng `taxonomy_skills` và `taxonomy_aliases` với `source == "AI_EXTRACTED"`, đồng thời cập nhật ngay vào RAM Cache để lần gọi thứ 2 trả về tức thì từ Cache.
3. **AC-3 (Single-SQL Skill & Role Search):** Truy vấn `JobService.search_jobs` với `skills=["k8s"]` hoặc `target_role="backend reactjs"` tìm thấy chính xác các công việc ghi `"Kubernetes"` / `"React"` trong DB chỉ bằng **1 câu truy vấn SQL lọc duy nhất** (khắc phục hoàn toàn lỗi `if request.skills: pass`).
4. **AC-4 (Umbrella Category Matching `0.95`):** Khi JD yêu cầu `"Relational Database"` hoặc `"SQL Database"` và ứng viên có `"PostgreSQL"`, `AnalysisService.analyze_match` ghi nhận kỹ năng đó là **đã đáp ứng theo phân cấp** với trọng số `0.95`.
5. **AC-5 (Sibling Tech Equivalence `0.70`):** Khi JD yêu cầu `"MySQL"` và ứng viên chưa có `"MySQL"` nhưng có `"PostgreSQL"`, hệ thống tính `0.70` trọng số chuyển đổi và trong `analyze_skill_gap` hạ mức độ từ `Critical` xuống `Important` kèm lộ trình chuyển đổi từ `PostgreSQL`.
6. **AC-6 (Lightcast Free API Client):** `LightcastOpenSkillClient` xử lý chuẩn xác luồng OAuth2 (`scope=emsi_open`) khi có credentials và tự động chuyển về chế độ Offline Seed khi không cấu hình API key.
7. **AC-7 (Zero Regression):** Toàn bộ bộ test hiện có của dự án cộng thêm bộ test mới `test_taxonomy_and_search.py` đều PASS 100%.
