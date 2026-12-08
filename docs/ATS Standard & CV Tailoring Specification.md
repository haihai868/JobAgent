# Đặc Tả Tiêu Chuẩn ATS & Kiến Trúc Phân Tích Năng Lực Thông Minh (ATS Standard & Hybrid Career Intelligence Specification)
## AI Job Search & Career Assistant (JobAgent)

- **Tài liệu:** `docs/ATS Standard & CV Tailoring Specification.md`
- **Phiên bản:** 1.0
- **Cập nhật lần cuối:** 2026-11-16
- **Hạng mục liên kết:** `IMP-14`, `IMP-14B`, `IMP-14C`, `IMP-15`, `IMP-15B` trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
- **Use Cases liên kết:** `AG-12` (Match Score), `AG-13` (Skill Gap), `AG-14` (Job Comparison), `AG-17` (ATS CV Draft Generation), `AG-18` (Contextual Slash Commands & Job Reference)

---

## 1. Tại Sao Cần Kiến Trúc Chuyên Biệt Thay Vì Chatbot LLM Thông Thường?

Khi người dùng copy-paste CV và Job Description (JD) vào một Chatbot LLM thông thường (như ChatGPT, Claude Web), họ thường gặp **4 vấn đề nghiêm trọng**:

| Vấn đề cốt lõi | Chatbot LLM Thông Thường (ChatGPT / Claude Web) | Kiến trúc Chuyên biệt của `JobAgent` (Hybrid Engine) |
| :--- | :--- | :--- |
| **1. Tính nhất quán của điểm số (Scoring Determinism)** | **Nhảy số cảm tính:** Cùng 1 CV và 1 JD, hỏi lần 1 ra 70%, hỏi lần 2 ra 85% vì LLM không có công thức toán học cố định. | **100% Nhất quán (Reproducible):** Điểm số được tính bởi **Deterministic Taxonomy Engine** (dựa trên Open Taxonomy & Hierarchical Matching), kết hợp LLM chỉ để giải thích ngữ nghĩa. |
| **2. Hiện tượng bịa đặt kỹ năng (Skill Hallucination / Keyword Stuffing)** | **Tự ý nhồi kỹ năng giả:** Khi bảo *"viết lại CV cho khớp JD"*, LLM tự động nhét thêm các công nghệ trong JD mà ứng viên chưa từng làm vào CV, khiến ứng viên trượt ngay khi phỏng vấn kỹ thuật. | **Zero-Fabrication (Chống bịa đặt tuyệt đối):** Đối chiếu chặt chẽ với `CandidateProfile`. Chỉ đưa vào CV kỹ năng ứng viên **thực sự có**, viết lại kinh nghiệm thật theo ngôn ngữ của JD, và tách kỹ năng thiếu ra danh sách cảnh báo riêng. |
| **3. Tuân thủ chuẩn máy quét ATS (True ATS Compliance)** | **Vi phạm quy tắc Parser:** Hay chèn các icon/emoji trang trí (`🎯`, `🛠️`, `🚀`), dùng tiêu đề mục sáng tạo hoặc bố cục nhiều cột làm gãy trình phân tích cú pháp của Workday, Greenhouse, Lever, Taleo. | **Parser-Safe 100% & Có Bộ Kiểm Định (`ATSValidator`):** Tuân thủ nghiêm ngặt tiêu đề mục chuẩn, không dùng emoji ở Header, cấu trúc 1 cột tuyến tính, kèm **Bảng điểm Kiểm định ATS (`ats_compliance_report`)**. |
| **4. Phân tích Lỗ hổng Kỹ năng (Skill Gap Actionability)** | **Lời khuyên sáo rỗng:** Chỉ liệt kê *"Bạn thiếu Kubernetes, Kafka. Hãy đi học khóa học Kubernetes cơ bản"*. | **Lộ trình Bắc cầu Cá nhân hóa (Bridge Learning Path):** Dựa trên kỹ năng và dự án ứng viên *đã có* để thiết kế lộ trình nối tiếp (vd: *"Tận dụng dự án FastAPI + Docker hiện có của bạn để thực hành viết Helm Chart triển khai lên Kubernetes"*). |

---

## 2. Bộ Quy Chuẩn Kỹ Thuật CV Chuẩn ATS (True ATS Standard Specification)

