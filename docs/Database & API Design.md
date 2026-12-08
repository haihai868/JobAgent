# **Database & API Design**

## **AI Job Search & Career Assistant — MVP & V2 Multi-Agent System**

---

# **1. Data Model (Entity Relationship)**

Hệ thống cơ sở dữ liệu hỗ trợ **PostgreSQL** (Production) và **SQLite** (Development/Local, mặc định neo tại `backend/jobagent.db`), kết hợp kho lưu trữ trạng thái hội thoại ngắn hạn (`backend/chat_history.sqlite` qua `SqliteSaver`) và kho bộ nhớ dài hạn (`long_term_memory_store` trong cùng SQLite DB).

### **Entity-Relationship Diagram (ERD)**

```text
       ┌────────────────────────────────────────────────────────────────────────────┐
       │                                   users                                    │
       └──────┬────────────┬───────────────┬──────────────────┬─────────────────────┘
              │            │               │                  │                │
         1..N │       1..1 │          1..N │             1..N │           1..N │
              ▼            ▼               ▼                  ▼                ▼
            cvs   candidate_profiles  saved_jobs        notifications    refresh_tokens
                                           │            & conversation_threads -> conversation_messages
                                      N..1 │
                                           ▼
                                         jobs
```

### **Nguyên tắc thiết kế dữ liệu cốt lõi:**
1. **User sở hữu nhiều CV (1 - N):** Người dùng có thể upload và lưu trữ nhiều file CV (``cvs``).
2. **User chỉ có 1 Profile (1 - 1):** Mỗi user chỉ có duy nhất một bản ghi hồ sơ ứng viên chuẩn hóa (``candidate_profiles``).
3. **Tính độc lập giữa CV và Profile:** Bảng ``candidate_profiles`` không tham chiếu khóa ngoại tới bảng ``cvs``. Khi một bản ghi trong ``cvs`` bị xóa, bản ghi ``candidate_profiles`` vẫn giữ nguyên vẹn.
4. **Saved Jobs là quan hệ nhiều - nhiều giữa Users và Jobs:** Có ràng buộc duy nhất ``UNIQUE(user_id, job_id)`` để chống lưu trùng lặp *(các cột Kanban pipeline `status`, `applied_at`, `notes` nằm trong lộ trình V2 `IMP-28`)*.
5. **User nhận nhiều Thông báo (1 - N / Quan hệ N - 1 với User):** Bảng ``notifications`` quản lý các thông báo gửi đến người dùng (``user_id`` FK -> ``users(id)`` ON DELETE CASCADE) phục vụ cảnh báo kết quả phân tích CV (`CV_PARSED`), gợi ý việc làm mới khớp cao (`JOB_ALERT`), hoàn tất phân tích (`MATCH_READY`) hoặc thông báo hệ thống (`SYSTEM`).
6. **Phân tách Bộ nhớ AI Đa tầng (Short-Term vs Long-Term Memory):**
   * **Short-Term Memory (`backend/chat_history.sqlite` + `conversation_threads` / `conversation_messages`):** Quản lý bởi `SqliteSaver` của LangGraph (bọc qua `CheckpointAdapter`) và đồng bộ ra bảng quan hệ khi client truyền `thread_id`. Truy vấn Guest hoặc không truyền `thread_id` thực thi qua `stateless_graph` nên không tạo bản ghi checkpoint trong DB.
   * **Long-Term Memory (`long_term_memory_store`):** Quản lý bởi `PersistentLongTermStore`, lưu trữ sở thích nghề nghiệp dài hạn theo namespace `(str(user_id), "preferences")` và `(str(user_id), "episodic")`. Chỉ kích hoạt cho người dùng đã đăng nhập (`user_id != None`).

---

# **2. Database Tables Specification**

### **2.1 Bảng ``users``**
Quản lý tài khoản người dùng và xác thực.

| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| ``id`` | UUID / INT | PRIMARY KEY | Định danh duy nhất của user |
| ``email`` | VARCHAR(255) | UNIQUE, NOT NULL | Địa chỉ email đăng nhập |
| ``password_hash`` | VARCHAR(255) | NOT NULL | Mật khẩu băm (bcrypt / argon2) |
| ``full_name`` | VARCHAR(255) | NULL | Họ và tên người dùng |
| ``is_active`` | BOOLEAN | DEFAULT TRUE, NOT NULL | Trạng thái kích hoạt tài khoản |
| ``created_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm tạo |
| ``updated_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm cập nhật cuối |

---

### **2.2 Bảng ``cvs``**
Quản lý các file CV do người dùng tải lên. Một user có thể có nhiều CV.

| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| ``id`` | UUID / INT | PRIMARY KEY | Định danh duy nhất của CV |
| ``user_id`` | UUID / INT | NOT NULL, REFERENCES users(id) ON DELETE CASCADE | Chủ sở hữu file CV |
| ``file_name`` | VARCHAR(255) | NOT NULL | Tên file gốc người dùng upload |
| ``file_path`` | VARCHAR(1024) | NOT NULL | Đường dẫn lưu trữ file trên server/storage |
| ``file_type`` | VARCHAR(50) | NOT NULL | Định dạng file (pdf, docx) |
| ``file_size`` | INTEGER | NOT NULL | Dung lượng file tính bằng bytes |
| ``status`` | VARCHAR(50) | DEFAULT 'UPLOADED', NOT NULL | Trạng thái xử lý (``UPLOADED``, ``PROCESSING``, ``COMPLETED``, ``FAILED``) |
| ``created_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm tải lên |
| ``updated_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm cập nhật cuối |

---

### **2.3 Bảng ``candidate_profiles``**
Lưu trữ hồ sơ ứng viên chuẩn hóa duy nhất của người dùng. Không có khóa ngoại tham chiếu sang bảng ``cvs``.

| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| ``id`` | UUID / INT | PRIMARY KEY | Định danh hồ sơ |
| ``user_id`` | UUID / INT | UNIQUE, NOT NULL, REFERENCES users(id) ON DELETE CASCADE | Mỗi user chỉ có 1 profile |
| ``summary`` | TEXT | NULL | Tóm tắt giới thiệu bản thân |
| ``target_roles`` | JSONB | DEFAULT '[]'::jsonb, NOT NULL | Danh sách chức danh mong muốn |
| ``educations`` | JSONB | DEFAULT '[]'::jsonb, NOT NULL | Lịch sử học vấn |
| ``skills`` | JSONB | DEFAULT '[]'::jsonb, NOT NULL | Danh sách kỹ năng kỹ thuật & kỹ năng mềm |
| ``experiences`` | JSONB | DEFAULT '[]'::jsonb, NOT NULL | Kinh nghiệm làm việc |
| ``projects`` | JSONB | DEFAULT '[]'::jsonb, NOT NULL | Dự án đã thực hiện |
| ``certifications`` | JSONB | DEFAULT '[]'::jsonb, NOT NULL | Chứng chỉ chuyên môn |
| ``languages`` | JSONB | DEFAULT '[]'::jsonb, NOT NULL | Ngôn ngữ sử dụng |
| ``created_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm tạo |
| ``updated_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm cập nhật cuối |

