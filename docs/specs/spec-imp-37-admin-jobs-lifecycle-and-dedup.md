# Đặc Tả Kỹ Thuật Chi Tiết: Quản Lý Kho Việc Làm, Mức Lương, Bulk Import & Gộp Trùng Lặp — Full-Stack (`IMP-37`)

- **Mã đặc tả (Spec ID):** `SPEC-IMP-37-ADMIN-JOBS-LIFECYCLE-DEDUP`
- **Hạng mục lộ trình:** `IMP-37` (kèm màn hình `/admin/jobs` của `IMP-41`) trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
- **Tài liệu liên kết:**
  - Tổng quan Admin: [spec-admin-portal-and-rbac.md](file:///d:/JobAgent/docs/specs/spec-admin-portal-and-rbac.md)
  - Nền tảng RBAC/Audit (`IMP-35` — `DONE`): [spec-imp-35-admin-rbac-and-audit.md](file:///d:/JobAgent/docs/specs/spec-imp-35-admin-rbac-and-audit.md)
  - Admin Shell & Dashboard (`IMP-36` — `DONE`): [spec-imp-36-admin-dashboard-and-users.md](file:///d:/JobAgent/docs/specs/spec-imp-36-admin-dashboard-and-users.md)
- **Yêu cầu chức năng & Use Case:** `FR-047`, `FR-054` / `UC-16`
- **Migration nối tiếp:** `0003_add_admin_rbac_and_audit` $\rightarrow$ **`0004_add_job_lifecycle_columns`**
- **Ngày tạo:** 2026-12-02
- **Trạng thái:** `DONE` *(Backend + Migration `0004` + Frontend `/admin/jobs` + 158/158 pytest + Chrome verified)*

---

## 1. Mục Tiêu & Phạm Vi Triển Khai (Full-Stack: Core + Advanced Ops)

`IMP-37` cung cấp năng lực quản trị toàn vòng đời kho việc làm cho Admin, đồng bộ đầy đủ với cấu trúc lương (`salary_min`, `salary_max`, `salary_currency`) và Open AI/IT Taxonomy (`role_id`, `canonical_skills`), đồng thời nâng cấp Dashboard `IMP-36` sang số liệu trạng thái job thực tế.

### 1.1. Tầng 1 — Core Job Management (Bắt buộc)
1. **Mở rộng Database & Migration `0004_add_job_lifecycle_columns`:**
   - Thêm 4 cột vào bảng `jobs`: `status` (`ACTIVE` | `HIDDEN` | `EXPIRED` | `DUPLICATE`, mặc định `'ACTIVE'`, indexed), `expires_at` (`TIMESTAMPTZ NULL`, indexed), `canonical_hash` (`VARCHAR(64) NULL`, indexed), `duplicate_of_id` (`UUID NULL FK jobs.id ON DELETE SET NULL`, indexed).
2. **Bảo vệ luồng tìm kiếm ứng viên & nâng cấp Dashboard:**
   - `JobService.search_jobs`, `JobService.get_random_jobs` và nhánh random của `SmartJobResolver` chỉ trả các job có `Job.status == "ACTIVE"`.
   - `AdminDashboardService.get_overview` đọc số liệu thật cho `active_jobs`, `hidden_jobs`, `expired_jobs` (thay cho giá trị placeholder `0` từ `IMP-36`).
3. **CRUD & Kiểm duyệt Trạng thái (5 API):**
   - `GET /api/v1/admin/jobs`: Phân trang, tìm kiếm (`title`/`company`/`location`), lọc theo `status`, `source`, `is_remote`, `salary_currency`, `has_salary`, sắp xếp (`created_at`, `title`, `salary_max`), kèm `saved_count` (GROUP BY, không N+1).
   - `POST /api/v1/admin/jobs`: Tạo job thủ công (đầy đủ `salary_min`/`salary_max`/`salary_currency` với kiểm tra `salary_min <= salary_max`, `expires_at`), tự tính `canonical_hash` + `role_id`/`canonical_skills` qua `TaxonomyService`, ghi `AuditService.record(action="JOB_CREATE")`.
   - `PUT /api/v1/admin/jobs/{job_id}`: Chỉnh sửa toàn bộ thông tin việc làm & mức lương, tự tính lại `canonical_hash`, `role_id`, `canonical_skills`, ghi `AuditService.record(action="JOB_UPDATE")`.
   - `PATCH /api/v1/admin/jobs/{job_id}/status`: Chuyển nhanh `ACTIVE` / `HIDDEN` / `EXPIRED` (kèm `reason` tùy chọn), ghi `AuditService.record(action="JOB_STATUS_UPDATE")`.
   - `DELETE /api/v1/admin/jobs/{job_id}`: Xóa job kèm `before_state` vào `audit_logs` (hiển thị cảnh báo số lượng `saved_jobs` bị ảnh hưởng trước khi xác nhận trên UI).
   - `POST /api/v1/admin/jobs/expire-overdue`: Quét và chuyển hàng loạt các job `ACTIVE` có `expires_at < now_utc` sang `EXPIRED` + ghi `audit_logs`.

### 1.2. Tầng 2 — Bulk Import & Job Deduplication
1. **`POST /api/v1/admin/jobs/bulk-import`:**
   - Nhận danh sách việc làm dạng JSON (`items: List[AdminJobCreateRequest]`, tối đa 200 bản ghi/lô) hoặc tệp CSV/JSON upload (`multipart/form-data`), kiểm tra schema từng dòng, chuẩn hóa Open Taxonomy, phát hiện trùng lặp theo `external_id` hoặc `canonical_hash` (tùy chọn `on_duplicate: "skip" | "update"`), trả báo cáo chi tiết (`created_count`, `updated_count`, `skipped_count`, `errors[]`).
2. **`GET /api/v1/admin/jobs/duplicates`:**
   - Gom nhóm các job `status != 'DUPLICATE'` có cùng `canonical_hash` (hoặc cùng `external_id` khác `NULL`) có số lượng $\ge 2$, kèm số `saved_count`, mức độ đầy đủ thông tin (`has_salary`, `skills_count`, `description_length`) để Admin chọn bản ghi chính.
3. **`POST /api/v1/admin/jobs/merge-duplicates`:**
   - Gộp danh sách `duplicate_job_ids` vào `primary_job_id` trong **1 transaction nguyên tử**:
     - Di chuyển toàn bộ `SavedJob` từ các `duplicate_job_ids` sang `primary_job_id` (xóa bản ghi `SavedJob` trùng nếu cùng `user_id` đã lưu sẵn `primary_job_id` để không bao giờ vi phạm `uq_saved_jobs_user_job`).
     - Gán `status = "DUPLICATE"` và `duplicate_of_id = primary_job_id` cho các job phụ (không xóa cứng để bảo toàn liên kết kiểm toán/lịch sử).
     - Ghi `AuditService.record(action="JOB_MERGE_DUPLICATES", ...)`.

### 1.3. Phạm vi Frontend (`/admin/jobs`)
- Kích hoạt mục **`Quản lý việc làm`** (`/admin/jobs`) trong [AdminLayout.tsx](file:///d:/JobAgent/frontend/src/components/admin/AdminLayout.tsx) (gỡ trạng thái disabled & nhãn *"Sắp ra mắt"*).
- Xây dựng [AdminJobsView.tsx](file:///d:/JobAgent/frontend/src/components/admin/AdminJobsView.tsx) gồm 2 tab gọn:
  1. **Danh sách việc làm:** Thanh lọc (`search`, `status`, `source`, `salary_currency`, `has_salary`), nút **Thêm việc làm**, **Nhập hàng loạt (JSON/CSV)**, **Quét hết hạn**; bảng việc làm hiển thị trạng thái (`ACTIVE`/`HIDDEN`/`EXPIRED`/`DUPLICATE`), badge mức lương (`salary_range` / *"Thỏa thuận"*), số người đã lưu, nút Sửa / Ẩn-Hiện / Xóa.
  2. **Rà soát trùng lặp:** Liệt kê các cụm trùng lặp kèm radio chọn bản ghi chính và nút **Gộp vào bản ghi chính** (kèm modal xác nhận bảo toàn `saved_jobs`).

---

## 2. Thiết Kế Cơ Sở Dữ Liệu & Alembic Migration (`0004`)

### 2.1. Mở rộng bảng `jobs` ([backend/app/models/job.py](file:///d:/JobAgent/backend/app/models/job.py))

```python
class JobStatus(str, Enum):
    ACTIVE = "ACTIVE"
    HIDDEN = "HIDDEN"
    EXPIRED = "EXPIRED"
    DUPLICATE = "DUPLICATE"
```

| Tên cột | Kiểu SQLAlchemy | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `status` | `Column(String(32), nullable=False, default="ACTIVE", server_default="ACTIVE", index=True)` | `NOT NULL`, `INDEX` (`ix_jobs_status`) | `ACTIVE` \| `HIDDEN` \| `EXPIRED` \| `DUPLICATE` |
| `expires_at` | `Column(DateTime(timezone=True), nullable=True, index=True)` | `NULL`, `INDEX` (`ix_jobs_expires_at`) | Hạn hiển thị tin tuyển dụng (tùy chọn) |
| `canonical_hash` | `Column(String(64), nullable=True, index=True)` | `NULL`, `INDEX` (`ix_jobs_canonical_hash`) | `SHA256(norm(title) + "|" + norm(company) + "|" + norm(location))` phục vụ phát hiện trùng lặp |
| `duplicate_of_id` | `Column(Uuid, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True, index=True)` | `NULL`, `FK`, `INDEX` | Trỏ tới `primary_job_id` khi `status == 'DUPLICATE'` |

### 2.2. Hàm tính `canonical_hash` xác định
```python
def compute_job_canonical_hash(
    title: Optional[str],
    company: Optional[str],
    location: Optional[str],
) -> str:
    """Normalize Vietnamese/Unicode whitespace & case, then compute SHA-256 dedup fingerprint."""
    def _norm(val: Optional[str]) -> str:
        text = unicodedata.normalize("NFKD", (val or "").strip().lower())
        text = "".join(ch for ch in text if not unicodedata.combining(ch))
        text = text.replace("đ", "d")
        return " ".join(re.findall(r"[a-z0-9]+", text))

    raw_key = f"{_norm(title)}|{_norm(company)}|{_norm(location)}"
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
```
- Tự động tính `canonical_hash` trong `JobService._seed_initial_jobs_if_empty`, `JobService.upsert_web_jobs`, `AdminJobService.create_job`, `AdminJobService.update_job`, và `AdminJobService.bulk_import_jobs`.
- Trong migration `0004_add_job_lifecycle_columns.py` (`down_revision = "0003_add_admin_rbac_and_audit"`, `op.batch_alter_table("jobs")`), không bắt buộc chạy Python backfill bên trong DDL migration; `AdminJobService.find_duplicate_groups` sẽ tự tính/backfill `canonical_hash` cho các dòng cũ còn `NULL` nếu gặp.

---

## 3. Hợp Đồng REST API & Schemas (`backend/app/schemas/admin_job.py`)

Toàn bộ route nằm dưới `admin_router` (`/api/v1/admin/jobs`, bảo vệ bởi `Depends(require_admin)`):

| Method & Endpoint | Request / Query | Response (`200` / `201`) | Audit Action |
| :--- | :--- | :--- | :--- |
| `GET /api/v1/admin/jobs` | `page`, `page_size (1..100)`, `search`, `status`, `source`, `is_remote`, `salary_currency`, `has_salary`, `sort_by`, `sort_order` | `AdminJobListResponse` (`items[]` gồm `salary_range`, `status`, `expires_at`, `canonical_hash`, `duplicate_of_id`, `saved_count`, phân trang) | — |
| `POST /api/v1/admin/jobs` | `AdminJobCreateRequest` (`title`, `company`, `location`, `employment_type`, `is_remote`, `salary_min`, `salary_max`, `salary_currency`, `description`, `required_skills`, `preferred_skills`, `experience_requirements`, `url`, `source`, `status`, `expires_at`) | `AdminJobItem` (`201 Created`) | `JOB_CREATE` |
| `PUT /api/v1/admin/jobs/{job_id}` | `AdminJobUpdateRequest` (validate `salary_min <= salary_max`, chuẩn hóa `VND`/`USD`) | `AdminJobItem` | `JOB_UPDATE` |
| `PATCH /api/v1/admin/jobs/{job_id}/status` | `{"status": "ACTIVE"\|"HIDDEN"\|"EXPIRED", "reason": Optional[str]}` | `AdminJobItem` | `JOB_STATUS_UPDATE` |
| `DELETE /api/v1/admin/jobs/{job_id}` | — | `{"message": "...", "deleted_job_id": "..."}` | `JOB_DELETE` |
| `POST /api/v1/admin/jobs/expire-overdue` | — | `{"expired_count": int, "expired_job_ids": List[str]}` | `JOB_EXPIRE_OVERDUE` |
| `POST /api/v1/admin/jobs/bulk-import` | JSON `{"items": [...], "on_duplicate": "skip"\|"update"}` hoặc CSV text trong `{"csv_content": "...", "on_duplicate": "skip"\|"update"}` (tối đa 200 dòng/lần) | `AdminJobBulkImportResponse` (`total_rows`, `created_count`, `updated_count`, `skipped_count`, `errors[]`) | `JOB_BULK_IMPORT` |
| `GET /api/v1/admin/jobs/duplicates` | — | `AdminJobDuplicateGroupsResponse` (`total_groups`, `groups[]` gồm `match_type`, `match_key`, `jobs[]`) | — |
| `POST /api/v1/admin/jobs/merge-duplicates` | `{"primary_job_id": UUID, "duplicate_job_ids": List[UUID], "reason": Optional[str]}` | `AdminJobMergeResponse` (`primary_job_id`, `merged_count`, `migrated_saved_jobs`, `deduplicated_saved_jobs`) | `JOB_MERGE_DUPLICATES` |

### Quy tắc an toàn khi gộp trùng (`merge_duplicates`)
1. `primary_job_id` phải tồn tại và `status != 'DUPLICATE'`; `duplicate_job_ids` không được rỗng và không được chứa `primary_job_id` (vi phạm $\rightarrow$ `400 BadRequestError`).
2. Duyệt từng `SavedJob` có `job_id IN duplicate_job_ids`:
   - Nếu `(saved.user_id, primary_job_id)` **chưa tồn tại** trong `saved_jobs`: cập nhật `saved.job_id = primary_job_id` (`migrated_saved_jobs += 1`).
   - Nếu **đã tồn tại**: xóa bản ghi `saved` dư (`deduplicated_saved_jobs += 1`).
3. Với mỗi job phụ: gán `status = "DUPLICATE"`, `duplicate_of_id = primary_job_id`.
4. Commit nguyên tử kèm `AuditService.record(action="JOB_MERGE_DUPLICATES", ...)`.

---

## 4. Bản Đồ File Triển Khai (`IMP-37`)

| STT | File | Hành động | Nội dung chính |
| :-: | :--- | :---: | :--- |
| 1 | `backend/app/models/job.py` | Sửa | Thêm `JobStatus`, 4 cột (`status`, `expires_at`, `canonical_hash`, `duplicate_of_id`) & `compute_job_canonical_hash` |
| 2 | `backend/alembic/versions/0004_add_job_lifecycle_columns.py` | **Mới** | Migration nâng từ `0003_add_admin_rbac_and_audit` (batch mode SQLite/PostgreSQL) |
| 3 | `backend/app/services/job_service.py`, `smart_job_resolver.py`, `admin_dashboard_service.py` | Sửa | Lọc `Job.status == "ACTIVE"` ở search/random; tính `canonical_hash` ở seed/upsert; cập nhật KPI thật trên Dashboard |
| 4 | `backend/app/schemas/admin_job.py` & `app/services/admin_job_service.py` | **Mới** | Schemas + service CRUD, status, expire-overdue, bulk import JSON/CSV, duplicate detection & atomic merge |
| 5 | `backend/app/api/v1/admin/jobs.py` & `admin/__init__.py` | **Mới / Sửa** | 9 endpoints `/api/v1/admin/jobs/*` |
| 6 | `backend/tests/test_admin_imp37.py` & `test_imp48_imp49.py` | **Mới / Sửa** | Kiểm thử toàn diện `AC-1`..`AC-6` + kiểm tra 4 cột mới ở Alembic smoke test |
| 7 | `frontend/src/types/api.ts`, `services/api.ts` | Sửa | Bổ sung types & `adminApi` cho Jobs CRUD, Bulk Import & Duplicates |
| 8 | `frontend/src/components/admin/AdminJobsView.tsx` & `AdminLayout.tsx` | **Mới / Sửa** | Màn hình `/admin/jobs` (CRUD modal có mức lương, Bulk Import modal, Tab Rà soát & Gộp trùng lặp) + mở khóa mục Sidebar |

---

## 5. Tiêu Chí Nghiệm Thu (`IMP-37` Acceptance Criteria)

1. **AC-1 (RBAC & Lifecycle Isolation):** Guest (`401`) và User (`403`) bị chặn trên cả 9 endpoint; khi Admin ẩn (`HIDDEN`) hoặc hết hạn (`EXPIRED`) một job, job đó **biến mất ngay** khỏi `POST /api/v1/jobs/search` và `GET /api/v1/jobs/random/{n}` của ứng viên, đồng thời Dashboard `hidden_jobs`/`expired_jobs` cập nhật đúng.
2. **AC-2 (CRUD + Salary Validation + Taxonomy Sync):** Tạo/sửa job với `salary_min > salary_max` bị chặn `422`; tạo/sửa hợp lệ tự động tính `role_id`, `canonical_skills`, `canonical_hash` và ghi `audit_logs`.
3. **AC-3 (Expire Overdue Sweep):** Job có `expires_at` ở quá khứ được `POST /expire-overdue` chuyển sang `EXPIRED` (không chạm job `expires_at` tương lai hoặc `NULL`).
4. **AC-4 (Bulk Import JSON & CSV):** Nhập hỗn hợp bản ghi hợp lệ, bản ghi trùng (`skip` và `update`) và bản ghi lỗi trả chính xác `created_count`, `updated_count`, `skipped_count`, `errors[]`.
5. **AC-5 (Duplicate Detection & Safe `saved_jobs` Merge):** Gộp 2 job trùng khi User A chỉ lưu job phụ và User B lưu cả 2 job $\rightarrow$ cả User A và User B đều giữ đúng 1 bản ghi `SavedJob` trỏ tới `primary_job_id` (0 lỗi unique constraint), job phụ chuyển `status='DUPLICATE'` & `duplicate_of_id=primary_job_id`, ghi `JOB_MERGE_DUPLICATES` vào `audit_logs`.
6. **AC-6 (Quality Gates & Chrome UI):** Toàn bộ `pytest` PASS 100% (gồm Alembic `0004` upgrade/downgrade), `npm run build` 0 lỗi, kiểm thử trực tiếp `/admin/jobs` trên Chrome không lỗi console/layout.
