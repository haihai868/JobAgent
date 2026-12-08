# Đặc tả kỹ thuật: Động cơ Tạo CV Chuẩn ATS Thực Thụ & Bộ Kiểm Định `ATSComplianceValidator` (`IMP-14C` & Hoàn tất `IMP-14`)

- **Mã kế hoạch (Spec ID):** `SPEC-IMP-14C-ATS-CV-ENGINE`
- **Hạng mục liên quan:** `IMP-14` & `IMP-14C` trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md), Mục 2 trong [ATS Standard & CV Tailoring Specification.md](file:///d:/JobAgent/docs/ATS%20Standard%20&%20CV%20Tailoring%20Specification.md)
- **Use Cases liên quan:** `AG-17` (ATS CV Draft Generation), `AG-18` (Slash `/cv` command & One-Click Action)
- **Liên kết kiểm thử:** `verify_ats_cv_safety` ([02-verifiers-and-ragas-spec.md](file:///d:/JobAgent/docs/specs/test_plan/02-verifiers-and-ragas-spec.md)) & Snapshot 2 ([03-benchmark-vs-raw-chatbots.md](file:///d:/JobAgent/docs/specs/test_plan/03-benchmark-vs-raw-chatbots.md))
- **Files mục tiêu:**
  - **Backend (Mới):** `backend/app/services/ats_cv_engine.py` *(tách riêng engine + validator để tránh phình to `analysis_service.py`)*
  - **Backend (Cập nhật):** [backend/app/schemas/analysis.py](file:///d:/JobAgent/backend/app/schemas/analysis.py), [backend/app/services/analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py), [backend/app/api/v1/analysis.py](file:///d:/JobAgent/backend/app/api/v1/analysis.py), [backend/agent/tools/analysis_tools.py](file:///d:/JobAgent/backend/agent/tools/analysis_tools.py)
  - **Frontend (Cập nhật):** [frontend/src/types/api.ts](file:///d:/JobAgent/frontend/src/types/api.ts), [frontend/src/components/cv/CVsView.tsx](file:///d:/JobAgent/frontend/src/components/cv/CVsView.tsx), [frontend/src/components/assistant/ArtifactCards.tsx](file:///d:/JobAgent/frontend/src/components/assistant/ArtifactCards.tsx)
  - **Tests (Cập nhật/Mới):** [backend/tests/test_analysis.py](file:///d:/JobAgent/backend/tests/test_analysis.py)
- **Trạng thái:** `DONE` *(123/123 tests Backend PASS, `27/27` tests `test_analysis.py` PASS, Frontend `npm run build` PASS)*

---

## 1. Hiện trạng Mã nguồn & Phần còn lại của `IMP-14`

Qua rà soát trực tiếp codebase sau `IMP-14B` (`DONE`) và `IMP-46` (`DONE`):

1. **Phần Match / Skill Gap / Compare của `IMP-14` đã hoàn tất 100% ở `IMP-14B`:**
   - `analyze_match`, `analyze_skill_gap`, `compare_multiple_jobs` đã chạy kiến trúc Hybrid 2 Tầng (`_enrich_with_llm`), dùng `TaxonomyService` và có kiểm chứng Tier-2 chống bịa bằng chứng (`IMP-46`).
2. **Phần `generate_cv_draft` (`AG-17`) là điểm nghẽn cuối cùng của `IMP-14` (`PARTIAL`) và toàn bộ phạm vi `IMP-14C`:**
   - **Emoji trong Fallback Builder ([analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py#L1313-L1419)):** Vẫn xuất hiện `📧`, `📍`, `💼`, `## 🎯`, `## 🛠️`, `## 💼`, `## 🚀`, `## 🎓`, `## 📜`, `## 🌐` làm gãy bộ tách phân vùng của parser ATS (`CVsView.tsx` dòng 114 thậm chí phải dò regex emoji để cảnh báo *"Cần bỏ ký tự biểu tượng"*).
   - **Nhánh LLM còn thô & không có Guardrail ([analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py#L1258-L1306)):** Gọi `model.invoke([SystemMessage, HumanMessage])` sinh chuỗi tự do (không dùng `with_structured_output`), không truyền `llm_provider` cho test, không chặn được việc LLM tự chèn emoji/Markdown table/kỹ năng JD chưa có/số liệu `%` bịa/kinh nghiệm giả.
   - **Thiếu phân loại 3 lớp từ khóa & phân nhóm kỹ năng:** Chưa tách rạch ròi `Verified Matched` vs `Transferable / Adjacent` (via Open Taxonomy) vs `Unverified Missing`, và chưa gom kỹ năng theo 4 nhóm (`Languages`, `Frameworks`, `Databases/Cloud/DevOps`, `Methodologies`).
   - **Chưa viết lại kinh nghiệm theo XYZ / STAR & chưa chuẩn hóa Header kinh nghiệm:** Còn xuất ra mô tả thô dạng `### {role} — **{company}**`, thiếu chuẩn `### Title | Company | MM/YYYY – MM/YYYY` và placeholder `[X]%` khi thiếu số liệu.
   - **Thiếu `ATSComplianceValidator` & UI Report:** `CVDraftResponse` chưa có `ats_compliance_report` (thang 0–100 gồm 30/40/20/10), `missing_keywords_warnings`, `transferable_skills`, `analysis_tier`.
   - **Lệch nhỏ ở Edge Cases (`IMP-14`):** Khi `target_job_id` truyền vào không tồn tại trong DB, `generate_cv_draft` hiện im lặng bỏ qua thay vì trả `NotFoundError(404)` như `analyze_match`; và router [analysis.py](file:///d:/JobAgent/backend/app/api/v1/analysis.py) vẫn đang raise `HTTPException` cho `401` thay vì dùng `UnauthorizedError` / `get_current_user` theo chuẩn `IMP-47`.

> [!IMPORTANT]
> Khi triển khai hoàn tất `IMP-14C` theo đặc tả này, cả **`IMP-14C`** và **`IMP-14`** (từ `PARTIAL`) đều đủ điều kiện nâng trạng thái lên **`DONE`**.

---

## 2. Kiến trúc Hybrid 2 Tầng Cho ATS CV Engine (`ats_cv_engine.py`)

Thay vì để LLM sinh toàn bộ văn bản Markdown tự do, `AnalysisService.generate_cv_draft(...)` đóng vai trò **Facade** gọi sang `app/services/ats_cv_engine.py` theo kiến trúc **Hybrid 2 Tầng + Hậu kiểm Khóa cứng**:

```mermaid
flowchart LR
    IN["Đầu vào\nCandidateProfile + natural_language_input\n+ Optional Target Job + language ('vi'|'en')"] --> T1

    subgraph T1 ["TẦNG 1: DETERMINISTIC GROUNDING & TAXONOMY (< 5ms)"]
        G1["1. Trích & Chuẩn hóa Owned Skills\n(Profile skills + NL skills không phủ định)"]
        G2["2. Phân lớp 3 nhóm Từ khóa JD (nếu có Job)\nClass 1: Verified Matched\nClass 2: Transferable/Adjacent (Parent/Sibling)\nClass 3: Unverified Missing -> Warnings"]
        G3["3. Gom 4 Nhóm Kỹ năng + Neo Kinh nghiệm/Dự án thật"]
        G4["4. Deterministic ATS Builder (100% Parser-Safe)\n0 Emoji, 0 Table, Header chuẩn, XYZ placeholder"]
    end

    subgraph T2 ["TẦNG 2: GROUNDED LLM STRUCTURED REWRITER (Optional / Fallback)"]
        L1{"is_llm_configured()\nhoặc llm_provider != None?"}
        L2["active_llm.with_structured_output(StructuredCVDraft)\nViết lại Summary + STAR/XYZ bullets từ Profile/NL thật"]
        L3["Post-Validation Guard\n• Chỉ nhận rewritten bullets gắn đúng anchor ID/index thật\n• Lọc mọi kỹ năng/công ty/dự án ngoài tập Allowed\n• Strip emoji & Markdown tables"]
        L1 -- "Có" --> L2 --> L3
        L1 -- "Không / Lỗi / Bịa nặng" --> T1
    end

    T1 -->|"Baseline ATS"| RENDER["Deterministic Markdown Renderer\n(Khóa cứng Section Headers & Format)"]
    L3 -->|"Verified Content"| RENDER
    RENDER --> VAL["ATSComplianceValidator\nChấm điểm 0-100 (30/40/20/10)\n& Sinh ats_compliance_report"]
    VAL --> OUT["CVDraftResponse\n(tương thích ngược + báo cáo ATS + warnings)"]
```

### 2.1. Quy tắc Tách Kỹ năng từ `natural_language_input` (`extract_verified_nl_skills`)
- Quét `natural_language_input` qua `TaxonomyService.resolve_skill` + `EXTENDED_TECH_KEYWORDS` (cùng ranh giới từ chính xác).
- **Chống nhận nhầm câu phủ định:** Bỏ qua các kỹ năng nằm ngay sau cụm phủ định trong cùng mệnh đề tiếng Việt/Anh (ví dụ: `chưa biết`, `chưa có`, `không có`, `chưa từng làm`, `haven't used`, `no experience with`, `missing`, `lack of`) để người dùng nhập *"Tôi biết FastAPI nhưng chưa biết Kafka"* không bị nhầm là đã sở hữu `Kafka`.
- Hợp nhất `owned_skills = profile.skills ∪ nl_skills` (lọc trùng theo canonical key, giữ nguyên tên hiển thị tự nhiên).

### 2.2. Phân lớp 3 Nhóm Từ khóa JD & Phân nhóm 4 Dòng Kỹ năng
Khi có `target_job`:
1. **Lớp 1 — Verified Matched (`matched_skills`):** Kỹ năng thuộc `owned_skills` khớp trực tiếp hoặc qua alias/umbrella (`1.0` hoặc `0.95` trong `TaxonomyService`) với `job.required_skills ∪ job.preferred_skills ∪ deep_jd_skills`. Đưa lên đầu mục `TECHNICAL SKILLS` theo dạng giữ tên JD để vượt cả exact filter (vd: `Kubernetes (K8s)` nếu cần).
2. **Lớp 2 — Transferable / Adjacent (`transferable_skills`):** Kỹ năng thuộc `owned_skills` là anh em cùng `category_id` (`0.70`) với kỹ năng thiếu trong JD (ví dụ: ứng viên có `PostgreSQL`, JD đòi `MySQL` $\rightarrow$ ghi nhận `PostgreSQL (Relational Database / SQL)` và lưu danh sách `transferable_skills` để minh bạch).
3. **Lớp 3 — Unverified Missing (`missing_keywords_warnings`):** Kỹ năng JD yêu cầu nhưng **không có** trong `owned_skills` và không phải umbrella match. **Tuyệt đối cấm đưa vào `TECHNICAL SKILLS`**, tách ra `missing_keywords_warnings` (tối đa 12 từ khóa quan trọng nhất kèm thông điệp gợi ý cập nhật Profile nếu thực tế ứng viên đã có kinh nghiệm).

Mục `TECHNICAL SKILLS` tự động gom thành tối đa 4 nhóm (ẩn nhóm nào rỗng) dựa trên `category_id` của `TaxonomyService` + ánh xạ chuẩn:
- **Ngôn ngữ lập trình / Programming Languages**
- **Frameworks & Thư viện / Frameworks & Libraries**
- **Cơ sở dữ liệu, Cloud & DevOps / Databases, Cloud & DevOps**
- **Kiến trúc, Công cụ & Phương pháp / Architecture, Tools & Practices**

### 2.3. Chuẩn Hóa Định dạng Markdown Bắt buộc (Deterministic Renderer)
Python luôn là bên render chuỗi `markdown_content` cuối cùng từ cấu trúc dữ liệu đã kiểm chứng (không bao giờ trả raw markdown thô do LLM tự kẻ khung), đảm bảo 100%:
1. **Contact Header:** Không dùng emoji (`📧`, `📍`, `💼`). Dùng plain text chuẩn ATS:
   `Email: {user_email} | Địa điểm: {location} | LinkedIn / GitHub` (hoặc tiếng Anh tương ứng khi `language == "en"`).
2. **Section Headers (`0` Emoji):**
   - Khi `language == "en"`: `## PROFESSIONAL SUMMARY`, `## TECHNICAL SKILLS`, `## WORK EXPERIENCE`, `## KEY PROJECTS`, `## EDUCATION`, `## CERTIFICATIONS`, `## LANGUAGES`.
   - Khi `language == "vi"` (mặc định): `## TÓM TẮT CHUYÊN MÔN (PROFESSIONAL SUMMARY)`, `## KỸ NĂNG CHUYÊN MÔN (TECHNICAL SKILLS)`, `## KINH NGHIỆM LÀM VIỆC (WORK EXPERIENCE)`, `## DỰ ÁN NỔI BẬT (KEY PROJECTS)`, `## HỌC VẤN (EDUCATION)`, `## CHỨNG CHỈ (CERTIFICATIONS)`, `## NGOẠI NGỮ (LANGUAGES)`.
3. **Cấu trúc Đơn cột Tuyến tính & Tiêu đề Kinh nghiệm Chuẩn:**
   - Cấm `<table>`, Markdown pipe tables (`| ... | ... |` nhiều cột), rating stars (`★`) hay thanh `%` (`Python: 85%`).
   - Dòng kinh nghiệm bắt buộc theo mẫu:
     `### {Job Title} | {Company Name} | {MM/YYYY – MM/YYYY hoặc Hiện tại/Present}`
   - Dòng dự án: `### {Project Name} | {Tech Stack}` (chỉ lấy tech thuộc `project.technologies ∩ owned_skills` hoặc đã khai báo trong `project`).
4. **XYZ / STAR Rewriting với Placeholder Trung thực:**
   - Mỗi bullet trong `WORK EXPERIENCE` và `KEY PROJECTS` bắt đầu bằng Action Verb phù hợp (ví dụ tiếng Việt: *Thiết kế, Xây dựng, Tối ưu hóa, Triển khai, Phối hợp...*; tiếng Anh: *Architected, Built, Optimized, Implemented, Delivered...*).
   - Nếu mô tả gốc của ứng viên chưa có số liệu định lượng (regex `\d+%|\d+\s*(ms|s|users|req|x|triệu)`), không được tự bịa con số cụ thể mà đính kèm placeholder có dấu ngoặc vuông để nhắc ứng viên điền tay trước khi nộp:
     `... đạt hiệu suất [X]% / phục vụ [N]+ người dùng.`

---

## 3. Thiết kế Chi tiết Data Schemas (`backend/app/schemas/analysis.py`)

Mở rộng [backend/app/schemas/analysis.py](file:///d:/JobAgent/backend/app/schemas/analysis.py) giữ nguyên 100% các trường hiện có và thêm default cho toàn bộ trường mới:

```python
class ATSComplianceBreakdown(BaseModel):
    structure_score: int = Field(..., ge=0, le=30, description="Điểm cấu trúc & parser-safe (tối đa 30)")
    keyword_coverage_score: int = Field(..., ge=0, le=40, description="Điểm phủ từ khóa hợp lệ (tối đa 40)")
    star_action_score: int = Field(..., ge=0, le=20, description="Điểm mô tả XYZ/STAR & Action Verb (tối đa 20)")
    zero_hallucination_score: int = Field(..., ge=0, le=10, description="Điểm trung thực không bịa đặt (tối đa 10)")


class ATSComplianceReport(BaseModel):
    overall_ats_score: int = Field(..., ge=0, le=100, description="Tổng điểm chuẩn ATS (0-100)")
    keyword_coverage_pct: float = Field(..., ge=0.0, le=100.0, description="Tỷ lệ % từ khóa JD hợp lệ đã xuất hiện trong CV")
    matched_keywords_count: int = Field(default=0, ge=0)
    total_jd_keywords_count: int = Field(default=0, ge=0)
    format_safety_passed: bool = Field(default=True, description="True nếu 0 emoji header, 0 bảng đa cột, đúng chuẩn Section Header")
    zero_hallucination_passed: bool = Field(default=True, description="True nếu không có kỹ năng/dự án ngoài Profile + NL")
    emoji_count_in_headers: int = Field(default=0, ge=0)
    table_detected: bool = Field(default=False)
    violations: List[str] = Field(default_factory=list, description="Danh sách lỗi ATS hoặc cảnh báo cần sửa")
    breakdown: ATSComplianceBreakdown


class StructuredCVExperienceRewrite(BaseModel):
    anchor_index: int = Field(..., ge=0, description="Chỉ số phần tử gốc trong profile.experiences")
    bullets: List[str] = Field(default_factory=list, description="2-4 gạch đầu dòng theo công thức XYZ/STAR, dùng [X]% nếu thiếu số liệu")


class StructuredCVProjectRewrite(BaseModel):
    anchor_index: int = Field(..., ge=0, description="Chỉ số phần tử gốc trong profile.projects")
    bullets: List[str] = Field(default_factory=list, description="2-3 gạch đầu dòng theo công thức XYZ/STAR, không bịa công nghệ ngoài dự án/hồ sơ")


class StructuredCVDraft(BaseModel):
    """Schema dùng cho LLM with_structured_output ở Tầng 2 của generate_cv_draft."""
    professional_summary: str = Field(..., description="Đoạn tóm tắt 2-4 câu bám sát kinh nghiệm/kỹ năng có thật")
    rewritten_experiences: List[StructuredCVExperienceRewrite] = Field(default_factory=list)
    rewritten_projects: List[StructuredCVProjectRewrite] = Field(default_factory=list)
    tailoring_highlights: List[str] = Field(default_factory=list)
```

Mở rộng `CVDraftResponse`:
```python
class CVDraftResponse(BaseModel):
    title: str
    markdown_content: str
    target_job_title: Optional[str] = None
    target_company: Optional[str] = None
    highlights: List[str]
    structured_data: Optional[Dict[str, Any]] = None
    # --- Trường mới IMP-14C (có default để tương thích ngược 100%) ---
    ats_compliance_report: Optional[ATSComplianceReport] = None
    missing_keywords_warnings: List[str] = Field(default_factory=list)
    transferable_skills: List[str] = Field(default_factory=list)
    analysis_tier: str = Field(
        default="hybrid_deterministic",
        description="'hybrid_llm' hoặc 'hybrid_deterministic'"
    )
```

> [!NOTE]
> Lưu ý kích thước `ToolMessage`: `generate_cv_draft_tool` trả về `CVDraftResponse.model_dump(mode="json")` để `FastPassthroughAnalysisAgent` gắn nguyên vào `state["cv_draft"]` (`IMP-23`) và `responder.py` bỏ qua bước LLM thứ 2 (`PASSTHROUGH`), nên không phát sinh chi phí token đọc lại JSON!

---

## 4. Thiết kế Post-Validation Guard & `ATSComplianceValidator`

### 4.1. Post-Validation Guard cho Output Tầng 2 (`_sanitize_llm_cv_draft`)
Khi nhận được `StructuredCVDraft` từ Tầng 2 (`active_llm.with_structured_output(StructuredCVDraft)`):
1. **Anchor Verification:** Chỉ chấp nhận `rewritten_experiences` và `rewritten_projects` có `anchor_index` hợp lệ (`0 <= idx < len(profile.experiences/projects)`). Mọi phần tử thừa hoặc bịa index mới đều bị loại bỏ; các mục thật trong Profile nếu LLM bỏ sót sẽ tự động điền bằng mô tả chuẩn hóa Tầng 1.
2. **Skill Hallucination Filter trên Bullets & Summary:**
   - Quét toàn bộ công nghệ nhắc tới trong `professional_summary` và các `bullets` (qua `TaxonomyService` + `EXTENDED_TECH_KEYWORDS`).
   - Nếu xuất hiện kỹ năng thuộc `missing_keywords_warnings` (tức kỹ năng chỉ có trong JD mà ứng viên KHÔNG có trong Profile + NL): loại bỏ bullet vi phạm đó và thay bằng bullet Tầng 1 từ mô tả gốc của Profile (hoặc fallback toàn bộ sang Tầng 1 nếu `professional_summary` cũng bịa kỹ năng lạ).
3. **Fabricated Numeric Metric Guard:** Nếu mô tả gốc của một experience/project **không chứa bất kỳ con số thực tế nào**, nhưng bullet do LLM viết lại tự chèn số phần trăm/chỉ số cụ thể (ví dụ `tăng 47%`, `giảm 65%` thay vì placeholder `[X]%`), thay số bịa đó thành `[X]%` / `[N]+` hoặc fallback bullet gốc để chống bịa đặt số liệu.
4. **Emoji & Markdown Sanitizer:** Strip toàn bộ emoji khỏi text tiêu đề và bullet trước khi render Markdown.

### 4.2. Bộ Kiểm định `validate_ats_compliance(...) -> ATSComplianceReport`
Chạy trực tiếp trên `final_markdown` cuối cùng bằng thuật toán tất định 100% (`0` LLM):

| Thành phần điểm | Trọng số | Cách tính tất định |
| :--- | :---: | :--- |
| **1. Structure & Format Safety (`structure_score`)** | **30** | Kiểm tra `^#{1,3}\s+` bằng Unicode emoji regex (`emoji_count_in_headers == 0`), phát hiện bảng Markdown (`\|.+\|[\r\n]+\|[-:\s\|]+\|`) hoặc thẻ `<table>`, kiểm tra rating stars (`★`), kiểm tra sự hiện diện của các Standard Section Headers (`PROFESSIONAL SUMMARY`, `TECHNICAL SKILLS`, `WORK EXPERIENCE` / `KEY PROJECTS`, `EDUCATION`) và chuẩn format dòng kinh nghiệm `### ... \| ... \| ...` (nếu có kinh nghiệm). Bất kỳ lỗi emoji/table nào sẽ set `format_safety_passed = False` và trừ điểm tương ứng. |
| **2. Verified Keyword Coverage (`keyword_coverage_score`)** | **40** | • Nếu có `target_job`: tính tỷ lệ số từ khóa JD thuộc tập **Class 1 (`matched_skills`) + Class 2 (`transferable_skills`)** xuất hiện trong `final_markdown` chia cho tổng từ khóa JD *(hoặc tỷ lệ từ khóa hợp lệ được lồng ghép đủ ở cả `TECHNICAL SKILLS` và `EXPERIENCE/PROJECTS` — trả kèm `keyword_coverage_pct`)*.<br>• Nếu không có `target_job` (`/cv` thuần Profile): đánh giá mức độ bao phủ `owned_skills` trong CV (đủ phân nhóm & nhắc trong mô tả). |
| **3. STAR / Action Verbs (`star_action_score`)** | **20** | Tính tỷ lệ bullet points trong `WORK EXPERIENCE` & `KEY PROJECTS` bắt đầu bằng Action Verb hợp lệ (từ điển Action Verbs tiếng Việt + tiếng Anh) và có ngữ cảnh kỹ thuật / tác động (hoặc placeholder `[X]%`/`[N]+`). Nếu Profile rỗng hoàn toàn chưa có bullet kinh nghiệm/dự án, chấm phần nền hợp lý và ghi rõ gợi ý bổ sung. |
| **4. Zero-Hallucination (`zero_hallucination_score`)** | **10** | Quét toàn bộ kỹ năng trong `TECHNICAL SKILLS` (và toàn văn CV) qua `TaxonomyService` + `EXTENDED_TECH_KEYWORDS`. Kiểm tra `extracted_cv_skills ⊆ allowed_owned_skills` (tập hợp kỹ năng từ `CandidateProfile ∪ natural_language_input` hoặc Umbrella parent tương ứng). Nếu phát hiện kỹ năng thuộc `jd_only_skills` lọt vào CV $\rightarrow$ `zero_hallucination_passed = False`, `zero_hallucination_score = 0` và ghi lỗi vào `violations`. |

---

## 5. Cải tiến Chữ ký, Edge Cases còn sót của `IMP-14` & Đồng bộ Frontend

### 5.1. Backend API & Service Signatures
1. **`AnalysisService.generate_cv_draft(...)` ([analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py)):**
   ```python
   @classmethod
   def generate_cv_draft(
       cls,
       db: Session,
       user_id: uuid.UUID,
       target_job_id: Optional[uuid.UUID] = None,
       natural_language_input: Optional[str] = None,
       language: str = "vi",
       llm_provider: Any = None,
   ) -> CVDraftResponse:
   ```
   - Khi `target_job_id is not None`: truy vấn `Job`; nếu `job is None` $\rightarrow$ raise `NotFoundError("Không tìm thấy công việc mục tiêu.")` (thống nhất với `analyze_match` và `analyze_skill_gap`).
   - Khi cả `CandidateProfile` trống lẫn `natural_language_input` trống: không lỗi, không bịa kinh nghiệm/học vấn/dự án giả; trả về bản thảo khung chuẩn ATS (ghi rõ ghi chú bổ sung thông tin) với `zero_hallucination_passed = True`.
   - Hỗ trợ `llm_provider` injection giống `IMP-14B` để test mock `with_structured_output(StructuredCVDraft)` và test fallback khi LLM văng ngoại lệ.
2. **Router [backend/app/api/v1/analysis.py](file:///d:/JobAgent/backend/app/api/v1/analysis.py):**
   - Đồng nhất với `IMP-47`: thay `HTTPException(401)` ở 4 endpoints (`/match`, `/skill-gap`, `/compare`, `/generate-cv`) bằng `UnauthorizedError` (`AppError`) hoặc `Depends(get_current_user)` để handler trung tâm xử lý đồng bộ (giữ nguyên status code `401` & payload JSON tương thích test cũ).

### 5.2. Frontend UI Updates (`CVsView.tsx`, `ArtifactCards.tsx`, `api.ts`)
1. **[frontend/src/types/api.ts](file:///d:/JobAgent/frontend/src/types/api.ts):**
   - Bổ sung interface `ATSComplianceBreakdown`, `ATSComplianceReport` và 4 trường mới tùy chọn vào `CVDraftResponse`.
2. **[frontend/src/components/cv/CVsView.tsx](file:///d:/JobAgent/frontend/src/components/cv/CVsView.tsx):**
   - Thay logic kiểm tra tạm `hasEmojiInDraft` trên tile KPI bằng dữ liệu thật từ `cvDraft.ats_compliance_report`:
     - Hiển thị **Điểm chuẩn ATS (`overall_ats_score / 100`)**, **Độ phủ từ khóa (`keyword_coverage_pct%`)**, và trạng thái **An toàn máy quét & Trung thực** (`format_safety_passed && zero_hallucination_passed` $\rightarrow$ *"Đạt chuẩn máy quét ATS"* / hiển thị `violations` nếu có).
   - Hiển thị thanh/bảng chi tiết 4 thành phần điểm (`30 / 40 / 20 / 10`) gọn theo phong cách Modern SaaS (tối giản Trắng/Đen/Xám + `#2E51A2`, không AI-slop gradient/emoji).
   - Nếu `missing_keywords_warnings.length > 0`: hiển thị hộp thông báo phân biệt rõ *"Từ khóa JD yêu cầu nhưng chưa có trong hồ sơ (không tự đưa vào CV để giữ trung thực)"* dưới dạng pill tag để người dùng biết cần cập nhật Profile nếu đã có kinh nghiệm.
3. **[frontend/src/components/assistant/ArtifactCards.tsx](file:///d:/JobAgent/frontend/src/components/assistant/ArtifactCards.tsx) (`CVDraftMiniCard`):**
   - Hiển thị badge điểm ATS (`ATS {score}/100`) ngay đầu card thay cho badge tĩnh, và nếu có `missing_keywords_warnings` thì hiện dòng cảnh báo gọn bên dưới phần xem trước Markdown.

---

## 6. Kế hoạch Triển khai Từng bước (Implementation Steps)

| Bước | Hạng mục thực hiện | File mã nguồn | Kết quả mong đợi |
| :---: | :--- | :--- | :--- |
| **1** | Thêm `ATSComplianceBreakdown`, `ATSComplianceReport`, `StructuredCVExperienceRewrite`, `StructuredCVProjectRewrite`, `StructuredCVDraft` và mở rộng `CVDraftResponse` | [backend/app/schemas/analysis.py](file:///d:/JobAgent/backend/app/schemas/analysis.py) | Schema đầy đủ, tương thích ngược 100% |
| **2** | Xây dựng module `ATSCVEngine` + `ATSComplianceValidator` (`extract_verified_nl_skills`, 3-class keyword split, 4-group skills, deterministic ATS renderer, Tầng 2 structured rewriter + Post-Validation Guard, hàm chấm điểm `30/40/20/10`) | `backend/app/services/ats_cv_engine.py` | Tầng 1 & Validator chạy thuần Python < 5ms, 0 emoji, 0 table, 0 bịa đặt |
| **3** | Kết nối `AnalysisService.generate_cv_draft(..., llm_provider=None)` làm facade gọi `ATSCVEngine`, sửa `NotFoundError` khi `target_job_id` không tồn tại, và chuẩn hóa `UnauthorizedError` ở `analysis.py` | [backend/app/services/analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py), [backend/app/api/v1/analysis.py](file:///d:/JobAgent/backend/app/api/v1/analysis.py) | Cả REST API và `generate_cv_draft_tool` trả đầy đủ `CVDraftResponse` mới |
| **4** | Cập nhật TypeScript types và UI hiển thị `ats_compliance_report` + `missing_keywords_warnings` theo chuẩn Modern SaaS | [frontend/src/types/api.ts](file:///d:/JobAgent/frontend/src/types/api.ts), [CVsView.tsx](file:///d:/JobAgent/frontend/src/components/cv/CVsView.tsx), [ArtifactCards.tsx](file:///d:/JobAgent/frontend/src/components/assistant/ArtifactCards.tsx) | `npm run build` pass, giao diện minh bạch điểm ATS và từ khóa thiếu |
| **5** | Bổ sung bộ test `IMP-14C` vào `test_analysis.py` và chạy toàn bộ test Backend + build Frontend + cập nhật trạng thái `IMP-14` & `IMP-14C` lên `DONE` | [backend/tests/test_analysis.py](file:///d:/JobAgent/backend/tests/test_analysis.py) | 100% tests Backend PASS, Frontend build PASS, sẵn sàng cho Eval Snapshot 2 (`IMP-33D`) |

---

## 7. Kế hoạch Kiểm thử & Tiêu chí Nghiệm thu (Test Plan & Acceptance Criteria)

### 7.1. Các test cases cần bổ sung vào `backend/tests/test_analysis.py`
1. **`test_imp14c_ats_parser_safe_formatting_no_emoji_no_table`:**
   - Sinh CV bằng cả tiếng Việt (`language="vi"`) và tiếng Anh (`language="en"`).
   - Kiểm tra `0` emoji ở mọi header (`^#{1,3}\s+`) và phần contact, không chứa Markdown table hay thanh `%`, các dòng kinh nghiệm đúng chuẩn `### Title | Company | Start – End`, `format_safety_passed == True`.
2. **`test_imp14c_zero_fabrication_three_tier_keywords_and_nl_negation`:**
   - Profile có `PostgreSQL`, `FastAPI`. JD đòi `PostgreSQL`, `MySQL`, `Kafka`, `Rust`. User truyền `natural_language_input="Có kinh nghiệm với Redis nhưng chưa biết Kafka"`.
   - Xác nhận: `PostgreSQL` & `Redis` xuất hiện trong `TECHNICAL SKILLS` (được phân nhóm chuẩn), `MySQL` được ghi nhận ở `transferable_skills` (`PostgreSQL (Relational Database / SQL)`), còn `Kafka` & `Rust` **không** có trong `TECHNICAL SKILLS` và nằm trong `missing_keywords_warnings`.
3. **`test_imp14c_llm_structured_output_guard_strips_hallucinations`:**
   - Inject `llm_provider` fake trả `StructuredCVDraft` cố tình nhồi `Rust`/`Kafka` vào bullet và tự bịa `tăng 78%` (khi mô tả gốc không có số liệu) hoặc sai `anchor_index`.
   - Xác nhận Post-Validation Guard chặn/lọc sạch phần bịa đặt, bảo toàn `zero_hallucination_passed == True`, và `analysis_tier == "hybrid_llm"`.
4. **`test_imp14c_llm_failure_fallback_and_missing_target_job`:**
   - Khi `llm_provider` văng ngoại lệ $\rightarrow$ fallback sang Tầng 1 (`analysis_tier == "hybrid_deterministic"`), điểm ATS & `format_safety_passed == True` vẫn hợp lệ.
   - Khi `target_job_id` là UUID không tồn tại $\rightarrow$ trả HTTP `404` (`NotFoundError`).
5. **`test_imp14c_ats_validator_detects_violations_accurately`:**
   - Gọi trực tiếp `validate_ats_compliance` với một chuỗi Markdown chứa emoji header (`## 🎯 SUMMARY`), bảng Markdown, và kỹ năng JD chưa sở hữu $\rightarrow$ xác nhận `format_safety_passed == False`, `zero_hallucination_passed == False`, điểm trừ tương ứng và `violations` nêu rõ từng lỗi.

### 7.2. Tiêu chí Nghiệm thu (Acceptance Criteria)
- **AC-1 (Parser-Safe 100%):** Bản thảo CV ở cả 2 chế độ (`hybrid_deterministic` và `hybrid_llm`) và 2 ngôn ngữ (`vi`/`en`) có `0` emoji ở headers, `0` bảng biểu đa cột, `format_safety_passed == True`.
- **AC-2 (Zero-Fabrication 100%):** Không một kỹ năng nào thuộc `jd_only_skills` (ngoài Profile & NL khẳng định) lọt vào bản thảo CV; mọi kinh nghiệm/dự án đều neo vào bản ghi thật; `zero_hallucination_passed == True`.
- **AC-3 (3-Tier Keyword Transparency):** Từ khóa thiếu của JD được tách minh bạch sang `missing_keywords_warnings`; kỹ năng anh em cùng nhóm Open Taxonomy được gắn nhãn `transferable_skills`.
- **AC-4 (Frontend & Regression Gates):** `CVsView.tsx` & `CVDraftMiniCard` hiển thị đúng `ats_compliance_report` & `missing_keywords_warnings`; `backend\venv\Scripts\python.exe -m pytest backend/tests/ -v` PASS 100% và `cd frontend; npm run build` thành công không lỗi TypeScript.