Các hệ thống quản lý tuyển dụng phổ biến toàn cầu và tại Việt Nam (**Workday, Greenhouse, Lever, iCIMS, Taleo, Base E-Hiring**) xử lý hồ sơ qua 3 bước: **(1) Text Stripping & Section Segmentation $\rightarrow$ (2) Entity & Keyword Extraction (Named Entity Recognition) $\rightarrow$ (3) Semantic & Rule-based Ranking**.

Để một bản thảo CV đạt chuẩn ATS 100%, hệ thống `JobAgent` áp dụng **6 Quy Tắc Bắt Buộc**:

### Quy tắc 1: Nghiêm cấm Emoji, Icon đồ họa và Ký tự đặc biệt trong Section Headers
* **Lý do kỹ thuật:** Các bộ phân tích cú pháp ATS (như Sovren, Textkernel, DaXtra) sử dụng biểu thức chính quy (Regex) và từ điển dòng tiêu đề để tách CV thành các phân vùng (`Experience`, `Education`, `Skills`). Khi tiêu đề chứa emoji như `## 🛠️ KỸ NĂNG CHUYÊN MÔN`, mã Unicode của emoji có thể làm trình parser không nhận diện được điểm bắt đầu của mục đó, dẫn đến toàn bộ kỹ năng bên dưới bị bỏ qua hoặc bị gộp nhầm vào mục trước.
* **Quy định trong `JobAgent`:**
  * **CẤM:** `## 🎯 TÓM TẮT`, `## 🛠️ KỸ NĂNG`, `## 💼 KINH NGHIỆM`, `## 🚀 DỰ ÁN`, `## 🎓 HỌC VẤN`.
  * **CHUẨN BẮT BUỘC (Tiếng Anh):**
    * `## PROFESSIONAL SUMMARY`
    * `## TECHNICAL SKILLS`
    * `## WORK EXPERIENCE`
    * `## KEY PROJECTS`
    * `## EDUCATION`
    * `## CERTIFICATIONS`
    * `## LANGUAGES`
  * **CHUẨN BẮT BUỘC (Tiếng Việt / Song ngữ chuẩn ATS):**
    * `## TÓM TẮT CHUYÊN MÔN (PROFESSIONAL SUMMARY)`
    * `## KỸ NĂNG CHUYÊN MÔN (TECHNICAL SKILLS)`
    * `## KINH NGHIỆM LÀM VIỆC (WORK EXPERIENCE)`
    * `## DỰ ÁN NỔI BẬT (KEY PROJECTS)`
    * `## HỌC VẤN (EDUCATION)`
    * `## CHỨNG CHỈ (CERTIFICATIONS)`
    * `## NGOẠI NGỮ (LANGUAGES)`

### Quy tắc 2: Cấu trúc Tuyến tính Đơn cột (Single-Column Linear Structure) & Định dạng Ngày tháng Chuẩn
* Không sử dụng bảng biểu (`<table>` hoặc Markdown table nhiều cột) để trình bày kinh nghiệm làm việc hoặc kỹ năng.
* Không dùng thang điểm tự đánh giá cảm tính (như `Python: 85%`, `★★★★☆`) vì ATS không hiểu các ký hiệu này.
* **Chuẩn hóa định dạng dòng tiêu đề Kinh nghiệm:**
  ```markdown
  ### [Chức danh / Job Title] | [Tên Công ty / Company Name] | [MM/YYYY – MM/YYYY hoặc Hiện tại/Present]
  ```
  Giúp bộ trích xuất thực thể của ATS tính toán chính xác tổng số năm kinh nghiệm (`Total Years of Experience`).

### Quy tắc 3: Nguyên tắc Zero-Fabrication (Chống Bịa Đặt & Nhồi Từ Khóa Gian Lận)
> [!CAUTION]
> Hệ thống **tuyệt đối không được tự động nối mảng `job.required_skills` vào danh sách kỹ năng trong CV của ứng viên** nếu ứng viên chưa có kỹ năng đó trong `CandidateProfile` hoặc trong mô tả bổ sung (`natural_language_input`).

