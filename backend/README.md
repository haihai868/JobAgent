# JobAgent Backend (MVP)

Backend API cho hệ thống **AI Job Search & Career Assistant** được phát triển bằng **FastAPI**, **SQLAlchemy 2.0**, và **Pydantic v2**.

---

## 1. Cấu trúc thư mục

```text
backend/
├── app/
│   ├── main.py                     # Entry point khởi tạo ứng dụng FastAPI
│   ├── core/                       # Cấu hình hệ thống, JWT security, database engine
│   │   ├── config.py
│   │   ├── security.py
│   │   └── database.py
│   ├── models/                     # SQLAlchemy ORM Models
│   │   ├── user.py                 # Users
│   │   ├── cv.py                   # CVs (1-N với User, độc lập với Profile)
│   │   ├── profile.py              # Candidate Profile (1-1 với User, độc lập với CV)
│   │   ├── job.py                  # Jobs (lưu trữ và cache việc làm)
│   │   └── saved_job.py            # Saved Jobs (quan hệ User-Job)
│   ├── schemas/                    # Pydantic Request/Response Schemas
│   │   ├── auth.py
│   │   ├── cv.py
│   │   ├── profile.py
│   │   ├── job.py
│   │   └── saved_job.py
│   ├── services/                   # Business Logic
│   │   ├── auth_service.py
│   │   ├── cv_service.py
│   │   ├── profile_service.py
│   │   └── job_service.py
│   └── api/                        # API Controllers & Dependencies
│       ├── deps.py                 # Dependency trích xuất current_user từ JWT
│       └── v1/
│           ├── auth.py             # /api/v1/auth
│           ├── cvs.py              # /api/v1/cvs
│           ├── profiles.py         # /api/v1/candidate-profile
│           ├── jobs.py             # /api/v1/jobs
│           ├── saved_jobs.py       # /api/v1/saved-jobs
│           └── router.py
├── tests/                          # Automated tests (Pytest)
├── requirements.txt
└── .env.example
```

---

## 2. Các nguyên tắc thiết kế quan trọng

1. **User & Multi-CV:**
   - Một người dùng có thể tải lên nhiều file CV khác nhau.
   - Endpoint `POST /api/v1/cvs` hỗ trợ form parameter `update_profile: bool` (mặc định `false`). Người dùng chủ động quyết định có cập nhật Profile từ CV mới hay không.
2. **Tính độc lập giữa CV và Candidate Profile:**
   - Bảng `cvs` và `candidate_profiles` đều thuộc về `user_id` nhưng **không có bất kỳ khóa ngoại hay liên kết trực tiếp nào với nhau**.
   - Mỗi người dùng chỉ có duy nhất 1 Candidate Profile.
   - Khi xóa một CV (`DELETE /api/v1/cvs/{cv_id}`), file và bản ghi CV bị xóa nhưng **Candidate Profile được bảo toàn nguyên vẹn**.
3. **Saved Jobs (Bắt buộc trong MVP):**
   - Đã được triển khai đầy đủ với các API: Lưu việc làm (`POST`), Hủy lưu (`DELETE`), và Xem danh sách việc làm đã lưu (`GET`).
   - Có ràng buộc `UNIQUE(user_id, job_id)` để ngăn lưu trùng lặp.
4. **Authentication:**
   - Bảo mật mật khẩu bằng `bcrypt`.
   - Cấp phát cặp JWT `access_token` và `refresh_token`.
   - Data Isolation: Người dùng chỉ thao tác được trên dữ liệu cá nhân của mình.
5. **Placeholders cho các chức năng mở rộng tương lai:**
   - **Tự động trích xuất Profile từ CV bằng LLM (`update_profile = true`):** Được đặt placeholder và ghi chú chi tiết trong `app/services/cv_service.py`.
   - **Tích hợp External Job Provider API:** Được đặt placeholder và ghi chú trong `app/services/job_service.py` (hệ thống hiện tại seed sẵn dữ liệu mẫu thực tế trong CSDL để kiểm thử trọn vẹn).
   - **Matching & Chat:** Đã lược bỏ hoàn toàn khỏi database và router của MVP đúng theo quyết định thiết kế.

---

## 3. Hướng dẫn chạy và kiểm thử

### Kích hoạt môi trường và cài đặt dependencies:
```bash
# Windows
.\venv\Scripts\activate
pip install -r backend/requirements.txt
```

### Chạy server phát triển (Development Server):
```bash
uvicorn app.main:app --reload --app-dir backend --port 8000
```
* Swagger UI Docs: `http://localhost:8000/docs`
* ReDoc: `http://localhost:8000/redoc`

### Chạy toàn bộ Automated Tests:
```bash
pytest -v backend/tests/
```
