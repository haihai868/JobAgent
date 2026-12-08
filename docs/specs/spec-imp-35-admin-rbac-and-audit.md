# Đặc Tả Kỹ Thuật Chi Tiết: Nền Tảng RBAC 2 Cấp, Bootstrap Admin, Anti-Lockout, Audit & System Foundation (`IMP-35`)

- **Mã đặc tả (Spec ID):** `SPEC-IMP-35-ADMIN-RBAC-AND-AUDIT`
- **Hạng mục lộ trình:** `IMP-35` trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
- **Tài liệu tổng quan Admin:** [spec-admin-portal-and-rbac.md](file:///d:/JobAgent/docs/specs/spec-admin-portal-and-rbac.md)
- **Yêu cầu chức năng liên quan:** `FR-044` (RBAC 2 cấp & Anti-Lockout), `FR-052` (nền tảng Hybrid Config), `FR-053` (nền tảng Audit Logs & System Logs)
- **Migration nối tiếp:** `0002_add_job_salary` $\rightarrow$ **`0003_add_admin_rbac_and_audit`**
- **Ngày tạo:** 2026-12-02
- **Trạng thái:** `DONE` (6/6 test groups trong `test_admin_imp35.py` + Alembic 15-table round-trip passed)

---

## 1. Mục Tiêu & Ranh Giới Phạm Vi (Scope Boundaries)

`IMP-35` xây dựng **tầng nền tảng bảo mật, phân quyền và quan sát cốt lõi** cho toàn bộ Phân hệ Quản trị (`IMP-36`..`IMP-41`), đảm bảo mọi API/Service Admin về sau chỉ cần gắn dependency và gọi helper có sẵn mà không lặp lại logic bảo mật hay kiểm toán.

### 1.1. Trong phạm vi `IMP-35` (In Scope)
1. **Phân quyền RBAC 2 cấp (`USER` / `ADMIN`):**
   - Bổ sung cột `users.role` (`VARCHAR(32) NOT NULL DEFAULT 'USER'`, có index) qua Alembic migration `0003_add_admin_rbac_and_audit`.
   - Thêm enum `UserRole` (`USER`, `ADMIN`) và dependency `require_admin` đọc **trực tiếp từ DB** (qua `get_current_user`) để mọi lệnh hạ quyền/khóa tài khoản có hiệu lực tức thì.
   - Bổ sung trường `role` vào `UserResponse` (`GET /api/v1/auth/me`) và khóa cứng `role = 'USER'` ở `POST /api/v1/auth/register` (chống leo thang đặc quyền).
2. **Database Foundation (3 bảng nền tảng dùng chung):**
   - Tạo 3 bảng mới trong cùng migration `0003`: `audit_logs`, `system_logs`, `system_configs` (batch-mode tương thích SQLite & PostgreSQL).
3. **Các Service & Guard dùng chung sẵn sàng cho `IMP-36`..`IMP-40`:**
   - `AntiLockoutGuard`: Chặn tự khóa, tự hạ quyền (`400 BadRequestError`) và chặn khóa/hạ quyền Admin hoạt động cuối cùng (`409 ConflictError`).
   - `AuditService`: Ghi nhật ký kiểm toán bất biến trong **cùng DB transaction** với thao tác quản trị, tự động ẩn (redaction) các trường nhạy cảm.
   - `SystemLogService`: Ghi nhận lỗi ứng dụng/HTTP `5xx` bằng session độc lập (an toàn kể cả khi transaction chính bị rollback) kèm `request_id` correlation middleware.
   - `SystemConfigService`: Đọc cấu hình động Hybrid từ `system_configs` (cache RAM TTL 30 giây có `threading.Lock`) fallback `.env`, kèm whitelist khóa hợp lệ và hàm che bí mật (`mask_secret_status`).
4. **Cơ chế Bootstrap Admin 2 đường an toàn:**
   - CLI quản trị: `python -m app.cli create-admin --email ... [--password ... | --promote]`.
   - Auto-bootstrap tùy chọn lúc khởi động `lifespan` khi `.env` khai báo đủ `INITIAL_ADMIN_EMAIL` & `INITIAL_ADMIN_PASSWORD` (**tắt hoàn toàn khi `TESTING=1`**).
5. **Endpoint nền tảng tối thiểu & Kiểm thử tự động:**
   - `GET /api/v1/admin/health` (xác minh `require_admin` trả `401`/`403`/`200` + trạng thái DB/Admin).
   - Bộ kiểm thử tự động [backend/tests/test_admin_imp35.py](file:///d:/JobAgent/backend/tests/test_admin_imp35.py) + cập nhật smoke test migration Alembic trong [backend/tests/test_imp48_imp49.py](file:///d:/JobAgent/backend/tests/test_imp48_imp49.py).

### 1.2. Ngoài phạm vi `IMP-35` (Deferred to Subsequent IMPs)
- **Không** thêm các cột mở rộng đặc thù của `jobs` (`status`, `expires_at`, `canonical_hash`, `duplicate_of_id` $\rightarrow$ `IMP-37`), `cvs` (`error_code`, `error_message`, `retry_count`, `processing_duration_ms` $\rightarrow$ `IMP-38`), hoặc bảng `ai_agent_logs` ($\rightarrow$ `IMP-39`).
- **Không** xây dựng các endpoint CRUD nghiệp vụ của Dashboard/Users (`IMP-36`), Jobs (`IMP-37`), CVs (`IMP-38`), AI Monitoring (`IMP-39`), hay các API tra cứu/chỉnh sửa Config/Audit/System Logs (`IMP-40`) và giao diện `/admin/*` (`IMP-41`).

---

## 2. Kiến Trúc & Luồng Xử Lý Chuẩn (Architecture Flow)

```mermaid
flowchart TD
    REQ["HTTP Request -> /api/v1/admin/*"] --> RID["RequestID Middleware\nGắn request.state.request_id & header X-Request-ID"]
    RID --> AUTH["get_current_user()\nDecode JWT Access Token -> Query User live từ DB\nKiểm tra user.is_active == True"]
    AUTH -- "Thiếu / Token lỗi" --> E401["401 Unauthorized"]
    AUTH -- "is_active == False" --> E403A["403 Forbidden (Account deactivated)"]
    AUTH -- "User hợp lệ" --> RBAC["require_admin()\nKiểm tra user.role == 'ADMIN' (live DB)"]
    RBAC -- "role != 'ADMIN'" --> E403B["403 Forbidden (Admin privileges required)"]
    RBAC -- "role == 'ADMIN'" --> SVC["Admin Service / Handler"]

    SVC --> GUARD["AntiLockoutGuard\nChặn self-lock / self-demote (400)\nChặn vô hiệu hóa Admin cuối cùng (409)"]
    GUARD --> MUT["Thay đổi dữ liệu nghiệp vụ\n(chung SQLAlchemy Session)"]
    MUT --> AUDIT["AuditService.record(...)\nAuto-redact bí mật + db.add(AuditLog)"]
    AUDIT --> COMMIT["db.commit() nguyên tử\n(Thất bại -> rollback cả mutation lẫn audit)"]

    SVC -- "Unhandled Exception (5xx)" --> EXH["Global Exception Handler\nSystemLogService.log_error() (session độc lập)\nTrả 500 Internal Server Error + request_id"]
```

---

## 3. Thiết Kế Cơ Sở Dữ Liệu & Alembic Migration (`0003`)

### 3.1. Mở rộng bảng `users` ([backend/app/models/user.py](file:///d:/JobAgent/backend/app/models/user.py))

```python
class UserRole(str, Enum):
    USER = "USER"
    ADMIN = "ADMIN"
```

| Tên cột | Kiểu SQLAlchemy | Ràng buộc | Ghi chú |
| :--- | :--- | :--- | :--- |
| `role` | `Column(String(32), nullable=False, default=UserRole.USER.value, server_default="USER", index=True)` | `NOT NULL`, `INDEX` (`ix_users_role`) | Giá trị hợp lệ: `"USER"`, `"ADMIN"`. Mọi bản ghi cũ sau migration tự nhận `"USER"`. |

### 3.2. Ba bảng mới trong [backend/app/models/admin.py](file:///d:/JobAgent/backend/app/models/admin.py)

Sử dụng `JsonType = JSON().with_variant(JSONB(), "postgresql")` từ [app/core/database.py](file:///d:/JobAgent/backend/app/core/database.py) để tương thích 100% SQLite và PostgreSQL.

#### A. Bảng `audit_logs` (Nhật ký kiểm toán quản trị — Bất biến)
| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `Uuid` | `PRIMARY KEY`, `default=uuid.uuid4` | Định danh bản ghi kiểm toán |
| `admin_user_id` | `Uuid` | `ForeignKey("users.id", ondelete="SET NULL")`, `NULL`, `INDEX` | Người thực hiện (`NULL` chỉ cho tác vụ bootstrap/CLI hệ thống khi chưa có admin nguồn) |
| `action` | `String(100)` | `NOT NULL`, `INDEX` | Tên hành động chuẩn hóa dạng `<RESOURCE>_<VERB>` (vd: `ADMIN_BOOTSTRAP`, `USER_ROLE_UPDATE`, `USER_STATUS_UPDATE`, `SYSTEM_CONFIG_UPDATE`) |
| `resource_type` | `String(64)` | `NOT NULL`, `INDEX` | Loại đối tượng (`user`, `job`, `cv`, `taxonomy_skill`, `system_config`, `notification`) |
| `resource_id` | `String(128)` | `NULL`, `INDEX` | ID đối tượng bị tác động (string hóa UUID hoặc config key) |
| `before_state` | `JsonType` | `NULL` | Trạng thái trước khi thay đổi (đã qua redaction bí mật) |
| `after_state` | `JsonType` | `NULL` | Trạng thái sau khi thay đổi (đã qua redaction bí mật) |
| `ip_address` | `String(64)` | `NULL` | IP client gửi yêu cầu (hoặc `"cli"` / `"startup_bootstrap"`) |
| `request_id` | `String(64)` | `NULL`, `INDEX` | Liên kết với `X-Request-ID` để đối chiếu cùng `system_logs` |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, `INDEX`, `default=utc_now` | Thời điểm ghi nhận |

> [!IMPORTANT]
> **Tính bất biến (Immutability):** `AuditService` **không** cung cấp bất kỳ phương thức `update` hoặc `delete` nào trên bảng `audit_logs`. Việc dùng `ondelete="SET NULL"` cho `admin_user_id` đảm bảo lịch sử kiểm toán không bao giờ bị xóa dây chuyền nếu một tài khoản bị dọn về sau.

#### B. Bảng `system_logs` (Nhật ký lỗi & sự kiện vận hành)
| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `Uuid` | `PRIMARY KEY`, `default=uuid.uuid4` | Định danh bản ghi log |
| `level` | `String(20)` | `NOT NULL`, `INDEX` | `INFO` \| `WARNING` \| `ERROR` \| `CRITICAL` |
| `service` | `String(64)` | `NOT NULL`, `INDEX` | Module phát sinh (`api`, `auth`, `cv_parser`, `llm_client`, `job_sync`, `bootstrap`) |
| `message` | `Text` | `NOT NULL` | Thông điệp lỗi/sự kiện đã tóm tắt an toàn |
| `context` | `JsonType` | `NOT NULL`, `default=dict` | Metadata bổ sung (`path`, `method`, `status_code`, `exception_type`, đã redact bí mật) |
| `request_id` | `String(64)` | `NULL`, `INDEX` | Mã truy vết yêu cầu HTTP |
| `created_at` | `DateTime(timezone=True)` | `NOT NULL`, `INDEX`, `default=utc_now` | Thời điểm phát sinh |

#### C. Bảng `system_configs` (Cấu hình vận hành Hybrid ghi đè `.env`)
| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `key` | `String(128)` | `PRIMARY KEY` | Khóa cấu hình nằm trong whitelist (vd: `llm.provider`, `cv.max_upload_size_mb`) |
| `value_json` | `JsonType` | `NOT NULL` | Giá trị JSON đã ép đúng kiểu (vd: `10`, `true`, `"9router"`) |
| `value_type` | `String(32)` | `NOT NULL` | `string` \| `int` \| `float` \| `bool` |
| `description` | `Text` | `NULL` | Mô tả ý nghĩa tham số hiển thị trên UI Admin |
| `updated_by` | `Uuid` | `ForeignKey("users.id", ondelete="SET NULL")`, `NULL` | Admin cập nhật gần nhất |
| `updated_at` | `DateTime(timezone=True)` | `NOT NULL`, `default=utc_now`, `onupdate=utc_now` | Thời điểm cập nhật cuối |

### 3.3. Quy tắc Alembic Migration (`0003_add_admin_rbac_and_audit.py`)
- `revision = "0003_add_admin_rbac_and_audit"`
- `down_revision = "0002_add_job_salary"`
- **Upgrade:**
  1. Dùng `with op.batch_alter_table("users") as batch_op:` thêm cột `role` (`server_default="USER"`, `nullable=False`) và index `ix_users_role`.
  2. Tạo 3 bảng `audit_logs`, `system_logs`, `system_configs` kèm đầy đủ các index trên `created_at`, `action`, `resource_type`, `level`, `service`, `request_id`.
- **Downgrade:**
  1. Xóa 3 bảng `system_configs`, `system_logs`, `audit_logs`.
  2. Dùng `with op.batch_alter_table("users") as batch_op:` xóa index `ix_users_role` và cột `role`.
- Đăng ký `AuditLog`, `SystemLog`, `SystemConfig` trong [backend/app/models/__init__.py](file:///d:/JobAgent/backend/app/models/__init__.py) để `Base.metadata` và Alembic tự động nhận diện (tổng số bảng toàn hệ thống: **12 + 3 = 15 bảng**).

---

## 4. Đặc Tả Chi Tiết Từng Thành Phần Code (Code-Ready Contracts)

### 4.1. Phân quyền RBAC & Auth Hygiene
1. **`require_admin` trong [backend/app/api/deps.py](file:///d:/JobAgent/backend/app/api/deps.py):**
   ```python
   def require_admin(current_user: User = Depends(get_current_user)) -> User:
       """Enforce live DB ADMIN role check for all /api/v1/admin/* routes."""
       if (current_user.role or UserRole.USER.value).upper() != UserRole.ADMIN.value:
           raise HTTPException(
               status_code=status.HTTP_403_FORBIDDEN,
               detail="Bạn không có quyền quản trị để truy cập tài nguyên này.",
           )
       return current_user
   ```
   - Vì `get_current_user` đã truy vấn `User` mới nhất từ DB và kiểm tra `user.is_active`, việc hạ quyền hoặc khóa tài khoản Admin có hiệu lực **ngay ở request kế tiếp** (không bị độ trễ chờ Access Token hết hạn).
2. **Phản hồi Auth & Chống leo thang đặc quyền:**
   - [backend/app/schemas/auth.py](file:///d:/JobAgent/backend/app/schemas/auth.py): Thêm `role: str = "USER"` vào `UserResponse`.
   - [frontend/src/types/api.ts](file:///d:/JobAgent/frontend/src/types/api.ts): Thêm `role?: 'USER' | 'ADMIN';` vào `UserResponse` (tùy chọn để tương thích ngược tuyệt đối với giao diện hiện tại).
   - `UserRegisterRequest` **tuyệt đối không** có trường `role`, và `AuthService.register` gán tường minh `role=UserRole.USER.value` (bỏ qua mọi field thừa nếu client cố gửi `{"role": "ADMIN"}`).

### 4.2. Chốt Chặn Chống Tự Khóa (`AntiLockoutGuard`)
Triển khai trong [backend/app/services/admin_guards.py](file:///d:/JobAgent/backend/app/services/admin_guards.py), dùng Domain Exceptions (`BadRequestError` `400`, `ConflictError` `409`) từ [app/core/exceptions.py](file:///d:/JobAgent/backend/app/core/exceptions.py):

1. `assert_can_change_user_status(db: Session, actor: User, target: User, new_is_active: bool) -> None`:
   - Nếu `actor.id == target.id` và `new_is_active is False`: raise `BadRequestError("Bạn không thể tự khóa tài khoản quản trị của chính mình.")`.
   - Nếu `target.role == "ADMIN"` và `target.is_active is True` và `new_is_active is False`:
     - Đếm `active_admin_count = db.query(User).filter(User.role == "ADMIN", User.is_active.is_(True)).count()`.
     - Nếu `active_admin_count <= 1`: raise `ConflictError("Hệ thống bắt buộc phải duy trì tối thiểu 01 tài khoản quản trị đang hoạt động.")`.
2. `assert_can_change_user_role(db: Session, actor: User, target: User, new_role: str) -> None`:
   - Chuẩn hóa `normalized = new_role.strip().upper()`, chỉ chấp nhận `{"USER", "ADMIN"}` (khác $\rightarrow$ `BadRequestError`).
   - Nếu `actor.id == target.id` và `normalized != "ADMIN"`: raise `BadRequestError("Bạn không thể tự hạ quyền quản trị của chính mình.")`.
   - Nếu `target.role == "ADMIN"` và `target.is_active is True` và `normalized != "ADMIN"`:
     - Nếu `active_admin_count <= 1`: raise `ConflictError("Không thể hạ quyền quản trị viên hoạt động cuối cùng của hệ thống.")`.

### 4.3. Dịch Vụ Kiểm Toán Bất Biến (`AuditService`)
Triển khai trong [backend/app/services/audit_service.py](file:///d:/JobAgent/backend/app/services/audit_service.py):

- **Auto-Redaction đệ quy (`sanitize_audit_payload`):**
  - Danh sách từ khóa nhạy cảm (khớp substring không phân biệt hoa thường): `{"password", "password_hash", "secret", "api_key", "apikey", "access_token", "refresh_token", "authorization", "private_key", "client_secret"}`.
  - Mọi giá trị dưới key khớp danh sách trên trong `before_state` / `after_state` được thay bằng `"[REDACTED]"`.
  - Giới hạn kích thước chuỗi con (vd: cắt tối đa `4000` ký tự) để tránh ghi blob quá lớn vào DB.
- **Chữ ký phương thức chính:**
  ```python
  class AuditService:
      @staticmethod
      def record(
          db: Session,
          *,
          admin_user_id: Optional[uuid.UUID],
          action: str,
          resource_type: str,
          resource_id: Optional[str] = None,
          before_state: Optional[Dict[str, Any]] = None,
          after_state: Optional[Dict[str, Any]] = None,
          ip_address: Optional[str] = None,
          request_id: Optional[str] = None,
          commit: bool = False,
      ) -> AuditLog: ...
  ```
- **Nguyên tắc nguyên tử (Atomic Transaction):** Mặc định `commit=False` để `AuditLog` được `db.add()` trong **cùng transaction** với thao tác nghiệp vụ (khi service gọi `db.commit()` thì cả dữ liệu nghiệp vụ và audit log cùng thành công; nếu lỗi thì cả hai cùng rollback). Chỉ truyền `commit=True` cho các tác vụ độc lập như bootstrap CLI.

### 4.4. Dịch Vụ Nhật Ký Lỗi Hệ Thống (`SystemLogService`) & Request ID Middleware
Triển khai trong [backend/app/services/system_log_service.py](file:///d:/JobAgent/backend/app/services/system_log_service.py) và nối vào [backend/app/main.py](file:///d:/JobAgent/backend/app/main.py):

1. **Request ID Middleware (`app/main.py`):**
   - Đọc header `X-Request-ID` từ client (nếu hợp lệ, tối đa 64 ký tự) hoặc sinh `uuid.uuid4().hex[:16]`.
   - Gắn vào `request.state.request_id` và phản hồi lại trong header `X-Request-ID`.
2. **`SystemLogService.log(...)`:**
   - Mở một **session DB ngắn độc lập** (`SessionLocal()` hoặc `db_session_factory` khi test) để ghi bản ghi `SystemLog`, tách biệt hoàn toàn khỏi session đang bị lỗi/rollback của request.
   - Bọc `try/except`: nếu DB tạm thời không ghi được, chỉ ghi ra Python `logger.error(...)`, **tuyệt đối không** làm crash luồng phản hồi lỗi.
   - Áp dụng `sanitize_audit_payload` cho trường `context` để không bao giờ lưu nhầm header `Authorization` hay mật khẩu vào `system_logs`.
3. **Global Unhandled Exception Handler (`@app.exception_handler(Exception)` trong `app/main.py`):**
   - Ghi nhận lỗi `500` (`level="ERROR"`, `service="api"`, `context={"method": ..., "path": ..., "exception_type": type(exc).__name__}`, `request_id=...`) vào `system_logs`.
   - Trả về JSON gọn sạch `{"detail": "Internal server error.", "request_id": request_id}` (không lộ stack trace ra client).
   - Lưu ý: `AppError` (`4xx`) vẫn do `handle_app_error` xử lý bình thường; chỉ `AppError` có `status_code >= 500` (`InternalServerError`) mới ghi thêm vào `system_logs`.

### 4.5. Dịch Vụ Cấu Hình Vận Hành Hybrid (`SystemConfigService`)
Triển khai trong [backend/app/services/system_config_service.py](file:///d:/JobAgent/backend/app/services/system_config_service.py):

1. **Whitelist tham số phi bí mật được phép ghi đè qua DB (`ALLOWED_SYSTEM_CONFIG_SPECS`):**

| Key | Kiểu (`value_type`) | Giá trị mặc định (`.env` fallback) | Ràng buộc hợp lệ |
| :--- | :---: | :--- | :--- |
| `llm.provider` | `string` | `settings.LLM_PROVIDER` | Thuộc `{"gemini", "openai", "openrouter", "anthropic", "groq", "mistral", "9router", "mock"}` |
| `llm.model` | `string` | `settings.LLM_MODEL` | Chuỗi dài $\le 120$ ký tự |
| `llm.temperature` | `float` | `0.2` | `0.0 <= val <= 1.0` |
| `llm.timeout_sec` | `int` | `45` | `5 <= val <= 180` |
| `cv.max_upload_size_mb` | `int` | `settings.MAX_UPLOAD_SIZE_MB` (`10`) | `1 <= val <= 50` |
| `agent.rate_limit_per_minute` | `int` | `settings.RATE_LIMIT_AGENT_PER_MINUTE` (`30`) | `5 <= val <= 300` |
| `system.maintenance_mode` | `bool` | `False` | `True` / `False` |
| `system.maintenance_message` | `string` | `""` | Chuỗi dài $\le 500$ ký tự |
| `taxonomy.auto_learning_enabled` | `bool` | `True` | `True` / `False` |

2. **Chống rò rỉ bí mật tuyệt đối:**
   - Mọi key **không nằm trong `ALLOWED_SYSTEM_CONFIG_SPECS`** (đặc biệt mọi key chứa `SECRET`, `KEY`, `PASSWORD`, `TOKEN`) khi gọi `set_config(...)` bị từ chối ngay với `BadRequestError`.
   - Cung cấp hàm `get_masked_service_statuses() -> List[Dict[str, Any]]` chỉ trả về trạng thái `is_configured: bool` và chuỗi che `masked_preview` (`"***...abcd"` nếu độ dài $\ge 8$, ngược lại `"***"` hoặc `None`) cho các biến `.env` (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `GROQ_API_KEY`, `MISTRAL_API_KEY`, `ANTHROPIC_API_KEY`, `NINEROUTER_BASE_URL`, `TAVILY_API_KEY`, `LIGHTCAST_CLIENT_ID`).
3. **Cache TTL 30 giây an toàn đa luồng:**
   - `_CONFIG_CACHE` lưu `(expires_at, snapshot_dict)` bảo vệ bởi `threading.Lock()`.
   - `get_value(db, key)` đọc từ cache RAM trước; khi `set_config(db, key, value, admin_user, ...)` cập nhật DB thành công (kèm `AuditService.record`), gọi ngay `invalidate_cache()` để thay đổi có hiệu lực tức thì.

### 4.6. Cơ Chế Bootstrap Admin 2 Đường (`admin_bootstrap_service.py` & `app/cli.py`)
1. **Biến môi trường tùy chọn trong [backend/app/core/config.py](file:///d:/JobAgent/backend/app/core/config.py) & [backend/.env.example](file:///d:/JobAgent/backend/.env.example):**
   ```python
   INITIAL_ADMIN_EMAIL: str = ""
   INITIAL_ADMIN_PASSWORD: str = ""
   INITIAL_ADMIN_FULL_NAME: str = "System Administrator"
   ```
2. **Hàm cốt lõi `bootstrap_admin_account(db, email, password=None, full_name=None, promote_existing=True, source="cli") -> Tuple[User, str]`:**
   - Chuẩn hóa `email = email.strip().lower()`.
   - Kiểm tra độ dài mật khẩu $\le 72$ UTF-8 bytes và $\ge 6$ ký tự nếu tạo mới.
   - **Nếu user đã tồn tại:**
     - Nếu đã là `ADMIN` và `is_active=True`: trả `(user, "unchanged")` (idempotent, không ghi đè mật khẩu, không tạo audit thừa).
     - Nếu là `USER` (hoặc đang `is_active=False`) và `promote_existing=True`: nâng lên `role="ADMIN"`, `is_active=True`, ghi `AuditService.record(action="ADMIN_BOOTSTRAP_PROMOTE", resource_type="user", resource_id=str(user.id), ip_address=source, commit=True)`.
   - **Nếu user chưa tồn tại:**
     - Bắt buộc có `password` hợp lệ; tạo `User(..., role="ADMIN", is_active=True)` + `CandidateProfile(user_id=user.id)` (giữ đúng invariant 1-1 User–Profile của hệ thống), ghi `AuditService.record(action="ADMIN_BOOTSTRAP_CREATE", ..., ip_address=source, commit=True)`.
3. **Đường 1 — CLI ([backend/app/cli.py](file:///d:/JobAgent/backend/app/cli.py)):**
   ```bash
   # Tạo mới hoặc nâng quyền admin từ terminal
   backend\venv\Scripts\python.exe -m app.cli create-admin --email admin@jobagent.local --password "StrongAdminPassword123!" --full-name "Admin"

   # Nâng quyền 1 tài khoản đã đăng ký sẵn (không cần truyền mật khẩu)
   backend\venv\Scripts\python.exe -m app.cli create-admin --email existing@example.com --promote
   ```
   - Không bao giờ in mật khẩu ra stdout; báo rõ trạng thái `created` / `promoted` / `already_admin`.
4. **Đường 2 — Startup Hook trong `lifespan` ([backend/app/main.py](file:///d:/JobAgent/backend/app/main.py)):**
   - Chỉ chạy khi `os.getenv("TESTING") != "1"` và cả `settings.INITIAL_ADMIN_EMAIL` lẫn `settings.INITIAL_ADMIN_PASSWORD` đều không rỗng.
   - Bọc `try/except` và ghi log qua `logger.info` / `SystemLogService` nếu cấu hình sai (vd mật khẩu quá ngắn), không in mật khẩu ra log.

### 4.7. Endpoint Nền Tảng Của `IMP-35`
Đăng ký router `admin_router` tại `/api/v1/admin` trong [backend/app/api/v1/router.py](file:///d:/JobAgent/backend/app/api/v1/router.py) (áp dụng chung `dependencies=[Depends(require_admin)]` ở cấp router để không thể quên gắn bảo vệ trên bất kỳ endpoint con nào về sau!).

- **`GET /api/v1/admin/health`** ([backend/app/api/v1/admin/health.py](file:///d:/JobAgent/backend/app/api/v1/admin/health.py)):
  - **Auth:** Bắt buộc `ADMIN` (`401` nếu Guest, `403` nếu `USER`).
  - **Response (`200 OK`):**
    ```json
    {
      "status": "ok",
      "admin_id": "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11",
      "admin_email": "admin@jobagent.local",
      "role": "ADMIN",
      "active_admin_count": 1,
      "environment": "development",
      "request_id": "9f8e7d6c5b4a3210"
    }
    ```

---

## 5. Bản Đồ File Triển Khai (Implementation File Map)

| STT | File | Hành động | Nội dung chính |
| :-: | :--- | :---: | :--- |
| 1 | `backend/app/models/user.py` | Sửa | Thêm enum `UserRole` (`USER`/`ADMIN`) và cột `role` (`indexed`, default `'USER'`) |
| 2 | `backend/app/models/admin.py` | **Mới** | Định nghĩa ORM models `AuditLog`, `SystemLog`, `SystemConfig` |
| 3 | `backend/app/models/__init__.py` | Sửa | Export `UserRole`, `AuditLog`, `SystemLog`, `SystemConfig` |
| 4 | `backend/alembic/versions/0003_add_admin_rbac_and_audit.py` | **Mới** | Migration nâng từ `0002_add_job_salary` (batch mode SQLite/PostgreSQL) |
| 5 | `backend/app/core/config.py` & `.env.example` | Sửa | Thêm `INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_PASSWORD`, `INITIAL_ADMIN_FULL_NAME` |
| 6 | `backend/app/schemas/auth.py` & `app/services/auth_service.py` | Sửa | Trả `role` trên `UserResponse`; khóa cứng `role="USER"` khi đăng ký |
| 7 | `backend/app/api/deps.py` | Sửa | Thêm dependency `require_admin` kiểm tra `user.role == "ADMIN"` live từ DB |
| 8 | `backend/app/services/audit_service.py` | **Mới** | `AuditService.record(...)` + `sanitize_audit_payload(...)` (bất biến, auto-redact) |
| 9 | `backend/app/services/admin_guards.py` | **Mới** | `AntiLockoutGuard` (`assert_can_change_user_status`, `assert_can_change_user_role`) |
| 10 | `backend/app/services/system_log_service.py` | **Mới** | `SystemLogService.log(...)` dùng session độc lập an toàn rollback |
| 11 | `backend/app/services/system_config_service.py` | **Mới** | `SystemConfigService` (whitelist, cache TTL 30s có lock, `.env` fallback, `get_masked_service_statuses`) |
| 12 | `backend/app/services/admin_bootstrap_service.py` & `app/cli.py` | **Mới** | Logic bootstrap idempotent + CLI `python -m app.cli create-admin` |
| 13 | `backend/app/api/v1/admin/__init__.py`, `health.py` & `router.py` | **Mới / Sửa** | Gắn `admin_router` prefix `/admin` kèm `dependencies=[Depends(require_admin)]` |
| 14 | `backend/app/main.py` | Sửa | Thêm `X-Request-ID` middleware, hook 5xx vào `SystemLogService`, gọi startup admin bootstrap khi `TESTING != "1"` |
| 15 | `frontend/src/types/api.ts` | Sửa | Bổ sung `role?: 'USER' | 'ADMIN'` vào `UserResponse` |
| 16 | `backend/tests/test_admin_imp35.py` & `test_imp48_imp49.py` | **Mới / Sửa** | 10 test case bao phủ toàn bộ tiêu chí `IMP-35` + kiểm tra Alembic 15 bảng |

---

## 6. Kế Hoạch Kiểm Thử & Tiêu Chí Nghiệm Thu (`IMP-35` Acceptance Criteria)

File kiểm thử: `backend/tests/test_admin_imp35.py` (chạy cùng toàn bộ suite `pytest backend/tests/ -v`):

1. **AC-1 (RBAC Enforcement):**
   - Guest gọi `GET /api/v1/admin/health` $\rightarrow$ `401 Unauthorized`.
   - User thường (`role="USER"`) gọi `GET /api/v1/admin/health` $\rightarrow$ `403 Forbidden`.
   - Admin (`role="ADMIN"`) gọi `GET /api/v1/admin/health` $\rightarrow$ `200 OK` kèm `X-Request-ID`.
2. **AC-2 (Live DB Revocation & Anti-Privilege-Escalation):**
   - Gửi `POST /api/v1/auth/register` kèm `"role": "ADMIN"` vẫn tạo tài khoản với `role="USER"`.
   - Khi hạ quyền một Admin trong DB sang `"USER"` (hoặc khóa `is_active=False`), Access Token cũ của tài khoản đó lập tức bị chặn `403 Forbidden` ở request kế tiếp.
3. **AC-3 (Anti-Lockout Invariants):**
   - Admin tự khóa chính mình (`actor.id == target.id`, `is_active=False`) $\rightarrow$ `BadRequestError` (`400`).
   - Admin tự hạ quyền chính mình (`actor.id == target.id`, `role="USER"`) $\rightarrow$ `BadRequestError` (`400`).
   - Hệ thống chỉ còn 1 Admin hoạt động: Admin khác (hoặc service call) cố khóa/hạ quyền Admin đó $\rightarrow$ `ConflictError` (`409`).
   - Khi có $\ge 2$ Admin hoạt động: Admin A được phép khóa hoặc hạ quyền Admin B thành công.
4. **AC-4 (Immutable Audit Log & Secret Redaction):**
   - `AuditService.record` lưu đúng `before_state`, `after_state`, `ip_address`, `request_id`, và tự động thay mọi giá trị dưới khóa `password`, `password_hash`, `api_key`, `secret`, `token` bằng `"[REDACTED]"`.
   - Khi transaction nghiệp vụ bị rollback, bản ghi `audit_logs` cùng transaction cũng rollback (không để lại audit ma).
5. **AC-5 (SystemLog Isolation & 5xx Capture):**
   - Khi một route phát sinh lỗi `500` không bắt được, global exception handler ghi bản ghi `level="ERROR"` kèm `request_id` vào `system_logs` và trả JSON sạch không lộ traceback.
6. **AC-6 (Hybrid SystemConfig & Secret Masking):**
   - `SystemConfigService.get_value` trả về mặc định `.env` khi chưa có bản ghi DB; sau `set_config(...)` cache tự invalidate và trả giá trị mới ngay lập tức kèm 1 dòng `audit_logs`.
   - Gọi `set_config` với key ngoài whitelist (vd `GEMINI_API_KEY`, `SECRET_KEY`) $\rightarrow$ `BadRequestError`.
   - `get_masked_service_statuses()` không bao giờ chứa giá trị raw API Key.
7. **AC-7 (Dual Bootstrap Idempotency):**
   - `bootstrap_admin_account` tạo mới Admin (kèm 1 `CandidateProfile`), gọi lại lần 2 không tạo trùng và trả `"unchanged"`; nâng quyền user sẵn có (`promote_existing=True`) đổi đúng sang `ADMIN` và ghi `audit_logs`.
8. **AC-8 (Alembic Migration Round-Trip):**
   - `alembic upgrade head` và `alembic downgrade base` chạy sạch trên SQLite tạm trong `test_imp48_imp49.py`, đủ 15 bảng sau upgrade và hạ sạch sau downgrade.
