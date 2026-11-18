# JobAgent - Core Project Rules & Guidelines

## 1. Project Overview & Architecture
JobAgent là nền tảng AI hỗ trợ người tìm việc quản lý đa phiên bản CV, trích xuất và chuẩn hóa Candidate Profile, tìm kiếm cơ hội việc làm thông minh, phân tích độ phù hợp (Fit Score), phát hiện lỗ hổng kỹ năng (Skill Gap) và tự động may đo bản thảo CV chuẩn ATS.

### Technology Stack
- **Backend**: Python 3.13, FastAPI, SQLAlchemy ORM, SQLite / PostgreSQL.
- **AI Agent System**: LangGraph Multi-Agent Orchestration (Supervisor, job_search, analysis, write_db_agent, clarify, responder), SqliteSaver checkpointer, PersistentLongTermStore.
- **Frontend**: React 19, TypeScript, Vite, CSS Design Tokens (phong cách Modern SaaS Obsidian / Slate).

---

## 2. Non-Negotiable Core Principles (PRD Compliance)
1. **Data Isolation (Cô lập dữ liệu tuyệt đối)**: Mỗi người dùng chỉ được xem và thao tác trên dữ liệu (CV, Profile, Saved Jobs, Sessions) của chính mình dựa trên `user_id`.
2. **Profile Independence (Độc lập dữ liệu)**: `CandidateProfile` hoàn toàn độc lập với bảng file `CV`. Việc tải lên, xử lý hoặc xóa file CV không bao giờ được làm mất hoặc ảnh hưởng tiêu cực đến Profile hiện có của người dùng.
3. **Human-in-the-Loop (HITL) Safety**: Mọi thao tác làm thay đổi dữ liệu người dùng (lưu job, hủy lưu job, cập nhật Profile) qua chatbot **bắt buộc** phải dừng lại để xin xác nhận của người dùng (`interrupt()`) trước khi thực thi vào database.
4. **Anti-AI Slop UI**:
   - Giao diện phải mang phong cách Modern SaaS thanh lịch (tương tự Linear, Raycast, Vercel).
   - Tuyệt đối không dùng gradient tím neon phát sáng, không dùng hiệu ứng nhấp nháy halo, không rải rác icon robot đồ chơi (`<Bot />`) hay icon lấp lánh (`<Sparkles />`) bừa bãi.
   - Không hiển thị thuật ngữ kỹ thuật nội bộ (như "Multi-Tier Engine", "Sliding Window", "RAM", "Token Budget") trên giao diện người dùng.
5. **Chuẩn hóa ngôn ngữ**:
   - Gọi tên trợ lý là **`Chatbot AI`** hoặc **`JobAgent AI`** (không dùng "Copilot").
   - Viết hoa tự nhiên theo chuẩn tiếng Việt (sentence case), không viết hoa chữ cái đầu của từng từ (Title Case) kiểu tiếng Anh.

---

## 3. Verification & Quality Gates
Trước khi báo cáo hoàn tất bất kỳ tính năng nào:
1. **Backend**: Phải chạy kiểm thử với virtual environment:
   `backend\venv\Scripts\python.exe -m pytest backend/tests/ -v`
   Tất cả test cases phải PASS 100%.
2. **Frontend**: Phải kiểm tra build TypeScript & Vite:
   `cd frontend; npm run build`
   Không có lỗi TypeScript hoặc cảnh báo nghiêm trọng.
