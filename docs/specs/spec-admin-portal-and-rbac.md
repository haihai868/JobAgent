# Đặc Tả Tổng Quan Phân Hệ Quản Trị Hệ Thống (Admin Portal, RBAC & Observability)

- **Mã tài liệu:** `docs/specs/spec-admin-portal-and-rbac.md`
- **Liên kết lộ trình:** `IMP-35` .. `IMP-41` ([IMPLEMENTATION_PLAN.md](../IMPLEMENTATION_PLAN.md))
- **Đặc tả chi tiết từng hạng mục:**
  - `IMP-35` *(DONE)*: [spec-imp-35-admin-rbac-and-audit.md](file:///d:/JobAgent/docs/specs/spec-imp-35-admin-rbac-and-audit.md)
  - `IMP-36` *(DONE — Full-Stack)*: [spec-imp-36-admin-dashboard-and-users.md](file:///d:/JobAgent/docs/specs/spec-imp-36-admin-dashboard-and-users.md)
  - `IMP-37` *(DONE — Full-Stack)*: [spec-imp-37-admin-jobs-lifecycle-and-dedup.md](file:///d:/JobAgent/docs/specs/spec-imp-37-admin-jobs-lifecycle-and-dedup.md)
  - `IMP-38` *(DONE — Full-Stack)*: [spec-imp-38-admin-cv-processing-and-retry.md](file:///d:/JobAgent/docs/specs/spec-imp-38-admin-cv-processing-and-retry.md)
  - `IMP-39` *(DONE — Full-Stack)*: [spec-imp-39-admin-ai-telemetry-and-feedback.md](file:///d:/JobAgent/docs/specs/spec-imp-39-admin-ai-telemetry-and-feedback.md)
- **Yêu cầu chức năng liên quan:** `FR-044` .. `FR-054` ([Functional Requirements.md](../Functional%20Requirements.md))
- **Ca sử dụng liên quan:** `UC-14` .. `UC-22` ([UC.md](../UC.md))
- **Ngày cập nhật:** 2026-12-02
- **Trạng thái:** Đã chốt kiến trúc 2 tầng (Core Admin & Advanced Ops) — `IMP-35` sẵn sàng triển khai

---

## 0. Phân Tầng Tính Năng Admin (2-Tier Delivery Strategy)

Để kiểm soát độ phức tạp, bàn giao sớm giá trị vận hành thực tế và tránh phình phạm vi ngay từ đợt đầu, toàn bộ **8 phân hệ Admin** được phân tách rõ thành **2 tầng triển khai**:

| Tầng | Hạng mục IMP | Phạm vi tính năng | Giá trị bàn giao |
| :--- | :--- | :--- | :--- |
| **Tầng 1 — Core Admin** *(Ưu tiên triển khai trước)* | **`IMP-35`** | Nền tảng RBAC 2 cấp (`users.role`), Bootstrap CLI/Startup, `AntiLockoutGuard`, `AuditService`, `SystemLogService` (hook 5xx), `SystemConfigService` (hybrid cache) & `GET /admin/health` | Khóa chặt phân quyền `/api/v1/admin/*`, chống tự khóa, sẵn sàng hạ tầng audit & logging |
| | **`IMP-36`** | **Module 1 (Dashboard KPI)** & **Module 2 (User Management)**: tổng quan hệ thống, tìm/lọc user, xem metadata, khóa/mở khóa, đổi vai trò | Điều hành tài khoản & theo dõi sức khỏe nền tảng hàng ngày |
| | **`IMP-37` *(Core)*** | **Module 3 (Jobs CRUD + Mức lương + Lifecycle)**: quản trị thêm/sửa/ẩn/hết hạn/xóa việc làm (đầy đủ `salary_min`, `salary_max`, `salary_currency`, tự chuẩn hóa Taxonomy) | Kiểm soát chất lượng kho việc làm hiển thị ra ứng viên |
| | **`IMP-38`** | **Module 4 (CV Processing & Retry)**: theo dõi CV `FAILED`, xem `error_code`/`error_message`, xử lý lại đơn lẻ & hàng loạt không ảnh hưởng Profile | Khắc phục nhanh sự cố đọc file PDF/DOCX & trích xuất CV |
| | **`IMP-39`** | **Module 5 (AI Telemetry Cơ bản)**: bảng `ai_agent_logs` theo dõi lượt gọi `Chatbot AI`, provider (gồm `9router`), token, latency, lỗi, HITL & feedback `UP`/`DOWN` | Đo đạc chi phí, độ trễ và chất lượng thực tế của Chatbot AI |
| | **`IMP-41` *(Core UI)*** | Giao diện `/admin/*` tích hợp trên React 19 cho 5 màn hình Tầng 1 (Route Guard `user.role === 'ADMIN'`) | Admin thao tác trực tiếp trên UI chuẩn Modern SaaS |
| **Tầng 2 — Advanced Ops** *(Triển khai sau khi Tầng 1 ổn định)* | **`IMP-37` *(Adv)*** | **Bulk Import JSON/CSV & Job Deduplication**: nhập hàng loạt, tính `canonical_hash`, rà soát cụm trùng & gộp giữ nguyên `saved_jobs` | Giảm thao tác nhập liệu thủ công & làm sạch dữ liệu trùng lặp |
| | **`IMP-40`** | **Module 6 (Taxonomy Governance)**, **Module 7 (Notification Broadcast)** & **Module 8 (Hybrid Config UI + Audit/System Logs Explorer & Export)** | Tự chủ duyệt kỹ năng `AI_EXTRACTED`, đồng bộ Lightcast, gửi thông báo toàn cục & chỉnh tham số vận hành không cần sửa `.env` |
| | **`IMP-41` *(Adv UI)*** | Mở rộng giao diện `/admin/*` cho 3 màn hình Tầng 2 (Taxonomy, Broadcast, Config & Logs) | Hoàn thiện trọn bộ 8 phân hệ quản trị |

---

## 1. Kiến Trúc Phân Quyền (RBAC) & Nguyên Tắc Bảo Mật Bắt Buộc

*(Chi tiết hợp đồng code, migration `0003` và test case xem tại [spec-imp-35-admin-rbac-and-audit.md](file:///d:/JobAgent/docs/specs/spec-imp-35-admin-rbac-and-audit.md).)*

### 1.1. Mô hình 2 cấp Role (`USER` và `ADMIN`)
Mở rộng bảng `users` thêm cột `role VARCHAR(32) NOT NULL DEFAULT 'USER'` (`ix_users_role`):
- **`USER` (Ứng viên — Mặc định):** Chỉ truy cập và thao tác trên dữ liệu thuộc sở hữu của chính mình (`CV`, `CandidateProfile`, `SavedJob`, `Notification`, `Agent Memory`). Mọi yêu cầu tới `/api/v1/admin/*` bị từ chối với mã `403 Forbidden`.
- **`ADMIN` (Quản trị viên hệ thống):** Toàn quyền truy cập phân hệ `/api/v1/admin/*` và giao diện `/admin/*` để vận hành, kiểm duyệt dữ liệu và giám sát sức khỏe nền tảng.
- **Kiểm tra live từ DB:** Dependency `require_admin` luôn kiểm tra `current_user.role == 'ADMIN'` và `current_user.is_active == True` trực tiếp từ DB (không tin vào JWT claim cũ), đảm bảo hạ quyền hoặc khóa tài khoản có hiệu lực tức thì.

### 1.2. Các Quy Tắc Bất Biến Về An Toàn & Quyền Riêng Tư (Non-Negotiable Invariants)
1. **Chống tự khóa / tự hạ quyền (Anti-Lockout):**
   - Admin **không thể** tự khóa tài khoản (`is_active = false`) hoặc tự hạ quyền (`role = 'USER'`) của chính mình (`400 Bad Request`).
   - Hệ thống **bắt buộc** luôn duy trì tối thiểu **01 tài khoản `ADMIN` đang hoạt động** (`is_active = true`). Nếu thao tác khóa/hạ quyền làm số Admin hoạt động bằng `0`, API phải trả về `409 Conflict`.
2. **Tôn trọng quyền riêng tư dữ liệu ứng viên (Privacy-First):**
   - Admin chỉ xem được **metadata, trạng thái xử lý và thông báo lỗi kỹ thuật** của CV (`file_name`, `file_type`, `file_size`, `status`, `error_message`, `retry_count`) và các chỉ số vận hành của AI Agent (`tool_calls`, `tokens`, `latency_ms`, `error_type`).
   - Hệ thống **không** cung cấp API cho phép Admin đọc tự do nội dung văn bản CV thô, chi tiết hồ sơ cá nhân hay toàn văn đoạn chat riêng tư của người dùng.
3. **Bảo toàn tính độc lập Profile (`Profile Independence`):**
   - Khi Admin yêu cầu xử lý lại (`retry`) một CV bị `FAILED`, thao tác chỉ phân tích lại tệp CV và cập nhật trạng thái CV; tuyệt đối không tự ý ghi đè `CandidateProfile` nếu người dùng không yêu cầu `update_profile = true` lúc upload.
4. **An toàn bí mật cấu hình (`Secret Isolation`):**
   - Mọi khóa bí mật (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `GROQ_API_KEY`, `MISTRAL_API_KEY`, `ANTHROPIC_API_KEY`, `TAVILY_API_KEY`, `SECRET_KEY`, `LIGHTCAST_CLIENT_SECRET`) chỉ tồn tại trong biến môi trường `.env`, **không bao giờ lưu vào DB** và **không bao giờ trả về giá trị thô qua API** (chỉ trả trạng thái `is_configured: true/false` và chuỗi che dạng `***...abcd`).
5. **Bắt buộc ghi nhật ký kiểm toán nguyên tử (`Immutable Atomic Audit Trail`):**
   - Mọi thao tác ghi (`POST`, `PUT`, `PATCH`, `DELETE`) trên `/api/v1/admin/*` phải gọi `AuditService.record(...)` trong **cùng DB transaction** với thao tác nghiệp vụ, tự động ẩn (redaction) trường bí mật, lưu đủ `admin_user_id`, `action`, `resource_type`, `resource_id`, `before_state`, `after_state`, `ip_address`, `request_id`, `created_at` và không có API sửa/xóa bản ghi `audit_logs`.

### 1.3. Khởi tạo Admin đầu tiên (Dual Safe Bootstrap)
- **Đường 1 (CLI):** `python -m app.cli create-admin --email ... [--password ... | --promote]` (idempotent: tạo mới hoặc nâng quyền tài khoản đã có, ghi audit log).
- **Đường 2 (Startup `.env` tùy chọn):** Khai báo `INITIAL_ADMIN_EMAIL` / `INITIAL_ADMIN_PASSWORD` trong `.env` (tự bootstrap lúc khởi động `lifespan`, tắt hoàn toàn khi `TESTING=1`).
- Tuyệt đối không cho phép truyền `role` qua `POST /api/v1/auth/register`.

---

## 2. Chi Tiết 8 Phân Hệ Chức Năng Admin

### Module 1 — Admin Dashboard (`FR-045` / `UC-14` — *Tầng 1 Core, `IMP-36`*)
Cung cấp cái nhìn tổng quan thời gian thực về tình trạng vận hành nền tảng:
- **Khối chỉ số tổng hợp (KPI Cards):**
  - Tổng số người dùng (`total_users`, người dùng mới trong 7/30 ngày, số tài khoản bị khóa).
  - Tổng số CV đã tải lên và tỷ lệ xử lý thành công (`completed_rate_pct`, số CV đang `FAILED`).
  - Tổng số công việc trên hệ thống (`ACTIVE`, `HIDDEN`, `EXPIRED`, tỷ lệ tin có mức lương rõ ràng so với *"Thỏa thuận"*).
  - Hoạt động `Chatbot AI` trong 24h / 7 ngày: tổng lượt hỏi đáp, tổng token tiêu thụ, thời gian phản hồi trung bình (`avg_latency_ms` & `p95_latency_ms`), tỷ lệ lỗi LLM.
- **Khối cảnh báo hệ thống (Operational Alerts):**
  - Danh sách lỗi gần nhất (`ERROR` / `CRITICAL` từ `system_logs`), các CV lỗi parsing mới phát sinh và số kỹ năng tự học `AI_EXTRACTED` đang chờ duyệt.
- **Biểu đồ xu hướng (7 ngày / 30 ngày):** Lượt tương tác AI & token theo ngày, số lượng CV tải lên/lỗi theo ngày.

### Module 2 — User Management (`FR-046` / `UC-15` — *Tầng 1 Core, `IMP-36`*)
Quản lý vòng đời tài khoản và quyền truy cập:
- Xem danh sách phân trang, tìm kiếm theo `email` / `full_name`, lọc theo `role` (`USER` / `ADMIN`) và trạng thái (`is_active`).
- Xem hồ sơ tổng quan tài khoản (chỉ metadata: ngày tạo, số CV, số việc làm đã lưu, số lượt dùng AI trong 30 ngày — không hiển thị dữ liệu nhạy cảm cá nhân).
- **Khóa / Mở khóa tài khoản (`PATCH /api/v1/admin/users/{id}/status`):** Khi `is_active = false`, mọi yêu cầu dùng JWT hiện hành bị chặn ngay tại `get_current_user` (có kiểm tra `AntiLockoutGuard` + ghi `audit_logs`).
- **Thay đổi vai trò (`PATCH /api/v1/admin/users/{id}/role`):** Nâng cấp `USER` $\rightarrow$ `ADMIN` hoặc hạ quyền `ADMIN` $\rightarrow$ `USER` (có kiểm tra `AntiLockoutGuard` + ghi `audit_logs`).

### Module 3 — Job Management, Salary Moderation, Ingestion & Deduplication (`FR-047` / `UC-16`)
- **Phần Tầng 1 Core (`IMP-37` Core):**
  - **CRUD đầy đủ:** Tạo mới, chỉnh sửa chi tiết (bao gồm đầy đủ `salary_min`, `salary_max`, `salary_currency` `'VND'|'USD'` kèm kiểm tra `salary_min <= salary_max`), ẩn (`HIDDEN`), hiển thị lại (`ACTIVE`), đánh dấu hết hạn (`EXPIRED`) hoặc xóa công việc.
  - Khi tạo/sửa công việc, tự động gọi `TaxonomyService.compute_job_taxonomy_fields()` để cập nhật `role_id` và `canonical_skills`.
  - Cập nhật `JobService.search_jobs` cho ứng viên chỉ trả các job có `status == 'ACTIVE'`.
  - Hỗ trợ đặt `expires_at` và lọc theo trạng thái / nguồn (`JSearch`, `Web (Tavily)`, `Admin`) / đơn vị lương.
- **Phần Tầng 2 Advanced (`IMP-37` Advanced):**
  - **Nhập dữ liệu hàng loạt (Bulk Import):** Nhập danh sách việc làm từ file JSON/CSV kèm kiểm tra schema (kể cả khoảng lương) và tự động chuẩn hóa kỹ năng.
  - **Phát hiện & Xử lý Job trùng lặp (Deduplication):** Tính mã băm `canonical_hash = sha256(normalize(title) + "|" + normalize(company) + "|" + normalize(location))` hoặc đối chiếu `external_id`; rà soát cụm trùng và **gộp (Merge)** giữ lại `primary_job_id`, tự động chuyển hướng `saved_jobs` sang bản ghi chính (tránh trùng `(user_id, job_id)`) trước khi chuyển bản ghi phụ sang `DUPLICATE`.

### Module 4 — CV Processing Management (`FR-048` / `UC-17` — *Tầng 1 Core, `IMP-38`*)
Giám sát chất lượng đường ống đọc và bóc tách CV:
- Xem danh sách tiến trình CV toàn hệ thống lọc theo trạng thái (`UPLOADED`, `PROCESSING`, `COMPLETED`, `FAILED`), định dạng (`pdf`, `docx`), và khoảng thời gian.
- Theo dõi chi tiết kỹ thuật khi xử lý thất bại: `error_code` (`PDF_ENCRYPTED`, `CORRUPT_DOCX`, `LLM_TIMEOUT`, `EMPTY_TEXT`), `error_message`, `retry_count`, `processing_duration_ms`.
- **Xử lý lại (Reprocess / Retry):**
  - `POST /api/v1/admin/cvs/{id}/retry` cho từng CV lỗi.
  - `POST /api/v1/admin/cvs/retry-failed` chạy lại hàng loạt các CV lỗi tạm thời (bảo toàn `CandidateProfile`).

### Module 5 — AI Agent Monitoring, HITL & Feedback Analytics (`FR-049` / `UC-18` — *Tầng 1 Core, `IMP-39`*)
Đo đạc hiệu năng, chi phí và độ tin cậy của hệ thống Multi-Agent LangGraph từ bảng nội bộ `ai_agent_logs`:
- **Giám sát từng lượt gọi (`ai_agent_logs`):** `request_id`, `thread_id`, `user_id` (`NULL` nếu Guest), `route_type` (`slash`, `graph_stateful`, `graph_stateless`), `llm_provider`, `llm_model`, `tool_calls` (tên tool, trạng thái, thời gian chạy), `input_tokens`, `output_tokens`, `total_tokens`, `latency_ms`, `status` (`SUCCESS`, `INTERRUPTED`, `ERROR`), `error_type`, `error_message`, `langsmith_run_url` (tùy chọn).
- **Thống kê chi phí & hiệu quả:** Phân bố lượt gọi và token theo nhà cung cấp (`gemini`, `openai`, `openrouter`, `anthropic`, `groq`, `mistral`, **`9router`**, `mock`) và phân tích lỗi LLM (`429`, timeout, invalid structured output).
- **Giám sát HITL & Phản hồi chất lượng:** Tỷ lệ **Xác nhận (`APPROVED`)** vs **Hủy bỏ (`CANCELLED`)** trên thao tác nhạy cảm (`save_job`, `unsave_job`, `update_user_profile_by_id`) và tỷ lệ phản hồi hữu ích (`UP` / `DOWN`) từ người dùng.

### Module 6 — Taxonomy & Skill Governance (`FR-050` / `UC-19` — *Tầng 2 Advanced, `IMP-40`*)
Quản trị trực tiếp hệ thống Open AI/IT Taxonomy (`IMP-27`):
- **Hàng đợi duyệt kỹ năng tự học (`source = 'AI_EXTRACTED'`):** Duyệt chuẩn hóa (`COMMUNITY`, chỉnh `category_id`, `is_hot_tech`) hoặc **Gộp làm bí danh (Merge as Alias)** vào kỹ năng chuẩn (cập nhật `taxonomy_aliases` và làm mới RAM cache ngay lập tức).
- **Quản lý Alias & Roles:** Thêm/sửa/xóa `taxonomy_aliases` và `taxonomy_roles`.
- **Đồng bộ & Tái lập chỉ mục:** Kích hoạt đồng bộ `LightcastOpenSkillClient.sync_to_db()` và tái lập chỉ mục `canonical_skills` / `role_id` cho toàn bộ bảng `jobs`.

### Module 7 — System Notification Broadcast (`FR-051` / `UC-20` — *Tầng 2 Advanced, `IMP-40`*)
Phát thông báo chính thức từ ban quản trị thông qua bảng `notifications` hiện có:
- Tạo thông báo `SYSTEM` kèm `title`, `content`, `link` điều hướng tùy chọn.
- Chọn đối tượng nhận: toàn bộ người dùng hoạt động hoặc nhóm lọc theo tiêu chí (vd: người dùng có CV lỗi, người dùng có `target_roles` cụ thể).
- Theo dõi lịch sử các đợt phát thông báo và tỷ lệ đã đọc (`read_rate_pct`).

### Module 8 — System Management, Hybrid Config & Logs (`FR-052`, `FR-053` / `UC-21`, `UC-22`)
- **Nền tảng Backend (`IMP-35` — Tầng 1 Core):** Đã có sẵn bảng `audit_logs`, `system_logs`, `system_configs` và 3 service `AuditService`, `SystemLogService` (hook 5xx), `SystemConfigService` (whitelist + cache TTL 30s + `.env` fallback + secret masking).
- **API Tra cứu & Giao diện Quản trị (`IMP-40` — Tầng 2 Advanced):**
  - Chỉnh sửa trực tiếp các tham số phi bí mật (`llm.provider` gồm cả `9router`, `llm.model`, `llm.temperature`, `llm.timeout_sec`, `cv.max_upload_size_mb`, `agent.rate_limit_per_minute`, `system.maintenance_mode`, `taxonomy.auto_learning_enabled`) và xem trạng thái kết nối dịch vụ dạng che (`masked`).
  - Tra cứu & xuất JSON/CSV cho `audit_logs` (chỉ đọc, lọc theo Admin/resource/thời gian) và `system_logs` (lọc theo level/service/request_id/thời gian).

---

## 3. Lộ Trình Migration Cơ Sở Dữ Liệu Theo Từng IMP

Để mỗi PR gọn nhẹ, dễ kiểm thử và dễ rollback, schema Admin được tách theo đúng mốc Alembic migration (nối sau `0002_add_job_salary`):

| Migration Revision | Thuộc IMP | Thay đổi Schema |
| :--- | :---: | :--- |
| **`0003_add_admin_rbac_and_audit`** | **`IMP-35`** | Thêm cột `users.role` (`ix_users_role`); tạo 3 bảng `audit_logs`, `system_logs`, `system_configs` |
| **`0004_add_job_lifecycle_columns`** | **`IMP-37`** | Mở rộng `jobs`: `status` (`ACTIVE`/`HIDDEN`/`EXPIRED`/`DUPLICATE`, indexed), `expires_at`, `canonical_hash` (indexed), `duplicate_of_id` |
| **`0005_add_cv_diagnostics_columns`** | **`IMP-38`** | Mở rộng `cvs`: `error_code`, `error_message`, `retry_count`, `processing_duration_ms` |
| **`0006_add_ai_agent_logs_table`** | **`IMP-39`** | Tạo bảng `ai_agent_logs` (telemetry lượt gọi `Chatbot AI`, tool calls, tokens, latency, HITL, feedback, LangSmith URL) |

---

## 4. Tổng Hợp REST API Phân Hệ Admin (`/api/v1/admin/*`)

Toàn bộ router `/api/v1/admin/*` gắn chung `dependencies=[Depends(require_admin)]` (trả `401` nếu chưa đăng nhập, `403` nếu `role != 'ADMIN'`).

| Nhóm & Tầng | Method & Endpoint | Chức năng | Thuộc IMP |
| :--- | :--- | :--- | :---: |
| **Foundation (T1)** | `GET /api/v1/admin/health` | Kiểm tra quyền Admin, trạng thái hệ thống, `active_admin_count` & `request_id` | `IMP-35` |
| **Dashboard (T1)** | `GET /api/v1/admin/dashboard/overview` | Trả KPI tổng hợp, xu hướng 7/30 ngày, cảnh báo lỗi & hàng đợi cần xử lý | `IMP-36` |
| **Users (T1)** | `GET /api/v1/admin/users` | Danh sách người dùng (phân trang, tìm kiếm, lọc theo `role` / `is_active`) | `IMP-36` |
| | `GET /api/v1/admin/users/{user_id}` | Chi tiết metadata người dùng (số CV, Saved Jobs, lượt AI — không lộ PII nhạy cảm) | `IMP-36` |
| | `PATCH /api/v1/admin/users/{user_id}/status` | Khóa / mở khóa tài khoản (`is_active`), qua `AntiLockoutGuard` & ghi Audit Log | `IMP-36` |
| | `PATCH /api/v1/admin/users/{user_id}/role` | Thay đổi vai trò (`USER` / `ADMIN`), qua `AntiLockoutGuard` & ghi Audit Log | `IMP-36` |
| **Jobs (T1 Core)** | `GET /api/v1/admin/jobs` | Danh sách việc làm quản trị (gồm `ACTIVE`, `HIDDEN`, `EXPIRED`, `DUPLICATE` + lọc lương) | `IMP-37` |
| | `POST /api/v1/admin/jobs` | Tạo công việc thủ công (gồm `salary_min/max/currency`, tự chuẩn hóa Taxonomy) | `IMP-37` |
| | `PUT /api/v1/admin/jobs/{job_id}` | Chỉnh sửa toàn bộ thông tin công việc & mức lương | `IMP-37` |
| | `PATCH /api/v1/admin/jobs/{job_id}/status` | Ẩn / hiện / đánh dấu hết hạn (`ACTIVE`, `HIDDEN`, `EXPIRED`) | `IMP-37` |
| | `DELETE /api/v1/admin/jobs/{job_id}` | Xóa công việc | `IMP-37` |
| **Jobs (T2 Adv)** | `POST /api/v1/admin/jobs/bulk-import` | Nhập hàng loạt việc làm từ JSON/CSV kèm phát hiện trùng lặp | `IMP-37` |
| | `GET /api/v1/admin/jobs/duplicates` | Liệt kê các nhóm công việc nghi ngờ trùng lặp theo `canonical_hash` / `external_id` | `IMP-37` |
| | `POST /api/v1/admin/jobs/merge-duplicates` | Gộp các công việc trùng vào bản ghi chính và bảo toàn `saved_jobs` | `IMP-37` |
| **CV Processing (T1)** | `GET /api/v1/admin/cvs` | Giám sát danh sách trạng thái xử lý CV, lọc theo `status` / `error_code` | `IMP-38` |
| | `POST /api/v1/admin/cvs/{cv_id}/retry` | Chạy lại pipeline đọc và trích xuất cho 1 CV bị lỗi | `IMP-38` |
| | `POST /api/v1/admin/cvs/retry-failed` | Chạy lại hàng loạt các CV đang ở trạng thái `FAILED` | `IMP-38` |
| **AI Monitoring (T1)** | `GET /api/v1/admin/ai/metrics` | Tổng hợp lượt dùng, token, độ trễ P50/P95, lỗi LLM, tỷ lệ HITL & Feedback | `IMP-39` |
| | `GET /api/v1/admin/ai/logs` | Tra cứu chi tiết từng lượt gọi trong `ai_agent_logs` | `IMP-39` |
| | `POST /api/v1/agent/feedback` *(User API)* | Cho phép ứng viên gửi đánh giá hữu ích (`UP` / `DOWN`) cho lượt trả lời AI | `IMP-39` |
| **Taxonomy (T2)** | `GET /api/v1/admin/taxonomy/skills` | Danh sách kỹ năng chuẩn hóa, lọc kỹ năng tự học `source=AI_EXTRACTED` | `IMP-40` |
| | `PATCH /api/v1/admin/taxonomy/skills/{id}` | Duyệt kỹ năng, cập nhật nhóm danh mục hoặc cờ `is_hot_tech` | `IMP-40` |
| | `POST /api/v1/admin/taxonomy/skills/{id}/merge` | Gộp kỹ năng `AI_EXTRACTED` thành alias của kỹ năng chuẩn & refresh RAM cache | `IMP-40` |
| | `POST /api/v1/admin/taxonomy/sync-lightcast` | Kích hoạt đồng bộ Lightcast Open Skills & làm mới RAM cache | `IMP-40` |
| | `POST /api/v1/admin/taxonomy/reindex-jobs` | Tái chuẩn hóa `role_id` & `canonical_skills` cho toàn bộ bảng `jobs` | `IMP-40` |
| **Broadcast (T2)** | `POST /api/v1/admin/notifications/broadcast` | Gửi thông báo `SYSTEM` tới toàn bộ hoặc nhóm người dùng lọc theo tiêu chí | `IMP-40` |
| | `GET /api/v1/admin/notifications/broadcasts` | Lịch sử các đợt phát thông báo và tỷ lệ đã đọc | `IMP-40` |
| **System (T2)** | `GET /api/v1/admin/system/config` | Xem thông số vận hành (DB override + `.env`) & trạng thái dịch vụ dạng che | `IMP-40` |
| | `PUT /api/v1/admin/system/config` | Cập nhật tham số vận hành không nhạy cảm vào `system_configs` + ghi Audit Log | `IMP-40` |
| | `GET /api/v1/admin/system/audit-logs` | Tra cứu nhật ký kiểm toán quản trị (hỗ trợ lọc & xuất JSON/CSV) | `IMP-40` |
| | `GET /api/v1/admin/system/logs` | Tra cứu nhật ký lỗi hệ thống (`WARNING` / `ERROR` / `CRITICAL`) | `IMP-40` |

---

## 5. Kiến Trúc Giao Diện Admin Portal (Frontend `/admin/*` — `IMP-41`)

- **Tích hợp chung ứng dụng React 19 + Vite** tại nhánh điều hướng `/admin/*` (chỉ hiển thị mục chuyển sang **"Khu vực quản trị"** trên Sidebar khi `user?.role === 'ADMIN'`).
- **Ngôn ngữ thiết kế:** Sử dụng chung bộ CSS Design Tokens tối giản **Trắng – Đen – Xám + `#2E51A2`** (hỗ trợ Light & Dark mode), văn phong tiếng Việt sentence case, tuyệt đối không dùng màu neon/AI slop và không lộ thuật ngữ kỹ thuật nội bộ không cần thiết.
- **Cấu trúc 8 mục điều hướng Admin Sidebar (chia 2 nhóm):**
  - *Tầng 1 (Core Admin):*
    1. `Tổng quan hệ thống` (`/admin/dashboard`)
    2. `Quản lý người dùng` (`/admin/users`)
    3. `Quản lý việc làm` (`/admin/jobs`)
    4. `Xử lý CV` (`/admin/cvs`)
    5. `Giám sát Chatbot AI` (`/admin/ai-monitoring`)
  - *Tầng 2 (Advanced Ops):*
    6. `Danh mục kỹ năng` (`/admin/taxonomy`)
    7. `Phát thông báo` (`/admin/notifications`)
    8. `Cấu hình & Nhật ký` (`/admin/system`)

---

## 6. Tiêu Chí Nghiệm Thu Tổng Thể (Acceptance Criteria)

- **AC-1 (RBAC Enforcement):** Người dùng có `role='USER'` hoặc chưa đăng nhập gọi bất kỳ endpoint `/api/v1/admin/*` nào đều nhận `403 Forbidden` hoặc `401 Unauthorized`; hạ quyền/khóa có hiệu lực ngay ở request tiếp theo.
- **AC-2 (Anti-Lockout Safety):** Admin không thể tự khóa tài khoản hoặc tự hạ quyền chính mình (`400`), và không thể vô hiệu hóa Admin hoạt động cuối cùng (`409`).
- **AC-3 (Job Lifecycle, Salary & Deduplication):** CRUD việc làm hỗ trợ đầy đủ `salary_min`/`salary_max`/`salary_currency`; job `HIDDEN` hoặc `EXPIRED` biến mất khỏi `POST /api/v1/jobs/search`; khi gộp job trùng, bản ghi `saved_jobs` của người dùng được bảo toàn sang job chính.
- **AC-4 (CV Retry & Profile Independence):** Admin xem được `error_message` của CV `FAILED` và kích hoạt `retry` thành công mà không làm thay đổi `CandidateProfile` của ứng viên.
- **AC-5 (AI Telemetry Logging):** Mọi lượt gọi `/api/v1/agent/chat` và `/api/v1/agent/resume` đều ghi bản ghi chuẩn xác vào `ai_agent_logs` (bao gồm `9router`, latency, tokens, tool_calls, HITL decision, lỗi nếu có) mà không làm tăng độ trễ đường nóng quá 10ms.
- **AC-6 (Taxonomy Governance):** Khi Admin gộp 1 kỹ năng `AI_EXTRACTED` thành alias của kỹ năng chuẩn, RAM cache của `TaxonomyService` cập nhật ngay lập tức mà không cần khởi động lại server.
- **AC-7 (Hybrid Config, Audit Immutability & Secret Masking):** Thay đổi `system_configs` có hiệu lực ngay và sinh 1 bản ghi bất biến trong `audit_logs` (cùng transaction, đã redact bí mật); API config tuyệt đối không trả về chuỗi API Key thô.
