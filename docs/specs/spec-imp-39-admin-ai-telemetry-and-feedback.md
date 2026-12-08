# Đặc Tả Kỹ Thuật Chi Tiết: Giám Sát Chatbot AI, Telemetry Nội Bộ, HITL Analytics & Phản Hồi Người Dùng — Full-Stack (`IMP-39`)

- **Mã đặc tả (Spec ID):** `SPEC-IMP-39-ADMIN-AI-TELEMETRY-FEEDBACK`
- **Hạng mục lộ trình:** `IMP-39` (kèm màn hình `/admin/ai-monitoring` của `IMP-41`) trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
- **Tài liệu liên kết:**
  - Tổng quan Admin: [spec-admin-portal-and-rbac.md](file:///d:/JobAgent/docs/specs/spec-admin-portal-and-rbac.md)
  - Nền tảng RBAC/Audit (`IMP-35` — `DONE`): [spec-imp-35-admin-rbac-and-audit.md](file:///d:/JobAgent/docs/specs/spec-imp-35-admin-rbac-and-audit.md)
  - Admin Dashboard & Users (`IMP-36` — `DONE`): [spec-imp-36-admin-dashboard-and-users.md](file:///d:/JobAgent/docs/specs/spec-imp-36-admin-dashboard-and-users.md)
  - Admin Jobs (`IMP-37` — `DONE`): [spec-imp-37-admin-jobs-lifecycle-and-dedup.md](file:///d:/JobAgent/docs/specs/spec-imp-37-admin-jobs-lifecycle-and-dedup.md)
  - Admin CV Processing (`IMP-38` — `DONE`): [spec-imp-38-admin-cv-processing-and-retry.md](file:///d:/JobAgent/docs/specs/spec-imp-38-admin-cv-processing-and-retry.md)
- **Yêu cầu chức năng & Use Case:** `FR-049`, `FR-054` / `UC-18`
- **Migration nối tiếp:** `0005_add_cv_diagnostics_columns` $\rightarrow$ **`0006_add_ai_agent_logs_table`** (nâng tổng số bảng hoạt động lên **16 bảng**)
- **Ngày tạo:** 2026-12-02
- **Trạng thái:** `DONE` *(Backend + Migration `0006` + Frontend `/admin/ai-monitoring` & Feedback UI + 162/162 pytest + Chrome verified)*

---

## 1. Mục Tiêu & Nguyên Tắc Thiết Kế Bắt Buộc

`IMP-39` hoàn thiện mảnh ghép cuối cùng của **Tầng 1 (Core Admin)** — giúp Admin đo lường chính xác lưu lượng, chi phí token, độ trễ (`avg` / `P50` / `P95`), tỷ lệ lỗi theo từng nhà cung cấp LLM (gồm `9router`, `gemini`, `openai`, `openrouter`, `anthropic`, `groq`, `mistral`, `mock`), tỷ lệ xác nhận HITL và mức độ hài lòng thực tế (`UP` / `DOWN`) của người dùng đối với **`Chatbot AI`**, đồng thời kích hoạt khối `telemetry` thực tế trên Dashboard `IMP-36`.

### 3 Nguyên tắc bất biến
1. **Quyền riêng tư tuyệt đối (Privacy-First):**
   - Bảng `ai_agent_logs` **tuyệt đối KHÔNG lưu nội dung tin nhắn người dùng (`query`), câu trả lời thô (`final_answer`), văn bản CV hay đối số tool chứa dữ liệu nhạy cảm**.
   - Chỉ lưu metadata vận hành: `route_type`, `command_or_intent`, `llm_provider`, `llm_model`, danh sách `tool_calls` rút gọn (`name`, `status`, `duration_ms`), số token, `latency_ms`, mã lỗi kỹ thuật, trạng thái HITL (`APPROVED`/`CANCELLED`) và đánh giá `UP`/`DOWN` (+ góp ý tùy chọn do chính người dùng chủ động gửi).
2. **Không làm chậm hoặc làm lỗi đường nóng (`Non-Blocking & Fail-Safe Hot Path`):**
   - Mọi thao tác ghi `ai_agent_logs` dùng **DB session độc lập** (`SessionLocal`, tương tự `SystemLogService`) và bọc `try/except` an toàn. Nếu ghi telemetry gặp sự cố, phản hồi `Chatbot AI` cho ứng viên vẫn hoàn tất bình thường và không bị rollback.
   - Chi phí đo đạc trên đường nóng `< 10ms` (chỉ đọc thời gian bằng `time.perf_counter()` và thu thập callback trong bộ nhớ).
3. **Không đếm trùng HITL (`Single Source of Truth for HITL Analytics`):**
   - Lượt `POST /api/v1/agent/chat` bị dừng bởi `interrupt()` ghi `status = "INTERRUPTED"`, `hitl_decision = "PENDING"`, `hitl_tool_name = <tool>`.
   - Lượt `POST /api/v1/agent/resume` ghi bản ghi `route_type = "hitl_resume"` với `hitl_decision = "APPROVED"` hoặc `"CANCELLED"` và `hitl_tool_name = <tool>`. Thống kê tỷ lệ duyệt HITL tính trực tiếp trên các bản ghi có `hitl_decision IN ('APPROVED', 'CANCELLED')` để đảm bảo chính xác tuyệt đối.

---

## 2. Thiết Kế Cơ Sở Dữ Liệu & Alembic Migration (`0006`)

### 2.1. Bảng mới `ai_agent_logs` ([backend/app/models/ai_log.py](file:///d:/JobAgent/backend/app/models/ai_log.py))

```python
class AIRouteType(str, Enum):
    SLASH = "slash"
    GRAPH_STATEFUL = "graph_stateful"
    GRAPH_STATELESS = "graph_stateless"
    HITL_RESUME = "hitl_resume"


class AIExecutionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    INTERRUPTED = "INTERRUPTED"
    ERROR = "ERROR"


class AIErrorType(str, Enum):
    RATE_LIMIT_429 = "RATE_LIMIT_429"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    INVALID_STRUCTURED_OUTPUT = "INVALID_STRUCTURED_OUTPUT"
    TOOL_ERROR = "TOOL_ERROR"
    HITL_VALIDATION_ERROR = "HITL_VALIDATION_ERROR"
    GRAPH_ERROR = "GRAPH_ERROR"
```

| Tên cột | Kiểu SQLAlchemy | Ràng buộc / Index | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `Column(Uuid, primary_key=True, default=uuid.uuid4)` | `PK` | Mã bản ghi telemetry (`log_id` trả kèm trong `ChatResponse`) |
| `request_id` | `Column(String(64), nullable=True, index=True)` | `INDEX` | Khớp `X-Request-ID` từ middleware (`IMP-35`) |
| `thread_id` | `Column(String(128), nullable=True, index=True)` | `INDEX` | Mã phiên hội thoại (`NULL` nếu Guest stateless) |
| `user_id` | `Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)` | `FK`, `INDEX` | `NULL` nếu khách chưa đăng nhập |
| `route_type` | `Column(String(32), nullable=False, index=True)` | `NOT NULL`, `INDEX` | `slash` \| `graph_stateful` \| `graph_stateless` \| `hitl_resume` |
| `command_or_intent` | `Column(String(64), nullable=True, index=True)` | `INDEX` | Vd: `/search`, `/match`, `/cv`, `natural_chat`, `save_job` |
| `llm_provider` | `Column(String(32), nullable=True, index=True)` | `INDEX` | `9router`, `gemini`, `openai`, `openrouter`, `anthropic`, `groq`, `mistral`, `mock`, `deterministic` |
| `llm_model` | `Column(String(128), nullable=True)` | `NULL` | Tên model thực tế (vd `gemini-2.5-flash`, model của `9router`) |
| `tool_calls` | `Column(JsonType, nullable=False, default=list)` | `NOT NULL` | Danh sách rút gọn `[{"name": str, "status": "ok"\|"error", "duration_ms": int}]` |
| `input_tokens` | `Column(Integer, nullable=True)` | `NULL` | Tổng prompt tokens trong lượt gọi |
| `output_tokens` | `Column(Integer, nullable=True)` | `NULL` | Tổng completion tokens trong lượt gọi |
| `total_tokens` | `Column(Integer, nullable=True)` | `NULL` | Tổng tokens (`input_tokens + output_tokens`) |
| `latency_ms` | `Column(Integer, nullable=False, default=0)` | `NOT NULL` | Tổng thời gian thực thi lượt gọi (ms, tối thiểu `1`) |
| `status` | `Column(String(32), nullable=False, index=True)` | `NOT NULL`, `INDEX` | `SUCCESS` \| `INTERRUPTED` \| `ERROR` |
| `error_type` | `Column(String(64), nullable=True, index=True)` | `INDEX` | Phân loại lỗi chuẩn hóa (`AIErrorType`) |
| `error_message` | `Column(Text, nullable=True)` | `NULL` | Thông điệp lỗi kỹ thuật đã cắt $\le 1000$ ký tự & redact bí mật |
| `hitl_tool_name` | `Column(String(64), nullable=True, index=True)` | `INDEX` | Tên công cụ nhạy cảm (`save_job`, `unsave_job`, `update_user_profile_by_id`) |
| `hitl_decision` | `Column(String(32), nullable=True, index=True)` | `INDEX` | `PENDING` \| `APPROVED` \| `CANCELLED` |
| `feedback_rating` | `Column(String(16), nullable=True, index=True)` | `INDEX` | `UP` \| `DOWN` |
| `feedback_comment` | `Column(String(500), nullable=True)` | `NULL` | Góp ý ngắn tùy chọn khi người dùng bấm đánh giá |
| `feedback_at` | `Column(DateTime(timezone=True), nullable=True)` | `NULL` | Thời điểm gửi/cập nhật đánh giá |
| `langsmith_run_url` | `Column(String(512), nullable=True)` | `NULL` | Đường dẫn run LangSmith (chỉ điền nếu tracing bật) |
| `created_at` | `Column(DateTime(timezone=True), nullable=False, index=True)` | `NOT NULL`, `INDEX` | Thời điểm ghi nhận (UTC) |

- Migration: `backend/alembic/versions/0006_add_ai_agent_logs_table.py` (`revision = "0006_add_ai_agent_logs_table"`, `down_revision = "0005_add_cv_diagnostics_columns"`), dùng `JsonType` tương thích kép SQLite (`JSON`) & PostgreSQL (`JSONB`), kèm đầy đủ index và `downgrade()` sạch sẽ.
- Đăng ký import `AIAgentLog` trong `backend/app/models/__init__.py` và `backend/alembic/env.py` (tự động nhận qua `Base.metadata`).

---

## 3. Kiến Trúc Thu Thập Telemetry & Gắn Vào `AgentChatService`

### 3.1. Bộ thu thập LangChain Callback (`backend/app/services/ai_telemetry_service.py`)
1. **`AITelemetryCallback(BaseCallbackHandler)`:**
   - Gắn vào `config["callbacks"] = [telemetry_cb]` khi gọi `runner.invoke(...)` hoặc `stateless.invoke(...)`.
   - `on_llm_end(response)`: Cộng dồn `input_tokens`, `output_tokens`, `total_tokens` từ `AIMessage.usage_metadata` (chuẩn LangChain v0.3/v1 cho Gemini, OpenAI, Anthropic, Groq, Mistral, OpenRouter, **9Router**) và fallback sang `response.llm_output.get("token_usage")`; đọc tên model thực tế nếu có (`response_metadata.get("model_name")`).
   - `on_tool_start` / `on_tool_end` / `on_tool_error`: Đo `duration_ms` của từng tool, ghi `{"name": tool_name, "status": "ok" | "error", "duration_ms": int}` (không lưu raw args/output để bảo vệ quyền riêng tư).
   - `on_llm_error`: Ghi nhận ngoại lệ gần nhất để phân loại `AIErrorType` (`429` $\rightarrow$ `RATE_LIMIT_429`, `timeout`/`timed out` $\rightarrow$ `LLM_TIMEOUT`, `validation`/`pydantic`/`json` $\rightarrow$ `INVALID_STRUCTURED_OUTPUT`, khác $\rightarrow$ `GRAPH_ERROR`).
2. **`resolve_active_llm_metadata()`:**
   - Trả `(canonical_provider, resolved_model)` dựa trên cấu hình thực tế từ `app.integrations.llm.llm` (hỗ trợ đầy đủ `9router` + `NINEROUTER_MODEL`, `gemini`, `openai`, `openrouter`, `anthropic`, `groq`, `mistral`, `mock`).
   - Với các lệnh tắt tất định không gọi LLM (như `/saved`, `/profile`, `/help`, `/clear`), ghi `llm_provider = "deterministic"`, `llm_model = None`.
3. **`AITelemetryService.record_log(...) -> Optional[uuid.UUID]`:**
   - Mở session độc lập (`session_factory or SessionLocal`), tạo bản ghi `AIAgentLog`, áp dụng `sanitize_audit_payload` cho `tool_calls` và cắt ngắn `error_message` $\le 1000$ ký tự, `commit()`, trả về `entry.id` để gắn vào `ChatResponse.log_id`.
   - Nếu có lỗi DB nội bộ: chỉ `logger.warning(...)` và trả `None` — **không bao giờ làm gián đoạn phản hồi chat**.

### 3.2. Điểm gắn trong `AgentChatService` ([agent_chat_service.py](file:///d:/JobAgent/backend/app/services/agent_chat_service.py)) & [agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py)
- Bổ sung `request_id: Optional[str] = None` truyền từ `getattr(http_request.state, "request_id", None)` vào `AgentChatService.handle_chat` và `AgentChatService.resume_action`.
- Bổ sung `log_id: Optional[str] = None` vào `ChatResponse` ([schemas/agent.py](file:///d:/JobAgent/backend/app/schemas/agent.py)) và `ResumeResponse`:
  - Trong `handle_chat`: đo `started_at = time.perf_counter()`, xác định `route_type` (`slash` | `graph_stateful` | `graph_stateless`), `command_or_intent`, `status` (`INTERRUPTED` nếu có `pending_action` hoặc `clarify_data`, `ERROR` nếu bắt ngoại lệ fallback, ngược lại `SUCCESS`), `hitl_tool_name`/`hitl_decision="PENDING"` nếu có `pending_action`. Ghi `AIAgentLog` và gán `response.log_id = str(log_id)` **trước khi** `ChatHistoryService.record_turn(...)` lưu `response_payload` xuống `conversation_messages` (nhờ vậy khi người dùng mở lại lịch sử hội thoại cũ vẫn giữ nguyên `log_id`!).
  - Trong `resume_action`: đo thời gian, lấy `hitl_tool_name` từ `pending_action` trước khi thực thi/hủy, ghi `AIAgentLog(route_type="hitl_resume", hitl_tool_name=..., hitl_decision="APPROVED" if confirmed else "CANCELLED", status="SUCCESS" | "ERROR", error_type=...)` trong khối `finally` (ngay cả khi tool trả `400 BadRequestError` hay `500 InternalServerError`), và trả `log_id` trong `ResumeResponse`.

### 3.3. Kích hoạt Telemetry thật trên `AdminDashboardService` (`IMP-36`)
- Trong [admin_dashboard_service.py](file:///d:/JobAgent/backend/app/services/admin_dashboard_service.py), thay khối placeholder `AdminAITelemetrySummary(enabled=False)` bằng truy vấn thật từ `ai_agent_logs` trong cửa sổ `window_start..now`:
  - `enabled = True`
  - `total_tokens = sum(total_tokens)` (mặc định `0`)
  - `avg_latency_ms = round(avg(latency_ms), 1)` (hoặc `0.0` khi chưa có lượt gọi)
  - `p95_latency_ms = compute_percentile(latencies, 95)` (tính trong Python trên mảng đã sắp xếp để đồng nhất SQLite & PostgreSQL)
  - `error_rate_pct = round((error_calls / total_calls) * 100.0, 1)` (hoặc `0.0` khi `total_calls == 0`)

---

## 4. Hợp Đồng REST API & Schemas (`backend/app/schemas/admin_ai.py`)

### 4.1. User Feedback API (Dưới `agent.py`, mở cho User đăng nhập & Guest hợp lệ)
| Method & Endpoint | Auth | Request | Response (`200 OK`) |
| :--- | :--- | :--- | :--- |
| `POST /api/v1/agent/feedback` | `get_current_user_optional` | `{"log_id": UUID, "rating": "UP"\|"DOWN", "comment": Optional[str] (<=500)}` | `{"log_id": UUID, "rating": "UP"\|"DOWN", "comment": Optional[str], "feedback_at": datetime, "message": str}` |

- **Kiểm tra quyền sở hữu (IDOR Protection):**
  - Không tìm thấy `log_id` $\rightarrow$ `404 NotFoundError`.
  - Nếu `log.user_id is not None`: bắt buộc `current_user` đã đăng nhập (`401`) và `current_user.id == log.user_id` (`403 ForbiddenError`).
  - Nếu `log.user_id is None` (lượt chat chế độ khách): cho phép gửi đánh giá bằng chính `log_id` UUID v4 đã nhận.
  - Cho phép người dùng cập nhật lại (vd đổi từ `UP` sang `DOWN` hoặc bổ sung `comment`).

### 4.2. Admin AI Monitoring APIs (Dưới `admin_router`, bảo vệ bởi `Depends(require_admin)`)
| Method & Endpoint | Query Params | Response (`200 OK`) |
| :--- | :--- | :--- |
| `GET /api/v1/admin/ai/metrics` | `days: 7 \| 30` (dùng `IntEnum`, mặc định `7`), `provider: Optional[str]` | `AdminAIMetricsResponse` gồm: `summary` (`total_calls`, `success_calls`, `interrupted_calls`, `error_calls`, `error_rate_pct`, `total_input_tokens`, `total_output_tokens`, `total_tokens`, `avg_latency_ms`, `p50_latency_ms`, `p95_latency_ms`), `by_provider[]`, `by_route[]`, `error_breakdown[]`, `hitl_analytics` (`total_decisions`, `approved_count`, `cancelled_count`, `approval_rate_pct`, `by_tool[]`), `feedback_analytics` (`total_feedback`, `up_count`, `down_count`, `satisfaction_rate_pct`), `daily_trends[]` (`window_days` điểm liên tục) |
| `GET /api/v1/admin/ai/logs` | `page`, `page_size (1..100)`, `days (1..90)`, `status`, `route_type`, `llm_provider`, `error_type`, `hitl_decision`, `feedback_rating`, `search` (khớp `request_id` / `thread_id` / `command_or_intent` / `user.email`), `sort_by` (`created_at` \| `latency_ms` \| `total_tokens`), `sort_order` | `AdminAILogListResponse` (`items[]` Privacy-First kèm `user_email`, `tool_calls`, tokens, latency, `hitl_tool_name`, `hitl_decision`, `feedback_rating`, `feedback_comment`, `langsmith_run_url`, phân trang) |

---

## 5. Đặc Tả Giao Diện Frontend (Admin `/admin/ai-monitoring` & Candidate Feedback)

### 5.1. Phản hồi `UP` / `DOWN` trong `ChatbotDrawer.tsx` (Ứng viên)
- Dưới mỗi bong bóng trả lời của **`Chatbot AI`** có `msg.response?.log_id` (bỏ qua tin nhắn chào mừng mặc định):
  - Hiển thị 2 nút nhỏ tối giản (`ThumbsUp`, `ThumbsDown`) theo phong cách Modern SaaS (không màu neon).
  - Bấm `ThumbsUp` gửi ngay `POST /api/v1/agent/feedback` với `rating: "UP"` và đánh dấu trạng thái đã chọn.
  - Bấm `ThumbsDown` gửi `rating: "DOWN"` và mở tùy chọn nhập góp ý ngắn 1 dòng (nút gửi bổ sung `comment` không bắt buộc).
  - Lưu trạng thái đã đánh giá vào state tin nhắn để tránh bấm trùng lặp ngoài ý muốn.

### 5.2. Màn hình `/admin/ai-monitoring` ([AdminAIMonitoringView.tsx](file:///d:/JobAgent/frontend/src/components/admin/AdminAIMonitoringView.tsx))
- Kích hoạt mục **`Giám sát Chatbot AI`** (`/admin/ai-monitoring`) trong [AdminLayout.tsx](file:///d:/JobAgent/frontend/src/components/admin/AdminLayout.tsx) (gỡ trạng thái disabled & nhãn *"Sắp ra mắt"* — hoàn tất **5/5 màn hình Quản trị cốt lõi**).
- Nâng cấp thẻ **"Hoạt động Chatbot AI"** trên [AdminDashboardView.tsx](file:///d:/JobAgent/frontend/src/components/admin/AdminDashboardView.tsx) hiển thị `total_tokens`, `p95_latency_ms` và `error_rate_pct` khi `telemetry.enabled === true`.
- Bố cục `AdminAIMonitoringView.tsx` chuẩn Modern SaaS (Trắng – Đen – Xám + `#2E51A2`):
  1. **Header & Bộ chọn nhanh:** Chuyển đổi `7 ngày` / `30 ngày`, lọc theo nhà cung cấp (`Tất cả`, `9router`, `gemini`, `openai`, `openrouter`, `anthropic`, `groq`, `mistral`, `deterministic`) và nút Làm mới.
  2. **Banner Quyền riêng tư:** Khẳng định màn hình chỉ ghi nhận chỉ số hiệu năng, token, công cụ gọi, HITL và đánh giá — không lưu hay hiển thị nội dung hội thoại cá nhân của ứng viên.
  3. **Hàng 4 thẻ KPI:**
     - *Tổng lượt gọi & tỷ lệ lỗi* (`total_calls`, `error_rate_pct%`, `interrupted_calls`).
     - *Tổng token tiêu thụ* (`total_tokens`, tách `input` / `output`).
     - *Độ trễ phản hồi* (`P50` & `P95` ms, kèm trung bình `avg_latency_ms`).
     - *Chất lượng & HITL* (Tỷ lệ hài lòng `UP%` từ `total_feedback` đánh giá + Tỷ lệ duyệt HITL `approval_rate_pct%`).
  4. **Hàng Biểu đồ & Thống kê phân rã (2 cột Recharts):**
     - *Biểu đồ xu hướng theo ngày:* Lượt gọi, lượt lỗi và token theo từng ngày trong cửa sổ `7`/`30` ngày.
     - *Phân bố theo Nhà cung cấp & HITL / Feedback:* Bảng/thanh so sánh từng provider (`9router`, `gemini`,...), breakdown mã lỗi LLM và thanh tỷ lệ `APPROVED` vs `CANCELLED` theo từng tool nhạy cảm (`save_job`, `unsave_job`, `update_user_profile_by_id`).
  5. **Bảng tra cứu `ai_agent_logs` + Slide-Over Chi tiết Kỹ thuật:**
     - Thanh lọc: ô tìm kiếm (`request_id`, `thread_id`, email, lệnh), `status`, `route_type`, `llm_provider`, `hitl_decision`, `feedback_rating`, `sort_by`.
     - Bấm **`Chi tiết`** mở `slideover-panel` bên phải hiển thị đầy đủ timeline `tool_calls` (tên tool + trạng thái + ms), phân tách `input`/`output`/`total` tokens, `error_type` & `error_message`, đánh giá & góp ý người dùng, và nút mở `langsmith_run_url` (nếu có).

---

## 6. Bản Đồ File Triển Khai (`IMP-39`)

| STT | File | Hành động | Nội dung chính |
| :-: | :--- | :---: | :--- |
| 1 | `backend/app/models/ai_log.py` & `app/models/__init__.py` | **Mới / Sửa** | Model `AIAgentLog` + enums `AIRouteType`, `AIExecutionStatus`, `AIErrorType` |
| 2 | `backend/alembic/versions/0006_add_ai_agent_logs_table.py` | **Mới** | Migration tạo bảng `ai_agent_logs` (nâng từ `0005`, tổng 16 bảng) |
| 3 | `backend/app/services/ai_telemetry_service.py` | **Mới** | `AITelemetryCallback`, `AITelemetryService` (session độc lập, percentile P50/P95, metrics, logs, feedback) |
| 4 | `backend/app/schemas/agent.py`, `app/services/agent_chat_service.py`, `app/api/v1/agent.py` | Sửa | Trả `log_id` trên `ChatResponse`/`ResumeResponse`, gắn callback/đo latency/HITL, thêm `POST /api/v1/agent/feedback` |
| 5 | `backend/app/schemas/admin_ai.py`, `app/api/v1/admin/ai_monitoring.py`, `admin/__init__.py` | **Mới / Sửa** | Schemas & 2 endpoints `GET /api/v1/admin/ai/metrics` và `GET /api/v1/admin/ai/logs` |
| 6 | `backend/app/services/admin_dashboard_service.py` | Sửa | Bật `AdminAITelemetrySummary(enabled=True)` với `total_tokens`, `avg_latency_ms`, `p95_latency_ms`, `error_rate_pct` thật |
| 7 | `backend/tests/test_admin_imp39.py` & `test_imp48_imp49.py` | **Mới / Sửa** | Kiểm thử toàn diện `AC-1`..`AC-6` + xác minh bảng `ai_agent_logs` ở Alembic smoke test (16 bảng) |
| 8 | `frontend/src/types/api.ts`, `services/api.ts`, `ChatbotDrawer.tsx`, `AdminDashboardView.tsx`, `AdminAIMonitoringView.tsx`, `AdminLayout.tsx` | **Mới / Sửa** | Nút đánh giá `UP`/`DOWN` trong chat, mở khóa `/admin/ai-monitoring`, biểu đồ Recharts, bảng log + slide-over kỹ thuật |

---

## 7. Tiêu Chí Nghiệm Thu (`IMP-39` Acceptance Criteria)

1. **AC-1 (RBAC & Privacy-First):** Guest (`401`) và User (`403`) bị chặn trên `GET /admin/ai/metrics` và `GET /admin/ai/logs`; toàn bộ phản hồi API và bảng `ai_agent_logs` tuyệt đối không lưu hay trả về nội dung câu hỏi/câu trả lời chat của người dùng.
2. **AC-2 (End-to-End Telemetry Capture & Fail-Safe):** Mọi lượt `POST /api/v1/agent/chat` (cả slash, stateful graph, guest stateless, lỗi ngoại lệ) và `POST /api/v1/agent/resume` đều sinh bản ghi `ai_agent_logs` đầy đủ `route_type`, `llm_provider` (bao gồm `9router`), `latency_ms >= 1`, `tool_calls`, tokens và trả về `log_id`; khi giả lập lỗi DB trong `AITelemetryService`, `POST /api/v1/agent/chat` vẫn trả `200 OK` bình thường.
3. **AC-3 (HITL & Provider Metrics Accuracy):** `GET /api/v1/admin/ai/metrics?days=7|30` tính đúng `p50_latency_ms`, `p95_latency_ms`, `error_rate_pct`, phân rã `by_provider` (gồm `9router`), `error_breakdown`, `hitl_analytics` (`APPROVED` vs `CANCELLED` không đếm trùng) và đúng `7`/`30` điểm `daily_trends` liên tục (giá trị `days` ngoài `7|30` trả `422`).
4. **AC-4 (User Feedback & IDOR Protection):** `POST /api/v1/agent/feedback` cho phép chủ sở hữu gửi/cập nhật `UP`/`DOWN` + `comment`, chặn user khác cập nhật log của nhau (`403`), chặn Guest sửa log của user đăng nhập (`401`), và phản ánh ngay vào `feedback_analytics`.
5. **AC-5 (Dashboard Integration):** `GET /api/v1/admin/dashboard/overview` trả `kpis.ai_activity.telemetry.enabled == True` cùng số liệu thực tế (`total_tokens`, `avg_latency_ms`, `p95_latency_ms`, `error_rate_pct`).
6. **AC-6 (Quality Gates & Chrome UI):** Toàn bộ `pytest` PASS 100% (gồm Alembic `0006` upgrade/downgrade 16 bảng), `npm run build` 0 lỗi, kiểm chứng trực tiếp nút `UP`/`DOWN` trong `ChatbotDrawer` và trang `/admin/ai-monitoring` trên Chrome không lỗi console/layout.
