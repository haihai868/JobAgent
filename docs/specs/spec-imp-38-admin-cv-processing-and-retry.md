# Đặc Tả Kỹ Thuật Chi Tiết: Giám Sát Xử Lý CV & Chạy Lại Khi Lỗi — Full-Stack (`IMP-38`)

- **Mã đặc tả (Spec ID):** `SPEC-IMP-38-ADMIN-CV-PROCESSING-RETRY`
- **Hạng mục lộ trình:** `IMP-38` (kèm màn hình `/admin/cvs` của `IMP-41`) trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
- **Tài liệu liên kết:**
  - Tổng quan Admin: [spec-admin-portal-and-rbac.md](file:///d:/JobAgent/docs/specs/spec-admin-portal-and-rbac.md)
  - Nền tảng RBAC/Audit (`IMP-35` — `DONE`): [spec-imp-35-admin-rbac-and-audit.md](file:///d:/JobAgent/docs/specs/spec-imp-35-admin-rbac-and-audit.md)
  - Admin Dashboard & Users (`IMP-36` — `DONE`): [spec-imp-36-admin-dashboard-and-users.md](file:///d:/JobAgent/docs/specs/spec-imp-36-admin-dashboard-and-users.md)
  - Admin Jobs (`IMP-37`): [spec-imp-37-admin-jobs-lifecycle-and-dedup.md](file:///d:/JobAgent/docs/specs/spec-imp-37-admin-jobs-lifecycle-and-dedup.md)
- **Yêu cầu chức năng & Use Case:** `FR-048`, `FR-054` / `UC-17`
- **Migration nối tiếp:** `0004_add_job_lifecycle_columns` $\rightarrow$ **`0005_add_cv_diagnostics_columns`**
- **Ngày tạo:** 2026-12-02
- **Trạng thái:** `DONE` *(Backend + Migration `0005` + Frontend `/admin/cvs` + 158/158 pytest + Chrome verified)*

---

## 1. Mục Tiêu & Hai Nguyên Tắc Bất Biến Bắt Buộc

`IMP-38` cung cấp khả năng quan sát kỹ thuật đường ống đọc/bóc tách file CV (`PDF`/`DOCX`) trên toàn hệ thống và cho phép Admin kích hoạt xử lý lại (`retry`) đơn lẻ hoặc hàng loạt đối với các CV bị lỗi, đồng thời tuân thủ **2 nguyên tắc bất biến của `AGENTS.md` & `FR-044`**:

1. **Tôn trọng quyền riêng tư (Privacy-First):**
   - Admin chỉ xem được **metadata & chẩn đoán lỗi kỹ thuật** (`file_name`, `file_type`, `file_size`, `status`, `error_code`, `error_message`, `retry_count`, `processing_duration_ms`, `user_email`, `created_at`).
   - Tuyệt đối **không** cung cấp API tải file CV gốc của ứng viên hoặc trả nội dung văn bản trích xuất thô từ CV cho Admin.
2. **Bảo toàn tính độc lập Hồ sơ (`Profile Independence`):**
   - Thao tác `retry` của Admin **chỉ kiểm định lại pipeline đọc/phân tích tệp CV** (`PDFParser`/`DocxParser` + đo `processing_duration_ms`, cập nhật `status`, `error_code`, `error_message`, `retry_count`).
   - **Tuyệt đối không tự ý ghi đè `CandidateProfile`** của người dùng khi Admin bấm `retry` (kể cả khi CV được retry thành công sang `COMPLETED`).

---

## 2. Thiết Kế Cơ Sở Dữ Liệu & Alembic Migration (`0005`)

### 2.1. Mở rộng bảng `cvs` ([backend/app/models/cv.py](file:///d:/JobAgent/backend/app/models/cv.py))

| Tên cột | Kiểu SQLAlchemy | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `error_code` | `Column(String(64), nullable=True, index=True)` | `NULL`, `INDEX` (`ix_cvs_error_code`) | Mã lỗi chuẩn hóa khi `status == 'FAILED'` (xem bảng mã lỗi bên dưới) |
| `error_message` | `Column(Text, nullable=True)` | `NULL` | Mô tả lỗi kỹ thuật ngắn gọn (tối đa 1000 ký tự, không chứa nội dung CV cá nhân) |
| `retry_count` | `Column(Integer, nullable=False, default=0, server_default="0")` | `NOT NULL` | Số lần Admin đã kích hoạt chạy lại pipeline |
| `processing_duration_ms` | `Column(Integer, nullable=True)` | `NULL` | Thời gian đọc & xử lý tệp tính bằng millisecond |

- Migration: `backend/alembic/versions/0005_add_cv_diagnostics_columns.py` (`revision = "0005_add_cv_diagnostics_columns"`, `down_revision = "0004_add_job_lifecycle_columns"`, dùng `op.batch_alter_table("cvs")` tương thích SQLite & PostgreSQL).

### 2.2. Chuẩn hóa Mã lỗi Kỹ thuật (`CVErrorCode`)

| Mã lỗi (`error_code`) | Điều kiện phát sinh | Có thể retry tự động hàng loạt? |
| :--- | :--- | :---: |
| `FILE_NOT_FOUND` | Tệp vật lý không tồn tại trên `STORAGE_DIR` | Không (cần ứng viên tải lại) |
| `UNSUPPORTED_FORMAT` | `file_type` không thuộc `pdf`/`docx` | Không |
| `PDF_ENCRYPTED` | `PDFParser` gặp lỗi file PDF có mật khẩu bảo vệ | Không |
| `CORRUPT_PDF` | `PDFParser` phát sinh ngoại lệ đọc cấu trúc PDF hỏng | Có thể thử lại |
| `CORRUPT_DOCX` | `DocxParser` phát sinh ngoại lệ giải nén/đọc DOCX hỏng | Có thể thử lại |
| `LLM_TIMEOUT` | Quá trình trích xuất LLM (khi `update_profile=True`) bị timeout/lỗi mạng | **Có (ưu tiên retry)** |
| `EXTRACTION_ERROR` | Lỗi không xác định từ tầng trích xuất LLM/Profile | **Có** |
| `PARSE_ERROR` | Lỗi đọc tài liệu tổng quát khác | **Có** |

---

## 3. Cải Tiến Instrument Trong `CVService` & Dịch Vụ `AdminCVService`

### 3.1. Đo đạc & Bắt lỗi có cấu trúc trong `CVService.upload_and_process_cv` ([cv_service.py](file:///d:/JobAgent/backend/app/services/cv_service.py))
- Bắt đầu đo `started_at = time.perf_counter()` trước bước đọc parser.
- Bọc bước `parser.parse(str(destination_path))` trong `try/except`:
  - Nếu parser văng exception: phân loại mã lỗi (`PDF_ENCRYPTED` / `CORRUPT_PDF` / `CORRUPT_DOCX` / `PARSE_ERROR`), gán `cv_record.status = "FAILED"`, `cv_record.error_code`, `cv_record.error_message` (cắt $\le 1000$ ký tự), ghi `SystemLogService.log_error(service="cv_parser", ...)`.
  - Nếu parser chạy êm không ném ngoại lệ (kể cả PDF ảnh/tệp mẫu ngắn trong unit test): gán `cv_record.status = "COMPLETED"`, `cv_record.error_code = None`, `cv_record.error_message = None` (bảo toàn 100% tương thích ngược với `test_api.py`).
- Nếu `update_profile=True` và bước `ProfileExtractionService.extract(...)` gặp timeout/lỗi LLM: ghi `error_code = "LLM_TIMEOUT"` hoặc `"EXTRACTION_ERROR"`, đánh dấu `status = "FAILED"`, ghi `SystemLogService.log_error(service="cv_parser", ...)` mà **không làm hỏng `CandidateProfile` hiện có**.
- Luôn lưu `cv_record.processing_duration_ms = max(1, int((time.perf_counter() - started_at) * 1000))`.

### 3.2. Dịch vụ Quản trị CV (`backend/app/services/admin_cv_service.py`)
1. **`list_cvs(...)`:**
   - Lọc theo `status` (`UPLOADED`, `PROCESSING`, `COMPLETED`, `FAILED`), `file_type` (`pdf`, `docx`), `error_code`, `search` (theo `file_name` hoặc `user.email`), `date_from` / `date_to`, sắp xếp (`created_at`, `file_size`, `processing_duration_ms`, `retry_count`) và phân trang (`page`, `page_size`).
   - Trả thêm khối tóm tắt `summary` (`total`, `completed`, `failed`, `processing`, `avg_duration_ms`) để hiển thị ngay đầu trang `/admin/cvs`.
   - **Không** trả `file_path` tuyệt đối trên máy chủ ra API response (tránh lộ cấu trúc thư mục server).
2. **`retry_single_cv(db, *, cv_id, actor, reason=None, ip_address=None, request_id=None)`:**
   - Tìm `cv = db.query(CV).filter(CV.id == cv_id).first()`; không có $\rightarrow$ `404 NotFoundError`.
   - Chỉ cho retry khi `cv.status in {"FAILED", "UPLOADED", "PROCESSING"}` (nếu đã `COMPLETED` $\rightarrow$ `400 BadRequestError("CV này đã xử lý thành công, không cần chạy lại.")`).
   - Thực thi kiểm định file vật lý + chạy lại parser (`PDFParser` / `DocxParser`), đo `processing_duration_ms`, tăng `cv.retry_count += 1`:
     - Nếu tệp thiếu trên ổ đĩa $\rightarrow$ `status = "FAILED"`, `error_code = "FILE_NOT_FOUND"`.
     - Nếu đọc thành công không lỗi $\rightarrow$ `status = "COMPLETED"`, `error_code = None`, `error_message = None`.
     - Nếu vẫn lỗi $\rightarrow$ giữ `status = "FAILED"`, cập nhật `error_code`, `error_message` mới nhất và ghi `SystemLogService.log_error(...)`.
   - **Tuyệt đối không truy vấn hay sửa `CandidateProfile`.**
   - Ghi `AuditService.record(action="CV_RETRY_SINGLE", resource_type="cv", resource_id=str(cv.id), before_state=..., after_state=..., commit=False)` và `db.commit()` nguyên tử.
3. **`retry_failed_cvs(db, *, actor, error_code=None, limit=50, reason=None, ip_address=None, request_id=None)`:**
   - Chọn tối đa `limit` (`1..100`, mặc định `50`) bản ghi có `status == "FAILED"` (lọc thêm theo `error_code` nếu truyền; mặc định bỏ qua `FILE_NOT_FOUND` và `UNSUPPORTED_FORMAT` trừ khi Admin chỉ định tường minh).
   - Chạy lại từng bản ghi bằng cùng logic an toàn không chạm `CandidateProfile`, đếm `attempted_count`, `succeeded_count`, `still_failed_count`.
   - Ghi 1 bản ghi tổng hợp `AuditService.record(action="CV_RETRY_BATCH", resource_type="cv", resource_id=None, after_state=..., commit=False)` và `db.commit()`.

### 3.3. Nâng cấp `AdminDashboardService` (`IMP-36` Alerts)
- Cập nhật `AdminFailedCVPreview` trong `GET /api/v1/admin/dashboard/overview` trả kèm `error_code`, `error_message`, `retry_count` để Admin nhìn thấy ngay nguyên nhân CV lỗi từ trang Tổng quan.

---

## 4. Hợp Đồng REST API (`backend/app/api/v1/admin/cvs.py`)

Toàn bộ route nằm dưới `admin_router` (`/api/v1/admin/cvs`, bảo vệ bởi `Depends(require_admin)`):

| Method & Endpoint | Request / Query | Response (`200 OK`) | Audit Action |
| :--- | :--- | :--- | :--- |
| `GET /api/v1/admin/cvs` | `page`, `page_size (1..100)`, `search`, `status`, `file_type`, `error_code`, `sort_by`, `sort_order` | `AdminCVListResponse` (`summary`, `items[]` không chứa `file_path`/nội dung CV, phân trang) | — |
| `POST /api/v1/admin/cvs/{cv_id}/retry` | `{"reason": Optional[str]}` (tùy chọn) | `AdminCVRetryResponse` (`cv`, `succeeded`, `message`) | `CV_RETRY_SINGLE` |
| `POST /api/v1/admin/cvs/retry-failed` | `{"error_code": Optional[str], "limit": int = 50, "reason": Optional[str]}` | `AdminCVBatchRetryResponse` (`attempted_count`, `succeeded_count`, `still_failed_count`, `results[]`) | `CV_RETRY_BATCH` |

---

## 5. Đặc Tả Giao Diện Frontend (`/admin/cvs`)

- Kích hoạt mục **`Xử lý CV`** (`/admin/cvs`) trong [AdminLayout.tsx](file:///d:/JobAgent/frontend/src/components/admin/AdminLayout.tsx) (gỡ trạng thái disabled & nhãn *"Sắp ra mắt"*).
- Xây dựng [AdminCVsView.tsx](file:///d:/JobAgent/frontend/src/components/admin/AdminCVsView.tsx) chuẩn Modern SaaS:
  1. **Header & Hàng KPI nhanh (4 thẻ gọn):** Tổng CV, Tỷ lệ thành công (`%`), CV đang lỗi (`FAILED`), Thời gian xử lý trung bình (`ms`), kèm nút **"Thử lại tất cả CV lỗi"** (disable khi `failed == 0`, mở modal xác nhận tùy chọn lọc theo mã lỗi & lý do).
  2. **Thanh lọc:** Ô tìm kiếm theo tên file hoặc email người tải, lọc trạng thái (`Tất cả` / `COMPLETED` / `FAILED` / `PROCESSING` / `UPLOADED`), lọc định dạng (`PDF` / `DOCX`), lọc mã lỗi (`error_code`).
  3. **Bảng giám sát CV (Privacy-First):**
     - Cột: `Tệp CV` (tên file + định dạng + dung lượng KB/MB), `Người tải lên` (email), `Trạng thái` (badge emerald/amber/neutral), `Chẩn đoán lỗi` (`error_code` + trích đoạn `error_message`), `Hiệu năng` (`processing_duration_ms` & `retry_count`), `Thời gian`, `Thao tác` (`Thử lại` cho CV lỗi, `Xem lỗi` mở slide-over kỹ thuật).
  4. **Banner bảo mật quyền riêng tư:** Ghi rõ chỉ hiển thị metadata và chẩn đoán kỹ thuật; không đọc nội dung CV cá nhân và thao tác thử lại không ghi đè Hồ sơ năng lực của ứng viên.

---

## 6. Bản Đồ File Triển Khai (`IMP-38`)

| STT | File | Hành động | Nội dung chính |
| :-: | :--- | :---: | :--- |
| 1 | `backend/app/models/cv.py` | Sửa | Thêm 4 cột (`error_code`, `error_message`, `retry_count`, `processing_duration_ms`) & enum `CVErrorCode` |
| 2 | `backend/alembic/versions/0005_add_cv_diagnostics_columns.py` | **Mới** | Migration nâng từ `0004_add_job_lifecycle_columns` (batch mode SQLite/PostgreSQL) |
| 3 | `backend/app/services/cv_service.py` & `admin_dashboard_service.py` | Sửa | Đo `processing_duration_ms`, ghi nhận `FAILED`/`error_code`/`error_message` an toàn; bổ sung trường chẩn đoán vào Dashboard failed CVs |
| 4 | `backend/app/schemas/admin_cv.py` & `app/services/admin_cv_service.py` | **Mới** | Schemas + service liệt kê, lọc, retry đơn lẻ & retry hàng loạt (bảo toàn `CandidateProfile`, ghi `AuditService`) |
| 5 | `backend/app/api/v1/admin/cvs.py` & `admin/__init__.py` | **Mới / Sửa** | 3 endpoints `/api/v1/admin/cvs/*` |
| 6 | `backend/tests/test_admin_imp38.py` & `test_imp48_imp49.py` | **Mới / Sửa** | Kiểm thử toàn diện `AC-1`..`AC-6` + xác minh 4 cột mới trên `cvs` trong Alembic smoke test |
| 7 | `frontend/src/types/api.ts`, `services/api.ts` | Sửa | Bổ sung types & `adminApi` cho CV list & retry |
| 8 | `frontend/src/components/admin/AdminCVsView.tsx` & `AdminLayout.tsx` | **Mới / Sửa** | Màn hình `/admin/cvs` + mở khóa mục Sidebar |

---

## 7. Tiêu Chí Nghiệm Thu (`IMP-38` Acceptance Criteria)

1. **AC-1 (RBAC & Privacy-First):** Guest (`401`) và User (`403`) bị chặn trên cả 3 endpoint; response JSON của `GET /api/v1/admin/cvs` tuyệt đối không chứa `file_path` hay nội dung văn bản trích xuất từ CV.
2. **AC-2 (CV Diagnostics Instrumentation):** Upload CV thành công ghi nhận `processing_duration_ms >= 1` và `status == 'COMPLETED'`; khi parser phát sinh ngoại lệ (vd PDF lỗi/mã hóa), bản ghi lưu `status == 'FAILED'`, `error_code`, `error_message` và ghi `SystemLog`.
3. **AC-3 (Single Retry & Strict Profile Independence):** Khi Admin retry 1 CV `FAILED` có tệp hợp lệ, CV chuyển `COMPLETED`, `retry_count` tăng 1, `error_code`/`error_message` được xóa, ghi `CV_RETRY_SINGLE` vào `audit_logs`, và **`CandidateProfile` của ứng viên hoàn toàn không thay đổi** (xác minh bằng snapshot trước/sau).
4. **AC-4 (Retry Missing File & Completed Guard):** Retry CV bị xóa file vật lý giữ `status == 'FAILED'` với `error_code == 'FILE_NOT_FOUND'` và vẫn tăng `retry_count`; retry CV đã `COMPLETED` bị chặn với `400 BadRequestError`.
5. **AC-5 (Batch Retry & Audit Trail):** `POST /api/v1/admin/cvs/retry-failed` xử lý hàng loạt đúng theo bộ lọc `error_code`/`limit`, trả đủ `attempted_count`, `succeeded_count`, `still_failed_count` và ghi `CV_RETRY_BATCH` vào `audit_logs`.
6. **AC-6 (Quality Gates & Chrome UI):** Toàn bộ `pytest` PASS 100% (gồm Alembic `0005` upgrade/downgrade), `npm run build` 0 lỗi, kiểm thử trực tiếp `/admin/cvs` trên Chrome không lỗi console/layout.
