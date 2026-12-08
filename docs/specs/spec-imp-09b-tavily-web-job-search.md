# Đặc tả kỹ thuật: Tìm kiếm việc làm trên Web qua Tavily & đường ống bóc tách JD Hybrid (`IMP-09B`)

- **Mã kế hoạch (Spec ID):** `SPEC-IMP-09B-TAVILY-WEB-JOB-SEARCH`
- **Hạng mục liên quan:** `IMP-09`, `IMP-09B`, `IMP-27` trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
- **Use Cases liên quan:** `AG-01` (Search Jobs From Criteria), `AG-01b` (Empty Search Fallback), `AG-02` (Profile-Based Search), `AG-18` (Slash Command `/websearch`)
- **Files mục tiêu:**
  - `backend/requirements.txt` (bổ sung `tavily-python`)
  - [backend/app/core/config.py](file:///d:/JobAgent/backend/app/core/config.py)
  - `backend/app/integrations/search/base.py` & `backend/app/integrations/search/tavily_job_provider.py` *(Mới)*
  - `backend/app/services/web_job_parser_service.py` *(Mới)*
  - [backend/app/schemas/job.py](file:///d:/JobAgent/backend/app/schemas/job.py)
  - [backend/app/services/job_service.py](file:///d:/JobAgent/backend/app/services/job_service.py)
  - [backend/agent/tools/search_job.py](file:///d:/JobAgent/backend/agent/tools/search_job.py)
  - [backend/agent/agents/job_search_agent.py](file:///d:/JobAgent/backend/agent/agents/job_search_agent.py)
  - [backend/agent/agents/supervisor.py](file:///d:/JobAgent/backend/agent/agents/supervisor.py)
  - [frontend/src/types/api.ts](file:///d:/JobAgent/frontend/src/types/api.ts) & [frontend/src/components/jobs/JobsView.tsx](file:///d:/JobAgent/frontend/src/components/jobs/JobsView.tsx)
  - `backend/tests/test_web_job_search.py` *(Mới)*
- **Trạng thái:** `DONE`

---

## 1. Hiện trạng & bài toán kỹ thuật cần giải quyết

### 1.1. Hiện trạng trong codebase (`IMP-09`)
Trong [job_service.py](file:///d:/JobAgent/backend/app/services/job_service.py#L178-L188) và [search_job.py](file:///d:/JobAgent/backend/agent/tools/search_job.py#L35-L88), hệ thống hiện mới chỉ tìm kiếm trong bảng `jobs` nội bộ (gồm 4 bản ghi mẫu được seed sẵn bởi `_seed_initial_jobs_if_empty()` và chú thích `PLACEHOLDER: FUTURE EXTENSION - CALL EXTERNAL JOB PROVIDER API`). Khi người dùng tìm các vị trí ngoài 4 job mẫu này (ví dụ *DevOps Engineer*, *Golang Backend tại TP.HCM*, *LLM Engineer*), hệ thống trả về 0 kết quả và chưa có cơ chế mở rộng ra Web trực tiếp.

### 1.2. Bốn vấn đề kỹ thuật cốt lõi khi tìm việc trên Web

1. **Nhiễu trang danh sách tổng hợp (Listing Page Pollution):**
   Khi tìm bằng công cụ tìm kiếm thông thường, kết quả trả về phần lớn là trang danh mục (vd: *"Tuyển dụng 200+ việc làm Python lương cao"*) hoặc bài blog chia sẻ kinh nghiệm thay vì **trang chi tiết của 1 tin tuyển dụng cụ thể (Single JD Page)**.
2. **Nhiễu kỹ năng từ mục "Việc làm tương tự" (Footer Skill Contamination):**
   Gần như mọi website tuyển dụng (ITViec, TopDev, TopCV, LinkedIn...) đều đặt 5–10 tin tuyển dụng gợi ý khác ở cuối trang. Nếu đưa toàn bộ văn bản thô của trang vào bộ quét kỹ năng hoặc LLM, kỹ năng của job khác sẽ bị trộn nhầm vào `required_skills` của JD chính.
3. **Độ trễ khi chuẩn hóa cấu trúc `Job`:**
   Dữ liệu web là văn bản phi cấu trúc, trong khi bảng [Job](file:///d:/JobAgent/backend/app/models/job.py#L11-L43) yêu cầu tách bạch `title`, `company`, `location`, `employment_type`, `is_remote`, `required_skills`, `preferred_skills`, `role_id`, `canonical_skills`. Nếu gọi LLM rời rạc cho 5 URL, độ trễ có thể lên tới 10–15 giây mỗi lượt tìm kiếm.
4. **Liên kết xuyên suốt với phân tích Match Score, Skill Gap & Lưu việc làm:**
   Toàn bộ các luồng [AnalysisService](file:///d:/JobAgent/backend/app/services/analysis_service.py), `SavedJob` và lệnh tắt `/match`, `/gap`, `/cv`, `/compare` yêu cầu một `job_id` (`UUID`) tồn tại trong DB nội bộ. Nếu job từ web chỉ trả về JSON tạm thời mà không lưu chuẩn hóa vào DB, người dùng không thể bấm *"Đánh giá độ phù hợp"* hay *"Lưu việc làm"* ngay trên kết quả tìm được.

---

## 2. Kiến trúc tổng thể & lựa chọn thư viện

### 2.1. Kiến trúc đường ống Tìm kiếm Web & Nhập liệu Hybrid

```mermaid
flowchart LR
    IN["Đầu vào thống nhất\n(query + target_role + skills + location\n+ experience_level + remote + Profile)"] --> QB["1. TavilyJobQueryBuilder\nGhép query + Domain & URL Filters"]
    QB --> TV["2. TavilyClient.search()\nsearch_depth='advanced'\ninclude_raw_content=True"]
    TV --> UF["3. Single-JD URL & Title Filter\nLoại bỏ trang danh sách / blog / category"]

    subgraph PARSE ["4. Hybrid Web JD Parser (3 Bước)"]
        S1["Bước 1: Content Sanitizer\nCắt vùng 'Việc làm tương tự' + giới hạn <= 4000 chars"]
        S2["Bước 2: Batch LLM Structured Extraction\n1 lời gọi duy nhất (BatchExtractedWebJobs + is_valid_jd)"]
        S3["Bước 3: Deterministic Fallback & Open Taxonomy\nRegex + TaxonomyService.scan_text_for_skills\n+ role_id & canonical_skills"]
        S1 --> S2
        S2 -- "Offline / Lỗi LLM" --> S3
        S2 -- "OK" --> S3
    end

    UF --> PARSE
    PARSE --> UPSERT["5. Idempotent Upsert vào bảng jobs\nexternal_id = 'web_' + sha256(canonical_url)[:16]\nCấp job.id (UUID) chuẩn"]
    UPSERT --> OUT["Trả về JobSearchResponse / CompactJobSearchResponse\nSẵn sàng chạy Match / Gap / Compare / Save / CV Draft"]
```

### 2.2. Thư viện & framework sử dụng

| Thành phần | Thư viện / Công cụ | Vai trò & lý do lựa chọn |
| :--- | :--- | :--- |
| **Web Search Engine (MVP)** | **`tavily-python >= 0.5.0`** | Tối ưu riêng cho AI Agent: trả về cả URL, `content` tóm tắt lẫn `raw_content` (Markdown/HTML text đã làm sạch cơ bản), hỗ trợ `include_domains`, `exclude_domains` và `TavilyClient.extract(urls)` khi cần đào sâu nội dung trang cụ thể. |
| **Giao diện trừu tượng (Adapter)** | **`BaseWebJobSearchProvider`** | Đóng gói `TavilyJobProvider` sau interface chuẩn hóa, giúp về sau dễ dàng cắm thêm nguồn có cấu trúc (`python-jobspy`, JSearch API) vào kiến trúc đa nguồn mà không phải sửa `JobService` hay UI. |
| **Fallback trích xuất HTML (Tùy chọn)** | **`httpx` (đã có) + `beautifulsoup4` / `trafilatura`** | Chỉ dùng làm lớp dự phòng nếu kết quả Tavily thiếu `raw_content` trên một số site cho phép HTTP GET công khai. Không dùng trình duyệt headless nặng (Playwright/Selenium) ở luồng search đồng bộ để giữ độ trễ thấp. |
| **Batch Extraction & Validation** | **LangChain `with_structured_output` + Pydantic v2** | Tận dụng Multi-Provider LLM sẵn có (`get_llm_model()`) để bóc tách đồng thời cả lô 3–5 JD trong **1 lần gọi LLM duy nhất**, kèm cơ chế fallback tất định khi `TESTING=1` hoặc không có API key LLM. |
| **Chuẩn hóa kỹ năng & vai trò** | **`TaxonomyService` (`IMP-27`)** | Tự động map `role_id` và `canonical_skills` cho mọi job lấy từ Web ngay khi Upsert, đảm bảo khớp chuẩn với `CandidateProfile` và tìm kiếm Single-SQL sau này. |

### 2.3. Biến môi trường cấu hình ([backend/app/core/config.py](file:///d:/JobAgent/backend/app/core/config.py))

```python
# Tavily Web Job Search Integration (IMP-09B)
TAVILY_API_KEY: str = ""
TAVILY_SEARCH_DEPTH: str = "advanced"
TAVILY_MAX_RESULTS: int = 8
WEB_JOB_CACHE_TTL_HOURS: int = 24
```

*Lưu ý tương thích `TESTING=1`:* Khi `TESTING=1` (trừ khi truyền `web_provider` mock trong unit test) hoặc `TAVILY_API_KEY` trống, `TavilyJobProvider.is_configured()` trả về `False` và hệ thống hoạt động an toàn ở chế độ offline/DB, tuyệt đối không làm gãy các luồng sẵn có.

---

## 3. Cơ chế nhận tham số, biên dịch truy vấn & lọc đúng trang JD

### 3.1. Hỗ trợ kết hợp cả trường có cấu trúc lẫn câu truy vấn tự do
`JobSearchRequest` trong [backend/app/schemas/job.py](file:///d:/JobAgent/backend/app/schemas/job.py#L7-L17) đã có sẵn `query`, `target_role`, `skills`, `location`, `experience_level`, `employment_type`, `remote`, `use_candidate_profile`. Hệ thống **giữ nguyên bộ tham số đầu vào thống nhất** cho cả tìm kiếm DB và tìm kiếm Web, đồng thời bổ sung trường điều phối chế độ:

```python
search_mode: Literal["db", "web", "hybrid"] = Field(
    default="db",
    description="Nguồn tìm kiếm: 'db' (kho nội bộ), 'web' (Tavily trực tiếp), 'hybrid' (DB trước, tự động mở rộng Web nếu kết quả ít)"
)
```

### 3.2. Bộ biên dịch truy vấn `TavilyJobQueryBuilder`
Thay vì đẩy nguyên văn chuỗi rời rạc lên công cụ tìm kiếm, `TavilyJobQueryBuilder.build(request, profile_context)` thực hiện:

1. **Hợp nhất ngữ cảnh hồ sơ (khi `use_candidate_profile=True`):**
   Nếu người dùng bật tự điền từ hồ sơ nhưng bỏ trống `target_role` hoặc `skills`, tự động lấy `profile.target_roles[0]` và tối đa 3 kỹ năng kỹ thuật ưu tiên nhất từ `profile.skills` (ưu tiên kỹ năng có tên chuẩn hóa rõ ràng để tránh làm query quá chật gây 0 kết quả).
2. **Biên dịch chuỗi tìm kiếm chuẩn tuyển dụng:**
   Ghép theo công thức gọn sắc nét (tránh nhồi quá 8–10 từ khóa làm Tavily mất trọng tâm):
   $$\text{Query} = \text{[tuyển dụng / job]} + \text{[target\_role hoặc query]} + \text{[top 3 skills]} + \text{[experience\_level]} + \text{[location]} + \text{["remote" nếu remote=True]}$$
   *Ví dụ:* Nhập `target_role="Backend Developer"`, `skills=["Python", "FastAPI", "Docker"]`, `location="Hà Nội"`, `experience_level="junior"` $\rightarrow$ Query biên dịch:
   `tuyển dụng Backend Developer Python FastAPI Docker junior Hà Nội`
3. **Khoanh vùng tên miền tuyển dụng uy tín (`include_domains`):**
   Ưu tiên các nền tảng đăng tin việc làm chuẩn có cấu trúc trang JD rõ ràng:
   ```python
   DEFAULT_JOB_DOMAINS: List[str] = [
       "itviec.com",
       "topdev.vn",
       "topcv.vn",
       "vietnamworks.com",
       "glints.com",
       "linkedin.com",
       "careerlink.vn",
       "careerviet.vn",
   ]
   ```
   *(Cho phép truyền `exclude_domains` đối với trang blog/tin tức như `medium.com`, `wikipedia.org`, `youtube.com`, `reddit.com` nếu mở rộng tìm kiếm toàn web khi kho domain chính ít kết quả).*

### 3.3. Bộ lọc URL & tiêu đề trang chi tiết (`is_single_jd_url`)
Trước khi đưa vào bộ bóc tách tốn chi phí LLM, mọi URL do Tavily trả về phải qua bộ lọc tất định 2 chiều:

* **Quy tắc giữ lại (Positive Single-JD Signals):**
  * Các mẫu URL chi tiết phổ biến:
    * ITViec: `/it-jobs/<slug>` (khác `/it-jobs` gốc hoặc `/it-jobs/<skill>` tổng hợp quá ngắn)
    * TopDev: `/detail-jobs/...` hoặc `/viec-lam/<slug>-<digits>`
    * TopCV: `/viec-lam/<slug>/<digits>.html`
    * LinkedIn: `/jobs/view/...`
    * Glints: `/opportunities/jobs/...`
    * VietnamWorks: `/-<digits>-jd` hoặc `/tuyen-dung/...`
* **Quy tắc loại bỏ (Listing / Aggregator Exclusion Patterns):**
  * Đường dẫn chứa `/tim-viec`, `/viec-lam-tai-`, `/search`, `/jobs?`, `/tag/`, `/blog/`, `/cam-nang/`, `/company/` (trang giới thiệu công ty chung không phải 1 job).
  * Tiêu đề chứa các dấu hiệu trang danh sách như regex: `^\s*(tuyển dụng\s+\d+|top\s+\d+|\d+\+?\s+việc làm|tìm việc làm)` hoặc kết thúc bằng tổng hợp chung không nêu vị trí cụ thể.

---

## 4. Đường ống bóc tách JD Hybrid 3 bước (`WebJobExtractionService`)

Để giải quyết triệt để bài toán rác HTML và nhầm lẫn kỹ năng từ *"Việc làm tương tự"*, `WebJobExtractionService` (`backend/app/services/web_job_parser_service.py`) xử lý tuần tự 3 bước:

### Bước 1: Làm sạch & cắt vùng nhiễu (`sanitize_raw_jd_content`)
1. Chọn nội dung dài nhất và sạch nhất giữa `raw_content` và `content` của Tavily (nếu cả hai quá ngắn $< 250$ ký tự, có thể gọi `TavilyClient.extract(urls=[url])` hoặc fallback HTTP GET qua `httpx`).
2. Chuẩn hóa khoảng trắng, loại bỏ dòng điều hướng lặp lại (cookie banner, footer đăng nhập).
3. **Cắt đứt phần đuôi "Việc làm tương tự" (`NOISE_CUTOFF_MARKERS`):**
   Tìm vị trí xuất hiện đầu tiên (sau 30% độ dài đầu văn bản để tránh cắt nhầm trong tiêu đề) của các cụm phân tách:
   `["việc làm tương tự", "việc làm liên quan", "công việc tương tự", "similar jobs", "related jobs", "more jobs from", "công việc cùng công ty", "các vị trí khác"]`
   và **cắt bỏ phần văn bản phía sau mốc đó**.
4. Giới hạn độ dài an toàn mỗi tài liệu ở mức `4,000` ký tự để tối ưu kích thước prompt khi gom lô ở Bước 2.

### Bước 2: Bóc tách gom lô 1 lần gọi LLM (`Batch Structured Output` + Gate `is_valid_jd`)
Gom tối đa 5 tài liệu đã làm sạch vào **1 lần gọi LLM duy nhất** sử dụng `active_llm.with_structured_output(BatchExtractedWebJobs)`:

```python
class ExtractedWebJobItem(BaseModel):
    source_url: str = Field(..., description="URL gốc của bài tuyển dụng tương ứng")
    is_valid_jd: bool = Field(
        ...,
        description="True chỉ khi đây là trang chi tiết của MỘT vị trí tuyển dụng cụ thể; False nếu là trang danh sách tổng hợp, blog hoặc tin tức"
    )
    title: str = Field("", description="Tên chức danh công việc chính xác, không kèm số lượng hay tên sàn")
    company: str = Field("Nhà tuyển dụng", description="Tên công ty tuyển dụng")
    location: Optional[str] = Field(None, description="Thành phố / khu vực làm việc (vd: Hanoi, Ho Chi Minh City, Da Nang)")
    employment_type: Optional[str] = Field("Full-time", description="Full-time, Part-time, Internship hoặc Contract")
    is_remote: bool = Field(False, description="True nếu mô tả ghi rõ làm việc từ xa (Remote / WFH hoàn toàn)")
    salary_min: Optional[int] = Field(None, description="Mức lương tối thiểu theo tháng (đơn vị theo salary_currency; null nếu Thỏa thuận)")
    salary_max: Optional[int] = Field(None, description="Mức lương tối đa theo tháng (đơn vị theo salary_currency; null nếu Thỏa thuận)")
    salary_currency: Optional[Literal["VND", "USD"]] = Field(None, description="Đơn vị tiền tệ của mức lương ('VND' hoặc 'USD')")
    required_skills: List[str] = Field(default_factory=list, description="Kỹ năng kỹ thuật & chuyên môn bắt buộc được nêu rõ trong JD")
    preferred_skills: List[str] = Field(default_factory=list, description="Kỹ năng ưu tiên / điểm cộng được nêu trong JD")
    experience_level: Optional[str] = Field(None, description="intern, fresher, junior, middle hoặc senior")
    min_years: Optional[int] = Field(None, description="Số năm kinh nghiệm tối thiểu (nếu có)")
    clean_description: str = Field("", description="Bản tóm tắt có cấu trúc (Mô tả công việc + Yêu cầu + Quyền lợi) đã lọc bỏ rác web")


class BatchExtractedWebJobs(BaseModel):
    jobs: List[ExtractedWebJobItem] = Field(default_factory=list)
```

**Ràng buộc Prompt chống bịa đặt (Zero-Hallucination Extraction):**
- Chỉ trích xuất các kỹ năng **có xuất hiện thực sự** trong phần thân JD đã cung cấp; nghiêm cấm tự suy diễn hoặc điền thêm công nghệ ngoài văn bản.
- Mọi trang tổng hợp nhiều vị trí khác nhau phải gán `is_valid_jd = False` để loại bỏ.

### Bước 3: Fallback tất định & chuẩn hóa Open Taxonomy (`IMP-27`)
1. **Chế độ dự phòng tất định (`_deterministic_parse_web_item`):**
   Khi `is_llm_configured() == False`, chạy trong unit test không truyền mock LLM, hoặc lời gọi LLM ở Bước 2 bị lỗi/timeout:
   - Tách `title` và `company` từ tiêu đề trang bằng bộ tách chuẩn (`"Backend Python Developer - SmartTech | ITViec"` $\rightarrow$ `title="Backend Python Developer"`, `company="SmartTech"`).
   - Nhận diện `is_remote` từ từ khóa `remote`, `work from home`, `wfh`, `từ xa`; nhận diện `location` (`Hà Nội`, `Hồ Chí Minh`, `Đà Nẵng`), `employment_type` (`Internship`, `Part-time`, `Full-time`) và mức lương qua regex tất định `_infer_salary(text)` (hỗ trợ khoảng/cận đơn `triệu`/`tr` VND và `$`/`USD`).
   - Gọi **`TaxonomyService.scan_text_for_skills(sanitized_text, db=db)`** để rút trích tự động danh sách kỹ năng kỹ thuật sạch trong $O(1)$ RAM Cache mà không tốn bất kỳ lệnh gọi LLM nào.
2. **Chuẩn hóa chuẩn Open AI/IT Taxonomy:**
   Dù bóc tách bằng LLM (Bước 2) hay Fallback tất định (Bước 3), mọi bản ghi đều chạy qua:
   ```python
   role_id, canonical_skills = TaxonomyService.compute_job_taxonomy_fields(
       db=db,
       title=parsed_item.title,
       required_skills=parsed_item.required_skills,
       preferred_skills=parsed_item.preferred_skills,
   )
   ```
   Nhờ vậy, job từ Web có ngay `role_id` và `canonical_skills` chuẩn để tái sử dụng cho tìm kiếm Single-SQL, Match Score 3 tầng và Skill Gap.

---

## 5. Cơ chế Upsert chống trùng lặp & phối hợp 3 chế độ tìm kiếm

### 5.1. Định danh URL chuẩn hóa & Upsert idempotent
* **Chuẩn hóa URL (`canonicalize_job_url`):** Loại bỏ các tham số tracking (`utm_*`, `fbclid`, `gclid`, `ref`, `source`), bỏ fragment `#...` và dấu `/` dư ở cuối.
* **Khóa chống trùng lặp:**
  $$\text{external\_id} = \text{"web\_"} + \text{SHA256}(\text{canonical\_url})[:16]$$
* **Quy tắc ghi DB (`JobService.upsert_web_jobs`):**
  * Kiểm tra trong bảng `jobs` theo `(external_id)` hoặc `(url == canonical_url)`.
  * Nếu **đã tồn tại**: cập nhật `retrieved_at = now()`, bổ sung `description` / `required_skills` / `canonical_skills` và cập nhật `salary_min`/`salary_max`/`salary_currency` nếu bản mới đầy đủ hơn, **giữ nguyên `job.id` (`UUID`)** để không làm hỏng các bản ghi `SavedJob` đang tham chiếu.
  * Nếu **chưa tồn tại**: tạo bản ghi `Job` mới với `source` ghi rõ sàn gốc (ví dụ: `"ITViec (Web)"`, `"TopDev (Web)"`, `"LinkedIn (Web)"`, hoặc `"Web (Tavily)"`).

### 5.2. Điều phối 3 chế độ trong `JobService.search_jobs`
1. **`search_mode = "db"` *(Mặc định)*:**
   Thực thi tìm kiếm Single-SQL siêu nhanh trên bảng `jobs` nội bộ như hiện tại (độ trễ $< 20\text{ms}$, không tốn quota Tavily).
2. **`search_mode = "web"`:**
   Gọi `TavilyJobProvider.search_raw_jobs(...)` $\rightarrow$ `WebJobExtractionService.extract_batch(...)` $\rightarrow$ `upsert_web_jobs(...)` $\rightarrow$ trả về đúng các bản ghi vừa đồng bộ kèm `id` (`UUID`), `is_saved` và `url` gốc.
   *(Cơ chế tiết kiệm quota thông minh: Nếu câu truy vấn giống hệt vừa được tìm trên Web trong vòng `WEB_JOB_CACHE_TTL_HOURS` hoặc `TAVILY_API_KEY` chưa cấu hình, có thể tự động fallback đọc kết quả phù hợp từ DB hoặc thông báo rõ ràng thay vì báo lỗi 500).*
3. **`search_mode = "hybrid"`:**
   Chạy tìm kiếm trong DB trước:
   * Nếu DB trả về đủ số lượng yêu cầu ($\ge 3$ kết quả trên trang đầu) $\rightarrow$ trả về ngay kết quả DB (nhanh, tiết kiệm API).
   * Nếu DB trả về ít hơn ngưỡng (ví dụ $< 3$ kết quả ở `page == 1` và `TavilyJobProvider.is_configured()`) $\rightarrow$ tự động gọi luồng Web Search để bổ sung và Upsert vào DB, sau đó gộp kết quả (khử trùng lặp theo `job.id`) trả về cho người dùng.

### 5.3. Tích hợp vào `Chatbot AI` & Giao diện người dùng
* **`Chatbot AI` (LangGraph `job_search` & `supervisor`):**
  * Giữ nguyên tool `search_jobs_in_db` cho tìm kiếm nhanh trong kho nội bộ.
  * Bổ sung tool **`search_jobs_on_web`** trong [search_job.py](file:///d:/JobAgent/backend/agent/tools/search_job.py) gọi `JobService.search_jobs(..., search_mode="web", compact=True)` kèm `extract_search_ctx` trong [job_search_agent.py](file:///d:/JobAgent/backend/agent/agents/job_search_agent.py) nhận diện cả hai tool (`search_jobs_in_db`, `search_jobs_on_web`) để lưu `result_job_ids` chuẩn xác vào `SearchContext`. Nhờ đó ngay sau khi bot tìm thấy job trên Web, người dùng gõ `/match 1` hay `/gap 1` đều chạy được ngay.
  * Cập nhật prompt của `job_search_agent`: khi `search_jobs_in_db` trả về `0` kết quả và Tavily khả dụng, chủ động gọi tiếp `search_jobs_on_web` (hoặc gợi ý người dùng bật tìm trên Web).
  * Bổ sung lệnh tắt **`/websearch <từ khóa>`** vào Tier-0 Pre-Router trong [supervisor.py](file:///d:/JobAgent/backend/agent/agents/supervisor.py).
* **Frontend ([JobsView.tsx](file:///d:/JobAgent/frontend/src/components/jobs/JobsView.tsx) & [api.ts](file:///d:/JobAgent/frontend/src/types/api.ts)):**
  * Bổ sung bộ chọn 3 chế độ tìm kiếm ngay cạnh nút tìm kiếm trong `JobsView`:
    - `Kho nội bộ` (`db`)
    - `Tìm trên Web` (`web`)
    - `Kết hợp tự động` (`hybrid`)
  * Hiển thị rõ nguồn bài đăng trên thẻ công việc (`ITViec (Web)`, `TopDev (Web)`...) kèm liên kết mở trang tuyển dụng gốc.

---

## 6. Kế hoạch triển khai từng bước & tiêu chí nghiệm thu

### 6.1. Danh sách bước thực hiện (Implementation steps)

| Bước | Hạng mục triển khai | File mã nguồn | Kết quả mong đợi |
| :---: | :--- | :--- | :--- |
| **1** | Cài đặt thư viện & cấu hình env (`tavily-python`, `TAVILY_API_KEY`, `TAVILY_SEARCH_DEPTH`, `TAVILY_MAX_RESULTS`) | `backend/requirements.txt`, [config.py](file:///d:/JobAgent/backend/app/core/config.py), `.env.example` | Đọc cấu hình an toàn, tương thích chế độ offline khi thiếu key |
| **2** | Xây dựng Adapter tìm kiếm Web (`BaseWebJobSearchProvider`, `TavilyJobProvider`, `TavilyJobQueryBuilder`, `is_single_jd_url`, `canonicalize_job_url`) | `backend/app/integrations/search/base.py`, `backend/app/integrations/search/tavily_job_provider.py` | Biên dịch query từ cả trường cấu trúc + tự do, lọc bỏ trang danh sách/blog |
| **3** | Xây dựng `WebJobExtractionService` (cắt nhiễu "Việc làm tương tự", `BatchExtractedWebJobs` 1 lần gọi LLM, Fallback tất định + `TaxonomyService` enrichment) | `backend/app/services/web_job_parser_service.py` | Bóc tách chuẩn cấu trúc `Job`, chống bịa đặt kỹ năng, tự gắn `role_id` & `canonical_skills` |
| **4** | Mở rộng `JobSearchRequest` (`search_mode`) và tích hợp Upsert + điều phối `db`/`web`/`hybrid` vào `JobService` | [schemas/job.py](file:///d:/JobAgent/backend/app/schemas/job.py), [services/job_service.py](file:///d:/JobAgent/backend/app/services/job_service.py) | Upsert idempotent cấp `job.id` (`UUID`), hỗ trợ đủ 3 chế độ |
| **5** | Bổ sung tool `search_jobs_on_web`, cập nhật `extract_search_ctx`, prompt `job_search_agent` và lệnh `/websearch` | [tools/search_job.py](file:///d:/JobAgent/backend/agent/tools/search_job.py), [job_search_agent.py](file:///d:/JobAgent/backend/agent/agents/job_search_agent.py), [supervisor.py](file:///d:/JobAgent/backend/agent/agents/supervisor.py) | `Chatbot AI` tự tìm trên Web và tham chiếu `#1..#5` sang Match/Gap/CV mượt mà |
| **6** | Bổ sung bộ chọn nguồn tìm kiếm (`db`/`web`/`hybrid`) lên giao diện Frontend | [types/api.ts](file:///d:/JobAgent/frontend/src/types/api.ts), [App.tsx](file:///d:/JobAgent/frontend/src/App.tsx), [JobsView.tsx](file:///d:/JobAgent/frontend/src/components/jobs/JobsView.tsx) | Người dùng chọn tìm Web trực tiếp, xem nguồn và phân tích ngay trên UI |
| **7** | Viết bộ kiểm thử tự động (mock Tavily & mock Batch LLM, không gọi mạng thật trong CI) và kiểm chứng build | `backend/tests/test_web_job_search.py` | 100% test suite Backend (`pytest`) và Frontend (`npm run build`) PASS |

### 6.2. Kế hoạch kiểm thử & tiêu chí nghiệm thu (`backend/tests/test_web_job_search.py`)

1. **`AC-1` (Biên dịch truy vấn & lọc URL trang danh sách):**
   - Kiểm chứng `TavilyJobQueryBuilder` kết hợp đúng `target_role`, `skills`, `location`, `remote` và thông tin `CandidateProfile` khi `use_candidate_profile=True`.
   - Kiểm chứng `is_single_jd_url` loại bỏ các URL danh sách (`/tim-viec-python`, `/it-jobs`, `/blog/...`) và giữ đúng URL chi tiết JD (`/it-jobs/backend-python-smarttech-123`).
2. **`AC-2` (Cắt nhiễu "Việc làm tương tự" & chống trộn kỹ năng):**
   - Truyền HTML/Markdown giả lập có phần thân yêu cầu `Python, FastAPI` và phần cuối `"Việc làm tương tự"` chứa `Ruby on Rails, PHP, Magento`.
   - Kiểm chứng `sanitize_raw_jd_content` cắt sạch phần đuôi và bộ parser không gán `Ruby`, `PHP`, `Magento` vào kỹ năng của job đó.
3. **`AC-3` (Batch Structured Output + Gate `is_valid_jd` + Graceful Fallback):**
   - Kiểm chứng khi mock LLM trả về 1 item `is_valid_jd=False` và 2 items `is_valid_jd=True`, chỉ có 2 job hợp lệ được lưu.
   - Kiểm chứng khi LLM tắt hoặc ném exception, pipeline tự động fallback sang bộ parser tất định + `TaxonomyService.scan_text_for_skills` mà không phát sinh lỗi `500`.
4. **`AC-4` (Idempotent Upsert & Tương thích Match / Gap / Save / CV):**
   - Chạy `search_mode="web"` hai lần liên tiếp với cùng 1 URL (chứa các biến thể `utm_source` khác nhau): tổng số bản ghi trong bảng `jobs` chỉ tăng thêm 1 (`job.id` giữ nguyên, không tạo bản ghi trùng).
   - Dùng `job.id` vừa tạo từ Web gọi trực tiếp `POST /api/v1/analysis/match`, `POST /api/v1/analysis/skill-gap` và `POST /api/v1/saved-jobs/{id}` đều thành công (`200 OK`).
5. **`AC-5` (Chế độ `hybrid` & An toàn offline khi thiếu `TAVILY_API_KEY`):**
   - Kiểm chứng `search_mode="hybrid"` không gọi `web_provider` khi DB đã đủ kết quả, và tự động kích hoạt `web_provider` khi DB thiếu kết quả.
   - Kiểm chứng khi không có `TAVILY_API_KEY`, request `search_mode="web"` / `"hybrid"` fallback an toàn về DB hoặc trả rỗng có hướng dẫn rõ ràng, không văng ngoại lệ.
6. **`AC-6` (Tích hợp `Chatbot AI` & Slash Command `/websearch`):**
   - Kiểm chứng lệnh `/websearch Python Hanoi` định tuyến vào `job_search`, `search_jobs_on_web` trả payload rút gọn chuẩn `CompactJobSearchResponse`, và `extract_search_ctx` lưu đủ `result_job_ids` để dùng ngay với `/match 1`.
