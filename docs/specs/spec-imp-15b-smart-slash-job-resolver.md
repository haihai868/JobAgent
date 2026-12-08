# Đặc tả kỹ thuật: Bộ phân giải tham chiếu việc làm cho lệnh slash (`IMP-15B`)

- **Mã kế hoạch (Spec ID):** `SPEC-IMP-15B-SMART-SLASH-JOB-RESOLVER`
- **Hạng mục liên quan:** `IMP-15`, `IMP-15B`, `IMP-18`, `IMP-23` trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
- **Thay thế / Cập nhật:** Mục 4 (*Lệnh tắt & Tham chiếu công việc*) trong [ATS Standard & CV Tailoring Specification.md](file:///d:/JobAgent/docs/ATS%20Standard%20&%20CV%20Tailoring%20Specification.md#L149-L207)
- **Use Cases liên quan:** `AG-18` (Slash Commands), `AG-12` (Match Analysis), `AG-13` (Skill Gap), `AG-14` (Job Comparison), `AG-17` (CV Draft)
- **Files mục tiêu:**
  - [backend/app/services/smart_job_resolver.py](file:///d:/JobAgent/backend/app/services/smart_job_resolver.py)
  - [backend/agent/state.py](file:///d:/JobAgent/backend/agent/state.py)
  - [backend/agent/agents/supervisor.py](file:///d:/JobAgent/backend/agent/agents/supervisor.py)
  - [backend/agent/agents/analysis_agent.py](file:///d:/JobAgent/backend/agent/agents/analysis_agent.py)
  - [backend/agent/agents/job_search_agent.py](file:///d:/JobAgent/backend/agent/agents/job_search_agent.py)
  - [backend/app/api/v1/agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py)
  - [frontend/src/types/api.ts](file:///d:/JobAgent/frontend/src/types/api.ts)
  - [frontend/src/App.tsx](file:///d:/JobAgent/frontend/src/App.tsx)
  - [frontend/src/components/assistant/ChatbotDrawer.tsx](file:///d:/JobAgent/frontend/src/components/assistant/ChatbotDrawer.tsx)
  - [frontend/src/components/assistant/ArtifactCards.tsx](file:///d:/JobAgent/frontend/src/components/assistant/ArtifactCards.tsx)
  - [backend/tests/test_analysis.py](file:///d:/JobAgent/backend/tests/test_analysis.py) & [backend/tests/test_smart_slash_resolver.py](file:///d:/JobAgent/backend/tests/test_smart_slash_resolver.py)
- **Trạng thái:** `DONE`

---

## 1. Hiện trạng kỹ thuật & yêu cầu nghiệp vụ đã chốt

### 1.1. Các lỗi và bất nhất hiện tại trong codebase
1. **Lấy bừa 5 bản ghi đầu bảng `jobs` trong Fast-path ([agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py#L148-L296)):**
   Khi người dùng gõ `/match 1`, `/gap 1`, `/compare 1, 2` hoặc `/cv 1` (ở nhánh `query.startswith("/")` hoặc `use_mock_llm`), API đang gọi cứng `db.query(Job).limit(5).all()` và kiểm tra chuỗi cứng `"momo"`, `"fpt"`, hoàn toàn bỏ qua `search_ctx`, `SavedJob` và `thread_id` của phiên trò chuyện.
2. **Nhánh `/search` & `/websearch` fast-path không lưu `search_ctx` vào LangGraph Checkpointer:**
   Nhánh fast-path trong [agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py#L87-L296) chạy trước `graph.invoke(...)` nên danh sách việc làm vừa tìm không được ghi vào `AgentState["search_ctx"]` của `thread_id`. Kết quả tìm kiếm ở lượt trước bị thất lạc ở lượt sau.
3. **Lệch ngữ cảnh giữa giao diện chính (`JobsView`) và Ngăn `Chatbot AI` ([App.tsx](file:///d:/JobAgent/frontend/src/App.tsx#L549-L554), [ChatbotDrawer.tsx](file:///d:/JobAgent/frontend/src/components/assistant/ChatbotDrawer.tsx#L117-L125)):**
   `App.tsx` đang truyền `availableJobsPool = [...jobs, ...savedJobs]` (tức kết quả từ màn hình `JobsView` bên ngoài) sang `ChatbotDrawer`. Điều này làm popover gợi ý `#1..#5` khi gõ `/` hoặc `@` hiển thị danh sách không khớp với `search_ctx` thực tế bên trong `Chatbot AI`.
4. **Hàm nhận diện trong [supervisor.py](file:///d:/JobAgent/backend/agent/agents/supervisor.py#L206-L245) thiếu tầng kiểm soát `search_ctx` trống:**
   Khi `search_ctx` trống, `supervisor` vẫn đẩy câu lệnh ghép chuỗi sang `analysis` mà chưa có cơ chế gợi ý việc làm đã lưu gần nhất hoặc việc làm ngẫu nhiên cho người dùng chọn.

### 1.2. Năm quy tắc cốt lõi đã thống nhất
1. **Phạm vi lệnh áp dụng:** Quy tắc phân giải job qua `search_ctx` chỉ áp dụng cho **3 lệnh**: `/match`, `/gap`, `/compare`. Lệnh `/cv` hoạt động **độc lập theo `CandidateProfile`** (và mô tả tự nhiên nếu có, luôn dùng `target_job_id=None`), không tham chiếu job từ `search_ctx`, danh sách đã lưu hay gợi ý ngẫu nhiên.
2. **Chỉ tham chiếu trong `search_ctx` khi bối cảnh đã có dữ liệu:** Khi `search_ctx["result_job_ids"]` không rỗng, hệ thống chỉ phân giải số thứ tự (`1..N`, `#1..#N`), tên công ty / tiêu đề (fuzzy match), hoặc UUID trong đúng tập `result_job_ids` đó — **tuyệt đối không tự ý tìm lan ra toàn bảng `jobs`**. Nếu tham số không khớp hoặc người dùng bỏ trống tham số (với `/match`, `/gap`), hệ thống báo rõ không tìm thấy trong bối cảnh hiện tại và hiển thị lại các job đang có trong `search_ctx` để người dùng chọn.
3. **Fallback 2 tầng khi `search_ctx` đang trống + Tự động nạp ngữ cảnh:**
   - **Tầng 1 (Saved gần nhất):** Nếu người dùng đã đăng nhập và có dữ liệu trong bảng `saved_jobs`, lấy tối đa **5 công việc gần nhất** sắp xếp theo `SavedJob.created_at DESC`.
   - **Tầng 2 (Random):** Nếu chưa lưu việc làm nào hoặc đang ở chế độ khách (`user_id=None`), lấy tối đa **5 công việc ngẫu nhiên** (`ORDER BY RANDOM()`) từ bảng `jobs` (gọi `JobService._seed_initial_jobs_if_empty(db)` nếu DB chưa có bản ghi mẫu).
   - Hệ thống trả về danh sách tối đa 5 job này dạng thẻ chọn nhanh (`job_picker`), đồng thời **nạp luôn danh sách đó vào `search_ctx`** của `thread_id` hiện tại để các lệnh nối tiếp (như `/match 1`, `/compare 1, 2`) chạy được ngay lập tức.
4. **Cô lập tuyệt đối giữa `JobsView` và `Chatbot AI`:** Chỉ lệnh `/search`, `/websearch`, lượt tìm kiếm tự nhiên qua `job_search` agent trong `Chatbot AI` và bước auto-seed từ Fallback Saved/Random mới ghi vào `search_ctx`. Bộ lọc hoặc danh sách trên trang `JobsView` bên ngoài không tự ghi đè vào `search_ctx` hay popover `/` của `Chatbot AI`.
5. **Điều kiện tối thiểu cho `/compare`:** Lệnh `/compare` yêu cầu ít nhất **2 công việc**. Nếu `search_ctx` đang có đúng 1 công việc, thông báo rõ cần tối thiểu 2 công việc để so sánh và gợi ý người dùng chạy `/search` hoặc `/websearch` thêm (không tự ý trộn ngầm nguồn ngoài vào `search_ctx` đang có sẵn).

---

## 2. Kiến trúc luồng phân giải (`SmartJobResolver`)

```mermaid
flowchart TD
    CMD["Người dùng gửi lệnh slash trong Chatbot AI"] --> CHK_CV{"Lệnh là /cv ?"}
    CHK_CV -- "Có" --> CV_RUN["Chạy thẳng generate_cv_draft\n(Profile + NL input, target_job_id=None)"]
    CHK_CV -- "Không (/match, /gap, /compare)" --> READ_CTX["Đọc search_ctx của thread_id"]

    READ_CTX --> HAS_CTX{"search_ctx['result_job_ids']\ncó dữ liệu?"}

    HAS_CTX -- "Không (Trống)" --> CHK_AUTH{"Đã đăng nhập &\ncó SavedJob?"}
    CHK_AUTH -- "Có" --> FB_SAVED["Lấy tối đa 5 job từ saved_jobs\nORDER BY SavedJob.created_at DESC"]
    CHK_AUTH -- "Không / Guest" --> FB_RAND["Lấy tối đa 5 job ngẫu nhiên\nORDER BY RANDOM() từ bảng jobs"]

    FB_SAVED --> SEED_CTX["Nạp danh sách vào search_ctx\n(source='saved' hoặc 'random')"]
    FB_RAND --> SEED_CTX
    SEED_CTX --> RETURN_PICKER["Trả JobPickerCard (1 chạm)\ncho người dùng chọn #1..#5"]

    HAS_CTX -- "Có (N > 0)" --> PARSE_ARGS["Phân giải đối số CHỈ TRONG search_ctx\n(#index / fuzzy title & company / UUID)"]
    PARSE_ARGS --> CHK_MATCH{"Tìm đủ job\nhợp lệ?"}

    CHK_MATCH -- "Không khớp / Bỏ trống\n(hoặc /compare chỉ có 1 job)" --> RETURN_CTX_PICKER["Báo lý do rõ ràng +\nHiện JobPickerCard của search_ctx hiện tại\n(hoặc gợi ý /search nếu mới có 1 job cho /compare)"]
    CHK_MATCH -- "Hợp lệ" --> EXEC["Thực thi AnalysisService:\nanalyze_match / analyze_skill_gap / compare_multiple_jobs"]
```

### 2.1. Quy tắc chi tiết cho từng trường hợp đối số khi `search_ctx` đã có dữ liệu
Giả sử `ctx_jobs` là danh sách `Job` theo đúng thứ tự trong `search_ctx["result_job_ids"]` ($N \ge 1$):

| Lệnh | Đầu vào của người dùng | Cách xử lý | Kết quả trả về |
| :--- | :--- | :--- | :--- |
| `/match` hoặc `/gap` | Có `#1`..`#N` hoặc `1`..`N` hợp lệ | Lấy `ctx_jobs[index - 1]` | Chạy phân tích ngay và trả `fit_analysis` / `skill_gap_analysis`. |
| `/match` hoặc `/gap` | Có tên công ty / vị trí / UUID | Tìm khớp **chỉ trong `ctx_jobs`** (chuẩn hóa không dấu, case-insensitive) | Nếu khớp duy nhất -> chạy phân tích. Nếu không khớp bất kỳ job nào trong `ctx_jobs` -> báo không tìm thấy trong danh sách hiện tại + trả `job_picker` gồm `ctx_jobs`. |
| `/match` hoặc `/gap` | Để trống (chỉ gõ `/match` hoặc `/gap`) | Nếu `len(ctx_jobs) == 1` -> chọn luôn `ctx_jobs[0]`; nếu `len(ctx_jobs) > 1` -> mơ hồ | `len == 1` chạy ngay; `len > 1` trả `job_picker` gồm `ctx_jobs` để người dùng bấm chọn 1 chạm. |
| `/compare` | Có danh sách phân tách dấu phẩy/khoảng trắng (vd `/compare 1, 2` hoặc `/compare MoMo, FPT`) | Phân giải từng token **chỉ trong `ctx_jobs`**, khử trùng lặp giữ nguyên thứ tự | Nếu đủ $\ge 2$ job hợp lệ (tối đa 5) -> chạy `compare_multiple_jobs`. Nếu `< 2` job hợp lệ -> báo rõ và trả `job_picker` (`multi_select=True`) với `ctx_jobs`. |
| `/compare` | Để trống (chỉ gõ `/compare`) | Kiểm tra `len(ctx_jobs)` | Nếu `len(ctx_jobs) >= 2` -> so sánh `ctx_jobs[:5]`. Nếu `len(ctx_jobs) == 1` -> báo *"Hiện bối cảnh chỉ có 1 công việc, cần tối thiểu 2 công việc để so sánh"* và gợi ý chạy `/search` hoặc `/websearch` thêm. |

> [!NOTE]
> Với lệnh `/compare`, khi người dùng gõ `/compare 1, 99` (trong đó `#1` hợp lệ còn `99` không nằm trong `search_ctx`), hệ thống **không tự chạy sai lệch** mà thông báo rõ `#99` không tồn tại trong bối cảnh hiện tại và hiển thị lại `job_picker` (`multi_select=True`) để chọn lại chính xác.

---

## 3. Hợp đồng dữ liệu (Schemas & State Contract)

### 3.1. Cập nhật `AgentState` ([backend/agent/state.py](file:///d:/JobAgent/backend/agent/state.py))
Mở rộng `SearchContext.source` và thêm trường phục vụ truyền thẳng Picker UI từ đồ thị:

```python
class SearchContext(TypedDict, total=False):
    criteria: dict[str, Any]
    result_job_ids: list[str]
    source: Literal["user", "cv", "saved", "random"]
    items: Optional[list[dict[str, Any]]]


class AgentState(TypedDict):
    # ... các trường hiện có ...
    search_ctx: Optional[SearchContext]
    job_picker_options: Optional[dict[str, Any]]
```

### 3.2. Schema API & Frontend (`ChatResponse`)
Bổ sung `JobPickerOption`, `JobPickerPayload` và `SearchContextJobItem` (cả Pydantic trong [agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py) lẫn TypeScript trong [api.ts](file:///d:/JobAgent/frontend/src/types/api.ts)):

```python
class JobPickerOption(BaseModel):
    ordinal: int                  # 1-indexed (#1..#5), khớp tuyệt đối với search_ctx
    id: str                       # UUID của Job
    title: str
    company: str
    location: Optional[str] = None
    is_remote: bool = False
    employment_type: Optional[str] = None
    salary_range: Optional[str] = None
    required_skills: List[str] = []
    is_saved: bool = False


class JobPickerPayload(BaseModel):
    command: Literal["/match", "/gap", "/compare"]
    picker_source: Literal["search_ctx", "saved", "random"]
    message: str
    multi_select: bool = False    # True khi command == "/compare"
    min_select: int = 1           # 2 khi command == "/compare"
    max_select: int = 5
    items: List[JobPickerOption]


class ChatResponse(BaseModel):
    final_answer: str
    pending_action: Optional[Dict[str, Any]] = None
    clarify_data: Optional[Dict[str, Any]] = None
    fit_analysis: Optional[Dict[str, Any]] = None
    skill_gap_analysis: Optional[Dict[str, Any]] = None
    job_comparison: Optional[Dict[str, Any]] = None
    cv_draft: Optional[Dict[str, Any]] = None
    job_picker: Optional[JobPickerPayload] = None
    referenced_job_ids: Optional[List[str]] = None
    search_context_jobs: Optional[List[JobPickerOption]] = None
    search_context_source: Optional[Literal["user", "cv", "saved", "random"]] = None
```

> [!IMPORTANT]
> **Mục đích của `search_context_jobs` và `search_context_source` trong `ChatResponse`:**
> Bất kỳ lượt chat nào làm thay đổi hoặc sử dụng `search_ctx` (`/search`, `/websearch`, `/match`, `/gap`, `/compare`, `/clear`, `/reset`) đều trả kèm danh sách `search_context_jobs` (`[]` nếu `/clear`). Nhờ đó Frontend không cần đoán từ `JobsView` mà luôn đồng bộ chính xác 1-1 với `search_ctx` ở Backend.

---

## 4. Thiết kế chi tiết Backend & Agent

### 4.1. Dịch vụ dùng chung `SmartJobResolver` (`backend/app/services/smart_job_resolver.py`)
Đặt toàn bộ logic phân giải và fallback vào 1 lớp thuần túy duy nhất để tái sử dụng đồng nhất giữa nhánh Fast-path ([agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py)) và LangGraph Worker ([analysis_agent.py](file:///d:/JobAgent/backend/agent/agents/analysis_agent.py)):

1. **`_normalize_vn_text(text: str) -> str`:** Dùng `unicodedata.normalize("NFD", text)` loại bỏ dấu thanh tiếng Việt + lowercase để khớp mượt tên công ty/vị trí có hoặc không có dấu (vd `fpt` khớp `FPT Software`, `ha noi` khớp `Hà Nội`).
2. **`fetch_fallback_jobs(db: Session, user_id: Optional[uuid.UUID], limit: int = 5) -> tuple[list[Job], Literal["saved", "random"]]`:**
   - Nếu `user_id is not None`:
     ```python
     saved_rows = (
         db.query(Job)
         .join(SavedJob, SavedJob.job_id == Job.id)
         .filter(SavedJob.user_id == user_id)
         .order_by(SavedJob.created_at.desc())
         .limit(limit)
         .all()
     )
     if saved_rows:
         return saved_rows, "saved"
     ```
   - Nếu chưa đăng nhập hoặc `saved_rows` rỗng:
     - Gọi `JobService._seed_initial_jobs_if_empty(db)` (đảm bảo DB mới không bị trống hoàn toàn).
     - Truy vấn ngẫu nhiên:
       ```python
       random_rows = db.query(Job).order_by(func.random()).limit(limit).all()
       return random_rows, "random"
       ```
3. **`build_search_ctx_from_jobs(jobs: list[Job], source: Literal["user", "cv", "saved", "random"], criteria: Optional[dict] = None) -> SearchContext`:**
   - Tạo `result_job_ids = [str(j.id) for j in jobs]` và `items` rút gọn (`id`, `title`, `company`, `location`, `is_remote`, `employment_type`, `required_skills[:5]`).
4. **`resolve_jobs_for_command(db: Session, user_id: Optional[uuid.UUID], command: Literal["/match", "/gap", "/compare"], raw_args: str, current_search_ctx: Optional[SearchContext]) -> SmartResolutionResult`:**
   - Đầu ra `SmartResolutionResult` gồm:
     - `status`: `"resolved"` | `"picker_required"` | `"insufficient_compare"` | `"empty_db"`
     - `resolved_jobs`: `list[Job]`
     - `updated_search_ctx`: `SearchContext` *(luôn có khi fallback seed kích hoạt)*
     - `picker_payload`: `Optional[JobPickerPayload]`
     - `message`: `str`
   - Trình tự xử lý:
     1. Lấy `result_job_ids = (current_search_ctx or {}).get("result_job_ids") or []`.
     2. Nếu `result_job_ids` rỗng -> gọi `fetch_fallback_jobs(db, user_id, limit=5)`.
        - Nếu DB hoàn toàn không có job -> trả `status="empty_db"`, thông báo khuyến khích chạy `/websearch`.
        - Tạo `updated_search_ctx = build_search_ctx_from_jobs(fb_jobs, fb_source, {"fallback_source": fb_source})`.
        - Xây `JobPickerPayload(command=command, picker_source=fb_source, multi_select=(command == "/compare"), min_select=2 if command == "/compare" else 1, ...)` với lời dẫn rõ ràng (*"Bối cảnh tìm kiếm hiện đang trống. Dưới đây là tối đa 5 việc làm bạn đã lưu gần nhất..."* hoặc *"...5 việc làm gợi ý ngẫu nhiên từ hệ thống..."*). Trả `status="picker_required"`.
     3. Nếu `result_job_ids` KHÔNG rỗng -> nạp đúng danh sách `ctx_jobs` theo thứ tự `result_job_ids` (bảo toàn index `#1..#N`, bỏ qua ID không còn trong DB). Nếu sau lọc rỗng -> quay lại bước 2.
     4. Phân giải `raw_args` **chỉ trong phạm vi `ctx_jobs`**:
        - Chế độ đơn (`/match`, `/gap`):
          - Nếu `raw_args == ""`: nếu `len(ctx_jobs) == 1` trả `"resolved"` `[ctx_jobs[0]]`; ngược lại trả `"picker_required"` (`picker_source="search_ctx"`).
          - Nếu `raw_args` khớp số `#?\d+` (vd `1`, `#2`): kiểm tra `1 <= idx <= len(ctx_jobs)`. Ngoài khoảng -> `"picker_required"` kèm lời báo số thứ tự không hợp lệ.
          - Nếu `raw_args` là UUID hợp lệ: chỉ chấp nhận nếu `uuid in ctx_ids`.
          - Fuzzy match trên `ctx_jobs`: chấm điểm khớp `_normalize_vn_text(raw_args)` với `title` và `company` của từng job trong `ctx_jobs`. Nếu có job khớp -> lấy các job có điểm cao nhất (nếu khớp duy nhất hoặc top score rõ ràng trả `"resolved"`, hoặc trả `"picker_required"` với danh sách `ctx_jobs` nếu không khớp ai).
        - Chế độ so sánh (`/compare`):
          - Nếu `len(ctx_jobs) < 2`: trả `status="insufficient_compare"`, không tạo fallback đè lên `ctx_jobs` đang có; thông báo cần thêm ít nhất 1 công việc nữa qua `/search` hoặc `/websearch`.
          - Nếu `raw_args == ""`: lấy `ctx_jobs[:5]` (đủ 2..5 job) -> `"resolved"`.
          - Nếu có `raw_args`: tách theo dấu `,` hoặc `;` (nếu không có dấu phẩy/chấm phẩy và toàn số nguyên phân tách bởi khoảng trắng như `"1 2"`, tách theo khoảng trắng). Phân giải từng token chỉ trong `ctx_jobs`. Nếu mọi token hợp lệ và thu được `2..5` job phân biệt -> `"resolved"`. Ngược lại -> `"picker_required"` (`picker_source="search_ctx"`, `multi_select=True`, `min_select=2`).

### 4.2. Cơ chế đọc & lưu `search_ctx` xuyên suốt giữa Fast-path và LangGraph ([agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py))
Vấn đề lớn nhất của kiến trúc hiện tại là Fast-path (`if query.startswith("/") or use_mock_llm:`) không đi qua LangGraph Checkpointer `SqliteSaver`. Cần bổ sung 2 helper dùng chung trong [agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py):
- **`_load_thread_search_ctx(thread_id: Optional[str]) -> Optional[SearchContext]`:**
  - Nếu `thread_id` có giá trị: đọc từ `graph.get_state({"configurable": {"thread_id": thread_id}}).values.get("search_ctx")`.
- **`_save_thread_search_ctx(thread_id: Optional[str], search_ctx: Optional[SearchContext]) -> None`:**
  - Nếu `thread_id` có giá trị: gọi `graph.update_state({"configurable": {"thread_id": thread_id}}, {"search_ctx": search_ctx})`.
  - Đồng bộ đồng thời cho cả `/clear`, `/reset` (ghi `{"criteria": {}, "result_job_ids": [], "source": "user", "items": []}`) và `/search`, `/websearch` trong Fast-path (gọi thật `JobService.search_jobs(..., search_mode="db"|"web", compact=True)` để kết quả luôn đồng nhất và ghi vào `search_ctx` của `thread_id`).

> [!IMPORTANT]
> **Xử lý khi `query == "/cv ..."` trong Fast-path & Supervisor:**
> - **Fast-path (`agent.py`):** Tách nhánh `/cv` ra khỏi mọi truy vấn `Job`. Lấy phần mô tả sau `/cv ` làm `natural_language_input` (nếu rỗng thì `None`) và luôn gọi `AnalysisService.generate_cv_draft(db, uid, target_job_id=None, natural_language_input=cv_arg or None, language="vi")`. Không chạm vào `search_ctx`.
> - **`supervisor.py`:** Cập nhật `HELP_MESSAGE` dòng `/cv` thành `- /cv [mô tả thêm]: Sinh bản thảo CV chuẩn ATS từ hồ sơ ứng viên cá nhân (vd: /cv, /cv ứng tuyển Backend Python).` và chuẩn hóa prompt điều hướng `/cv` sang `analysis` luôn kèm chỉ dẫn tạo CV từ hồ sơ ứng viên (`target_job_id=None`).

### 4.3. Đồng bộ với chế độ Live LLM (`analysis_node`, `supervisor.py`, `write_db_agent.py`)
1. **`supervisor.py`:** Khi nhận lệnh `/match`, `/gap`, `/compare`, truyền thêm metadata hoặc cấu trúc hóa lệnh gốc (`user_query` đã có sẵn trong `AgentState`) để `analysis_node` nhận diện chính xác đây là lệnh slash và kích hoạt `SmartJobResolver` trước khi gọi LLM.
2. **`analysis_agent.py`:**
   - Trong `analysis_node`: nếu `last_human_msg` bắt đầu bằng `/match`, `/gap`, `/compare`, gọi `SmartJobResolver.resolve_jobs_for_command(...)` ngay đầu node:
     - Nếu `status != "resolved"`: trả về luôn `Command(goto="responder", update={"messages": [AIMessage(content=res.message, name="analysis")], "search_ctx": res.updated_search_ctx or state.get("search_ctx"), "job_picker_options": res.picker_payload.model_dump() if res.picker_payload else None, "hops": hops + 1, "next": "FINISH"})` — không tốn LLM token!
     - Nếu `status == "resolved"`: chạy thẳng tool phân tích tương ứng (`analyze_candidate_job_match` / `analyze_job_skill_gap` / `compare_jobs_for_candidate`) với danh sách `job.id` đã phân giải hoặc gắn `Resolved job_ids` vào system context để Agent thực thi chuẩn 100%, không chọn nhầm job ngoài `search_ctx`.
   - Khi người dùng yêu cầu phân tích tự nhiên (không có `/`): `analysis_agent` giữ nguyên việc đọc `search_ctx["result_job_ids"]` trong prompt hệ thống.
3. **`job_search_agent.py` & `write_db_agent.py`:** Giữ nguyên cơ chế cập nhật `search_ctx` khi tìm kiếm (`search_jobs_in_db` / `search_jobs_on_web`) và đọc `search_ctx["result_job_ids"]` khi lưu job qua chat (*"Lưu job 1"*). Nhờ `search_ctx` được cập nhật cả ở Fast-path và Fallback Saved/Random, lệnh *"Lưu job 1"* ngay sau khi xem danh sách gợi ý cũng hoạt động chuẩn xác.
4. **Live LLM `agent.py` return:** Đồng bộ trả về `job_picker`, `search_context_jobs`, `search_context_source`, `referenced_job_ids` từ `result.get("search_ctx")` và `result.get("job_picker_options")` ở nhánh `graph.invoke(...)` (dòng 318–331 trong [agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py#L318-L331)).

---

## 5. Thiết kế chi tiết Frontend (`ChatbotDrawer`, `ArtifactCards`, `App.tsx`)

### 5.1. Cô lập ngữ cảnh giữa `JobsView` và `ChatbotDrawer`
1. Trong [App.tsx](file:///d:/JobAgent/frontend/src/App.tsx#L549-L554):
   - Thay thế việc truyền `availableJobsPool = [...jobs, ...savedJobs]` vào `ChatbotDrawer` bằng state riêng:
     - `const [chatContextJobs, setChatContextJobs] = useState<JobPickerOption[]>([]);`
     - `const [chatContextSource, setChatContextSource] = useState<'user' | 'cv' | 'saved' | 'random' | null>(null);`
   - Trong `handleSendChat(query)`:
     - Nếu `res.search_context_jobs !== undefined && res.search_context_jobs !== null`: cập nhật `setChatContextJobs(res.search_context_jobs)` và `setChatContextSource(res.search_context_source ?? null)`.
     - Nếu người dùng gõ `/clear` hoặc `/reset` (hoặc bấm nút *"Hội thoại mới"* trong `handleResetThread`): reset `setChatContextJobs([])` và `setChatContextSource(null)`.
2. Trong [ChatbotDrawer.tsx](file:///d:/JobAgent/frontend/src/components/assistant/ChatbotDrawer.tsx#L96-L140):
   - Nhận `chatContextJobs: JobPickerOption[]` thay cho `availableJobs` của `JobsView`.
   - Khi người dùng gõ `/match `, `/gap `, `/compare ` (hoặc `@`):
     - Nếu `chatContextJobs.length > 0`: Popover gợi ý đúng danh sách `#1..#N` đang nằm trong `chatContextJobs` (kèm nhãn nguồn ngắn gọn, vd *"Từ tìm kiếm trong chat"*, *"Từ việc làm đã lưu gần nhất"*, hoặc *"Gợi ý ngẫu nhiên"*).
     - Nếu `chatContextJobs.length === 0`: Popover không liệt kê job từ `JobsView`; chỉ gợi ý lệnh hoàn chỉnh kèm dòng mô tả rõ *"Bối cảnh chat đang trống — gửi lệnh để xem việc làm đã lưu hoặc gợi ý ngẫu nhiên"*.
   - Với `/cv` trong `SLASH_COMMANDS`: cập nhật `hint: '/cv [mô tả thêm]'`, `desc: 'Tạo bản thảo CV chuẩn ATS từ hồ sơ cá nhân'`, và **bỏ `/cv` khỏi danh sách lệnh mở picker `#1..#5`** (hiện tại dòng 117 đang gộp `['/match', '/gap', '/cv', '/compare']`, cần sửa thành `['/match', '/gap', '/compare']`).

### 5.2. Thành phần `JobPickerCard` ([ArtifactCards.tsx](file:///d:/JobAgent/frontend/src/components/assistant/ArtifactCards.tsx))
- Thiết kế theo quy chuẩn Modern SaaS (nền `--color-bg-elevated`, viền `--color-border-subtle`, điểm nhấn `#2E51A2`, viết hoa chuẩn tiếng Việt sentence case, không dùng gradient tím hay icon robot/ngôi sao lấp lánh).
- **Chế độ chọn đơn (`/match`, `/gap`):**
  - Hiển thị tối đa 5 thẻ việc làm đánh số `[#1]..[#5]`, gồm tiêu đề, tên công ty, địa điểm/Remote, tối đa 3 kỹ năng chính và nhãn nguồn (`Đã lưu gần nhất` / `Gợi ý ngẫu nhiên` / `Kết quả tìm kiếm`).
  - Bấm vào 1 thẻ sẽ gọi ngay `onPickCommand(`${data.command} ${item.ordinal}`)` để gửi lệnh nối tiếp và thực thi tức thì trên `search_ctx` vừa nạp.
- **Chế độ chọn nhiều (`/compare`, `multi_select = true`):**
  - Cho phép tick chọn từ 2 đến 5 công việc trong thẻ và bấm nút *"So sánh N công việc đã chọn"* -> gửi `/compare 1, 3` (hoặc `/compare <danh sách ordinal đã tick>`).
  - Nếu có từ 2 job trở lên, cung cấp thêm 1 nút phụ gọn *"So sánh Top 2"* (`onPickCommand('/compare 1, 2')`).
- **Tương tác độc lập với nút trên `JobCard` / `JobDetailSlideOver`:**
  - Các nút 1 chạm (*Đánh giá độ phù hợp*, *Phân tích khoảng cách kỹ năng*, *Tạo bản thảo CV*) trên màn hình `JobsView` và `SavedJobsView` tiếp tục gọi trực tiếp `analysisApi` theo `job.id`, không phụ thuộc hay làm thay đổi `search_ctx` của `Chatbot AI`.

---

## 6. Kế hoạch triển khai & Kiểm thử (Implementation & Verification Plan)

### 6.1. Thứ tự triển khai đề xuất
1. **Backend Core & Schemas:** Tạo `backend/app/services/smart_job_resolver.py`, mở rộng `AgentState` (`state.py`) và Pydantic schemas (`agent.py`).
2. **Tích hợp Fast-path & LangGraph Nodes:** Xóa toàn bộ đoạn `db.query(Job).limit(5).all()` và nhánh giả lập trong [agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py); nối `_load_thread_search_ctx` / `_save_thread_search_ctx`; tích hợp `SmartJobResolver` vào [analysis_agent.py](file:///d:/JobAgent/backend/agent/agents/analysis_agent.py) và cập nhật [supervisor.py](file:///d:/JobAgent/backend/agent/agents/supervisor.py).
3. **Frontend Sync & Picker Card:** Mở rộng `types/api.ts`, cô lập `chatContextJobs` trong [App.tsx](file:///d:/JobAgent/frontend/src/App.tsx) & [ChatbotDrawer.tsx](file:///d:/JobAgent/frontend/src/components/assistant/ChatbotDrawer.tsx), bổ sung `JobPickerCard` vào [ArtifactCards.tsx](file:///d:/JobAgent/frontend/src/components/assistant/ArtifactCards.tsx).
4. **Cập nhật & Bổ sung Test Suite:** Cập nhật `test_agent_chat_and_resume_endpoints` trong [test_analysis.py](file:///d:/JobAgent/backend/tests/test_analysis.py#L235-L274) và viết mới `backend/tests/test_smart_slash_resolver.py`.

### 6.2. Ca kiểm thử & Tiêu chí nghiệm thu (Acceptance Criteria)

| Mã kiểm thử | Kịch bản kiểm thử | Kết quả kỳ vọng |
| :--- | :--- | :--- |
| **`TC-15B-01`** | **Search context trống + User có Saved Jobs:** User lưu lần lượt Job A (cũ), Job B (mới hơn), sau đó mở thread mới và gửi `/match 1`. | Trả `job_picker` với `picker_source="saved"`, tối đa 5 job sắp xếp **Job B trước Job A**; đồng thời `search_ctx` của `thread_id` được nạp `[B.id, A.id, ...]`. |
| **`TC-15B-02`** | **Lệnh nối tiếp sau khi auto-seed `search_ctx`:** Ngay sau `TC-15B-01`, cùng `thread_id` gửi tiếp `/match 1`. | Chạy thành công `fit_analysis` cho **Job B** (không hiện lại picker). |
| **`TC-15B-03`** | **Search context trống + User chưa lưu job nào:** User mới chưa có `SavedJob`, gửi `/gap 1`. | Trả `job_picker` với `picker_source="random"`, tối đa 5 job ngẫu nhiên trong DB; `search_ctx` được nạp tương ứng để lượt sau `/gap 1` chạy được ngay. |
| **`TC-15B-04`** | **Guest Mode (`user_id=None`) + Search context trống:** Khách vãng lai gửi `/match 1`. | Bỏ qua bảng `saved_jobs`, trả `job_picker` với `picker_source="random"` tối đa 5 job ngẫu nhiên. |
| **`TC-15B-05`** | **Cô lập chặt trong `search_ctx` khi đã có dữ liệu:** User chạy `/search Python` ra `[Job_Python_1, Job_Python_2]`. Trong DB có `Job_Java` nhưng **không** nằm trong `search_ctx`. User gửi `/match Job_Java` hoặc `/match 9`. | Không trả kết quả của `Job_Java` (không tìm lan ra toàn DB); trả `job_picker` (`picker_source="search_ctx"`) chỉ gồm `[Job_Python_1, Job_Python_2]` kèm thông báo rõ ràng. |
| **`TC-15B-06`** | **Cô lập với màn hình `JobsView` bên ngoài:** Frontend gọi `GET /api/v1/jobs` không làm thay đổi `search_ctx`; trong `ChatbotDrawer`, popover `/` & `@` chỉ hiện `chatContextJobs` của phiên chat. | Gõ `/` trước khi tìm trong chat không hiển thị job của `JobsView`; chỉ hiển thị danh sách sau khi `/search`, `/websearch` hoặc sau khi backend trả `job_picker`/`search_context_jobs`. |
| **`TC-15B-07`** | **Lệnh `/compare` hợp lệ & thiếu dữ liệu:** (a) `/compare 1, 2` sau `/search` ra >= 2 job; (b) `/compare` khi `search_ctx` mới có 1 job. | (a) Chạy `job_comparison` giữa đúng `#1` và `#2`; (b) Trả thông báo cần >= 2 công việc và gợi ý `/search` hoặc `/websearch` thêm (không tự ý trộn thêm job ngoài `search_ctx`). |
| **`TC-15B-08`** | **Lệnh `/cv` độc lập Profile:** Gửi `/cv` hoặc `/cv Backend Python` khi `search_ctx` trống hoặc đang giữ job khác. | Không trả `job_picker` và không lấy `target_job_id`; sinh thẳng `cv_draft` từ `CandidateProfile` + mô tả tự do. |
| **`TC-15B-09`** | **Lệnh `/clear` / `/reset` và Hội thoại mới:** Sau khi đã có `search_ctx`, gửi `/clear` rồi gửi `/gap 1`. | `/clear` xóa sạch `search_ctx` của `thread_id` và `chatContextJobs` trên UI; lượt `/gap 1` tiếp theo kích hoạt lại fallback Saved/Random. |
| **`TC-15B-10`** | **Hồi quy toàn hệ thống:** Chạy `pytest backend/tests/ -v` và `cd frontend; npm run build`. | 100% test backend (bao gồm `test_agent_chat_and_resume_endpoints` đã cập nhật cho thread stateful 2 bước) PASS và Frontend build 0 lỗi TypeScript. |

> [!WARNING]
> **Lưu ý kiểm thử hồi quy khi triển khai (`test_agent_chat_and_resume_endpoints`):**
> Trong [backend/tests/test_analysis.py](file:///d:/JobAgent/backend/tests/test_analysis.py#L235-L274), ca test hiện tại gọi `/match 1`, `/gap 1`, `/compare 1, 2` trực tiếp khi chưa từng tìm kiếm và không giữ `search_ctx`. Khi triển khai `IMP-15B`, cần cập nhật ca test này theo đúng hợp đồng mới (cung cấp `thread_id`, kiểm chứng lượt 1 trả về `job_picker` + tự nạp `search_ctx`, và lượt 2 `/match 1` / `/gap 1` / `/compare 1, 2` thực thi phân tích thành công).
