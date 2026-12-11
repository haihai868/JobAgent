# Đặc Tả Kỹ Thuật Chi Tiết: Streaming Phản Hồi & Trạng Thái Xử Lý Qua SSE cho Chatbot AI (`IMP-26`)

- **Mã đặc tả (Spec ID):** `SPEC-IMP-26-SSE-AGENT-STREAMING`
- **Hạng mục lộ trình:** `IMP-26` (Mục 2.8 trong [Architecture Review & Optimization.md](file:///d:/JobAgent/docs/Architecture%20Review%20&%20Optimization.md)) tại [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
- **Tài liệu liên kết:**
  - Tổng quan tối ưu kiến trúc: [Architecture Review & Optimization.md](file:///d:/JobAgent/docs/Architecture%20Review%20&%20Optimization.md)
  - Telemetry AI Agent & Feedback (`IMP-39` — `DONE`): [spec-imp-39-admin-ai-telemetry-and-feedback.md](file:///d:/JobAgent/docs/specs/spec-imp-39-admin-ai-telemetry-and-feedback.md)
  - Smart Job Resolver (`IMP-15B` — `DONE`): [spec-imp-15b-smart-slash-job-resolver.md](file:///d:/JobAgent/docs/specs/spec-imp-15b-smart-slash-job-resolver.md)
- **Yêu cầu chức năng:** `FR-030`, `FR-032`, `FR-049` (TTFT Telemetry)
- **Migration nối tiếp:** `0006_add_ai_agent_logs_table` $\rightarrow$ **`0007_add_ai_log_ttft_ms`** (bổ sung cột `ttft_ms` vào bảng `ai_agent_logs`; giữ nguyên tổng **16 bảng** hoạt động)
- **Ngày tạo:** 2026-12-11
- **Trạng thái:** `DONE` *(Backend SSE + Migration `0007` + Frontend Stream/Stop UX + Admin TTFT UI + 207/207 pytest + `npm run build` OK + Chrome verified)*

---

## 1. Tổng Quan & Mục Tiêu (Overview & Goals)

### 1.1. Bối cảnh & Bài toán
Hiện tại `POST /api/v1/agent/chat` vận hành theo mô hình Request–Response đồng bộ (blocking). Với các truy vấn qua LangGraph, tìm kiếm việc làm trên web (Tavily + bóc tách JD), hoặc phân tích Hybrid LLM Tầng 2 (`/match`, `/gap`, `/compare`, `/cv`), người dùng phải nhìn trạng thái chờ cố định suốt **2.8 – 6.0 giây** trước khi toàn bộ kết quả xuất hiện cùng lúc.

### 1.2. Mục tiêu thiết kế
1. **Giảm thời gian phản hồi cảm nhận đầu tiên (`TTFT < 400ms`):** Người dùng nhận được sự kiện trạng thái xử lý hoặc token đầu tiên gần như tức thì sau khi gửi tin nhắn.
2. **Minh bạch tiến trình đa bước:** Hiển thị đúng chặng đang chạy (*tìm kiếm trên web*, *chấm điểm phù hợp*, *tối ưu CV bằng AI*...) bằng ngôn ngữ tự nhiên tiếng Việt, tuyệt đối không lộ thuật ngữ kỹ thuật nội bộ.
3. **Đo lường `TTFT` thực tế (`IMP-39` Extension):** Bổ sung cột `ttft_ms` (`Time-To-First-Token/Event`) vào `ai_agent_logs` qua migration `0007` và hiển thị chỉ số `TTFT P50 / P95` trên màn hình Admin `/admin/ai-monitoring`.
4. **Kiểm soát hủy tác vụ (Stop Generation):** Cho phép người dùng dừng tạo phản hồi giữa chừng an toàn cả ở Frontend và Backend mà không làm hỏng bộ nhớ hội thoại (`SqliteSaver` / `ConversationThread`).

### 1.3. Phạm vi & Ranh giới hệ thống (Scope & Boundaries)
- **Áp dụng SSE Streaming (`POST /api/v1/agent/chat/stream`) cho:** Toàn bộ **Chatbot AI (`ChatbotDrawer`)**, bao phủ cả **chat tự nhiên qua LangGraph** và **toàn bộ Slash commands**.
- **Giữ nguyên Blocking JSON cho:**
  - `POST /api/v1/agent/chat`: giữ nguyên hành vi và contract hiện tại để bảo đảm tương thích ngược, bộ test tự động hiện có (`pytest`) và bộ đánh giá AI (`IMP-33C` / `run_chatbot_eval.py`).
  - `POST /api/v1/agent/resume`: thao tác duyệt/hủy HITL thực thi tức thì hoặc theo bước xác nhận, tiếp tục trả JSON chuẩn.
  - Các API REST màn hình `JobsView`, `SavedJobsView`, `CVsView`, `ProfileView` (`/jobs/search`, `/analysis/*`, `/cvs`): giữ nguyên REST JSON độc lập.

---

## 2. Phân Loại 4 Nhóm Luồng & Ma Trận Các Trường Hợp Cần Streaming

Hệ thống áp dụng chiến lược **Hybrid 2 lớp chuẩn xác** cho Chatbot AI: **chỉ stream token thật** ở những bước LLM sinh văn bản tự do cho người dùng; phát **`status` chi tiết theo từng chặng** ở các tác vụ có cấu trúc/phân tích nặng; và **trả thẳng `final_result`** không giả lập gõ chữ cho lệnh tức thì.

| Nhóm | Bản chất tác vụ | Các trường hợp cụ thể trong Chatbot AI | Cơ chế SSE phát ra | Ghi chú kỹ thuật |
| :--- | :--- | :--- | :--- | :--- |
| **Nhóm A**<br>*Stream `status` + `token` thật từ LLM* | LLM sinh trực tiếp câu văn trả lời cho người dùng | 1. **`responder`** ([responder.py](file:///d:/JobAgent/backend/agent/agents/responder.py)): chat tự do, chào hỏi, tư vấn nghề nghiệp/CV chung, tổng hợp `is_multi_intent=True`, câu thông báo lỗi thân thiện.<br>2. **`job_search`** ([job_search_agent.py](file:///d:/JobAgent/backend/agent/agents/job_search_agent.py)): câu trả lời Hỏi–Đáp trên kết quả tìm kiếm hoặc tóm tắt danh sách khi đi qua LLM tổng hợp (nhánh không fast-format).<br>3. **`analysis` (Profile Review)**: nhánh `_synthesize_profile_review` khi người dùng hỏi *"đánh giá hồ sơ/profile của tôi"* (không kèm job mục tiêu). | `status` khởi đầu / từng bước $\rightarrow$ nhiều `token` liên tiếp $\rightarrow$ `final_result` $\rightarrow$ `done` | • Phải lọc chặt `tool_call_chunks` và output trung gian.<br>• Tái sử dụng `tags=["final_answer"]` và tag cho phép stream ở `job_search` / `analysis` review. |
| **Nhóm B**<br>*Stream `status` đa chặng + `final_result` chứa Rich Card* | Xử lý đường ống đa bước (Tavily / Hybrid LLM Tầng 2 trả JSON có cấu trúc để render Card, câu dẫn ngắn) | 1. **`/websearch` & tool `search_jobs_on_web`**: `searching_web` $\rightarrow$ `extracting_jobs`.<br>2. **`/match` & `analyze_candidate_job_match`**: `scoring_match` $\rightarrow$ `enriching_analysis`.<br>3. **`/gap` & `analyze_job_skill_gap`**: `analyzing_gap` $\rightarrow$ `enriching_analysis`.<br>4. **`/compare` & `compare_multiple_jobs`**: `comparing_jobs` $\rightarrow$ `enriching_analysis`.<br>5. **`/cv` & `generate_cv_draft_tool`**: `drafting_cv` $\rightarrow$ `enriching_cv` $\rightarrow$ `validating_ats`. | Chuỗi `status` cập nhật từng chặng theo tiến độ thực tế $\rightarrow$ `final_result` (đầy đủ `fit_analysis` / `skill_gap_analysis` / `job_comparison` / `cv_draft` / `job_picker`) $\rightarrow$ `done` | • **Tuyệt đối không** dùng LLM stream chữ ở `with_structured_output` Tầng 2.<br>• **Không** giả lập typing effect (fake typewriter) cho câu dẫn ngắn. |
| **Nhóm C**<br>*HITL & Clarify (`interrupt()`)* | Tạm dừng đồ thị chờ người dùng xác nhận thao tác DB hoặc bổ sung tiêu chí thiếu | 1. **`write_db_agent` $\rightarrow$ `write_confirm`**: lưu việc làm (`save_job`), hủy lưu (`unsave_job`), cập nhật hồ sơ (`update_user_profile_by_id`).<br>2. **`clarify`**: thiếu địa điểm/cấp độ/kỹ năng khi tìm kiếm hoặc cập nhật hồ sơ. | `status` (*"Đang chuẩn bị thao tác cần xác nhận..."* / *"Đang kiểm tra thông tin cần thiết..."*) $\rightarrow$ `final_result` (chứa `pending_action` hoặc `clarify_data`) $\rightarrow$ `done` (`status="INTERRUPTED"`) | • Tuân thủ tuyệt đối nguyên tắc **HITL Safety** trong `AGENTS.md`.<br>• Khi phát `final_result` bị `interrupt()`, không tạo thêm LLM call thừa. |
| **Nhóm D**<br>*Lệnh tức thì (`< 50ms`) & Chế độ Mock* | Truy vấn DB/Cache thuần hoặc kiểm thử offline | 1. Lệnh tức thì: `/search` (DB thuần `< 30ms`), `/profile`, `/saved`, `/memory`, `/clear`, `/help`.<br>2. Trạng thái không cấu hình LLM thật (`LLM_PROVIDER=mock`).<br>3. Fast-format danh sách việc làm không qua LLM tổng hợp. | Phát thẳng `final_result` $\rightarrow$ `done` (`0` delay thừa, không phát fake `status` hay fake `token`) | • Tránh nháy spinner vô ích cho phản hồi hoàn thành dưới `50ms`. |

### 2.1. Bảng ánh xạ nhãn `status` chuẩn hóa (Tiếng Việt, Anti-AI Slop)
Tất cả thông điệp `status.message` phải dùng tiếng Việt tự nhiên (sentence case), **không** chứa tên node nội bộ (`supervisor`, `write_db_agent`), tên hàm, hay thuật ngữ kỹ thuật (`LangGraph`, `LLM Tier 2`, `Token Budget`):

| `stage` | Thông điệp `message` hiển thị trên UI | Nơi phát sinh |
| :--- | :--- | :--- |
| `routing` | `Đang phân tích yêu cầu...` | Khi bắt đầu lượt LangGraph |
| `searching_db` | `Đang tìm kiếm việc làm phù hợp...` | Node `job_search` (khi gọi DB search) |
| `searching_web` | `Đang tìm kiếm việc làm trên web...` | `/websearch` & `search_jobs_on_web` (trước khi gọi Tavily) |
| `extracting_jobs` | `Đang chuẩn hóa danh sách việc làm...` | `WebJobExtractionService` (khi bóc tách JD từ kết quả web) |
| `resolving_job` | `Đang xác định công việc mục tiêu...` | `SmartJobResolver` (nếu cần truy vấn/fallback Saved $\rightarrow$ Random) |
| `scoring_match` | `Đang tính điểm phù hợp...` | `AnalysisService.analyze_match` (Tầng 1) |
| `analyzing_gap` | `Đang rà soát lỗ hổng kỹ năng...` | `AnalysisService.analyze_skill_gap` (Tầng 1) |
| `comparing_jobs` | `Đang so sánh các cơ hội việc làm...` | `AnalysisService.compare_multiple_jobs` (Tầng 1) |
| `enriching_analysis` | `Đang tổng hợp phân tích và khuyến nghị chi tiết...` | `AnalysisService` (Tầng 2 AI Enrichment) |
| `drafting_cv` | `Đang dựng cấu trúc CV chuẩn ATS...` | `ATSCVEngine` (Tầng 1) |
| `enriching_cv` | `Đang tối ưu nội dung kinh nghiệm và dự án...` | `ATSCVEngine` (Tầng 2 Grounded AI Rewrite) |
| `validating_ats` | `Đang kiểm định tiêu chuẩn ATS...` | `ATSComplianceValidator` |
| `preparing_confirm` | `Đang chuẩn bị thao tác cần xác nhận...` | `write_db_agent` / nhánh HITL staging |
| `checking_info` | `Đang kiểm tra thông tin cần bổ sung...` | `clarify` / nhánh thiếu tham số |
| `writing_response` | `Đang soạn phản hồi...` | `responder` (ngay trước khi stream token đầu tiên) |

---

## 3. Hợp Đồng Giao Thức SSE (`POST /api/v1/agent/chat/stream`)

### 3.1. Thông số Endpoint & Bảo mật
- **Route:** `POST /api/v1/agent/chat/stream`
- **Router:** [backend/app/api/v1/agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py)
- **Dependencies:** `Depends(rate_limit_chat)`, `Depends(get_db)`, `Depends(get_current_user)` (giống hệt `POST /api/v1/agent/chat`, bắt buộc đăng nhập — trả `401` nếu chưa xác thực).
- **Request Body:** `ChatRequest` (`query`, `thread_id`).
- **Kiểm tra quyền trước khi mở stream (`Pre-stream Guard`):** Gọi `assert_thread_access(db, effective_thread_id, current_user)` **trước** khi trả `StreamingResponse` để các lỗi `401 Unauthorized`, `403 Forbidden`, `422 ValidationError`, `429 RateLimit` trả về mã HTTP chuẩn chứ không mở SSE rỗng.
- **Response Headers bắt buộc:**
  ```http
  Content-Type: text/event-stream; charset=utf-8
  Cache-Control: no-cache, no-transform
  Connection: keep-alive
  X-Accel-Buffering: no
  X-Request-ID: <request_id>
  ```

### 3.2. Định dạng 5 loại SSE Events & Heartbeat
Mỗi sự kiện tuân theo chuẩn W3C Server-Sent Events (`event: <type>\ndata: <json>\n\n`):

1. **`event: status`** — Cập nhật dòng trạng thái xử lý hiện tại (không tích lũy thành tin nhắn):
   ```json
   {"stage": "searching_web", "message": "Đang tìm kiếm việc làm trên web..."}
   ```
2. **`event: token`** — Đoạn văn bản tăng dần (delta chunk) sinh trực tiếp từ LLM thuộc Nhóm A:
   ```json
   {"content": "Dựa trên hồ sơ hiện tại, bạn có "}
   ```
3. **`event: final_result`** — Bản kết quả hoàn chỉnh tương đương `ChatResponse` (chốt nội dung cuối cùng, toàn bộ Rich Cards, `search_context_jobs`, `log_id`, và `ttft_ms`):
   ```json
   {
     "final_answer": "...",
     "log_id": "9f1c2e...",
     "ttft_ms": 218,
     "fit_analysis": null,
     "skill_gap_analysis": null,
     "job_comparison": null,
     "cv_draft": null,
     "job_picker": null,
     "pending_action": null,
     "clarify_data": null,
     "referenced_job_ids": ["..."],
     "search_context_jobs": ["..."],
     "search_context_source": "web"
   }
   ```
4. **`event: error`** — Lỗi phát sinh trong lúc stream (sau khi SSE đã bắt đầu kết nối):
   ```json
   {"code": "STREAM_EXECUTION_ERROR", "message": "Hệ thống tạm thời gặp sự cố khi xử lý yêu cầu. Vui lòng thử lại sau giây lát."}
   ```
5. **`event: done`** — Tín hiệu đóng luồng dứt điểm (luôn là sự kiện cuối cùng khi kết nối không bị cắt đột ngột):
   ```json
   {"status": "SUCCESS", "log_id": "9f1c2e...", "ttft_ms": 218}
   ```
   Trong đó `status` $\in$ `{"SUCCESS", "INTERRUPTED", "ERROR", "CANCELLED"}`.
6. **Heartbeat Keep-Alive:** Nếu hàng đợi không có sự kiện nào trong vòng **15 giây** (khi công cụ bên ngoài phản hồi chậm), phát comment chuẩn SSE `: keep-alive\n\n` để giữ kết nối không bị proxy/browser ngắt timeout.

---

## 4. Kiến Trúc Backend & Tách Biệt Đồng Bộ / Bất Đồng Bộ

### 4.1. `ContextVar` Progress Emitter (`app/core/stream_progress.py`)
Để chèn các mốc `status` chi tiết vào bên trong `AnalysisService`, `ATSCVEngine`, `WebJobExtractionService`, `SmartJobResolver` mà **không phá vỡ chữ ký hàm** hay ảnh hưởng tới REST endpoints (`/analysis/*`, `/jobs/search`) và Eval suite (`IMP-33C`):
- Tạo module nhẹ `backend/app/core/stream_progress.py`:
  - Lưu `_progress_emitter_var: ContextVar[Optional[Callable[[str, str], None]]] = ContextVar("stream_progress_emitter", default=None)`.
  - Hàm `emit_stream_status(stage: str, message: str) -> None`: nếu có emitter đang active trong `ContextVar`, gọi `emitter(stage, message)` (bọc `try/except` để không bao giờ làm sập nghiệp vụ); nếu không (`None`), thực hiện **no-op tức thì** (`0ms`).
  - Context manager `stream_progress_context(emitter)` dùng `set` / `reset`.
- Khi `worker_thread` bắt đầu, sao chép `contextvars.copy_context()` hoặc thiết lập trực tiếp `stream_progress_context` bên trong worker thread để mọi cuộc gọi tool, service con đều phát `status` về đúng hàng đợi SSE của request đó.

### 4.2. Cầu nối Sync Worker Thread $\leftrightarrow$ Async Generator
Do `SQLAlchemy Session` (đặc biệt SQLite) và LangGraph `SqliteSaver` (`sqlite3.Connection`) hoạt động đồng bộ (sync):
1. Trong `AgentChatService.stream_chat(...)` (hoặc helper `stream_chat_events(...)`):
   - Khởi tạo `asyncio.Queue` trên event loop hiện tại cùng một `threading.Event` tên `cancel_event`.
   - Đẩy toàn bộ quá trình xử lý lượt chat (Slash / Mock / LangGraph) vào một `threading.Thread` (daemon thread) chạy đồng bộ với `SessionLocal` / `use_db_session(db)` an toàn (lưu ý: tạo session riêng hoặc kiểm soát vòng đời session đóng sau khi worker kết thúc để không chạm `yield` generator của `Depends(get_db)` nếu FastAPI đóng dependency sớm — giải pháp an toàn nhất là worker mở `with SessionLocal() as stream_db:` cho pha chạy ngầm hoặc đọc `user_id` trước khi mở stream).
   - Worker đẩy các tuple `(event_name, payload)` vào queue qua `loop.call_soon_threadsafe(queue.put_nowait, ...)`, và phát sentinel `_STREAM_END` trong khối `finally`.
2. Vòng lặp `async def event_generator()` trong endpoint:
   - Định kỳ `asyncio.wait_for(queue.get(), timeout=15.0)`: nếu timeout thì kiểm tra `await http_request.is_disconnected()`; nếu chưa disconnect thì yield `: keep-alive\n\n`.
   - Nếu `await http_request.is_disconnected()` trả về `True` (client bấm Dừng hoặc đóng tab): lập tức gọi `cancel_event.set()`, chờ worker dọn telemetry `CANCELLED` (tối đa timeout ngắn hoặc để worker tự ghi trong `finally`), và thoát generator an toàn.

### 4.3. Lọc Token Chặt Chẽ Khi Dùng `graph.stream(..., stream_mode=["updates", "messages"])`
Khi chạy LangGraph thật bằng `stream(inputs, config, stream_mode=["updates", "messages"])`:
- **Từ nhánh `"messages"` (`(msg_chunk, metadata)`):**
  - Kiểm tra `metadata.get("langgraph_node")` $\in$ `{"responder", "job_search", "analysis"}`.
  - **Chặn tuyệt đối token từ:** `supervisor` (structured `Route` JSON), `write_db_agent` / `write_confirm`, `clarify`, và bất kỳ LLM call nào có `tool_call_chunks` khác rỗng hoặc không phải văn bản thuần.
  - **Cụ thể từng node được phép stream token:**
    - `responder`: chấp nhận chunk từ `responder_llm` (`tags` chứa `"final_answer"`).
    - `job_search`: chỉ stream chunk văn bản khi model **không** đang sinh `tool_calls` (kiểm tra `getattr(msg_chunk, "tool_call_chunks", None)` rỗng và `additional_kwargs.get("tool_calls")` rỗng).
    - `analysis`: chỉ stream chunk của bước tổng hợp đánh giá hồ sơ (`_synthesize_profile_review` gắn tag `"final_answer"`), **chặn tuyệt đối** structured JSON của `analysis_llm.invoke()` (chọn tool) và `with_structured_output` Tầng 2.
  - Với mọi token hợp lệ thu được: tích lũy vào `streamed_text_buffer` đồng thời phát `event: token` ngay lập tức.
  - **Nhất quán giữa `token` và `final_result`:** Nếu `final_answer` cuối cùng từ `PASSTHROUGH` của `responder` trùng nội dung đã stream ở bước `job_search` hoặc `analysis`, không stream lặp lại lần thứ 2 (theo dõi cờ `has_streamed_final_answer`), chỉ dùng `final_answer` đó trong `final_result`.
- **Từ nhánh `"updates"` (`chunk_dict`):**
  - Bắt tên node vừa chuyển/cập nhật để phát `event: status` phù hợp (tránh phát lặp nếu vừa ở cùng trạng thái).
  - Bắt trạng thái `__interrupt__` để chuyển sang xây dựng `pending_action` / `clarify_data` tương tự `AgentChatService._build_interrupt_chat_response`.
  - Chạy qua `graph.stream` với `[telemetry_cb]` trong `config["callbacks"]` và `telemetry_callback_context(telemetry_cb)` — tận dụng sẵn cơ chế chống đếm trùng theo `run_id` (`_seen_llm_runs`) của `AITelemetryCallback` trong `IMP-39`.

### 4.4. Quy tắc Bảo toàn Lịch sử & Bộ nhớ khi Bị Hủy (`CANCELLED`)
- Nếu `cancel_event.is_set()` là `True` tại bất kỳ điểm kiểm tra nào (trước/sau node hoặc khi kết thúc worker):
  1. **KHÔNG gọi** `ChatHistoryService.record_turn(...)` — không lưu câu trả lời dở dang vào bảng `conversation_messages` / `conversation_threads`.
  2. **KHÔNG lên lịch** `run_post_turn_summarization(...)`.
  3. Ghi 1 bản ghi vào `ai_agent_logs` qua `AITelemetryService.record_log(...)` với `status = AIExecutionStatus.CANCELLED.value`, đầy đủ `input_tokens`/`output_tokens` đã tiêu thụ đến thời điểm dừng, `latency_ms` và `ttft_ms` (nếu đã phát event đầu tiên).

---

## 5. Thiết Kế Frontend: SSE Client, Nút Dừng & Progress UX

### 5.1. SSE Client trên `frontend/src/services/api.ts`
Không dùng `EventSource` mặc định của trình duyệt (vì `EventSource` chỉ hỗ trợ `GET` và không gắn được header `Authorization: Bearer <token>`). Thay bằng `fetch` + `ReadableStream`:

```typescript
export interface StreamChatCallbacks {
  onStatus?: (payload: { stage: string; message: string }) => void;
  onToken?: (payload: { content: string }) => void;
  onFinalResult?: (payload: ChatResponse & { ttft_ms?: number | null }) => void;
  onError?: (payload: { code: string; message: string }) => void;
  onDone?: (payload: { status: string; log_id?: string | null; ttft_ms?: number | null }) => void;
}
```
- Hỗ trợ truyền `signal?: AbortSignal` từ `AbortController`.
- Bộ phân tích SSE (`SSE Buffer Parser`): dùng `TextDecoder('utf-8', { stream: true })`, cộng dồn chuỗi vào buffer và tách frame theo `\n\n` (hỗ trợ cả `\r\n\r\n`) để không bao giờ gãy JSON khi 1 chunk mạng cắt đôi 1 dòng UTF-8 hoặc JSON.
- Nếu phản hồi HTTP `401 Unauthorized`: thử cơ chế refresh token sẵn có trong `api.ts` trước khi báo lỗi hoặc mở lại modal đăng nhập.
- **Pre-first-event Fallback sang `agentApi.chat()`:**
  - Theo dõi cờ `receivedAnySseEvent = false`.
  - Nếu lỗi xảy ra **không phải** `AbortError` *và* `receivedAnySseEvent === false` (ví dụ trình duyệt/proxy chặn `text/event-stream`, kết nối rớt trước event đầu tiên), tự động fallback gọi `agentApi.chat({ query, thread_id })` 1 lần và chuyển thẳng kết quả đó cho UI như một lượt hoàn chỉnh.

### 5.2. Giao diện Progress UX & Nút Dừng trong `ChatbotDrawer.tsx`
Tuân thủ nghiêm nguyên tắc **Modern SaaS Obsidian / Slate + `#2E51A2`** và **Anti-AI Slop UI** trong `AGENTS.md`:
1. **Inline Status Line (1 dòng trạng thái tối giản):**
   - Trong lúc đang xử lý mà chưa nhận được `token` chữ đầu tiên hoặc `final_result`, hiển thị **1 dòng trạng thái gọn** với spinner mảnh `14px` (màu muted `--text-secondary` / `--accent-primary`) ngay ở vị trí phản hồi của **`Chatbot AI`**, cập nhật nội dung trực tiếp theo từng `event: status` (mặc định ban đầu: `"Đang xử lý yêu cầu..."`).
   - Ngay khi nhận `event: token` đầu tiên **hoặc** `event: final_result`: **tự động ẩn hoàn toàn Inline Status Line** và hiển thị văn bản đang stream / thẻ kết quả.
   - Không hiển thị timeline nhiều dòng dư thừa, không dùng icon robot/lấp lánh (`<Bot />`, `<Sparkles />`), không phát hiệu ứng halo hay gradient tím neon.
2. **Cập nhật văn bản mượt & Kết quả cuối (`final_result`):**
   - Mỗi `event: token` nối thêm vào `text` của tin nhắn trợ lý tạm trên state React.
   - Khi nhận `event: final_result`: thay thế/đồng bộ trọn vẹn tin nhắn trợ lý bằng dữ liệu chuẩn từ `final_result` (`text: payload.final_answer`, `logId: payload.log_id`, `fit_analysis`, `skill_gap_analysis`, `job_comparison`, `cv_draft`, `job_picker`, `pending_action`, `clarify_data`), đồng thời cập nhật `chatContextJobs` (`search_context_jobs`, `search_context_source`).
   - Sau khi `final_result` hoàn tất và có `logId`: cụm nút phản hồi `ThumbsUp` / `ThumbsDown` (`IMP-39`) tự động hiển thị như bình thường.
3. **Nút Dừng (`Stop Generation`):**
   - Khi `isStreaming === true`, nút Gửi (`Send`) chuyển thành nút **Dừng** (icon ô vuông `Square` kèm tooltip *"Dừng tạo phản hồi"*).
   - Khi người dùng bấm **Dừng**:
     - Gọi `abortController.abort()`.
     - **Trường hợp 1 — Đã có văn bản stream được (`streamingMsg.text.trim().length > 0`):** giữ nguyên phần văn bản đã hiện trên màn hình và gắn nhãn nhỏ ở chân tin nhắn: *"Đã dừng tạo phản hồi"*; không hiển thị nút `ThumbsUp`/`ThumbsDown` (vì không đồng bộ vào lịch sử chat).
     - **Trường hợp 2 — Chưa có chữ nào (mới đang ở Inline Status Line):** ẩn/xóa bubble tạm khỏi danh sách tin nhắn, trả ô nhập về trạng thái sẵn sàng.
   - Cho phép gửi tin nhắn mới ngay sau khi dừng mà không cần tải lại trang.

---

## 6. Telemetry, Migration `0007` & Nâng Cấp Admin Monitoring (`/admin/ai-monitoring`)

### 6.1. Migration `0007_add_ai_log_ttft_ms`
- **File migration mới:** `backend/alembic/versions/0007_add_ai_log_ttft_ms.py` (`down_revision = "0006_add_ai_agent_logs_table"`).
- **Thay đổi schema trên bảng `ai_agent_logs` ([backend/app/models/ai_log.py](file:///d:/JobAgent/backend/app/models/ai_log.py)):**
  - `upgrade()`: thêm cột `ttft_ms = sa.Column(sa.Integer(), nullable=True)` (với `render_as_batch=True` tương thích SQLite & PostgreSQL).
  - `downgrade()`: xóa cột `ttft_ms`.
- **Cập nhật Enum `AIExecutionStatus`:**
  ```python
  class AIExecutionStatus(str, Enum):
      SUCCESS = "SUCCESS"
      INTERRUPTED = "INTERRUPTED"
      ERROR = "ERROR"
      CANCELLED = "CANCELLED"
  ```

### 6.2. Quy tắc đo `ttft_ms` chính xác
- Sử dụng `started_at = time.perf_counter()` tại thời điểm bắt đầu điều phối lượt chat trong `AgentChatService.stream_chat`.
- Ghi nhận `first_event_at` **đúng 1 lần duy nhất** tại thời điểm backend đẩy sự kiện hiển thị hữu ích đầu tiên ra SSE cho người dùng (bất kỳ sự kiện nào tới trước trong nhóm `{status, token, final_result}`, **không** tính comment `: keep-alive`).
- `ttft_ms = max(1, int((first_event_at - started_at) * 1000))`.
- Với endpoint blocking `POST /api/v1/agent/chat` và `POST /api/v1/agent/resume`: giữ `ttft_ms = None` để phân biệt rạch ròi tập dữ liệu đo TTFT thực của luồng Streaming khi tính `P50 / P95` trên Admin.
- Lưu ý đồng bộ test baseline bảng DB trong [backend/tests/test_imp48_imp49.py](file:///d:/JobAgent/backend/tests/test_imp48_imp49.py) nếu test kiểm tra đầu-cuối `alembic upgrade head` (tổng số bảng vẫn là **16 bảng**).

### 6.3. Mở rộng API & Schema Admin AI (`IMP-39` $\rightarrow$ `IMP-26`)
1. **[backend/app/schemas/admin_ai.py](file:///d:/JobAgent/backend/app/schemas/admin_ai.py):**
   - Trong `AdminAIMetricsSummary`: bổ sung:
     - `cancelled_calls: int = 0`
     - `ttft_p50_ms: Optional[float] = None` *(tính trên các bản ghi có `ttft_ms IS NOT NULL` trong cửa sổ 7/30 ngày; trả `None` nếu chưa có lượt stream nào)*
     - `ttft_p95_ms: Optional[float] = None`
   - Trong `AdminAILogItem`: bổ sung `ttft_ms: Optional[int] = None`.
2. **[backend/app/services/ai_telemetry_service.py](file:///d:/JobAgent/backend/app/services/ai_telemetry_service.py):**
   - Hàm `record_log(...)` nhận thêm tham số tùy chọn `ttft_ms: Optional[int] = None`.
   - Hàm `get_metrics(...)` lọc tập `ttft_values = sorted(log.ttft_ms for log in logs if log.ttft_ms is not None)` và dùng lại `compute_percentile(ttft_values, 50/95)` để điền `ttft_p50_ms`, `ttft_p95_ms`, đồng thời thống kê `cancelled_calls`.
   - Lưu ý công thức `error_rate_pct`: tiếp tục tính `error_calls / total_calls * 100` (không coi `CANCELLED` do người dùng chủ động dừng là lỗi hệ thống).
3. **[backend/app/api/v1/admin/ai_monitoring.py](file:///d:/JobAgent/backend/app/api/v1/admin/ai_monitoring.py):**
   - Cho phép tham số lọc `status=CANCELLED` trên `GET /api/v1/admin/ai/logs`.
4. **Frontend Admin (`frontend/src/components/admin/AdminAIMonitoringView.tsx` & `frontend/src/types/api.ts`):**
   - Cập nhật type `AdminAIMetricsSummary` (`cancelled_calls`, `ttft_p50_ms`, `ttft_p95_ms`) và `AdminAILogItem` (`ttft_ms`).
   - Trên màn hình `/admin/ai-monitoring`:
     - Thẻ KPI **Độ trễ phản hồi**: bổ sung dòng phụ gọn hiển thị **`TTFT P50: <X>ms • P95: <Y>ms`** (hoặc *"Chưa có dữ liệu TTFT"* nếu `null`).
     - Bộ lọc trạng thái bảng logs: bổ sung tùy chọn **`CANCELLED`**.
     - Bảng nhật ký & ngăn chi tiết bên phải (`.slideover-panel`): hiển thị trường **`TTFT`** (`<ttft_ms> ms` hoặc `"—"`).

---

## 7. Kế Hoạch Kiểm Thử & Tiêu Chí Nghiệm Thu (Verification & Acceptance Criteria)

### 7.1. Kiểm thử Backend (`backend/tests/test_agent_streaming_imp26.py`)
1. **Bảo mật & Hợp đồng HTTP:**
   - Chưa đăng nhập gọi `POST /api/v1/agent/chat/stream` $\rightarrow$ `401`.
   - Truy cập `thread_id` của người dùng khác $\rightarrow$ `403`.
   - Header trả về đúng `text/event-stream; charset=utf-8`, `Cache-Control: no-cache, no-transform`, `X-Accel-Buffering: no`.
2. **Kiểm chứng 4 nhóm luồng SSE (Nhóm A / B / C / D):**
   - **Nhóm A (Mock/Fake Streaming LLM):** phát đúng trình tự `status` $\rightarrow$ nhiều `token` $\rightarrow$ `final_result` $\rightarrow$ `done` (`status="SUCCESS"`); **tuyệt đối không** rò JSON `Route` của `supervisor` hay JSON `tool_calls` vào event `token`.
   - **Nhóm B (`/match`, `/gap`, `/compare`, `/cv`, `/websearch`):** phát đủ các `status` chi tiết theo từng chặng và `final_result` chứa nguyên vẹn payload structured card + `search_context_jobs`, không phát token giả.
   - **Nhóm C (HITL `pending_action` & `clarify_data`):** phát `status` $\rightarrow$ `final_result` có `pending_action`/`clarify_data` $\rightarrow$ `done` với `status="INTERRUPTED"`.
   - **Nhóm D (`/help`, `/clear`, `/search` hoặc mock mode):** phát thẳng `final_result` $\rightarrow$ `done`, không phát fake `token`.
3. **Telemetry, Migration `0007` & Hủy giữa chừng:**
   - Kiểm tra `ai_agent_logs` lưu đúng `ttft_ms` (khác `None` với `/chat/stream`, `None` với `/chat` blocking), không đếm trùng token `run_id`, và `GET /api/v1/admin/ai/metrics` trả `ttft_p50_ms` / `ttft_p95_ms` chính xác.
   - Mô phỏng `CANCELLED`: `record_turn` không được gọi (lịch sử hội thoại giữ nguyên sạch sẽ), `ai_agent_logs` ghi `status="CANCELLED"`, `GET /api/v1/admin/ai/logs?status=CANCELLED` lọc đúng.
   - Xác nhận toàn bộ test suite cũ (`POST /api/v1/agent/chat` & `test_imp48_imp49.py` với `0007` upgrade/downgrade) PASS 100%.

### 7.2. Kiểm thử Frontend & Trình duyệt Thực tế (Chrome Verification)
1. Build TypeScript & Vite (`cmd /c "cd /d d:\JobAgent\frontend && npm run build"`): **0 lỗi**.
2. Kiểm thử trực tiếp trên Chrome (`ChatbotDrawer` + `/admin/ai-monitoring`):
   - Gửi câu hỏi tự nhiên: thấy **1 dòng trạng thái tối giản** biến mất ngay khi chữ bắt đầu chạy mượt, xong lượt hiển thị nút `ThumbsUp`/`ThumbsDown` hoạt động bình thường.
   - Chạy `/match 1` hoặc `/websearch`: thấy trạng thái cập nhật theo từng bước rồi render Rich Card chuẩn xác.
   - Bấm nút **Dừng**: dừng stream tức thì; nếu đã có chữ thì giữ nguyên kèm nhãn *"Đã dừng tạo phản hồi"*; nếu chưa có chữ thì ẩn bubble tạm; tải lại lịch sử không dính tin nhắn cụt.
   - Mở `/admin/ai-monitoring`: xác minh thẻ KPI hiển thị `TTFT P50 / P95`, cột/chi tiết `TTFT` và lọc được trạng thái `CANCELLED`, 0 lỗi console, 0 tràn giao diện.