Khi đối chiếu hồ sơ ứng viên với một JD mục tiêu, các từ khóa của JD được phân thành **3 phân lớp xử lý**:
1. **Lớp 1 — Verified Matched Keywords (Kỹ năng ứng viên ĐÃ CÓ $\cap$ JD):**
   * Đưa lên đầu mục `TECHNICAL SKILLS`.
   * Ghi đồng thời cả tên từ khóa chính xác như trong JD (Exact Match) và tên chuẩn hóa (ví dụ: `Kubernetes (K8s)`, `PostgreSQL`, `RESTful API`) để vượt qua cả bộ lọc khớp từ khóa cứng lẫn bộ lọc ngữ nghĩa của ATS.
2. **Lớp 2 — Transferable / Adjacent Keywords (Kỹ năng cùng nhóm `category_id` trong Open Taxonomy):**
   * Ví dụ: JD yêu cầu `Relational Database / MySQL`, ứng viên có `PostgreSQL`.
   * Ghi rõ trong CV: `PostgreSQL (Relational Database / SQL)` để hệ thống ATS và HR nhận diện ngay sự tương đương.
3. **Lớp 3 — Unverified Missing Keywords (Kỹ năng JD yêu cầu nhưng ứng viên CHƯA CÓ):**
   * **Không đưa vào nội dung CV.**
   * Trả về trong trường `missing_keywords_warnings` của `CVDraftResponse` để hiển thị hộp gợi ý trên giao diện: *"Lưu ý: JD yêu cầu thêm [Kafka, AWS]. Các kỹ năng này chưa có trong hồ sơ của bạn nên chưa được đưa vào CV để đảm bảo tính trung thực. Nếu bạn đã có kinh nghiệm với chúng, hãy cập nhật vào Profile."*

### Quy tắc 4: Viết lại Kinh nghiệm & Dự án theo Công thức Google XYZ / STAR
* Mỗi gạch đầu dòng (bullet point) trong mục `WORK EXPERIENCE` và `KEY PROJECTS` phải bắt đầu bằng **Động từ hành động mạnh (Strong Action Verb)** và tuân theo cấu trúc:
  $$\text{[Action Verb]} + \text{[Bài toán / Hệ thống kỹ thuật (Context)]} + \text{[Công nghệ sử dụng (Keywords)]} + \text{[Kết quả / Tác động định lượng (Impact)]}$$
* **Quy tắc trung thực về số liệu:** Nếu trong `CandidateProfile` của ứng viên chưa có con số đo lường cụ thể, LLM không được tự bịa ra con số giả (như *"tăng 47% doanh thu"*), mà phải sử dụng **Placeholder có đánh dấu rõ ràng** (ví dụ: `giúp tối ưu hóa khoảng [X]% thời gian phản hồi API` hoặc `phục vụ [N]+ người dùng`) để nhắc ứng viên điền con số thực tế của mình trước khi xuất file.

### Quy tắc 5: Phân nhóm Kỹ năng Có Cấu trúc (Categorized Skill Grouping)
Thay vì liệt kê một danh sách phẳng 20 kỹ năng nối tiếp nhau, mục `TECHNICAL SKILLS` phải được nhóm thành 3–4 dòng rõ ràng:
* **Ngôn ngữ lập trình (Programming Languages):** ...
* **Frameworks & Thư viện (Frameworks & Libraries):** ...
* **Cơ sở dữ liệu & Hạ tầng (Databases, Cloud & DevOps):** ...
* **Phương pháp & Kỹ năng chuyên môn (Methodologies & Practices):** ...

### Quy tắc 6: Bộ Kiểm Định Chuẩn ATS Tự Động (`ATSComplianceValidator`)
Mọi bản thảo CV trước khi trả về từ `AnalysisService.generate_cv_draft()` đều phải đi qua hàm kiểm định `validate_ats_compliance(markdown_content, profile, target_job)` để tạo báo cáo `ats_compliance_report`:
* `overall_ats_score` (0–100 điểm):
  * **Cấu trúc & Định dạng chuẩn (30 điểm):** Có đầy đủ các Standard Section Headers, 0 emoji trong tiêu đề, không dùng bảng đa cột.
  * **Độ phủ Từ khóa Hợp lệ — Verified Keyword Coverage (40 điểm):** Tỷ lệ từ khóa của JD được lồng ghép hợp lệ vào cả mục `Skills` và mục `Experience/Projects`.
  * **Chất lượng Mô tả STAR / Action Verbs (20 điểm):** Tỷ lệ bullet points bắt đầu bằng động từ hành động và gắn kèm công nghệ cụ thể.
  * **Tính toàn vẹn Không bịa đặt — Zero Hallucination (10 điểm):** Đảm bảo 100% kỹ năng liệt kê trong CV đều có nguồn gốc từ `CandidateProfile` hoặc `natural_language_input`.

