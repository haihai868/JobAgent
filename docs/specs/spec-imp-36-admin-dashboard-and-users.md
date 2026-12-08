# Đặc Tả Kỹ Thuật Chi Tiết: Admin Dashboard & Quản Lý Người Dùng — Full-Stack (`IMP-36`)

- **Mã đặc tả (Spec ID):** `SPEC-IMP-36-ADMIN-DASHBOARD-AND-USERS`
- **Hạng mục lộ trình:** `IMP-36` (kèm khung điều hướng nền tảng của `IMP-41`) trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
- **Tài liệu liên kết:**
  - Tổng quan Admin: [spec-admin-portal-and-rbac.md](file:///d:/JobAgent/docs/specs/spec-admin-portal-and-rbac.md)
  - Nền tảng đã hoàn thiện (`IMP-35`): [spec-imp-35-admin-rbac-and-audit.md](file:///d:/JobAgent/docs/specs/spec-imp-35-admin-rbac-and-audit.md)
- **Yêu cầu chức năng & Use Cases:** `FR-045`, `FR-046`, `FR-054` / `UC-14`, `UC-15`
- **Migration mới:** **Không cần** (dùng trực tiếp 15 bảng hiện tại ở revision `0003_add_admin_rbac_and_audit`)
- **Ngày tạo:** 2026-12-02
- **Trạng thái:** `DONE` (3/3 integration test suites + 151/151 toàn suite + Frontend build OK + 7/7 Chrome live checks passed)

---

## 1. Mục Tiêu & Phạm Vi Triển Khai (Full-Stack Vertical Slice)

`IMP-36` bàn giao lát cắt dọc hoàn chỉnh đầu tiên có giao diện thực tế của phân hệ Quản trị, xây dựng trực tiếp trên nền tảng `IMP-35` (`require_admin`, `AntiLockoutGuard`, `AuditService`, `SystemLogService`):

### 1.1. Phạm vi Backend
1. **Admin Dashboard API (`UC-14` / `FR-045`):**
   - `GET /api/v1/admin/dashboard/overview?days=7|30`: Tổng hợp 100% số liệu thật từ 15 bảng hiện có (Users, CVs, Jobs gồm phân bổ có lương / thỏa thuận, hội thoại từ `conversation_threads` & `conversation_messages`, cảnh báo `system_logs`, CV `FAILED`, kỹ năng `AI_EXTRACTED` chờ duyệt, và chuỗi xu hướng theo ngày 7/30 ngày), đồng thời giữ cấu trúc **forward-compatible** (`hidden_jobs: 0`, `expired_jobs: 0`, `telemetry.enabled: false`) để `IMP-37` & `IMP-39` cắm dữ liệu vào không vỡ giao diện.
2. **Admin User Management API (`UC-15` / `FR-046`):**
   - `GET /api/v1/admin/users`: Danh sách phân trang, tìm kiếm (`email`/`full_name`), lọc (`role`, `is_active`), sắp xếp (`created_at`, `email`, `role`) kèm đếm metadata tổng hợp bằng truy vấn gom nhóm `GROUP BY` (0 lỗi N+1).
   - `GET /api/v1/admin/users/{user_id}`: Chi tiết metadata tuân thủ **Privacy-First** (`cv_count`, `failed_cv_count`, `saved_jobs_count`, `chat_threads_count`, `chat_messages_30d`, `has_profile_skills`, `active_sessions_count`) + **5 bản ghi `audit_logs` gần nhất liên quan tới user đó** (tuyệt đối không trả nội dung CV, nội dung Profile hay nội dung hội thoại).
   - `PATCH /api/v1/admin/users/{user_id}/status`: Khóa / mở khóa tài khoản (`is_active`), hỗ trợ trường `reason` tùy chọn ($\le 500$ ký tự), qua `AntiLockoutGuard`, **tự động thu hồi toàn bộ `refresh_tokens` đang hoạt động** khi `is_active = false`, và ghi `AuditService.record(action="USER_STATUS_UPDATE", ...)` trong cùng DB transaction.
   - `PATCH /api/v1/admin/users/{user_id}/role`: Nâng/hạ vai trò (`USER` $\leftrightarrow$ `ADMIN`), hỗ trợ `reason` tùy chọn, qua `AntiLockoutGuard`, và ghi `AuditService.record(action="USER_ROLE_UPDATE", ...)` trong cùng DB transaction.

### 1.2. Phạm vi Frontend (React 19 + `react-router-dom` + `recharts`)
1. **Chuẩn hóa định tuyến & biểu đồ:** Cài `react-router-dom` và `recharts` vào `frontend/package.json`.
2. **Khung Admin Portal (`/admin/*`):**
   - Bọc `<BrowserRouter>` tại `main.tsx`, giữ nguyên toàn bộ không gian ứng viên ở `/` (chỉ hiển thị nút **"Khu vực quản trị"** trên Sidebar khi `user?.role === 'ADMIN'`).
   - `<AdminRouteGuard>`: Chặn Guest và `USER` tại client (hiện trang từ chối truy cập gọn gàng kèm nút quay về `/` hoặc đăng nhập; backend vẫn luôn kiểm tra `require_admin`).
   - `<AdminLayout>`: Ẩn ngăn `Chatbot AI`, dùng chung bộ Design Tokens Obsidian/Slate + `#2E51A2` (Light & Dark mode), hiển thị **đủ khung 8 mục Admin Sidebar** (2 mục hoạt động ngay: `Tổng quan hệ thống` `/admin/dashboard`, `Quản lý người dùng` `/admin/users`; 6 mục thuộc `IMP-37`..`IMP-40` ở trạng thái disabled kèm nhãn *"Sắp ra mắt"*).
3. **Hai màn hình đầy đủ chức năng:**
   - `<AdminDashboardView>` (`/admin/dashboard`): Bộ chọn 7 / 30 ngày, 4 KPI Cards, 2 biểu đồ Recharts (Xu hướng hoạt động & CV), Khối cảnh báo vận hành.
   - `<AdminUsersView>` (`/admin/users`): Thanh tìm kiếm/lọc/sắp xếp, bảng người dùng phân trang, ngăn kéo chi tiết `AdminUserDetailSlideOver` (metadata + 5 audit logs gần nhất), và hộp thoại xác nhận có ô nhập lý do tùy chọn cho thao tác Khóa/Mở khóa & Đổi vai trò (vô hiệu hóa thao tác tự khóa/tự hạ quyền ngay trên hàng của chính Admin đang đăng nhập).

---

## 2. Kiến Trúc Luồng Dữ Liệu & Bảo Mật

```mermaid
flowchart LR
    subgraph FE ["Frontend React 19 (react-router-dom + recharts)"]
        CAND["/ (Không gian Ứng viên)\nNút 'Khu vực quản trị' chỉ hiện khi role=ADMIN"]
        GUARD["AdminRouteGuard\nKiểm tra user?.role === 'ADMIN'"]
        LAY["AdminLayout (Ẩn Chatbot Drawer)\nSidebar 8 mục (2 active + 6 Sắp ra mắt)"]
        DASH["/admin/dashboard\n4 KPI + 2 Recharts + Alerts"]
        USR["/admin/users\nFilter Table + Detail SlideOver + Confirm Modal"]
        CAND --> GUARD --> LAY
        LAY --> DASH
        LAY --> USR
    end

    subgraph BE ["Backend FastAPI (/api/v1/admin/* + Depends(require_admin))"]
        API_D["admin/dashboard.py\nGET /dashboard/overview?days=7|30"]
        API_U["admin/users.py\nGET/PATCH /users/*"]
        SVC["AdminDashboardService & AdminUserService"]
        G["AntiLockoutGuard (IMP-35)"]
        A["AuditService (IMP-35, atomic)"]
        DB[("SQLite / PostgreSQL\n15 bảng hiện tại")]
        API_D --> SVC --> DB
        API_U --> SVC
        SVC --> G
        SVC --> A --> DB
    end

    DASH --> API_D
    USR --> API_U
```

---

## 3. Đặc Tả Chi Tiết Backend API & Schemas

Tất cả endpoint đăng ký vào `admin_router` (`/api/v1/admin`, đã gắn `dependencies=[Depends(require_admin)]` từ `IMP-35`). File schema đặt tại [backend/app/schemas/admin.py](file:///d:/JobAgent/backend/app/schemas/admin.py).

### 3.1. `GET /api/v1/admin/dashboard/overview`
- **Query params:** `days: Literal[7, 30] = 7` (validate chỉ nhận `7` hoặc `30`, mặc định `7`).
- **Response (`200 OK` — `AdminDashboardOverviewResponse`):**
  ```json
  {
    "window_days": 7,
    "generated_at": "2026-12-02T03:00:00Z",
    "kpis": {
      "users": {
        "total_users": 24,
        "new_users_in_window": 5,
        "active_users": 22,
        "locked_users": 2,
        "admin_users": 2
      },
      "cvs": {
        "total_cvs": 41,
        "completed_cvs": 37,
        "failed_cvs": 3,
        "processing_cvs": 1,
        "completed_rate_pct": 90.2
      },
      "jobs": {
        "total_jobs": 14,
        "active_jobs": 14,
        "hidden_jobs": 0,
        "expired_jobs": 0,
        "salaried_jobs": 12,
        "negotiable_jobs": 2,
        "remote_jobs": 4
      },
      "ai_activity": {
        "total_threads": 19,
        "messages_in_window": 128,
        "active_chat_users_in_window": 9,
        "telemetry": {
          "enabled": false,
          "total_tokens": null,
          "avg_latency_ms": null,
          "p95_latency_ms": null,
          "error_rate_pct": null
        }
      }
    },
    "trends": [
      {
        "date": "2026-11-26",
        "new_users": 1,
        "cv_uploads": 4,
        "cv_failed": 0,
        "chat_messages": 18
      }
    ],
    "alerts": {
      "pending_ai_skills_count": 3,
      "recent_system_errors": [
        {
          "id": "...",
          "level": "ERROR",
          "service": "api",
          "message": "...",
          "request_id": "9f8e7d6c5b4a3210",
          "created_at": "2026-12-02T02:45:00Z"
        }
      ],
      "recent_failed_cvs": [
        {
          "id": "...",
          "user_id": "...",
          "user_email": "user@example.com",
          "file_name": "corrupt.pdf",
          "file_type": "pdf",
          "file_size": 120400,
          "status": "FAILED",
          "created_at": "2026-12-02T01:20:00Z"
        }
      ]
    }
  }
  ```
- **Quy tắc tính toán chuẩn:**
  - `trends` luôn trả **đủ đúng `window_days` phần tử liên tiếp** (theo UTC date từ `today - (days - 1)` đến `today`), điền `0` cho ngày không có sự kiện để biểu đồ Recharts không bị đứt trục X.
  - `completed_rate_pct`: `round(completed_cvs / total_cvs * 100, 1)` nếu `total_cvs > 0` else `100.0`.
  - `salaried_jobs`: đếm job có `(salary_min IS NOT NULL OR salary_max IS NOT NULL)`; `negotiable_jobs = total_jobs - salaried_jobs`.
  - `recent_system_errors`: tối đa 5 bản ghi mới nhất từ `system_logs` có `level IN ('ERROR', 'CRITICAL')`.
  - `recent_failed_cvs`: tối đa 5 bản ghi mới nhất từ `cvs` có `status == 'FAILED'` (chỉ metadata, không đọc file vật lý).

### 3.2. `GET /api/v1/admin/users`
- **Query params:**
  - `page: int = 1` (`>= 1`)
  - `page_size: int = 20` (`1 <= page_size <= 100`)
  - `search: Optional[str] = None` (tìm `ILIKE` trên `email` hoặc `full_name`)
  - `role: Optional[Literal["USER", "ADMIN"]] = None`
  - `is_active: Optional[bool] = None`
  - `sort_by: Literal["created_at", "email", "role"] = "created_at"`
  - `sort_order: Literal["asc", "desc"] = "desc"`
- **Tối ưu truy vấn:** Sau khi phân trang lấy `page_users` (tối đa 100 ID), chạy 3 câu `GROUP BY user_id` ngắn trên `cvs`, `saved_jobs`, `conversation_threads` cho đúng tập `user_ids` của trang hiện tại $\rightarrow$ **không bao giờ phát sinh N+1 queries**.
- **Response (`200 OK` — `AdminUserListResponse`):**
  ```json
  {
    "items": [
      {
        "id": "...",
        "email": "candidate@example.com",
        "full_name": "Nguyen Van A",
        "role": "USER",
        "is_active": true,
        "created_at": "2026-11-20T08:00:00Z",
        "updated_at": "2026-12-01T10:00:00Z",
        "cv_count": 2,
        "saved_jobs_count": 5,
        "chat_threads_count": 3
      }
    ],
    "total_items": 24,
    "page": 1,
    "page_size": 20,
    "total_pages": 2
  }
  ```

### 3.3. `GET /api/v1/admin/users/{user_id}`
- **Quy tắc Privacy-First:** Tuyệt đối chỉ trả metadata thống kê + lịch sử quản trị, **không** trả `password_hash`, nội dung CV, mảng `skills`/`experiences` chi tiết của Profile hay tin nhắn hội thoại.
- **Response (`200 OK` — `AdminUserDetailResponse`):**
  ```json
  {
    "id": "...",
    "email": "candidate@example.com",
    "full_name": "Nguyen Van A",
    "role": "USER",
    "is_active": true,
    "created_at": "2026-11-20T08:00:00Z",
    "updated_at": "2026-12-01T10:00:00Z",
    "metrics": {
      "cv_count": 2,
      "failed_cv_count": 0,
      "saved_jobs_count": 5,
      "chat_threads_count": 3,
      "chat_messages_30d": 42,
      "has_profile_skills": true,
      "active_sessions_count": 1
    },
    "recent_audit_logs": [
      {
        "id": "...",
        "admin_user_id": "...",
        "admin_email": "admin@jobagent.local",
        "action": "USER_STATUS_UPDATE",
        "before_state": {"is_active": true},
        "after_state": {"is_active": false, "reason": "Vi phạm điều khoản"},
        "ip_address": "127.0.0.1",
        "request_id": "...",
        "created_at": "2026-12-01T10:00:00Z"
      }
    ]
  }
  ```
- Trả `404 NotFoundError` nếu `user_id` không tồn tại.

### 3.4. `PATCH /api/v1/admin/users/{user_id}/status`
- **Request Body (`AdminUpdateUserStatusRequest`):**
  ```json
  {
    "is_active": false,
    "reason": "Tạm khóa theo yêu cầu kiểm tra bảo mật"
  }
  ```
  *(Trong đó `reason: Optional[str] = Field(None, max_length=500)`.)*
- **Luồng xử lý nguyên tử (`AdminUserService.update_user_status`):**
  1. Tìm `target = db.query(User).filter(User.id == user_id).first()`; không thấy $\rightarrow$ `NotFoundError` (`404`).
  2. Gọi `AntiLockoutGuard.assert_can_change_user_status(db, actor, target, request.is_active)` (tự khóa $\rightarrow$ `400`, khóa Admin cuối cùng $\rightarrow$ `409`).
  3. Nếu trạng thái thực sự thay đổi:
     - Ghi nhận `before_state = {"is_active": target.is_active}`.
     - Cập nhật `target.is_active = request.is_active`.
     - **Thu hồi phiên khi khóa (`is_active == False`):** cập nhật `RefreshToken.revoked_at = utc_now` cho toàn bộ bản ghi `RefreshToken` của `target.id` đang có `revoked_at IS NULL`, đếm `revoked_sessions_count`.
     - Ghi `AuditService.record(db, admin_user_id=actor.id, action="USER_STATUS_UPDATE", resource_type="user", resource_id=str(target.id), before_state=before_state, after_state={"is_active": target.is_active, "reason": cleaned_reason, "revoked_sessions_count": revoked_count}, ip_address=..., request_id=..., commit=False)`.
     - `db.commit()` nguyên tử.
  4. Trả về `AdminUserMutationResponse` (`user`, `message`, `revoked_sessions_count`).

### 3.5. `PATCH /api/v1/admin/users/{user_id}/role`
- **Request Body (`AdminUpdateUserRoleRequest`):**
  ```json
  {
    "role": "ADMIN",
    "reason": "Cấp quyền quản trị vận hành"
  }
  ```
- **Luồng xử lý nguyên tử (`AdminUserService.update_user_role`):**
  1. Tìm `target`; không thấy $\rightarrow$ `404`.
  2. Gọi `normalized_role = AntiLockoutGuard.assert_can_change_user_role(db, actor, target, request.role)` (sai enum hoặc tự hạ quyền $\rightarrow$ `400`, hạ quyền Admin cuối cùng $\rightarrow$ `409`).
  3. Nếu `target.role != normalized_role`:
     - Ghi nhận `before_state = {"role": target.role}`.
     - Cập nhật `target.role = normalized_role`.
     - Ghi `AuditService.record(db, admin_user_id=actor.id, action="USER_ROLE_UPDATE", resource_type="user", resource_id=str(target.id), before_state=before_state, after_state={"role": normalized_role, "reason": cleaned_reason}, ip_address=..., request_id=..., commit=False)`.
     - `db.commit()` nguyên tử.
  4. Trả về `AdminUserMutationResponse`.

---

## 4. Đặc Tả Giao Diện Frontend (`/admin/*` — Modern SaaS Obsidian/Slate)

Tuân thủ tuyệt đối `AGENTS.md`: phong cách Modern SaaS gọn sắc nét (Linear/Vercel), bảng màu Trắng – Đen – Xám + `#2E51A2` (hỗ trợ Light & Dark mode), viết hoa sentence case tiếng Việt tự nhiên, không gradient tím neon, không icon robot/lấp lánh thừa.

### 4.1. Cài đặt Dependencies & Routing (`frontend/src/main.tsx`, `App.tsx`)
- Cài `react-router-dom` và `recharts` (`cmd /c "npm install react-router-dom recharts"`).
- Cấu trúc tuyến:
  - `/` (và fallback `*`): Giữ nguyên Không gian Ứng viên (`App.tsx`). Trên Sidebar của ứng viên, khi `user?.role === 'ADMIN'`, hiển thị 1 nút chuyển gọn gàng **"Khu vực quản trị"** dẫn tới `/admin/dashboard`.
  - `/admin`: Tự động điều hướng sang `/admin/dashboard`.
  - `/admin/dashboard` & `/admin/users`: Bọc trong `<AdminRouteGuard>` $\rightarrow$ `<AdminLayout>`.
- **`<AdminRouteGuard>`:**
  - Nếu đang kiểm tra phiên (`/auth/me`) $\rightarrow$ hiển thị trạng thái tải ngắn gọn.
  - Nếu chưa đăng nhập hoặc `user.role !== 'ADMIN'` $\rightarrow$ hiển thị thẻ thông báo quyền truy cập (`403 — Khu vực chỉ dành cho quản trị viên`) kèm nút **"Quay lại trang chính"** (không render dữ liệu quản trị).

### 4.2. `<AdminLayout>` & 8 Mục Sidebar
- **Bố cục:** Sidebar trái cố định (`248px`), Header trên cùng hiển thị breadcrumb (`Quản trị hệ thống / ...`) + nút làm mới dữ liệu, vùng nội dung rộng toàn màn hình (**ẩn hoàn toàn `ChatbotDrawer`**).
- **8 mục điều hướng trên Admin Sidebar:**
  1. `Tổng quan hệ thống` (`/admin/dashboard`) — **Hoạt động (`IMP-36`)**
  2. `Quản lý người dùng` (`/admin/users`) — **Hoạt động (`IMP-36`)**
  3. `Quản lý việc làm` — *Disabled + badge `Sắp ra mắt` (`IMP-37`)*
  4. `Xử lý CV` — *Disabled + badge `Sắp ra mắt` (`IMP-38`)*
  5. `Giám sát Chatbot AI` — *Disabled + badge `Sắp ra mắt` (`IMP-39`)*
  6. `Danh mục kỹ năng` — *Disabled + badge `Sắp ra mắt` (`IMP-40`)*
  7. `Phát thông báo` — *Disabled + badge `Sắp ra mắt` (`IMP-40`)*
  8. `Cấu hình & Nhật ký` — *Disabled + badge `Sắp ra mắt` (`IMP-40`)*
- Footer Sidebar Admin: Nút **"Quay lại không gian ứng viên"** (`/`), bộ chuyển giao diện **Sáng / Tối** (dùng chung `jobagent_theme`), thông tin tài khoản Admin + nút Đăng xuất.

### 4.3. `<AdminDashboardView>` (`/admin/dashboard`)
1. **Header & Bộ lọc khoảng thời gian:** Tiêu đề *"Tổng quan hệ thống"*, nút chuyển nhanh `7 ngày` / `30 ngày` và nút *"Làm mới"*.
2. **4 KPI Cards (lưới 4 cột responsive):**
   - **Người dùng:** Tổng số + số mới trong kỳ + số tài khoản bị khóa & số quản trị viên.
   - **Xử lý CV:** Tổng số CV + tỷ lệ thành công (`%`) + số CV bị lỗi (`FAILED`).
   - **Kho việc làm:** Tổng số tin + số tin có mức lương rõ ràng vs *"Thỏa thuận"* + số tin Remote.
   - **Hoạt động Chatbot AI:** Tổng phiên hội thoại + số tin nhắn trong kỳ + số người dùng tương tác (kèm chú thích gọn nếu telemetry token chi tiết chưa bật).
3. **2 Biểu đồ Recharts (lưới 2 cột responsive, `ResponsiveContainer`):**
   - Biểu đồ 1 (`AreaChart` / `LineChart`): **Tương tác Chatbot AI & Người dùng mới theo ngày** (`chat_messages`, `new_users`).
   - Biểu đồ 2 (`BarChart`): **Tải lên & Lỗi xử lý CV theo ngày** (`cv_uploads`, `cv_failed`).
4. **Khối Cảnh báo Vận hành (2 cột):**
   - **Lỗi hệ thống gần nhất (`system_logs`):** Bảng gọn hiển thị mức độ (`ERROR`/`CRITICAL`), dịch vụ, thông điệp, `request_id` và thời gian.
   - **Hàng đợi cần chú ý:** Badge số kỹ năng tự học chờ duyệt (`pending_ai_skills_count`) + danh sách 5 CV `FAILED` gần nhất (tên file, email người tải, thời gian).

### 4.4. `<AdminUsersView>` (`/admin/users`)
1. **Thanh công cụ lọc:** Ô tìm kiếm theo email / họ tên, lọc vai trò (`Tất cả` / `USER` / `ADMIN`), lọc trạng thái (`Tất cả` / `Đang hoạt động` / `Đã khóa`), chọn sắp xếp (`Mới nhất` / `Cũ nhất` / `Email A-Z`).
2. **Bảng dữ liệu phân trang:**
   - Cột: `Người dùng` (họ tên + email, gắn badge `Bạn` trên dòng của chính Admin), `Vai trò` (`ADMIN` navy / `USER` neutral), `Trạng thái` (`Hoạt động` emerald / `Đã khóa` amber), `Hoạt động` (số CV • việc đã lưu • phiên chat), `Ngày tạo`, `Thao tác` (`Chi tiết`, `Đổi vai trò`, `Khóa` / `Mở khóa`).
   - Vô hiệu hóa (disable + tooltip rõ lý do) nút `Khóa` và `Đổi vai trò` trên chính hàng của Admin đang đăng nhập để phản hồi sớm trước khi gọi API.
3. **Ngăn kéo chi tiết `AdminUserDetailSlideOver`:**
   - Hiển thị thông tin tài khoản, 6 ô chỉ số metadata Privacy-First (CV, CV lỗi, việc đã lưu, phiên chat, tin nhắn 30 ngày, phiên đăng nhập hoạt động) và danh sách 5 `audit_logs` gần nhất.
4. **Hộp thoại xác nhận thao tác nhạy cảm (`AdminUserActionModal`):**
   - Hiện rõ đối tượng, thay đổi dự kiến (vd: *Khóa tài khoản và thu hồi phiên đăng nhập hiện hành*), ô nhập **Lý do (tùy chọn)**, nút **Xác nhận** / **Hủy bỏ**, hiển thị lỗi trả về từ Backend (như `409 Conflict` khi chỉ còn 1 Admin) ngay trong modal hoặc toast.

---

## 5. Bản Đồ File Triển Khai (Implementation File Map)

| STT | File | Hành động | Nội dung chính |
| :-: | :--- | :---: | :--- |
| 1 | `backend/app/schemas/admin.py` | **Mới** | Pydantic schemas cho Dashboard Overview, User List/Detail, Status/Role update & Audit summary |
| 2 | `backend/app/services/admin_dashboard_service.py` | **Mới** | Truy vấn tổng hợp KPI, chuỗi `trends` 7/30 ngày & Operational Alerts từ 15 bảng hiện tại |
| 3 | `backend/app/services/admin_user_service.py` | **Mới** | Tìm/lọc/sắp xếp user (không N+1), detail Privacy-First + 5 audit logs, khóa/đổi role nguyên tử + thu hồi `refresh_tokens` |
| 4 | `backend/app/api/v1/admin/dashboard.py` | **Mới** | Endpoint `GET /api/v1/admin/dashboard/overview` |
| 5 | `backend/app/api/v1/admin/users.py` | **Mới** | 4 endpoints `GET/PATCH /api/v1/admin/users/*` |
| 6 | `backend/app/api/v1/admin/__init__.py` | Sửa | Gắn `dashboard_router` và `users_router` vào `admin_router` |
| 7 | `backend/tests/test_admin_imp36.py` | **Mới** | Bộ test Backend đầy đủ cho `UC-14` & `UC-15` (RBAC, KPI/trends, Privacy-First, token revocation, AntiLockout, Audit) |
| 8 | `frontend/package.json` | Sửa | Cài `react-router-dom` & `recharts` |
| 9 | `frontend/src/types/api.ts` & `services/api.ts` | Sửa | Thêm TypeScript types & `adminApi` (`getDashboardOverview`, `listUsers`, `getUserDetail`, `updateUserStatus`, `updateUserRole`) |
| 10 | `frontend/src/components/admin/AdminLayout.tsx` | **Mới** | `AdminRouteGuard` + khung layout Admin với 8 mục Sidebar (2 active + 6 Sắp ra mắt) |
| 11 | `frontend/src/components/admin/AdminDashboardView.tsx` | **Mới** | Màn hình `/admin/dashboard` (KPI Cards + 2 Recharts + Operational Alerts) |
| 12 | `frontend/src/components/admin/AdminUsersView.tsx` | **Mới** | Màn hình `/admin/users` (bảng lọc/phân trang, `AdminUserDetailSlideOver`, modal xác nhận có lý do) |
| 13 | `frontend/src/main.tsx`, `App.tsx` & `styles/global.css` | Sửa | Gắn `<BrowserRouter>`, tuyến `/admin/*`, nút chuyển sang Khu vực quản trị trên Sidebar ứng viên & CSS chuẩn SaaS |

---

## 6. Tiêu Chí Nghiệm Thu & Kiểm Chứng (`IMP-36` Acceptance Criteria)

1. **AC-1 (Dashboard Accuracy & Forward-Compatibility):** `GET /api/v1/admin/dashboard/overview?days=7` và `days=30` trả chính xác tổng số Users/CVs/Jobs/Threads/Messages, số tin có lương vs thỏa thuận, `pending_ai_skills_count`, `recent_system_errors`, `recent_failed_cvs`, đúng 7 hoặc 30 ngày liên tiếp trong `trends`, và `telemetry.enabled == false`.
2. **AC-2 (User List Filtering, Pagination & No N+1):** Tìm kiếm theo `email`/`full_name`, lọc theo `role` & `is_active`, sắp xếp và phân trang hoạt động chính xác kèm số đếm `cv_count`, `saved_jobs_count`, `chat_threads_count`.
3. **AC-3 (Privacy-First User Detail + Audit History):** `GET /api/v1/admin/users/{id}` trả metadata tổng hợp + tối đa 5 `audit_logs` gần nhất của user; response JSON tuyệt đối không chứa `password_hash`, nội dung CV, mảng `experiences`/`projects` hay nội dung tin nhắn chat.
4. **AC-4 (Lock User Revokes Refresh Tokens + Audit):** Khóa user (`is_active=false`, kèm `reason`) vừa chặn ngay access token hiện tại (`403`), vừa đánh dấu `revoked_at` cho toàn bộ `refresh_tokens` đang hoạt động của user (gọi `/auth/refresh` bị từ chối `403`/`401`), đồng thời ghi 1 bản ghi `USER_STATUS_UPDATE` vào `audit_logs`.
5. **AC-5 (Anti-Lockout Enforcement on HTTP Layer):** Admin tự khóa/tự hạ quyền nhận HTTP `400`; khóa/hạ quyền Admin hoạt động cuối cùng nhận HTTP `409`; khi có $\ge 2$ Admin thì hạ quyền/khóa Admin kia thành công và ghi `audit_logs`.
6. **AC-6 (RBAC & Frontend Route Guard):** Guest nhận `401`, User thường nhận `403` trên cả 5 endpoint mới; truy cập trực tiếp `/admin/dashboard` bằng tài khoản `USER` hoặc Guest hiển thị màn hình chặn 403 gọn gàng.
7. **AC-7 (Quality Gates & Live UI Verification):**
   - `backend\venv\Scripts\python.exe -m pytest backend/tests/ -v` đạt **100% PASS**.
   - `cd frontend; npm run build` đạt **0 lỗi TypeScript**.
   - Kiểm tra trực tiếp trên trình duyệt Chrome: chuyển sang `/admin/dashboard` (KPI + 2 biểu đồ Recharts + Alerts hiển thị đẹp ở cả Light & Dark mode), chuyển sang `/admin/users` (tìm kiếm, lọc, mở SlideOver chi tiết, thử khóa/mở khóa và đổi quyền 1 tài khoản test).