#### **Cấu trúc JSON Schema chuẩn hóa cho các trường JSONB trong ``candidate_profiles``:**
``````json
{
  "target_roles": ["Frontend Developer", "Fullstack Engineer"],
  "educations": [
    {
      "school": "Đại học Bách Khoa Hà Nội",
      "degree": "Kỹ sư",
      "field_of_study": "Công nghệ thông tin",
      "start_year": 2020,
      "end_year": 2024,
      "gpa": 3.6
    }
  ],
  "skills": [
    {
      "name": "Python 3",
      "canonical_name": "python",
      "taxonomy_id": "KS1200364C9C1544",
      "category_id": "software_development",
      "is_hot_tech": true,
      "category": "technical",
      "level": "intermediate",
      "years": 2
    },
    {
      "name": "ReactJS",
      "canonical_name": "react",
      "taxonomy_id": "KS1265B67G7M5Z4H",
      "category_id": "web_frameworks",
      "is_hot_tech": true,
      "category": "technical",
      "level": "junior",
      "years": 1
    },
    {
      "name": "Teamwork",
      "canonical_name": "teamwork",
      "taxonomy_id": "KS1200570F2848R9",
      "category_id": "soft_skills",
      "is_hot_tech": false,
      "category": "soft",
      "level": "intermediate",
      "years": null
    }
  ],
  "experiences": [
    {
      "company": "Tech Corp",
      "role": "Backend Intern",
      "start_date": "2023-06",
      "end_date": "2023-12",
      "description": "Phát triển REST API sử dụng FastAPI và PostgreSQL",
      "technologies": ["Python", "FastAPI", "PostgreSQL"]
    }
  ],
  "projects": [
    {
      "name": "E-Commerce System",
      "role": "Lead Backend",
      "description": "Xây dựng hệ thống bán hàng đa kênh",
      "technologies": ["Python", "Docker", "PostgreSQL"],
      "url": "https://github.com/example/project"
    }
  ],
  "certifications": [
    {"name": "AWS Certified Cloud Practitioner", "issuer": "Amazon Web Services", "issue_date": "2024-01"}
  ],
  "languages": [
    {"language": "English", "proficiency": "Professional working"}
  ]
}
``````

---

### **2.4 Bảng ``jobs``**
Lưu trữ thông tin việc làm nội bộ và kết quả web discovery (`Tavily`), đóng vai trò kho dữ liệu tìm kiếm & cache theo URL.

| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| ``id`` | UUID | PRIMARY KEY | Định danh duy nhất nội bộ của job |
| ``source`` | VARCHAR(255) | NOT NULL | Nguồn tuyển dụng (vd: Seed, Tavily Web, TopCV, ITViec) |
| ``external_id`` | VARCHAR(255) | NULL, INDEX | ID của công việc từ nguồn gốc |
| ``title`` | VARCHAR(255) | NOT NULL, INDEX | Tiêu đề công việc |
| ``company`` | VARCHAR(255) | NOT NULL, INDEX | Tên công ty tuyển dụng |
| ``location`` | VARCHAR(255) | NULL, INDEX | Địa điểm làm việc |
| ``employment_type`` | VARCHAR(100) | NULL | Hình thức (Full-time, Internship, Part-time) |
| ``is_remote`` | BOOLEAN | DEFAULT FALSE, NOT NULL | Có làm việc từ xa hay không |
| ``salary_min`` | INTEGER | NULL, INDEX | Mức lương tối thiểu theo tháng tính theo `salary_currency` (vd: `18000000` VND hoặc `1200` USD); `NULL` cùng `salary_max` = *"Thỏa thuận"* |
| ``salary_max`` | INTEGER | NULL, INDEX | Mức lương tối đa theo tháng tính theo `salary_currency` |
| ``salary_currency`` | VARCHAR(16) | DEFAULT 'VND', NULL | Đơn vị tiền tệ (`VND` hoặc `USD`). Chuỗi hiển thị `salary_range` được tính động qua `@property` (`format_salary_range`) thay vì lưu cột văn bản trùng lặp trong DB |
| ``description`` | TEXT | NULL | Nội dung chi tiết bài tuyển dụng |
| ``required_skills`` | JSON / JSONB | DEFAULT '[]', NOT NULL | Danh sách kỹ năng bắt buộc |
| ``preferred_skills`` | JSON / JSONB | DEFAULT '[]', NOT NULL | Danh sách kỹ năng ưu tiên |
| ``experience_requirements`` | JSON / JSONB | DEFAULT '{}', NOT NULL | Yêu cầu kinh nghiệm (`{"level": "junior", "min_years": 1}`) |
| ``role_id`` | VARCHAR(100) | NULL, INDEX | Mã chức danh chuẩn hóa từ `taxonomy_roles` |
| ``canonical_skills`` | JSON / JSONB | DEFAULT '[]', NOT NULL | Danh sách tên chuẩn hóa (`canonical_name`) phục vụ tìm kiếm Single-SQL |
| ``url`` | VARCHAR(1024) | NULL | Đường dẫn gốc tới bài tuyển dụng |
| ``published_at`` | TIMESTAMPTZ | NULL | Ngày đăng tin tuyển dụng |
| ``retrieved_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm gần nhất cào / làm mới từ web |
| ``created_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm tạo bản ghi |
| ``updated_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm cập nhật cuối |

---

### **2.5 Bảng ``saved_jobs``**
Quản lý danh sách việc làm người dùng đã lưu lại (`AG-04`). *(Các cột Kanban pipeline `status`, `applied_at`, `notes` thuộc phạm vi mở rộng V2 `IMP-28`.)*

| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| ``id`` | UUID | PRIMARY KEY | Định danh bản ghi lưu việc làm |
| ``user_id`` | UUID | NOT NULL, INDEX, REFERENCES users(id) ON DELETE CASCADE | Người dùng lưu việc làm |
| ``job_id`` | UUID | NOT NULL, INDEX, REFERENCES jobs(id) ON DELETE CASCADE | Công việc được lưu |
| ``created_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm lưu |

**Ràng buộc duy nhất:**
``````sql
CONSTRAINT uq_saved_jobs_user_job UNIQUE (user_id, job_id)
``````
Đảm bảo một người dùng không thể lưu trùng lặp một công việc.

---