---

## 3. Kiến Trúc Hybrid 2 Tầng Cho `Match`, `Skill Gap` & `Compare` (`IMP-14B`)

Hiện tại trong `backend/app/services/analysis_service.py`, các hàm `analyze_match`, `analyze_skill_gap`, và `compare_multiple_jobs` mới chỉ thực hiện ở **Tầng 1 (ghép chuỗi tĩnh)**. Kiến trúc nâng cấp kết hợp **Tầng 1 (Toán học tất định)** + **Tầng 2 (Suy luận ngữ nghĩa LLM có cấu trúc)**:

```mermaid
flowchart LR
    subgraph INPUT ["Dữ liệu Đầu vào"]
        P["CandidateProfile\n(Skills, Experiences, Projects)"]
        J["Target Job (JD)\n(Required/Preferred Skills, Description)"]
        TAX["Open Taxonomy Cache\n(Canonical & Category Hierarchy)"]
    end

    subgraph TIER1 ["TẦNG 1: DETERMINISTIC TAXONOMY ENGINE (< 5ms)"]
        M1["1. Exact & Hierarchical Skill Match\n(Exact=1.0, Category=0.95)"]
        M2["2. Weighted Score Calculation\n(55% Req + 20% Pref + 15% Role + 10% Exp)"]
        M3["3. Evidence Extractor\n(Trích xuất câu mô tả dự án chứa kỹ năng)"]
    end

    subgraph TIER2 ["TẦNG 2: GROUNDED LLM SEMANTIC ENGINE (Structured Output)"]
        L1["Match: Đối chiếu sâu Dự án thực tế vs Bài toán của JD"]
        L2["Gap: Thiết kế Bridge Learning Path (Học kỹ năng mới từ kỹ năng đã biết)"]
        L3["Compare: Phân tích Ma trận Đánh đổi (Career Trade-off)"]
    end

    INPUT --> TIER1
    TIER1 -->|"Điểm số cố định + Evidence Map"| TIER2
    TIER2 --> OUT["Rich Interactive UI Cards\n(FitAnalysisCard, SkillGapCard, JobComparisonCard)"]
```

### 3.1. Cải tiến `analyze_match` (`AG-12`)
* **Điểm số (`score`):** Giữ nguyên công thức tính toán tất định ở Tầng 1 (nâng cấp thêm Hierarchical Taxonomy Matching) để đảm bảo tính ổn định tuyệt đối.
* **Phân tích Chiều sâu bằng LLM (`StructuredMatchInsight`):**
  * **Project-to-JD Evidence Mapping:** LLM đọc danh sách `profile.projects` / `profile.experiences` và `job.description` để chỉ rõ: *"Dự án [Tên dự án] của bạn sử dụng [Công nghệ A, B] là minh chứng trực tiếp cho yêu cầu [Yêu cầu X] trong JD của công ty"*.
  * **Interview Talking Points:** Gợi ý 2–3 điểm mạnh đắt giá nhất mà ứng viên nên nhấn mạnh khi phỏng vấn ở công ty này.

### 3.2. Cải tiến `analyze_skill_gap` (`AG-13`)
* **Quét sâu kỹ năng ẩn trong JD (`Deep JD Skill Extraction`):** Không chỉ dùng mảng ` core_tech_keywords` cố định 8 từ như hiện tại, mà kết hợp quét toàn bộ từ điển **Open Taxonomy Cache** trên văn bản `job.description` để phát hiện mọi công nghệ được nhắc tới trong JD.
* **Lộ trình Bắc cầu Cá nhân hóa (`Bridge Learning Path` bằng LLM):**
  * Với mỗi kỹ năng thiếu (`missing_skill`), truyền vào cho LLM cả **danh sách kỹ năng ứng viên ĐÃ CÓ (`matched_skills`)** và **dự án hiện tại của ứng viên**.
  * LLM sinh ra:
    1. `bridge_strategy`: Cách học nhanh kỹ năng mới dựa trên kiến thức nền đã có (vd: đã biết `React` $\rightarrow$ học `Next.js App Router & SSR`; đã biết `PostgreSQL` $\rightarrow$ học `Redis Caching layer`).
    2. `capstone_project_idea`: Đề xuất 1 tính năng nhỏ cụ thể để nâng cấp ngay vào dự án hiện có trong CV của ứng viên nhằm lấp đầy lỗ hổng kỹ năng đó.

