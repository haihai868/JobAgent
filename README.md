# JobAgent — AI Job Search & Career Assistant

> Hệ thống trợ lý AI thông minh hỗ trợ tìm kiếm việc làm, quản lý CV, phân tích độ phù hợp và tư vấn nghề nghiệp với kiến trúc **Multi-Agent** và cơ chế tương tác an toàn **Human-in-the-Loop (HITL)**.

---

## 1. Giới thiệu Tổng quan

**JobAgent** là giải pháp toàn diện hỗ trợ người tìm việc (đặc biệt là sinh viên, fresh graduate và developer) giải quyết các khó khăn trong quá trình tìm việc và chuẩn bị hồ sơ ứng tuyển:

* **Quản lý đa CV & Tự động trích xuất:** Tải lên nhiều phiên bản CV (PDF, DOCX), tự động trích xuất kỹ năng, kinh nghiệm và cập nhật vào Hồ sơ ứng viên chuẩn hóa (Candidate Profile).
* **Tìm kiếm việc làm thông minh:** Tìm kiếm đa tiêu chí (vị trí, kỹ năng, địa điểm, hình thức làm việc Remote/Hybrid/Onsite, mức lương), hỗ trợ **1-Click AI Fill** tự động lấy thông tin từ profile để tối ưu bộ lọc.
* **Quản lý danh sách theo dõi (Saved Jobs):** Lưu trữ các cơ hội tiềm năng, kèm tính năng ghi chú cá nhân để theo dõi tiến độ ứng tuyển.
* **Phân tích tương thích & Khoảng trống kỹ năng (Fit Analysis & Skill Gap):** Chấm điểm mức độ phù hợp giữa hồ sơ và mô tả công việc (Job Description), chỉ ra điểm mạnh cùng các kỹ năng còn thiếu kèm lộ trình bổ sung.
* **Trợ lý AI với 2-Tier HITL (Human-in-the-Loop):**
  * **Tier 1 (Programmatic Confirmation):** Mọi tác vụ nhạy cảm làm biến đổi dữ liệu (lưu việc làm, cập nhật hồ sơ, tạo mới CV) đều phải qua cơ chế ngắt tạm dừng để người dùng duyệt xác nhận trực quan trước khi commit vào cơ sở dữ liệu.
  * **Tier 2 (Conversational Clarification):** Chủ động đặt câu hỏi làm rõ các tiêu chí tìm kiếm còn thiếu hoặc mơ hồ từ người dùng.

---

## 2. Kiến trúc Hệ thống & Công nghệ

Dự án được tổ chức theo mô hình tách biệt **Client - Server**:

```
JobAgent/
├── backend/                  # FastAPI REST API & LangGraph Multi-Agent Engine
│   ├── app/                  # Tầng ứng dụng API (Auth, CV, Profile, Jobs, Saved Jobs)
│   ├── agent/                # Multi-Agent: StateGraph, Tools, HITL Node, SQLite Checkpointer
│   ├── storage/              # Lưu trữ vật lý file CV upload (PDF/DOCX)
│   ├── tests/                # Bộ kiểm thử tự động pytest
│   ├── requirements.txt      # Thư viện phụ thuộc Python
│   └── .env.example          # Mẫu cấu hình môi trường backend
├── frontend/                 # Giao diện người dùng hiện đại (SPA)
│   ├── src/
│   │   ├── components/       # Dashboard, CV, Profile, Jobs, Saved, AI Assistant Drawer
│   │   ├── context/          # AppContext, AuthContext
│   │   ├── services/         # API client & AI Agent Simulator/Service
│   │   └── index.css         # Design system tokens (Dark/Light mode, Glassmorphism)
│   └── package.json          # Cấu hình dự án frontend
└── docs/                     # Tài liệu phân tích, đặc tả yêu cầu, thiết kế hệ thống & UI-UX
```

### Công nghệ sử dụng:
* **Backend:** Python 3.10+, FastAPI, SQLAlchemy, Alembic, SQLite / PostgreSQL, Pydantic v2, PyPDF, python-docx.
* **AI & Agent Workflow:** LangChain, LangGraph (StateGraph, Checkpointer SqliteSaver), Google Gemini API (`langchain-google-genai`).
* **Frontend:** React 19, TypeScript, Vite, Vanilla CSS Design System (hỗ trợ Dark/Light Theme), Lucide Icons.

---

## 3. Hướng dẫn Cài đặt & Chạy Dự án

### Yêu cầu tiên quyết:
* **Python:** Phiên bản `>= 3.10`
* **Node.js:** Phiên bản `>= 18.x` (khuyến nghị 20+) và `npm`

---

### Bước 1: Khởi chạy Backend API

1. Mở terminal và di chuyển vào thư mục `backend`:
   ```bash
   cd backend
   ```

2. Tạo và kích hoạt môi trường ảo Python (Virtual Environment):
   * **Trên Windows:**
     ```powershell
     python -m venv venv
     .\venv\Scripts\activate
     ```
   * **Trên Linux / macOS:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. Cài đặt các thư viện phụ thuộc:
   ```bash
   pip install -r requirements.txt
   ```

4. Thiết lập biến môi trường:
   * Sao chép file cấu hình mẫu `.env.example` thành `.env`:
     * **Windows (PowerShell):** `copy .env.example .env`
     * **Linux / macOS:** `cp .env.example .env`
   * Mở file `.env` và điền cấu hình cần thiết (như `SECRET_KEY`, `DATABASE_URL`, `GEMINI_API_KEY` nếu sử dụng tính năng Agent với Gemini).

5. Khởi chạy máy chủ phát triển FastAPI:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
   * API server hoạt động tại: `http://localhost:8000`
   * Tài liệu API tương tác trực quan (Swagger UI): `http://localhost:8000/docs`
   * Kiểm tra tình trạng server: `http://localhost:8000/health`

---

### Bước 2: Khởi chạy Frontend Web

1. Mở một cửa sổ terminal mới và di chuyển vào thư mục `frontend`:
   ```bash
   cd frontend
   ```

2. Cài đặt các gói phụ thuộc:
   ```bash
   npm install
   ```

3. Khởi chạy máy chủ phát triển Vite:
   ```bash
   npm run dev
   ```
   * Giao diện web sẵn sàng tại: `http://localhost:5173`

4. *(Tùy chọn)* Kiểm tra biên dịch bản dựng production:
   ```bash
   npm run build
   ```

---