### **2.6 Bảng ``notifications``**
Quản lý các thông báo gửi tới người dùng (quan hệ N - 1 với ``users``: mỗi người dùng có nhiều thông báo, mỗi thông báo thuộc về 1 người dùng).

| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| ``id`` | UUID / INT | PRIMARY KEY | Định danh duy nhất của thông báo |
| ``user_id`` | UUID / INT | NOT NULL, REFERENCES users(id) ON DELETE CASCADE | Người dùng nhận thông báo (quan hệ N - 1) |
| ``title`` | VARCHAR(255) | NOT NULL | Tiêu đề thông báo |
| ``content`` | TEXT | NOT NULL | Nội dung chi tiết thông báo |
| ``type`` | VARCHAR(50) | DEFAULT 'SYSTEM', NOT NULL | Phân loại thông báo (``SYSTEM``, ``JOB_ALERT``, ``CV_PARSED``, ``MATCH_READY``) |
| ``is_read`` | BOOLEAN | DEFAULT FALSE, NOT NULL | Trạng thái đã đọc hay chưa |
| ``link`` | VARCHAR(1024) | NULL | Đường dẫn điều hướng chi tiết (URL / route frontend) |
| ``metadata`` | JSONB | DEFAULT '{}'::jsonb, NOT NULL | Dữ liệu ngữ cảnh đính kèm (job_id, cv_id, match_score, v.v.) |
| ``created_at`` | TIMESTAMPTZ | DEFAULT CURRENT_TIMESTAMP, NOT NULL | Thời điểm tạo thông báo |
| ``read_at`` | TIMESTAMPTZ | NULL | Thời điểm người dùng đọc thông báo |

**Chỉ mục tối ưu truy vấn (Indexes):**
- ``idx_notifications_user_id`` trên ``notifications(user_id)``
- ``idx_notifications_user_read`` trên ``notifications(user_id, is_read)``
- ``idx_notifications_created_at`` trên ``notifications(created_at DESC)``

---

### **2.7 Bảng ``long_term_memory_store``, ``conversation_threads``, ``conversation_messages`` & ``refresh_tokens``**
* **``long_term_memory_store`` (`chat_history.sqlite`):** Lưu trữ bộ nhớ dài hạn xuyên phiên bởi `PersistentLongTermStore` với `(namespace TEXT, key TEXT)` làm composite PK, `value_json TEXT NOT NULL`, `updated_at TEXT NOT NULL`.
* **``conversation_threads``:** `id` (UUID PK), `thread_id` (VARCHAR(128) UNIQUE), `user_id` (UUID FK `users.id` CASCADE), `title` (VARCHAR(255)), `search_ctx` (JSON/JSONB NULL), `created_at`, `updated_at`.
* **``conversation_messages``:** `id` (UUID PK), `thread_ref_id` (UUID FK `conversation_threads.id` CASCADE), `role` (`user`/`assistant`), `content` (TEXT), `payload` (JSON/JSONB NULL), `created_at`.
* **``refresh_tokens``:** `jti` (VARCHAR(64) PK), `user_id` (UUID FK `users.id` CASCADE), `expires_at` (TIMESTAMPTZ), `revoked_at` (TIMESTAMPTZ NULL), `replaced_by_jti` (VARCHAR(64) NULL), `created_at` (TIMESTAMPTZ) phục vụ refresh token rotation và chống replay.

---

