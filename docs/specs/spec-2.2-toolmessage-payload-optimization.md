# Kế Hoạch Kỹ Thuật: Tối Ưu Hóa Phình To Payload Tool (`ToolMessage` Bloat) Trong `job_search_agent`

- **Mã kế hoạch (Spec ID):** `SPEC-2.2-TOOLMESSAGE-PAYLOAD-OPTIMIZATION`
- **Tác vụ liên quan:** Mục 2.2 trong [Architecture Review & Optimization.md](file:///d:/JobAgent/docs/Architecture%20Review%20&%20Optimization.md)
- **Agent liên quan:** `job_search_agent` (`backend/agent/agents/job_search_agent.py`)
- **Công cụ liên quan:** `search_jobs_in_db` (`backend/agent/tools/search_job.py`)
- **Trạng thái:** DRAFT $\rightarrow$ READY FOR EXECUTION

---

## 1. Tổng Quan & Bối Cảnh (Context & Problem Statement)

### 1.1. Hiện trạng cũ
Trong kiến trúc hiện tại, quy trình tìm kiếm việc làm qua Agent trải qua luồng ReAct:
1. **Lượt 1 (Decision):** User nhập *"tìm cho tôi job backend"* $\rightarrow$ Supervisor chuyển sang `job_search_agent` $\rightarrow$ LLM sinh lời gọi công cụ:
   ```json
   search_jobs_in_db(target_role="backend", page=1, page_size=20)
   ```
2. **Lượt 2 (Tool Execution & Bloat):** Công cụ `search_jobs_in_db` thực thi và trả về toàn bộ danh sách 20 công việc dạng `JobSearchResponse` chứa đầy đủ các trường: `id`, `title`, `company`, `location`, `employment_type`, `is_remote`, `description_snippet`, `required_skills` (dài), `preferred_skills`, `source`, `url`, `published_at`, `is_saved`.
3. **Lượt 3 (Synthesis Overhead):** Toàn bộ chuỗi JSON khổng lồ này (~15.000 – 25.000 ký tự thô) được đẩy vào `ToolMessage`. Khi LLM đọc `ToolMessage` để tổng hợp câu trả lời cho người dùng:
   - Tiêu tốn **~3.500 – 5.500 tokens** đầu vào chỉ cho 1 lượt đọc ToolMessage.
   - Làm tăng độ trễ mạng và độ trễ suy luận LLM thêm **~0.8s – 1.4s**.
   - Trong khi quy tắc nghiệp vụ tại `responder.py` và UX chỉ yêu cầu hiển thị tối đa **Top 5 công việc**!

### 1.2. Mục tiêu tối ưu (Target Metrics)
| Tiêu chí đo lường | Trước tối ưu | Sau tối ưu | Mức cải thiện |
| :--- | :---: | :---: | :---: |
| **Số lượng công việc trả về cho Agent** | 20 jobs | **5 jobs** (Trần cứng cho Agent) | Giảm 75% |
| **Kích thước Payload `ToolMessage`** | ~18.000 ký tự (~4.500 tokens) | **~3.500 ký tự (~850 tokens)** | **Tiết kiệm ~80% tokens** |
| **Độ trễ suy luận bước tổng hợp** | ~1.5s – 2.0s | **~0.5s – 0.8s** | Nhanh hơn ~2.5 lần |
| **Trải nghiệm hiển thị UI Web** | Chỉ có văn bản Markdown | **Rich Interactive Cards đầy đủ URL & Bookmark** | Giữ trọn 100% UX |

---

## 2. Kiến Trúc Giải Pháp: Two-Tier Payload Architecture

Nhằm tối ưu hóa triệt để lượng token mà không làm suy giảm chất lượng hiển thị trên Frontend, giải pháp áp dụng mô hình **Two-Tier Payload**:

```
                       ┌────────────────────────────────────────┐
                       │ User Query: "tìm cho tôi job backend"   │
                       └───────────────────┬────────────────────┘
                                           │
                                           ▼
                       ┌────────────────────────────────────────┐
                       │           job_search_agent             │
                       │ Calls: search_jobs_in_db(compact=True) │
                       └───────────────────┬────────────────────┘
                                           │
                                           ▼
             ┌─────────────────────────────────────────────────────────────┐
             │                JobService.search_jobs(...)                  │
             │           Query 1 câu SQL JSONB chỉ mục (@> / ?|)           │
             └──────────────────────┬───────────────┬──────────────────────┘
                                    │               │
            Tier 1: Compact (Cho LLM)               │ Tier 2: Rich Metadata (Cho UI)
                                    │               │
                                    ▼               ▼
        ┌───────────────────────────────────┐   ┌───────────────────────────────────┐
        │        Compact ToolMessage        │   │         AgentState search_ctx     │
        │ - Giới hạn page_size = 5          │   │ - result_job_ids: [id1..id5]      │
        │ - Chỉ các trường suy luận cốt lõi │   │ - full_cards: [url, is_saved,     │
        │ - description_snippet <= 150 ký tự│   │   metadata chi tiết render UI]    │
        │ - required_skills tối đa top 5    │   └─────────────────┬─────────────────┘
        └─────────────────┬─────────────────┘                     │
                          │                                       │
                          ▼                                       │
        ┌───────────────────────────────────┐                     │
        │      LLM Synthesis (Nhẹ & Nhanh)  │                     │
        │      Chỉ tốn ~850 input tokens!   │                     │
        └─────────────────┬─────────────────┘                     │
                          │                                       │
                          ▼                                       ▼
        ┌───────────────────────────────────────────────────────────────────┐
        │            Direct Fast Edge -> responder (0ms Passthrough)        │
        │      Trả về: { final_answer: Markdown, search_ctx: ... }           │
        └─────────────────────────────────┬─────────────────────────────────┘
                                          │
                                          ▼
                         Frontend Render (Chat + Rich Cards)
```

### 2.1. Phân Tầng Dữ Liệu
1. **Tier 1 — Compact ToolMessage (Dành riêng cho Agent LLM đọc):**
   * Giới hạn `page_size = 5` (áp dụng trần cứng `min(page_size, 5)` khi gọi từ agent).
   * **Field Projection:** Chỉ giữ lại 8 trường bắt buộc cho việc giới thiệu việc làm và đối chiếu thứ tự:
     - `id`: Định danh UUID để người dùng tham chiếu (*"job 1"*, *"job thứ 2"*).
     - `title`: Chức danh công việc.
     - `company`: Tên doanh nghiệp.
     - `location`: Địa điểm làm việc.
     - `employment_type`: Toàn thời gian / Bán thời gian / Thực tập.
     - `is_remote`: Boolean cờ làm việc từ xa.
     - `salary_range`: Chuỗi mức lương tóm tắt (vd: *"20 - 35 triệu"* hoặc `min_salary`, `max_salary`).
     - `required_skills`: Tối đa 5 kỹ năng chính (`job.required_skills[:5]`).
     - `description_snippet`: Rút ngắn tối đa 150 ký tự (`[:150] + "..."`).
   * **Các trường loại bỏ khỏi `ToolMessage`:** `url` (link dài), `source` (JSearch...), `published_at` (timestamp), `preferred_skills` (kỹ năng phụ dài), `experience_requirements` chi tiết.
2. **Tier 2 — Rich Metadata Card (Lưu trữ trong State & Trả về Frontend UI):**
   * Đính kèm đầy đủ `url`, `source`, `is_saved`, ngày đăng vào `search_ctx["job_cards"]` trong `AgentState`.
   * Frontend có thể nhận trực tiếp payload này qua SSE event hoặc REST API response để render nút *"Ứng tuyển ngay"*, nút bookmark *"Lưu tin"* mà LLM không cần tốn 1 token nào để đọc hay sinh lại các link URL dài dòng đó.

---

## 3. Chi Tiết Kỹ Thuật Thay Đổi Trong Codebase

### 3.1. Cập nhật Schemas (`backend/app/schemas/job.py`)
Định nghĩa schema tinh gọn chuyên dụng cho Agent:

```python
class CompactJobItem(BaseModel):
    id: uuid.UUID
    title: str
    company: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    is_remote: bool = False
    salary_range: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    description_snippet: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class CompactJobSearchResponse(BaseModel):
    items: List[CompactJobItem]
    total_items: int
    page: int
    page_size: int
    total_pages: int
```

### 3.2. Cập nhật Tầng Service (`backend/app/services/job_service.py`)
Mở rộng phương thức `search_jobs` với cờ `compact: bool = False`:
- Khi `compact=False` (REST API công khai của Web): Hoạt động như cũ, trả về `JobSearchResponse` với đầy đủ các trường và `page_size` mặc định là 20.
- Khi `compact=True` (Agent Tool):
  - Áp dụng trần phân trang: `request.page_size = min(request.page_size, 5)`.
  - Cắt `job.required_skills[:5]`.
  - Cắt `description_snippet = job.description[:150] + "..."`.
  - Định dạng `salary_range` ngắn gọn (nếu có trường lương).
  - Trả về đối tượng `CompactJobSearchResponse`.

### 3.3. Cập nhật Tool Agent (`backend/agent/tools/search_job.py`)
- Cập nhật `JobSearchToolInput`:
  - `page_size: int = Field(5, le=5, description="Number of results per page for Agent (max 5)")`.
- Trong hàm `search_jobs_in_db`:
  - Đặt `page_size = min(page_size, 5)`.
  - Gọi `JobService.search_jobs(..., request=..., compact=True)`.
  - Trả về JSON compact cho `ToolMessage`.

### 3.4. Cập nhật Trích Xuất Ngữ Cảnh (`backend/agent/agents/job_search_agent.py`)
Trong hàm `extract_search_ctx(messages)`:
- Trích xuất `result_job_ids = [str(item["id"]) for item in compact_items]`.
- Lưu trữ danh sách `items` vào `search_ctx["items"]`.
- Bảo toàn đầy đủ ngữ cảnh để các Worker tiếp theo (`analysis_agent`, `write_db_agent`) có thể phân giải chính xác các lệnh tham chiếu như *"job 1"*, *"lưu job thứ 2"*.

---

## 4. Kế Hoạch Triển Khai (Implementation Steps)

| Bước | Hạng mục thực hiện | File mã nguồn | Kết quả mong đợi |
| :---: | :--- | :--- | :--- |
| **1** | Bổ sung `CompactJobItem` và `CompactJobSearchResponse` | `backend/app/schemas/job.py` | Schema Pydantic mới sẵn sàng |
| **2** | Cập nhật `JobService.search_jobs(compact=True)` | `backend/app/services/job_service.py` | Service hỗ trợ cắt tỉa 5 jobs và snippet 150 ký tự |
| **3** | Cập nhật công cụ `search_jobs_in_db` với `page_size=5` | `backend/agent/tools/search_job.py` | ToolMessage trả về payload nhỏ gọn |
| **4** | Cập nhật `extract_search_ctx` và prompt của Agent | `backend/agent/agents/job_search_agent.py` | Đảm bảo context lưu đúng `result_job_ids` |
| **5** | Viết Unit Test kiểm thử kích thước payload | `backend/tests/test_payload_compact.py` | Đo lường chính xác dung lượng payload |
| **6** | Chạy toàn bộ Test Suite để đảm bảo 0 regression | `backend/tests/` | 100% tests passed |

---

## 5. Kế Hoạch Kiểm Thử & Tiêu Chí Nghiệm Thu (Acceptance Criteria)

1. **AC-1 (Payload Size Limit):** Khi Agent gọi `search_jobs_in_db`, số lượng phần tử trong `items` tối đa luôn bằng **5** (kể cả khi caller truyền `page_size=20`).
2. **AC-2 (Field Exclusion):** Trong `ToolMessage`, tuyệt đối không xuất hiện các trường thừa như `url`, `source`, `published_at`.
3. **AC-3 (Snippet Trimming):** Chiều dài trường `description_snippet` trong mỗi item không vượt quá 155 ký tự (150 ký tự + dấu `"..."`).
4. **AC-4 (Token Consumption):** Lượng input token của lượt tổng hợp câu trả lời trong `job_search_agent` giảm $\ge 70\%$ so với trước tối ưu.
5. **AC-5 (Backward Compatibility):** Endpoint REST API `POST /api/v1/jobs/search` vẫn trả về đầy đủ `JobSearchResponse` (20 jobs, full fields) cho giao diện người dùng web duyệt tin tuyển dụng.
6. **AC-6 (Test Suite):** Toàn bộ các kiểm thử hồi quy (`test_api.py`, `test_memory.py`, `test_analysis.py`, `test_direct_edge.py`) đều pass 100%.