### 3.3. Cải tiến `compare_multiple_jobs` (`AG-14`)
* Ngoài việc xếp hạng theo `score`, LLM phân tích **3 chiều chiến lược** giữa các công việc:
  1. **Cơ hội trúng tuyển ngắn hạn cao nhất (Best Immediate Fit):** Công việc nào ít rào cản kỹ năng bắt buộc nhất.
  2. **Đòn bẩy phát triển dài hạn tốt nhất (Best Career Growth):** Công việc nào giúp ứng viên tiếp cận nhiều công nghệ xu hướng (`is_hot_tech = true`) nhất.
  3. **Khuyến nghị phân bổ nỗ lực ứng tuyển:** Nên nộp CV hiện tại cho job nào ngay, và cần dành 1–2 tuần ôn tập thêm cho job nào.

---

## 4. Thiết Kế Hệ Thống Tham Chiếu Công Việc Thông Minh & Lệnh Tắt (`IMP-15B`)

### 4.1. Bài toán thực tế của Người dùng
Trước đây, nếu người dùng phải gõ `/gap 1`, `/match 2`, `/cv 1`:
1. **Về mặt UX:** Người dùng không thể nhớ số `1`, `2` ứng với công việc nào nếu danh sách tìm kiếm đã trôi lên trên, hoặc khi họ đang xem một công việc ở cột bên trái và mở khung chat ở bên phải.
2. **Về mặt Kỹ thuật (Lỗi hiện tại trong `agent.py`):** Các nhánh xử lý `/match`, `/gap`, `/cv`, `/compare` trong `backend/app/api/v1/agent.py` (dòng 152–220) hiện đang gọi `db.query(Job).limit(5).all()` (lấy 5 bản ghi đầu tiên trong bảng `jobs`), dẫn đến việc người dùng vừa tìm kiếm việc làm ở Đà Nẵng nhưng khi gõ `/gap 1` lại bị phân tích nhầm sang công việc đầu tiên trong cơ sở dữ liệu!

### 4.2. Giải pháp Toàn diện 3 Lớp (3-Layer Smart Job Reference Architecture)

```mermaid
flowchart TD
    U["Người dùng nhập lệnh tắt hoặc câu hỏi\n(vd: '/gap', '/gap smarttech', '/match #2', hoặc bấm nút trên Card)"] --> L1

    subgraph L1 ["LỚP 1: BACKEND MULTI-MODE JOB RESOLVER (resolve_job_reference)"]
        direction TB
        C1{"1. Có truyền trực tiếp job_id\nhoặc active_job_id đang mở?"}
        C1 -- "Có (vd: gõ '/gap' khi đang mở Job Detail)" --> R1["Chọn ngay active_job_id"]
        C1 -- "Không" --> C2{"2. Tham số là số thứ tự\n('1', '#1', 'đầu tiên', 'số 2')?"}
        C2 -- "Có" --> R2["Tra cứu từ search_ctx['result_job_ids']\ncủa phiên chat (thread_id) hiện tại"]
        C2 -- "Không" --> C3{"3. Tham số là tên Công ty / Vị trí\n(vd: '/gap smarttech', '/match momo python')?"}
        C3 -- "Có" --> R3["Tìm khớp mờ (Fuzzy Match) theo thứ tự ưu tiên:\n(1) search_ctx -> (2) saved_jobs -> (3) bảng jobs"]
        C3 -- "Không (Gõ '/gap' trống & không mở job)" --> R4["Trả về job_picker_options\n(Gợi ý chọn nhanh từ lịch sử tìm kiếm & việc đã lưu)"]
    end

    R1 & R2 & R3 --> EXEC["Thực thi phân tích chính xác trên Job đã chọn\n& Hiển thị rõ Tiêu đề + Công ty trong câu trả lời"]
    R4 --> PICKER["UI hiển thị danh sách nút chọn Job 1 chạm"]
```