### **2.8 Bảng ``taxonomy_skills``, ``taxonomy_aliases`` & ``taxonomy_roles`` (Open AI/IT Taxonomy & In-Memory Cache)**
Cung cấp bộ chuẩn dữ liệu kỹ năng mở chuyên sâu IT & AI (seed khởi tạo **122 skills** theo chuẩn Lightcast Open Skills kết hợp **9 Modern AI/IT Roles** độc lập trong [data/](file:///d:/JobAgent/backend/app/data/lightcast_open_skills_seed.json)), được nạp vào **In-memory Cache** để tra cứu chuẩn hóa $O(1)$ và hỗ trợ tự động học (`AI_EXTRACTED` / Lightcast API) khi phát hiện kỹ năng mới.

#### **A. Bảng ``taxonomy_skills``**
| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| ``id`` | UUID | PRIMARY KEY | Định danh nội bộ của kỹ năng |
| ``canonical_name`` | VARCHAR(255) | UNIQUE, NOT NULL | Tên chuẩn hóa (vd: `python`, `kubernetes`, `fastapi`) |
| ``display_name`` | VARCHAR(255) | NOT NULL | Tên hiển thị chuẩn |
| ``taxonomy_id`` | VARCHAR(100) | NULL, INDEX | Mã định danh mở (vd: `KS1200364C9C1544`) |
| ``skill_type`` | VARCHAR(20) | DEFAULT 'ST1', NOT NULL | Loại kỹ năng (`ST1` Specialized, `ST2` Common, `ST3` Certification) |
| ``category_id`` | VARCHAR(100) | NULL, INDEX | Mã nhóm công nghệ |
| ``category_title``| VARCHAR(255) | NULL | Tên nhóm công nghệ cha |
| ``category`` | VARCHAR(50) | DEFAULT 'technical', NOT NULL | `technical` hoặc `soft` |
| ``is_umbrella`` | BOOLEAN | DEFAULT FALSE, NOT NULL | Nhóm kỹ năng bao trùm |
| ``is_hot_tech`` | BOOLEAN | DEFAULT FALSE, NOT NULL | Công nghệ nhu cầu cao |
| ``source`` | VARCHAR(50) | DEFAULT 'LIGHTCAST_OPEN', NOT NULL | `LIGHTCAST_OPEN`, `COMMUNITY`, `AI_EXTRACTED` |
| ``description`` | TEXT | NULL | Mô tả ngắn |
| ``created_at`` / ``updated_at`` | TIMESTAMPTZ | NOT NULL | Thời điểm tạo/cập nhật |

#### **B. Bảng ``taxonomy_aliases``**
| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| ``id`` | UUID | PRIMARY KEY | Khóa chính bản ghi alias |
| ``alias_name`` | VARCHAR(255) | UNIQUE, NOT NULL | Khóa tìm kiếm đã chuẩn hóa (`k8s`, `reactjs`, `py`) |
| ``raw_alias`` | VARCHAR(255) | NULL | Chuỗi alias gốc |
| ``skill_id`` | UUID | NOT NULL, REFERENCES taxonomy_skills(id) ON DELETE CASCADE | Kỹ năng chuẩn hóa trỏ tới |

#### **C. Bảng ``taxonomy_roles``**
| Tên cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| ``role_id`` | VARCHAR(100) | PRIMARY KEY | Mã định danh vị trí độc lập (`ai_engineer`, `backend_developer`, ...) |
| ``title`` | VARCHAR(255) | NOT NULL | Tên nghề nghiệp chuẩn |
| ``domain`` | VARCHAR(100) | NOT NULL, INDEX | Lĩnh vực chuyên môn |
| ``alternate_titles`` | JSON / JSONB | DEFAULT '[]', NOT NULL | Các chức danh thay thế |
| ``core_category_ids`` | JSON / JSONB | DEFAULT '[]', NOT NULL | Nhóm kỹ năng cốt lõi gắn với role |
| ``source`` | VARCHAR(50) | DEFAULT 'COMMUNITY', NOT NULL | Nguồn dữ liệu role |
| ``created_at`` | TIMESTAMPTZ | NOT NULL | Thời điểm tạo |

---

### **2.9 Mở rộng Schema & Các Bảng Phân hệ Quản trị (Admin RBAC, Telemetry & Operations)**
*Đặc tả chi tiết xem tại [spec-admin-portal-and-rbac.md](specs/spec-admin-portal-and-rbac.md).*

1. **Cột mở rộng trên các bảng hiện có:**
   - ``users``: bổ sung ``role VARCHAR(32) NOT NULL DEFAULT 'USER'`` (`USER` | `ADMIN`).
   - ``cvs``: bổ sung ``error_code VARCHAR(64) NULL``, ``error_message TEXT NULL``, ``retry_count INT NOT NULL DEFAULT 0``, ``processing_duration_ms INT NULL``.
   - ``jobs``: bổ sung ``status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE'`` (`ACTIVE` | `HIDDEN` | `EXPIRED` | `DUPLICATE`), ``expires_at TIMESTAMPTZ NULL``, ``canonical_hash VARCHAR(64) NULL``, ``duplicate_of_id UUID NULL``.

2. **Bảng ``ai_agent_logs`` (Telemetry nội bộ cho `Chatbot AI`):**
   | Tên cột | Kiểu dữ liệu | Mô tả |
   | :--- | :--- | :--- |
   | ``id`` | UUID (PK) | Mã bản ghi lượt tương tác |
   | ``request_id`` / ``thread_id`` | VARCHAR | Mã yêu cầu và phiên hội thoại |
   | ``user_id`` | UUID NULL | Người dùng (NULL nếu chế độ khách) |
   | ``route_type`` | VARCHAR(32) | `slash` / `graph_stateful` / `graph_stateless` |
   | ``llm_provider`` / ``llm_model`` | VARCHAR | Nhà cung cấp và tên model thực thi |
   | ``tool_calls`` | JSONB | Danh sách tool đã gọi kèm trạng thái và độ trễ |
   | ``input_tokens`` / ``output_tokens`` / ``total_tokens`` | INT | Số lượng token tiêu thụ |
   | ``latency_ms`` | INT | Tổng thời gian phản hồi (ms) |
   | ``status`` | VARCHAR(32) | `SUCCESS` / `INTERRUPTED` / `ERROR` |
   | ``hitl_action`` / ``hitl_decision`` | VARCHAR NULL | Thao tác HITL & quyết định `APPROVED` / `CANCELLED` |
   | ``user_feedback`` | VARCHAR(16) NULL | Phản hồi chất lượng từ người dùng (`UP` / `DOWN`) |
   | ``error_type`` / ``error_message`` / ``langsmith_run_url`` | VARCHAR/TEXT NULL | Chi tiết lỗi LLM và liên kết trace tùy chọn |
   | ``created_at`` | TIMESTAMPTZ | Thời điểm ghi nhận |

3. **Bảng ``audit_logs`` (Nhật ký kiểm toán quản trị — bất biến):**
   - ``id`` (UUID PK), ``admin_user_id`` (UUID FK ``users``), ``action`` (VARCHAR), ``resource_type`` (VARCHAR), ``resource_id`` (VARCHAR NULL), ``before_state`` (JSONB NULL), ``after_state`` (JSONB NULL), ``ip_address`` (VARCHAR NULL), ``created_at`` (TIMESTAMPTZ).

4. **Bảng ``system_logs`` (Nhật ký lỗi hệ thống):**
   - ``id`` (UUID PK), ``level`` (`INFO` | `WARNING` | `ERROR` | `CRITICAL`), ``service`` (VARCHAR), ``message`` (TEXT), ``context`` (JSONB), ``request_id`` (VARCHAR NULL), ``created_at`` (TIMESTAMPTZ).

5. **Bảng ``system_configs`` (Cấu hình vận hành động ghi đè `.env`):**
   - ``key`` (VARCHAR PK), ``value_json`` (JSONB NOT NULL), ``value_type`` (VARCHAR), ``description`` (TEXT NULL), ``updated_by`` (UUID FK ``users``), ``updated_at`` (TIMESTAMPTZ).

---

# **3. API Design**

Toàn bộ các API yêu cầu xác thực (ngoại trừ ``/auth/register`` và ``/auth/login``) đều phải gửi kèm header:
``Authorization: Bearer <access_token>``

---

## **3.1 Authentication API**

### **Đăng ký tài khoản**
* **Endpoint:** ``POST /api/v1/auth/register``
* **Request Body:**
  ``````json
  {
    "email": "user@example.com",
    "password": "StrongPassword123!",
    "full_name": "Nguyen Van A"
  }
  ``````
* **Response (201 Created):**
  ``````json
  {
    "id": "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11",
    "email": "user@example.com",
    "full_name": "Nguyen Van A",
    "created_at": "2026-09-24T16:00:00Z"
  }
  ``````

### **Đăng nhập**
* **Endpoint:** ``POST /api/v1/auth/login``
* **Request Body:**
  ``````json
  {
    "email": "user@example.com",
    "password": "StrongPassword123!"
  }
  ``````
* **Response (200 OK):**
  ``````json
  {
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6...",
    "token_type": "bearer",
    "expires_in": 3600
  }
  ``````

### **Làm mới Access Token (Refresh Token Rotation)**
* **Endpoint:** ``POST /api/v1/auth/refresh``
* **Request Body:**
  ``````json
  {
    "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6..."
  }
  ``````
* **Response (200 OK):**
  ``````json
  {
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6...",
    "token_type": "bearer",
    "expires_in": 7200
  }
  ``````

### **Lấy thông tin người dùng hiện tại**
* **Endpoint:** ``GET /api/v1/auth/me``
* **Response (200 OK):**
  ``````json
  {
    "id": "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11",
    "email": "user@example.com",
    "full_name": "Nguyen Van A",
    "is_active": true,
    "created_at": "2026-09-24T16:00:00Z"
  }
  ``````

---

## **3.2 CV Management API**

### **Upload CV mới (kèm tùy chọn cập nhật Profile)**
* **Endpoint:** ``POST /api/v1/cvs``
* **Content-Type:** ``multipart/form-data``
* **Parameters:**
  * ``file``: File nhị phân (PDF, DOCX)
  * ``update_profile`` (boolean, mặc định ``false``): Người dùng lựa chọn có trích xuất và cập nhật dữ liệu vào Profile của mình từ CV này hay không.
* **Response (202 Accepted):**
  ``````json
  {
    "id": "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11",
    "file_name": "NguyenVanA_Resume.pdf",
    "status": "COMPLETED",
    "update_profile_requested": true,
    "created_at": "2026-09-24T16:05:00Z",
    "message": "CV uploaded and stored successfully."
  }
  ``````

### **Lấy danh sách các CV của người dùng**
* **Endpoint:** ``GET /api/v1/cvs``
* **Response (200 OK):**
  ``````json
  [
    {
      "id": "cv_a0eebc99-9c0b-4ef8-bb6d",
      "file_name": "NguyenVanA_Resume_Backend.pdf",
      "file_type": "pdf",
      "file_size": 245000,
      "status": "COMPLETED",
      "created_at": "2026-09-24T16:05:00Z"
    },
    {
      "id": "cv_f1e2d3c4-b5a6-7890-abcd",
      "file_name": "NguyenVanA_Resume_Fullstack.pdf",
      "file_type": "pdf",
      "file_size": 312000,
      "status": "COMPLETED",
      "created_at": "2026-09-20T10:00:00Z"
    }
  ]
  ``````

### **Xem chi tiết/trạng thái một CV**
* **Endpoint:** ``GET /api/v1/cvs/{cv_id}``
* **Response (200 OK):**
  ``````json
  {
    "id": "cv_a0eebc99-9c0b-4ef8-bb6d",
    "file_name": "NguyenVanA_Resume_Backend.pdf",
    "file_type": "pdf",
    "file_size": 245000,
    "status": "COMPLETED",
    "created_at": "2026-09-24T16:05:00Z"
  }
  ``````

### **Xóa một CV**
* **Endpoint:** ``DELETE /api/v1/cvs/{cv_id}``
* **Quy tắc:** Xóa file vật lý và bản ghi trong bảng ``cvs``. **Không làm ảnh hưởng đến dữ liệu trong ``candidate_profiles``.**
* **Response (200 OK):**
  ``````json
  {
    "message": "CV deleted successfully. Candidate profile remains untouched."
  }
  ``````

### **Yêu cầu cập nhật Profile từ một CV cụ thể đã lưu**
* **Endpoint:** ``POST /api/v1/cvs/{cv_id}/extract-to-profile``
* **Mô tả:** Cho phép người dùng chủ động trích xuất nội dung từ một CV đã tải lên trước đó để cập nhật đồng bộ vào `CandidateProfile`.
* **Response (200 OK):** Trả về ``CandidateProfileResponse`` đã cập nhật.

---

## **3.3 Candidate Profile API**

### **Lấy thông tin Profile của người dùng hiện tại**
* **Endpoint:** ``GET /api/v1/candidate-profile``
* **Response (200 OK):**
  ``````json
  {
    "id": "prof_12345678-abcd-ef01-2345",
    "user_id": "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11",
    "summary": "Junior Software Engineer with 1 year experience in Python and FastAPI",
    "target_roles": ["Python Developer", "Backend Engineer"],
    "educations": [
      {
        "school": "Hanoi University of Science and Technology",
        "degree": "Bachelor",
        "field_of_study": "Computer Science",
        "start_year": 2020,
        "end_year": 2024,
        "gpa": 3.6
      }
    ],
    "skills": [
      {
        "name": "Python 3",
        "canonical_name": "python",
        "taxonomy_id": "KS1200364C9C1544",
        "category_id": "software_development",
        "is_hot_tech": true,
        "category": "technical",
        "level": "intermediate"
      },
      {
        "name": "FastAPI",
        "canonical_name": "fastapi",
        "taxonomy_id": "KS1265B67G7M5Z4H",
        "category_id": "web_frameworks",
        "is_hot_tech": true,
        "category": "technical",
        "level": "intermediate"
      },
      {
        "name": "Docker Engine",
        "canonical_name": "docker",
        "taxonomy_id": "KS122416X74P4C1M",
        "category_id": "cloud_devops",
        "is_hot_tech": true,
        "category": "technical",
        "level": "basic"
      }
    ],
    "experiences": [],
    "projects": [],
    "certifications": [],
    "languages": [{"language": "English", "proficiency": "Professional working"}],
    "updated_at": "2026-09-24T16:10:00Z"
  }
  ``````

### **Cập nhật thủ công Profile (Replace / Update)**
* **Endpoint:** ``PUT /api/v1/candidate-profile``
* **Request Body:** Truyền đầy đủ cấu trúc của Profile đã chỉnh sửa (Summary, Target roles, Educations, Skills, Experiences, Projects, Certifications, Languages).
* **Response (200 OK):** Trả về đối tượng Profile vừa được cập nhật.

---

## **3.4 Job Search & Details API**

### **Tìm kiếm việc làm (Search Jobs — Hỗ trợ DB, Web Tavily, Lọc Lương & Open Taxonomy)**
* **Endpoint:** ``POST /api/v1/jobs/search``
* **Request Body:**
  ``````json
  {
    "query": "Backend Engineer",
    "target_role": "Backend Engineer",
    "location": "Hanoi",
    "experience_level": "junior",
    "skills": ["k8s", "fastapi"],
    "remote": false,
    "min_salary": 25000000,
    "max_salary": 45000000,
    "salary_currency": "VND",
    "use_candidate_profile": false,
    "search_mode": "db",
    "page": 1,
    "page_size": 20
  }
  ``````
  *(Backend tự động chuyển `["k8s", "fastapi"]` thành canonical `["kubernetes", "fastapi"]` qua **In-memory Taxonomy Cache**, hỗ trợ `search_mode`: `db`, `web` qua Tavily, hoặc `hybrid`. Khi lọc bằng `min_salary` hoặc `max_salary`, hệ thống lọc **nghiêm ngặt theo đơn vị tiền tệ** `salary_currency` — mặc định `"VND"`, không tự quy đổi chéo VND↔USD, loại bỏ các job *"Thỏa thuận"* `salary_min=NULL & salary_max=NULL`, và trả HTTP `422` nếu `min_salary > max_salary`.)*
* **Response (200 OK):** Trả về ``JobSearchResponse`` gồm `items` (``JobItemResponse`` với `salary_min`, `salary_max`, `salary_currency`, `salary_range` tính động hoặc `null` nếu thỏa thuận, `required_skills`/`preferred_skills` là mảng string, `description_snippet` tối đa 180 ký tự ở REST / 150 ký tự ở Agent `CompactJobItem`, `source`, `url`, `published_at`, `is_saved`), `total_items`, `page`, `page_size`, `total_pages`.

### **Xem danh sách việc làm ngẫu nhiên**
* **Endpoint:** ``GET /api/v1/jobs/random/{num_job}`` (`1 <= num_job <= 50`)
* **Response (200 OK):** Mảng các ``JobDetailResponse``.

### **Xem chi tiết một công việc**
* **Endpoint:** ``GET /api/v1/jobs/{job_id}``
* **Response (200 OK):**
  ``````json
  {
    "id": "job_98765432-10fe-dcba-9876",
    "title": "Junior Python/FastAPI Developer",
    "company": "SmartTech Vietnam",
    "location": "Hanoi",
    "employment_type": "Full-time",
    "is_remote": false,
    "salary_min": 18000000,
    "salary_max": 25000000,
    "salary_currency": "VND",
    "salary_range": "18 - 25 triệu VND",
    "description": "Full job description text...",
    "required_skills": ["Python", "FastAPI", "PostgreSQL"],
    "preferred_skills": ["Docker", "Redis"],
    "experience_requirements": {"min_years": 1, "level": "junior"},
    "source": "JSearch",
    "url": "https://example.com/jobs/123",
    "published_at": "2026-09-22T08:00:00Z",
    "is_saved": false
  }
  ``````

---

## **3.5 Saved Jobs API (Tính năng bắt buộc trong MVP)**

### **Lưu một công việc**
* **Endpoint:** ``POST /api/v1/saved-jobs/{job_id}``
* **Response (201 Created):**
  ``````json
  {
    "id": "saved_55555555-6666-7777-8888",
    "job_id": "job_98765432-10fe-dcba-9876",
    "created_at": "2026-09-24T16:15:00Z",
    "message": "Job saved successfully"
  }
  ``````

### **Hủy lưu một công việc**
* **Endpoint:** ``DELETE /api/v1/saved-jobs/{job_id}``
* **Response (200 OK):**
  ``````json
  {
    "message": "Job removed from saved list"
  }
  ``````

### **Lấy danh sách các công việc đã lưu**
* **Endpoint:** ``GET /api/v1/saved-jobs?page=1&page_size=20``
* **Response (200 OK):**
  ``````json
  {
    "items": [
      {
        "saved_id": "saved_55555555-6666-7777-8888",
        "saved_at": "2026-09-24T16:15:00Z",
        "job": {
          "id": "job_98765432-10fe-dcba-9876",
          "title": "Junior Python/FastAPI Developer",
          "company": "SmartTech Vietnam",
          "location": "Hanoi",
          "employment_type": "Full-time",
          "is_remote": false,
          "salary_min": 18000000,
          "salary_max": 25000000,
          "salary_currency": "VND",
          "salary_range": "18 - 25 triệu VND",
          "source": "JSearch",
          "url": "https://example.com/jobs/123"
        }
      }
    ],
    "total_items": 1,
    "page": 1,
    "page_size": 20,
    "total_pages": 1
  }
  ``````

---

## **3.6 Notifications API**

### **Lấy danh sách thông báo**
* **Endpoint:** ``GET /api/v1/notifications?page=1&page_size=20&unread_only=false``
* **Response (200 OK):**
  ``````json
  {
    "items": [
      {
        "id": "notif_11111111-2222-3333-4444",
        "title": "Trích xuất CV thành công",
        "content": "File CV 'NguyenHoangNam_CV.pdf' đã được phân tích và trích xuất dữ liệu vào hồ sơ ứng viên.",
        "type": "CV_PARSED",
        "is_read": false,
        "link": "/profile",
        "metadata": {
          "cv_id": "cv_12345678-abcd-ef01-2345"
        },
        "created_at": "2026-10-31T08:30:00Z",
        "read_at": null
      }
    ],
    "total_items": 1,
    "page": 1,
    "page_size": 20,
    "total_pages": 1
  }
  ``````

### **Đếm số lượng thông báo chưa đọc**
* **Endpoint:** ``GET /api/v1/notifications/unread-count``
* **Response (200 OK):**
  ``````json
  {
    "unread_count": 3
  }
  ``````

### **Đánh dấu một thông báo đã đọc**
* **Endpoint:** ``PATCH /api/v1/notifications/{notification_id}/read``
* **Response (200 OK):**
  ``````json
  {
    "id": "notif_11111111-2222-3333-4444",
    "is_read": true,
    "read_at": "2026-10-31T08:35:00Z",
    "message": "Notification marked as read"
  }
  ``````

### **Đánh dấu tất cả thông báo đã đọc**
* **Endpoint:** ``PATCH /api/v1/notifications/read-all``
* **Response (200 OK):**
  ``````json
  {
    "updated_count": 3,
    "message": "All notifications marked as read"
  }
  ``````

### **Xóa một thông báo**
* **Endpoint:** ``DELETE /api/v1/notifications/{notification_id}``
* **Response (200 OK):**
  ``````json
  {
    "message": "Notification deleted successfully"
  }
  ``````

---

## **3.7 AI Career Analysis API (`/api/v1/analysis`)**

### **Đánh giá độ phù hợp CV ↔ Job (Match Score — Hybrid 2 Tầng + Open Taxonomy)**
* **Endpoint:** ``POST /api/v1/analysis/match``
* **Request Body:** `{"job_id": "<uuid>"}` (`MatchAnalysisRequest`)
* **Response (200 OK — `MatchAnalysisResponse`):**
  ``````json
  {
    "job_id": "98765432-10fe-dcba-9876-000000000001",
    "job_title": "Backend Engineer (Python/FastAPI)",
    "company": "FPT Software",
    "location": "Hanoi",
    "score": 85,
    "fit_level": "High Match",
    "matched_skills": ["Python", "FastAPI", "PostgreSQL"],
    "missing_skills": ["Kubernetes"],
    "strengths": ["Thành thạo Python, FastAPI và PostgreSQL"],
    "skill_gaps": ["Cần bổ sung Kubernetes"],
    "advice": "Tự tin ứng tuyển và nhấn mạnh kinh nghiệm API backend.",
    "evidence_mappings": [],
    "interview_talking_points": [],
    "analysis_tier": "hybrid_llm"
  }
  ``````

### **Phân tích khoảng cách kỹ năng (Skill-Gap Analysis)**
* **Endpoint:** ``POST /api/v1/analysis/skill-gap``
* **Request Body:** `{"job_id": "<uuid>"}` (`SkillGapAnalysisRequest`)
* **Response (200 OK — `SkillGapAnalysisResponse`):** Gồm `job_id`, `job_title`, `company`, `overall_score`, `readiness_timeline`, `critical_gaps`, `important_gaps`, `nice_to_have_gaps` (`SkillGapItem`), `action_plan`, `capstone_project_idea`, `analysis_tier`.

### **So sánh nhiều công việc (Multi-Job Comparison)**
* **Endpoint:** ``POST /api/v1/analysis/compare``
* **Request Body:** `{"job_ids": ["<uuid-1>", "<uuid-2>"]}` (từ 2 đến 5 UUID khác nhau)
* **Response (200 OK — `JobComparisonResponse`):** Gồm `total_jobs`, `best_choice`, `ranking` (`JobComparisonItem`), `summary_advice`, `tradeoff_analysis`, `analysis_tier`.

### **Sinh bản thảo CV chuẩn ATS (CV Draft)**
* **Endpoint:** ``POST /api/v1/analysis/cv-draft``
* **Request Body:** `{"target_job_id": "<uuid|null>", "natural_language_input": "<str|null>", "language": "vi"}`
* **Response (200 OK — `CVDraftResponse`):** Gồm `title`, `markdown_content`, `target_job_title`, `target_company`, `highlights`, `structured_data`.

---

## **3.8 Multi-Agent Chat, HITL Resume & Multi-Tier Memory API (`/api/v1/agent`)**

### **Trò chuyện với Hệ thống Multi-Agent (Hỗ trợ cả Stateful & Stateless / Guest)**
* **Endpoint:** ``POST /api/v1/agent/chat``
* **Authentication:** Tùy chọn (`Authorization: Bearer <token>` hoặc Guest không token).
  * **Guest (`current_user = None`):** Hệ thống khóa cứng `effective_user_id = None`, chạy `stateless_graph`, **không** lưu lịch sử và **không** đọc/ghi Long-Term Memory.
  * **Authenticated không truyền `thread_id` (`thread_id = null`):** Chạy `stateless_graph` (không tự sinh `thread_id` mới để tiết kiệm bộ nhớ SQLite), chỉ đọc (`Read-Only`) Long-Term Memory để cá nhân hóa kết quả.
  * **Authenticated có truyền `thread_id`:** Chạy `graph` có `SqliteSaver`, bật đầy đủ Short-Term Memory và Long-Term Memory (`Read + Write`).
* **Request Body:**
  ``````json
  {
    "query": "Tìm cho tôi job backend tại Hà Nội",
    "thread_id": "thread-uuid-optional"
  }
  ``````
* **Response (200 OK — `ChatResponse`):**
  ``````json
  {
    "final_answer": "Dưới đây là các vị trí Backend phù hợp tại Hà Nội...",
    "pending_action": null,
    "clarify_data": null,
    "fit_analysis": null,
    "skill_gap_analysis": null,
    "job_comparison": null,
    "cv_draft": null,
    "job_picker": null,
    "referenced_job_ids": ["98765432-10fe-dcba-9876-000000000001"],
    "search_context_jobs": [
      {
        "ordinal": 1,
        "id": "98765432-10fe-dcba-9876-000000000001",
        "title": "Python Backend Developer",
        "company": "VNG Corporation",
        "location": "Hanoi",
        "salary_range": "28 - 42 triệu VND",
        "is_saved": false
      }
    ],
    "search_context_source": "user"
  }
  ``````

### **Phê duyệt và Tiếp tục luồng HITL (`interrupt` Resume)**
* **Endpoint:** ``POST /api/v1/agent/resume``
* **Request Body:** `{"thread_id": "<thread-uuid>", "resume_value": "yes"}`
* **Response (200 OK):** `{"final_answer": "..."}` *(yêu cầu đăng nhập & kiểm tra quyền sở hữu `thread_id`)*

### **Quản lý Lịch sử Hội thoại (Conversation Threads & Checkpoints)**
* **Liệt kê các phiên hội thoại của user:** ``GET /api/v1/agent/threads``
* **Xem chi tiết 1 phiên & đồng bộ `search_ctx`:** ``GET /api/v1/agent/threads/{thread_id}``
* **Xóa 1 phiên hội thoại & checkpoint liên quan:** ``DELETE /api/v1/agent/threads/{thread_id}``

### **Quản lý Bộ nhớ Ngắn hạn & Dài hạn (`Memory`)**
* **Xem trạng thái bộ nhớ (`short_term` & `long_term`):** ``GET /api/v1/agent/memory?thread_id=...`` *(truyền `thread_id` yêu cầu xác thực & kiểm tra sở hữu)*
* **Cập nhật sở thích dài hạn trực tiếp từ UI:** ``POST /api/v1/agent/memory/preferences``
* **Xóa bộ nhớ (`scope=long_term|short_term|all`):** ``DELETE /api/v1/agent/memory?scope=long_term&thread_id=...`` *(Yêu cầu JWT Bearer Token)*

---

## **3.9 Admin Portal & Observability API (`/api/v1/admin/*` — Yêu cầu `role = ADMIN`)**

*Mọi endpoint dưới đây đều đi qua dependency ``require_admin`` (trả ``401`` nếu chưa đăng nhập, ``403`` nếu ``role != 'ADMIN'``). Chi tiết payload xem tại [spec-admin-portal-and-rbac.md](specs/spec-admin-portal-and-rbac.md).*

* **Dashboard:** ``GET /api/v1/admin/dashboard/overview``
* **User Management:** ``GET /api/v1/admin/users``, ``GET /api/v1/admin/users/{user_id}``, ``PATCH /api/v1/admin/users/{user_id}/status``, ``PATCH /api/v1/admin/users/{user_id}/role``
* **Job Management & Dedup:** ``GET/POST /api/v1/admin/jobs``, ``PUT/DELETE /api/v1/admin/jobs/{job_id}``, ``PATCH /api/v1/admin/jobs/{job_id}/status``, ``POST /api/v1/admin/jobs/bulk-import``, ``GET /api/v1/admin/jobs/duplicates``, ``POST /api/v1/admin/jobs/merge-duplicates``
* **CV Processing:** ``GET /api/v1/admin/cvs``, ``POST /api/v1/admin/cvs/{cv_id}/retry``, ``POST /api/v1/admin/cvs/retry-failed``
* **AI Agent Monitoring:** ``GET /api/v1/admin/ai/metrics``, ``GET /api/v1/admin/ai/logs``, ``POST /api/v1/agent/feedback`` *(User API)*
* **Taxonomy Governance:** ``GET /api/v1/admin/taxonomy/skills``, ``PATCH /api/v1/admin/taxonomy/skills/{id}``, ``POST /api/v1/admin/taxonomy/skills/{id}/merge``, ``POST /api/v1/admin/taxonomy/sync-lightcast``, ``POST /api/v1/admin/taxonomy/reindex-jobs``
* **Notification Broadcast:** ``POST /api/v1/admin/notifications/broadcast``, ``GET /api/v1/admin/notifications/broadcasts``
* **System Management:** ``GET/PUT /api/v1/admin/system/config``, ``GET /api/v1/admin/system/audit-logs``, ``GET /api/v1/admin/system/logs``

---

# **4. Backend Project Structure**

``````text
backend/
├── alembic/                        # Migration versions (`0001_baseline` + `0002_add_job_salary` + `0003_add_admin_rbac_and_audit`, tổng 15 bảng)
├── agent/                          # Phân hệ LangGraph Multi-Agent
│   ├── graph.py                    # `graph` (SqliteSaver) & `stateless_graph`
│   ├── checkpoint_adapter.py       # Adapter bọc API SqliteSaver cho service
│   ├── security_context.py         # ContextVar cô lập user_id trong tool calls
│   ├── state.py                    # AgentState, SearchContext, PendingAction
│   ├── memory.py                   # PersistentLongTermStore, Sliding Window & LTM Cache
│   ├── agents/
│   │   ├── supervisor.py           # Slash Fast-Path + LLM Router
│   │   ├── job_search_agent.py     # Tìm việc DB/Web, chi tiết JD & trích search_ctx
│   │   ├── write_db_agent.py       # write_plan_node -> write_confirm_node (HITL)
│   │   ├── analysis_agent.py       # Match, Skill Gap, Compare & ATS CV Draft
│   │   ├── clarify_agent.py        # Hỏi làm rõ thông tin (HITL)
│   │   └── responder.py            # Passthrough + tổng hợp phản hồi & error fallback
│   └── tools/                      # db_tools.py, search_job.py, analysis_tools.py
├── app/
│   ├── main.py                     # FastAPI entry point, lifespan, CORS & AppError handler
│   ├── core/                       # config.py, security.py, database.py, exceptions.py, rate_limit.py, text_utils.py
│   ├── integrations/
│   │   ├── llm/llm.py              # `get_llm_model()` (Gemini, OpenAI, OpenRouter, Anthropic, Groq, Mistral, 9Router, Mock)
│   │   ├── document/               # pdf_parser.py, docx_parser.py
│   │   └── search/                 # tavily_job_provider.py, lightcast_client.py
│   ├── models/                     # 12 bảng SQLAlchemy (User, CV, CandidateProfile, Job, SavedJob, Notification, Taxonomy*, Conversation*, RefreshToken)
│   ├── schemas/                    # Pydantic schemas (auth, cv, profile, job, saved_job, notification, analysis, agent)
│   ├── services/                   # Auth, CV, Profile, Job, Analysis, Notification, Taxonomy, ChatHistory, AgentChatService
│   └── api/
│       ├── deps.py                 # get_current_user, get_current_user_optional
│       └── v1/
│           ├── auth.py             # /auth/*
│           ├── cvs.py              # /cvs/*
│           ├── profiles.py         # /candidate-profile
│           ├── jobs.py             # /jobs/*
│           ├── saved_jobs.py       # /saved-jobs/*
│           ├── analysis.py         # /analysis/*
│           ├── notifications.py    # /notifications/*
│           └── agent.py            # Thin HTTP router ủy quyền cho AgentChatService
├── tests/                          # Bộ kiểm thử Pytest (cô lập qua tmp workspace trong conftest.py)
├── pytest.ini
├── requirements.txt
└── .env.example
``````

---

# **5. Technology Selection Summary**

| Thành phần | Lựa chọn công nghệ | Ghi chú |
| :--- | :--- | :--- |
| **Backend Framework** | FastAPI (Python 3.13) | Hiệu năng cao, tự động sinh OpenAPI & xử lý lỗi qua `AppError` |
| **Database** | PostgreSQL / SQLite | Mặc định `backend/jobagent.db` (SQLite bật `PRAGMA foreign_keys=ON`) |
| **ORM & Migration** | SQLAlchemy 2.0 + Alembic | `render_as_batch=True` cho SQLite, baseline 12 bảng |
| **Authentication** | JWT (`python-jose`) + `bcrypt` + Refresh Rotation | Giới hạn 72 bytes UTF-8 & thu hồi khi phát hiện replay |
| **Document Parser** | ``pypdf``, ``python-docx`` | Đọc cả paragraphs và tables từ DOCX, kiểm tra magic bytes |
| **Multi-Provider LLM** | `langchain-google-genai`, `langchain-openai`, `langchain-anthropic`, `langchain-groq`, `langchain-mistralai` | Hỗ trợ `gemini`, `openai`, `openrouter`, `anthropic`, `groq`, `mistral`, `9router`, `mock` |
| **Agent Orchestrator** | LangGraph 1.x | Supervisor–Worker + Direct Worker-to-Responder + Native `interrupt()` HITL |
| **Multi-Tier Memory** | `SqliteSaver` + `PersistentLongTermStore` | Tách biệt `graph` (stateful) và `stateless_graph` (stateless/guest) |
| **Frontend** | React 19 + TypeScript + Vite | Giao diện Modern SaaS quản lý CV, Profile, Job Search & `Chatbot AI` |

---

# **6. End-to-End System & Agent Flow Diagram**

``````text
                   USER / GUEST
                    │
                    ├── 1. POST /api/v1/auth/register, /login, /refresh
                    │      └──> Nhận JWT Access + Refresh Token (hoặc Guest Stateless)
                    │
                    ├── 2. POST /api/v1/cvs (file, update_profile=true/false)
                    │      ├── Lưu file CV vào `backend/storage/` & bản ghi vào ``cvs``
                    │      └── [Nếu update_profile = true] ──> Trích xuất & cập nhật ``candidate_profiles``
                    │
                    ├── 3. GET & PUT /api/v1/candidate-profile
                    │      └── Xem và chỉnh sửa độc lập hồ sơ năng lực ứng viên
                    │
                    ├── 4. POST /api/v1/jobs/search & /api/v1/saved-jobs
                    │      └── Tìm kiếm việc làm (DB / Tavily Web) & quản lý danh sách đã lưu
                    │
                    ├── 5. POST /api/v1/analysis/{match, skill-gap, compare, cv-draft}
                    │      └── Chấm điểm độ phù hợp CV–JD, phân tích thiếu hụt kỹ năng, so sánh & tạo CV ATS
                    │
                    └── 6. POST /api/v1/agent/chat & /resume (Multi-Agent Assistant)
                           ├── [Guest / Không có thread_id] ──> Chạy `stateless_graph` (Không lưu checkpoint)
                           └── [User + có thread_id]        ──> Chạy `graph` (Short-Term + Long-Term Memory)
``````
