# Đặc tả kỹ thuật: Kiến trúc Hybrid 2 tầng — Grounded LLM Semantic Analysis (`IMP-14B`)

- **Mã kế hoạch (Spec ID):** `SPEC-IMP-14B-HYBRID-SEMANTIC-ANALYSIS`
- **Hạng mục liên quan:** `IMP-14B` trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md), Mục 3 trong [ATS Standard & CV Tailoring Specification.md](file:///d:/JobAgent/docs/ATS%20Standard%20&%20CV%20Tailoring%20Specification.md)
- **Use Cases liên quan:** `AG-12` (Match Score & Evidence Mapping), `AG-13` (Deep Skill Gap & Bridge Learning Path), `AG-14` (Multi-Job Career Trade-off Comparison)
- **Files mục tiêu:**
  - [backend/app/schemas/analysis.py](file:///d:/JobAgent/backend/app/schemas/analysis.py)
  - [backend/app/services/analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py)
  - [backend/tests/test_analysis.py](file:///d:/JobAgent/backend/tests/test_analysis.py)
- **Trạng thái:** `DONE`

---

## 1. Tổng quan & vấn đề cần giải quyết (Context & Problem Statement)

### 1.1. Hạn chế của hiện trạng (`IMP-14` trong `analysis_service.py`)
Trong phiên bản hiện tại ([analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py)), phần tính điểm toán học ở Tầng 1 đã hoạt động ổn định, nhưng cả 3 nghiệp vụ phân tích chính vẫn dừng ở mức ghép chuỗi tĩnh và chưa khai thác chiều sâu hồ sơ thực tế của ứng viên:

1. **`analyze_match` (dòng 71–188):**
   - Công thức trọng số 55/20/15/10 tính điểm `score` tất định tốt, nhưng `strengths`, `skill_gaps`, và `advice` chỉ nội suy chuỗi mẫu cứng (`f"Kỹ năng bắt buộc đáp ứng tốt: ..."`).
   - Chưa đọc sâu vào `profile.experiences` và `profile.projects` để chỉ ra **bằng chứng thực tế (`evidence_mappings`)** nào của ứng viên chứng minh năng lực giải quyết bài toán trong `job.description`, đồng thời chưa gợi ý `interview_talking_points`.
2. **`analyze_skill_gap` (dòng 191–276):**
   - Quét JD còn sơ sài với danh sách cứng chỉ gồm 8 từ khóa `core_tech_keywords = ["docker", "kubernetes", "redis", "kafka", "aws", "ci/cd", "microservices", "unit test"]` (dòng 225), bỏ sót nhiều công nghệ phổ biến khác trong `job.description`.
   - Khuyến nghị (`recommendation`) còn chung chung (*"Học nhanh cú pháp/kiến trúc cốt lõi của {s}..."*), chưa thiết kế **Lộ trình bắc cầu cá nhân hóa (`Bridge Learning Path`)** dựa trên kỹ năng ứng viên *đã sở hữu* và chưa đề xuất ý tưởng nâng cấp dự án hiện tại (`capstone_project_idea`).
3. **`compare_multiple_jobs` (dòng 279–336):**
   - Mới chỉ sắp xếp giảm dần theo `score` và sinh `summary_advice` một chiều theo điểm số cao nhất.
   - Thiếu **Ma trận đánh đổi chiến lược (`Career Trade-off`)** giữa *Cơ hội trúng tuyển ngắn hạn (`Best Immediate Fit`)* và *Đòn bẩy phát triển công nghệ dài hạn (`Best Long-Term Growth`)* kèm chiến lược phân bổ nỗ lực ứng tuyển (`application_strategy`).

### 1.2. Mục tiêu cải tiến (Target Metrics)

| Tiêu chí đo lường | Hiện trạng (`IMP-14`) | Mục tiêu sau triển khai (`IMP-14B`) |
| :--- | :--- | :--- |
| **Tính nhất quán điểm số (`score`)** | Tất định theo công thức 55/20/15/10 | **Giữ nguyên 100% tất định ở Tầng 1** (`< 5ms`, Reproducible 100%) |
| **Chiều sâu ngữ nghĩa (Tầng 2)** | Ghép chuỗi tĩnh, không đọc nội dung dự án | **Grounded 100% vào `CandidateProfile`** (`experiences`, `projects`, `skills`) — Zero Hallucination |
| **Độ bền vững & Fallback** | Chưa phân tầng LLM / Fallback | **Grounded Rule-Based Engine** tại Tầng 1 tự sinh đầy đủ `evidence_mappings`, `bridge_strategy`, `capstone_project_idea`, `tradeoff_analysis` khi `is_llm_configured() == False` hoặc LLM lỗi/timeout |
| **Tương thích ngược (API/Tests)** | 9/9 tests trong `test_analysis.py` pass | **Bảo toàn 100%** tên trường và kiểu dữ liệu cũ trong các Response schemas |

---

## 2. Kiến trúc giải pháp Hybrid 2 tầng (2-Tier Hybrid Architecture)

Giải pháp tách bạch hoàn toàn việc tính toán định lượng/trích xuất bằng chứng (**Tầng 1**) khỏi việc tổng hợp ngữ nghĩa bằng LLM có cấu trúc (**Tầng 2**), đảm bảo điểm số không bao giờ "nhảy số" và hệ thống luôn hoạt động ngay cả khi chạy offline/mock.

```mermaid
flowchart LR
    subgraph IN ["Dữ liệu đầu vào"]
        P["CandidateProfile\n(skills, experiences, projects, target_roles)"]
        J["Target Job / List[Job]\n(required_skills, preferred_skills, description)"]
    end

    subgraph T1 ["TẦNG 1: DETERMINISTIC & EVIDENCE ENGINE (< 5ms)"]
        S1["1. _normalize_skill & EXTENDED_TECH_KEYWORDS\nChuẩn hóa alias + quét sâu công nghệ trong JD"]
        S2["2. Deterministic Scoring\n(55% Req + 20% Pref + 15% Role + 10% Readiness)"]
        S3["3. _extract_evidence_from_profile\nĐối chiếu projects/experiences với JD"]
        S4["4. Grounded Baseline Builders\nSinh evidence, bridge_strategy, tradeoff mặc định"]
    end

    subgraph T2 ["TẦNG 2: GROUNDED LLM SEMANTIC ENGINE (Optional / Fallback)"]
        L1{"is_llm_configured()\nhoặc llm_provider != None?"}
        L2["model.with_structured_output(Schema)\nLàm giàu Evidence, Bridge Path & Trade-off\n(Cấm sửa score, cấm bịa kỹ năng)"]
        L3["Graceful Fallback\nGiữ kết quả Tầng 1 (hybrid_deterministic)"]
        L1 -- "Có" --> L2
        L2 -- "Lỗi / Timeout" --> L3
        L1 -- "Không" --> L3
    end

    IN --> T1
    T1 -->|"Baseline + Evidence Map + Score cố định"| T2
    L2 -->|"analysis_tier='hybrid_llm'"| OUT["Response Schemas\n(MatchAnalysis / SkillGapAnalysis / JobComparison)"]
    L3 -->|"analysis_tier='hybrid_deterministic'"| OUT
```

### 2.1. Phân tách trách nhiệm giữa 2 tầng
* **Tầng 1 — Deterministic Engine (luôn thực thi):**
  1. Chuẩn hóa tên kỹ năng qua `_normalize_skill` và mở rộng quét JD qua `EXTENDED_TECH_KEYWORDS`; nhận diện nhóm kỹ năng tiềm năng phát triển (`growth_skills`) từ các kỹ năng ưu tiên (`preferred_skills`) và kỹ năng có thể bắc cầu (`bridgeable skills`).
  2. Tính điểm trọng số cố định (`55% Required + 20% Preferred + 15% Role + 10% Readiness`, giới hạn `[15, 98]`).
  3. Trích xuất **Evidence Map** bằng `_extract_evidence_from_profile(profile, job, matched_skills)` từ các bản ghi thật trong `profile.projects` và `profile.experiences`.
  4. Tạo bộ dữ liệu nền tảng có căn cứ (Grounded Baseline) cho `evidence_mappings`, `interview_talking_points`, `bridge_strategy`, `capstone_project_idea`, và `tradeoff_analysis`.
* **Tầng 2 — Grounded LLM Semantic Engine (kích hoạt khi LLM khả dụng):**
  1. Gọi `active_llm.with_structured_output(schema_cls)` qua helper `_enrich_with_llm(...)` (hỗ trợ inject `llm_provider` phục vụ unit test).
  2. Chỉ làm giàu lập luận, kết nối dự án với bài toán trong JD, đề xuất lộ trình bắc cầu và chiến lược đánh đổi dựa trên dữ liệu Tầng 1 đã cung cấp.
  3. **Ràng buộc bất biến:** Tầng 2 không được phép ghi đè `score`, `matched_skills`, `missing_skills`, hay tự thêm kỹ năng ứng viên không sở hữu vào `existing_foundation`.

---

## 3. Thiết kế chi tiết thay đổi Schema (`backend/app/schemas/analysis.py`)

Mở rộng [backend/app/schemas/analysis.py](file:///d:/JobAgent/backend/app/schemas/analysis.py) với các model mới và trường bổ sung đều có giá trị mặc định để đảm bảo tương thích ngược 100%:

### 3.1. Nhóm schema cho `AG-12` (Match Analysis)
```python
class ProjectEvidenceItem(BaseModel):
    source_type: str = Field(..., description="'project' hoặc 'experience'")
    source_name: str = Field(..., description="Tên dự án hoặc 'Chức danh @ Công ty'")
    matched_skills: List[str] = Field(default_factory=list, description="Các kỹ năng khớp với JD xuất hiện trong mục này")
    jd_requirement: str = Field(..., description="Yêu cầu tương ứng trong JD")
    alignment_explanation: str = Field(..., description="Giải thích cách dự án/kinh nghiệm này đáp ứng bài toán của JD")


class StructuredMatchInsight(BaseModel):
    """Schema dùng cho LLM with_structured_output ở Tầng 2 của analyze_match."""
    strengths: List[str]
    skill_gaps: List[str]
    advice: str
    evidence_mappings: List[ProjectEvidenceItem] = Field(default_factory=list)
    interview_talking_points: List[str] = Field(default_factory=list)
```

Mở rộng `MatchAnalysisResponse`:
```python
class MatchAnalysisResponse(BaseModel):
    job_id: uuid.UUID
    job_title: str
    company: str
    location: Optional[str] = None
    score: int = Field(..., ge=0, le=100, description="Match score from 0 to 100")
    fit_level: str
    matched_skills: List[str]
    missing_skills: List[str]
    strengths: List[str]
    skill_gaps: List[str]
    advice: str
    evidence_mappings: List[ProjectEvidenceItem] = Field(default_factory=list)
    interview_talking_points: List[str] = Field(default_factory=list)
    analysis_tier: str = Field(
        default="hybrid_deterministic",
        description="'hybrid_llm' hoặc 'hybrid_deterministic'"
    )
```

### 3.2. Nhóm schema cho `AG-13` (Skill Gap & Bridge Learning Path)
Mở rộng `SkillGapItem`:
```python
class SkillGapItem(BaseModel):
    skill: str
    importance: str  # Critical, Important, Nice-to-have
    reason: str
    recommendation: str
    existing_foundation: List[str] = Field(
        default_factory=list,
        description="Kỹ năng ứng viên đã có làm nền tảng bắc cầu"
    )
    bridge_strategy: Optional[str] = Field(
        None,
        description="Chiến lược học bắc cầu từ kỹ năng đã biết sang kỹ năng thiếu"
    )
    project_upgrade_suggestion: Optional[str] = Field(
        None,
        description="Gợi ý nâng cấp dự án hiện tại bằng kỹ năng này"
    )
```

Bổ sung schema structured output cho LLM và mở rộng `SkillGapAnalysisResponse`:
```python
class StructuredGapBridgeItem(BaseModel):
    skill: str
    reason: str
    recommendation: str
    existing_foundation: List[str] = Field(default_factory=list)
    bridge_strategy: str
    project_upgrade_suggestion: str


class StructuredSkillGapInsight(BaseModel):
    """Schema dùng cho LLM with_structured_output ở Tầng 2 của analyze_skill_gap."""
    bridge_items: List[StructuredGapBridgeItem] = Field(default_factory=list)
    capstone_project_idea: str
    action_plan: List[str] = Field(default_factory=list)


class SkillGapAnalysisResponse(BaseModel):
    job_id: uuid.UUID
    job_title: str
    company: str
    overall_score: int
    readiness_timeline: str
    critical_gaps: List[SkillGapItem]
    important_gaps: List[SkillGapItem]
    nice_to_have_gaps: List[SkillGapItem]
    action_plan: List[str]
    capstone_project_idea: Optional[str] = Field(
        None,
        description="Ý tưởng nâng cấp dự án thực tế trong hồ sơ để lấp đầy các lỗ hổng kỹ năng"
    )
    analysis_tier: str = Field(default="hybrid_deterministic")
```

### 3.3. Nhóm schema cho `AG-14` (Multi-Job Comparison & Career Trade-off)
```python
class CareerTradeoffInsight(BaseModel):
    best_immediate_fit_job_id: uuid.UUID
    best_immediate_fit_title: str
    best_immediate_fit_reason: str
    best_long_term_growth_job_id: uuid.UUID
    best_long_term_growth_title: str
    best_long_term_growth_reason: str
    application_strategy: List[str] = Field(default_factory=list)


class StructuredComparisonInsight(BaseModel):
    """Schema dùng cho LLM with_structured_output ở Tầng 2 của compare_multiple_jobs."""
    best_immediate_fit_reason: str
    best_long_term_growth_reason: str
    application_strategy: List[str] = Field(default_factory=list)
    summary_advice: str
```

Mở rộng `JobComparisonItem` và `JobComparisonResponse`:
```python
class JobComparisonItem(BaseModel):
    rank: int
    job_id: uuid.UUID
    job_title: str
    company: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    is_remote: bool = False
    score: int
    fit_level: str
    key_strengths: List[str]
    key_gaps: List[str]
    growth_skills: List[str] = Field(default_factory=list, description="Kỹ năng ưu tiên và kỹ năng thiếu có thể bắc cầu để mở rộng năng lực")
    immediate_win_probability: str = Field(default="Trung bình")
    career_leverage_note: Optional[str] = None


class JobComparisonResponse(BaseModel):
    total_jobs: int
    best_choice: JobComparisonItem
    ranking: List[JobComparisonItem]
    summary_advice: str
    tradeoff_analysis: Optional[CareerTradeoffInsight] = None
    analysis_tier: str = Field(default="hybrid_deterministic")
```

---

## 4. Thiết kế chi tiết tầng dịch vụ (`backend/app/services/analysis_service.py`)

### 4.1. Mở rộng từ điển kỹ năng, alias & tri thức bắc cầu
1. **Mở rộng `_normalize_skill(skill: str) -> str`:**
   Bổ sung các biến thể phổ biến bên cạnh các alias sẵn có:
   - `"ts": "typescript"`, `"js": "javascript"`, `"py": "python"`, `"pg": "postgresql"`, `"mongo": "mongodb"`
   - `"aws": "aws"`, `"gcp": "gcp"`, `"azure": "azure"`, `"cicd": "cicd"`, `"githubactions": "cicd"`
   - `"nextjs": "nextjs"`, `"fastapi": "fastapi"`, `"rag": "rag"`, `"langchain": "langchain"`, `"langgraph": "langgraph"`
   - `"rabbitmq": "rabbitmq"`, `"graphql": "graphql"`, `"grpc": "grpc"`, `"pytest": "pytest"`
2. **Mở rộng danh sách quét JD (`EXTENDED_TECH_KEYWORDS`) và cơ chế xác định `growth_skills`:**
   - `EXTENDED_TECH_KEYWORDS`: Bao phủ rộng hơn các nhóm từ khóa ngoài 8 từ cũ: `docker`, `kubernetes`, `redis`, `kafka`, `rabbitmq`, `aws`, `gcp`, `azure`, `ci/cd`, `microservices`, `unit test`, `pytest`, `postgresql`, `mongodb`, `elasticsearch`, `graphql`, `grpc`, `typescript`, `next.js`, `tailwind`, `pytorch`, `tensorflow`, `langchain`, `langgraph`, `rag`, `prometheus`, `grafana`, `terraform`, `linux`, `nginx`.
   - **Loại bỏ hoàn toàn hardcoded `HOT_TECH_SET`**: Tránh phụ thuộc vào danh sách từ khóa cố định, cảm tính và dễ lỗi thời.
   - **Xác định `growth_skills`**: Kết hợp giữa danh sách kỹ năng ưu tiên (`job.preferred_skills`) của JD và các kỹ năng còn thiếu nhưng có khả năng bắc cầu/chuyển đổi (`bridgeable skills` từ `SKILL_BRIDGE_KNOWLEDGE` dựa trên nền tảng sẵn có của ứng viên).
3. **Từ điển ánh xạ bắc cầu `SKILL_BRIDGE_KNOWLEDGE`:**
   Lưu cấu trúc gợi ý học nối tiếp theo kỹ năng thiếu và nền tảng liên quan, ví dụ:
   - `kubernetes`: nền tảng `["Docker", "FastAPI", "Linux", "Microservices"]` $\rightarrow$ viết Deployment, Service, ConfigMap để chạy container hiện có trên Minikube/Kind.
   - `redis`: nền tảng `["PostgreSQL", "MySQL", "FastAPI", "Node.js", "Python"]` $\rightarrow$ thêm tầng Cache-Aside cho các endpoint đọc nhiều dữ liệu trong dự án sẵn có.
   - `kafka` / `rabbitmq`: nền tảng `["FastAPI", "Node.js", "Microservices", "Python", "Java"]` $\rightarrow$ tách tác vụ bất đồng bộ (gửi thông báo, xử lý job nền) sang hàng đợi Producer/Consumer.
   - `aws` / `gcp`: nền tảng `["Docker", "Nginx", "Linux", "CI/CD"]` $\rightarrow$ đóng gói dịch vụ container hiện có lên Cloud Run/ECS và kết nối Object Storage.
   - `typescript` / `nextjs`: nền tảng `["JavaScript", "React"]` $\rightarrow$ bật `strict` type cho component React hiện tại hoặc chuyển routing sang App Router & SSR.
   - `cicd`: nền tảng `["Git", "Pytest", "Docker"]` $\rightarrow$ thêm workflow GitHub Actions tự động chạy unit test và build Docker image khi push code.

### 4.2. Các hàm helper mới ở Tầng 1 trong `AnalysisService`
1. **`_extract_evidence_from_profile(profile: Optional[CandidateProfile], job: Job, matched_skills: List[str]) -> List[ProjectEvidenceItem]`:**
   - Duyệt từng phần tử trong `profile.projects` (lấy `name`, `technologies`, `description`, `role`) và `profile.experiences` (lấy `role`, `company`, `description`).
   - Chuẩn hóa tập kỹ năng của JD (`req_skills + pref_skills + deep_jd_skills`).
   - Với mỗi project/experience, trích xuất các kỹ năng xuất hiện trong văn bản mô tả hoặc danh sách `technologies` mà trùng khớp với JD.
   - Trả về danh sách `ProjectEvidenceItem` (giữ tối đa 5 bằng chứng rõ nét nhất, ưu tiên mục khớp nhiều kỹ năng bắt buộc nhất) với `jd_requirement` và `alignment_explanation` tham chiếu đúng tên dự án/kinh nghiệm thật của ứng viên.
2. **`_build_deterministic_talking_points(profile: Optional[CandidateProfile], job: Job, matched_req: List[str], matched_pref: List[str], evidence_items: List[ProjectEvidenceItem]) -> List[str]`:**
   - Sinh 2–3 gạch đầu dòng chuẩn bị phỏng vấn dựa trên `evidence_items` (nhắc đích danh tên dự án/công ty cũ và kỹ năng đã triển khai) hoặc các kỹ năng mạnh nhất khớp với `job.title` tại `job.company`.
3. **`_extract_deep_jd_skills(job: Job) -> List[str]`:**
   - Quét `job.description` theo ranh giới từ/regex với `EXTENDED_TECH_KEYWORDS` (không phân biệt hoa thường, tránh khớp nhầm chuỗi con vô nghĩa), loại trùng với `job.required_skills` và `job.preferred_skills`.
4. **`_build_bridge_for_skill(missing_skill: str, user_skills_raw: List[str], profile: Optional[CandidateProfile], job: Job) -> Dict[str, Any]`:**
   - Tìm `existing_foundation` bằng cách lọc các kỹ năng trong `user_skills_raw` giao với nhóm nền tảng của `missing_skill` trong `SKILL_BRIDGE_KNOWLEDGE` (nếu không khớp nhóm đặc thù, lấy tối đa 2 kỹ năng kỹ thuật hiện có của ứng viên làm đòn bẩy).
   - Xác định dự án hoặc kinh nghiệm mỏ neo (`anchor_name`) từ `profile.projects[0]["name"]` hoặc `profile.experiences[0]`.
   - Sinh `bridge_strategy` (cách chuyển tiếp kiến thức từ nền tảng đã có) và `project_upgrade_suggestion` (cách tích hợp trực tiếp vào `anchor_name`).
5. **`_build_capstone_project_idea(profile: Optional[CandidateProfile], job: Job, critical_gaps: List[SkillGapItem], important_gaps: List[SkillGapItem]) -> str`:**
   - Lấy tên dự án hiện có (hoặc đề xuất module mới phù hợp với `target_role` nếu hồ sơ chưa có project), kết hợp tối đa 2–3 kỹ năng thiếu ưu tiên cao nhất để đề xuất bài toán nâng cấp thực tế phục vụ trực tiếp vị trí `job.title` tại `job.company`.
6. **`_build_tradeoff_insight(ranking: List[JobComparisonItem], job_meta_map: Dict[uuid.UUID, Dict[str, Any]]) -> CareerTradeoffInsight`:**
   - `best_immediate_fit`: Công việc có `score` cao nhất (hòa điểm thì ưu tiên số `missing_req` ít hơn).
   - `best_long_term_growth`: Chấm điểm tiềm năng phát triển nghề nghiệp dựa trên `len(growth_skills) * 12 + score * 0.5` để tìm vị trí vừa mang lại cơ hội mở rộng năng lực lớn nhất, vừa trong tầm với khả thi của ứng viên.
   - Sinh `application_strategy` gồm 2–3 hành động phân bổ thời gian rõ ràng (nộp ngay job nào, chuẩn bị thêm kỹ năng gì trong 1–2 tuần cho job nào).

### 4.3. Tích hợp Tầng 2 (`_enrich_with_llm`) và cơ chế Fallback an toàn
1. **Helper dùng chung `_enrich_with_llm(schema_cls, system_prompt: str, user_prompt: str, llm_provider: Any = None) -> Optional[BaseModel]`:**
   - Xác định `active_llm`: Nếu `llm_provider is not None`, ưu tiên dùng `llm_provider`; ngược lại chỉ dùng singleton `model` khi `is_llm_configured()` trả về `True`.
   - Kiểm tra `hasattr(active_llm, "with_structured_output")`.
   - Thực thi `structured_llm = active_llm.with_structured_output(schema_cls)` và gọi `.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])` trong `try...except Exception`.
   - Nếu có ngoại lệ hoặc trả về `None`, bắt lỗi an toàn và trả về `None` để giữ kết quả Tầng 1 (`analysis_tier = "hybrid_deterministic"`).
2. **Chữ ký phương thức dịch vụ (tương thích ngược hoàn toàn):**
   - `analyze_match(cls, db: Session, user_id: uuid.UUID, job_id: uuid.UUID, llm_provider: Any = None) -> MatchAnalysisResponse`
   - `analyze_skill_gap(cls, db: Session, user_id: uuid.UUID, job_id: uuid.UUID, llm_provider: Any = None) -> SkillGapAnalysisResponse`
   - `compare_multiple_jobs(cls, db: Session, user_id: uuid.UUID, job_ids: List[uuid.UUID], llm_provider: Any = None) -> JobComparisonResponse`
   - Các lời gọi cũ từ Router (`app/api/v1/analysis.py`, `app/api/v1/agent.py`) và Tool (`agent/tools/analysis_tools.py`) không cần truyền `llm_provider`, hoạt động bình thường với giá trị mặc định `None`.
3. **Nguyên tắc hợp nhất kết quả Tầng 2 vào Response:**
   - **Cho `analyze_match`:** Khi nhận được `StructuredMatchInsight`, giữ nguyên `score`, `fit_level`, `matched_skills`, `missing_skills`; cập nhật `strengths`, `skill_gaps`, `advice`, `evidence_mappings` (nếu không rỗng), `interview_talking_points` (nếu không rỗng) và gán `analysis_tier = "hybrid_llm"`.
   - **Cho `analyze_skill_gap`:** Khi nhận được `StructuredSkillGapInsight`, đối chiếu theo tên kỹ năng đã chuẩn hóa (`_normalize_skill`) để làm giàu `reason`, `recommendation`, `bridge_strategy`, `project_upgrade_suggestion` cho từng gap (giữ nguyên tập kỹ năng và danh sách `existing_foundation` đã kiểm chứng từ hồ sơ nếu LLM không trả hoặc trả kỹ năng lạ), cập nhật `capstone_project_idea`, `action_plan`, và gán `analysis_tier = "hybrid_llm"`.
   - **Cho `compare_multiple_jobs`:** Khi nhận được `StructuredComparisonInsight`, giữ nguyên bảng xếp hạng `ranking`, `score`, `best_choice` và ID của `best_immediate_fit_job_id` / `best_long_term_growth_job_id` từ Tầng 1; làm giàu các trường mô tả `best_immediate_fit_reason`, `best_long_term_growth_reason`, `application_strategy`, `summary_advice`, và gán `analysis_tier = "hybrid_llm"`.

---

## 5. Kế hoạch triển khai từng bước (Implementation Steps)

| Bước | Hạng mục thực hiện | File mã nguồn | Kết quả mong đợi |
| :---: | :--- | :--- | :--- |
| **1** | Bổ sung `ProjectEvidenceItem`, `StructuredMatchInsight`, `StructuredGapBridgeItem`, `StructuredSkillGapInsight`, `CareerTradeoffInsight`, `StructuredComparisonInsight` và mở rộng các Response schemas | [backend/app/schemas/analysis.py](file:///d:/JobAgent/backend/app/schemas/analysis.py) | Pydantic schemas đầy đủ, tương thích ngược 100% |
| **2** | Xây dựng bộ từ điển mở rộng (`EXTENDED_TECH_KEYWORDS`, `SKILL_BRIDGE_KNOWLEDGE`) và các hàm Tầng 1 (`_extract_evidence_from_profile`, `_extract_deep_jd_skills`, `_build_bridge_for_skill`, `_build_capstone_project_idea`, `_build_tradeoff_insight` với `growth_skills`) | [backend/app/services/analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py) | Hệ thống phân tích Grounded Deterministic hoạt động độc lập, sinh đủ trường mới |
| **3** | Triển khai `_enrich_with_llm` và tích hợp nhánh Tầng 2 (`with_structured_output`) kèm graceful fallback vào `analyze_match`, `analyze_skill_gap`, `compare_multiple_jobs` | [backend/app/services/analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py) | Hỗ trợ cả chế độ `hybrid_llm` và `hybrid_deterministic` không làm gián đoạn request |
| **4** | Viết bộ unit test & integration test cho 5 kịch bản kiểm thử mới của `IMP-14B` | [backend/tests/test_analysis.py](file:///d:/JobAgent/backend/tests/test_analysis.py) | Bao phủ evidence mapping, bridge learning path, trade-off matrix, mock LLM và fallback |
| **5** | Chạy toàn bộ test suite Backend qua `pytest` | `backend/tests/` | 100% test cases PASS, 0 regression |

---

## 6. Kế hoạch kiểm thử & tiêu chí nghiệm thu (Test Plan & Acceptance Criteria)

### 6.1. Các test cases cần bổ sung vào `backend/tests/test_analysis.py`
1. **`test_imp14b_match_evidence_mapping_and_talking_points`:**
   - Thiết lập profile có `projects` (vd: *"Realtime Order API"* dùng `FastAPI`, `PostgreSQL`, `Docker`) và `experiences`.
   - Gọi `POST /api/v1/analysis/match` với job yêu cầu `Python`, `FastAPI`, `Docker`.
   - Xác nhận response có `evidence_mappings` chứa đúng tên dự án/kinh nghiệm thật, `matched_skills` không rỗng, `interview_talking_points` có ít nhất 2 điểm gợi ý thực tế, và `analysis_tier == "hybrid_deterministic"`.
2. **`test_imp14b_skill_gap_deep_scan_and_bridge_learning_path`:**
   - Tạo job mà phần `description` đề cập các công nghệ mở rộng ngoài 8 từ cũ (vd: `Kubernetes`, `Redis`, `Prometheus`, `TypeScript`).
   - Gọi `POST /api/v1/analysis/skill-gap`.
   - Xác nhận `important_gaps` bắt được công nghệ trong mô tả JD; mỗi item trong `critical_gaps`/`important_gaps` đều có `existing_foundation`, `bridge_strategy` (khác rỗng), `project_upgrade_suggestion`; và `capstone_project_idea` gắn với dự án có sẵn của ứng viên.
3. **`test_imp14b_compare_jobs_career_tradeoff_matrix`:**
   - Tạo 2 job đối lập: Job A khớp cao (`score` cao nhất, ít thiếu kỹ năng bắt buộc) và Job B chứa nhiều kỹ năng ưu tiên và cơ hội bắc cầu phát triển (`growth_skills`) dù điểm fit ban đầu thấp hơn một chút.
   - Gọi `POST /api/v1/analysis/compare`.
   - Xác nhận `tradeoff_analysis` khác `None`, chứa đủ `best_immediate_fit_job_id`, `best_long_term_growth_job_id`, `application_strategy` ($\ge 2$ bước), và mỗi phần tử `JobComparisonItem` có `growth_skills` cùng `immediate_win_probability`.
4. **`test_imp14b_llm_structured_output_enrichment_with_mock`:**
   - Tạo fake LLM object cài đặt `.with_structured_output(schema)` trả về đối tượng `StructuredMatchInsight` / `StructuredSkillGapInsight` / `StructuredComparisonInsight` hợp lệ.
   - Truyền trực tiếp `llm_provider=fake_llm` vào `AnalysisService.analyze_match`, `analyze_skill_gap`, `compare_multiple_jobs`.
   - Xác nhận `analysis_tier == "hybrid_llm"`, nội dung phân tích được làm giàu từ structured output nhưng điểm số `score` tất định của Tầng 1 hoàn toàn không thay đổi.
5. **`test_imp14b_llm_failure_graceful_fallback`:**
   - Truyền `llm_provider` ném ngoại lệ `RuntimeError("API rate limit")` khi gọi `.invoke(...)`.
   - Xác nhận service không văng lỗi `500`, tự động fallback về Tầng 1 với `analysis_tier == "hybrid_deterministic"` và vẫn trả về đầy đủ `evidence_mappings`, `bridge_strategy`, `tradeoff_analysis`.

### 6.2. Tiêu chí nghiệm thu (Acceptance Criteria)
1. **AC-1 (Score Determinism):** Điểm số `score` trả về từ `analyze_match` và `compare_multiple_jobs` giống hệt nhau 100% giữa chế độ `hybrid_deterministic` và `hybrid_llm`.
2. **AC-2 (Grounded Evidence):** Mọi phần tử trong `evidence_mappings` và `existing_foundation` chỉ được trích từ dữ liệu có thật trong `CandidateProfile` của `user_id` tương ứng (tuyệt đối cô lập dữ liệu giữa các user).
3. **AC-3 (Actionable Skill Gap):** Mọi `critical_gaps` và `important_gaps` đều có `bridge_strategy` nối từ kỹ năng sẵn có (nếu có) và toàn bộ phân tích gap trả về `capstone_project_idea`.
4. **AC-4 (Trade-off Comparison):** `compare_multiple_jobs` luôn trả về `tradeoff_analysis` phân biệt rõ `best_immediate_fit` và `best_long_term_growth` kèm `application_strategy`.
5. **AC-5 (Resilience & Regression):** Toàn bộ test suite Backend (37 tests hiện có + 5 tests mới của `IMP-14B`) đều PASS 100% khi chạy bằng `backend\venv\Scripts\python.exe -m pytest backend/tests/ -v`.