#### Lớp 1 — Bộ Phân Giải Đa Chế Độ tại Backend (`resolve_job_reference`)
Hàm dùng chung `resolve_job_reference(db, user_id, thread_id, ref_str, active_job_id)` xử lý thống nhất cho cả `/match`, `/gap`, `/cv`, `/compare`, `save_job`:
1. **Chế độ Ngữ cảnh Đang xem (`Active Job Context`):**
   * `ChatRequest` bổ sung trường tùy chọn `active_job_id: Optional[str] = None` (Frontend tự động đính kèm khi người dùng đang mở modal chi tiết 1 công việc hoặc vừa click chọn 1 thẻ công việc).
   * Khi đó, người dùng chỉ cần gõ ngắn gọn **`/gap`**, **`/match`**, **`/cv`** (không cần tham số!) hoặc hỏi *"công việc này có hợp với tôi không?"*, hệ thống lập tức phân tích đúng `active_job_id` đó.
2. **Chế độ Số thứ tự Phiên Chat (`#1`..`#5` từ `search_ctx`):**
   * Mọi kết quả tìm kiếm do Agent trả về đều được đánh số thứ tự rõ ràng **`[#1]`**, **`[#2]`**, **`[#3]`** kèm tên vị trí và tên công ty.
   * Khi người dùng gõ `/gap 1` hoặc `/gap #1`, hệ thống đọc `state_snapshot.values["search_ctx"]["result_job_ids"][0]` của đúng `thread_id` hiện tại.
3. **Chế độ Tìm theo Tên Công ty / Tiêu đề Việc làm (`Fuzzy Text Reference`):**
   * Người dùng có thể gõ tự nhiên: **`/gap smarttech`**, **`/match fintech đà nẵng`**, **`/cv ml intern`**, hoặc **`/compare smarttech, fpt`**.
   * Bộ resolver tìm kiếm ưu tiên trong: (1) Các job vừa tìm thấy trong `search_ctx` $\rightarrow$ (2) Các job người dùng đã lưu trong `saved_jobs` $\rightarrow$ (3) Toàn bộ bảng `jobs`.
4. **Chế độ Hỏi lại Trực quan (`Interactive Job Picker Fallback`):**
   * Nếu người dùng gõ `/gap` hoặc `/match` khi chưa mở job nào và cũng chưa tìm kiếm trong phiên chat, thay vì lấy bừa 1 job trong DB, hệ thống trả về trường `job_picker_options: List[CompactJobItem]` (lấy từ `saved_jobs` hoặc top jobs phù hợp với Profile) kèm thông điệp: *"Bạn muốn phân tích công việc nào? Hãy chọn nhanh một vị trí bên dưới hoặc gõ `/gap <tên công ty>`:"*.

#### Lớp 2 — Gợi Ý Tự Động Trên Khung Chat (Slash Command & `@job` Autocomplete Popover)
Trên giao diện `AIAssistantDrawer`:
* Ngay khi người dùng gõ `/match `, `/gap `, `/cv `, `/compare ` hoặc gõ ký tự `@`, một **Popover Gợi ý Công việc** bật lên ngay phía trên ô nhập liệu, hiển thị:
  * 📌 **Đang xem trên màn hình:** `Junior Python/FastAPI Developer — SmartTech Vietnam`
  * 🔍 **Kết quả tìm kiếm gần đây:**
    * `#1 Junior Python/FastAPI Developer — SmartTech Vietnam (Hanoi)`
    * `#2 Frontend React / TypeScript Engineer — Creative Digital Studio (Remote)`
  * ⭐ **Việc làm đã lưu của bạn:**
    * `[Đã lưu] Machine Learning Engineer Intern — AI Labs Vietnam`
* Khi người dùng click chọn 1 dòng (hoặc nhấn `Enter`), ô chat hiển thị một chip trực quan (ví dụ: `/gap [SmartTech - Junior Python]`) và gửi kèm `target_job_id` chính xác tuyệt đối xuống Backend!

#### Lớp 3 — Nút Hành Động 1 Chạm (One-Click Quick Action Pills)
* Ngay trên mỗi thẻ `JobCard` (ở cả màn hình Tìm kiếm, màn hình Việc đã lưu và danh sách việc làm trong khung Chat) cùng `JobDetailModal`, tích hợp thanh nút bấm nhanh:
  * **`[Đánh giá Match]`**
  * **`[Phân tích Skill Gap]`**
  * **`[Tạo CV chuẩn ATS]`**
* Người dùng chỉ cần 1 cú click chuột để mở ngay kết quả phân tích trong Drawer mà không cần gõ bất kỳ câu lệnh nào.
