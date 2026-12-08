# TÀI LIỆU PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG
## AI Job Search & Career Assistant (JobAgent System)

---

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Dự án** | AI Job Search & Career Assistant (JobAgent) |
| **Phiên bản** | 2.0 (MVP + V2 Optimized Multi-Agent Architecture) |
| **Loại tài liệu** | System Analysis & Architecture Design Document (SADD) |
| **Đối tượng áp dụng** | Software Architects, Backend Developers, AI/Agent Engineers, Frontend Developers, QA/Testers |
| **Ngôn ngữ hệ thống** | Python (FastAPI, LangGraph, LangChain), PostgreSQL / SQLite, React/TypeScript |
| **Mô hình AI** | Multi-Provider LLM (`Gemini`, `OpenAI`, `OpenRouter`, `Anthropic`, `Groq`, `Mistral`, `Mock`), LangGraph Supervisor–Worker Pattern |

---

## MỤC LỤC
1. [TỔNG QUAN HỆ THỐNG (SYSTEM OVERVIEW)](#1-tổng-quan-hệ-thống-system-overview)
   - 1.1 Bối cảnh & Tuyên bố vấn đề (Problem Statement)
   - 1.2 Tầm nhìn & Mục tiêu (Product Vision & Goals)
   - 1.3 Phạm vi hệ thống (System Scope: In-Scope vs Out-of-Scope)
   - 1.4 Chân dung người dùng (User Personas)
2. [PHÂN TÍCH YÊU CẦU HỆ THỐNG (SYSTEM REQUIREMENTS ANALYSIS)](#2-phân-tích-yêu-cầu-hệ-thống-system-requirements-analysis)
   - 2.1 Yêu cầu chức năng nền tảng (Platform Functional Requirements)
   - 2.2 Yêu cầu chức năng phân hệ AI Agent (AI Multi-Agent Requirements - 23 Use Cases)
   - 2.3 Yêu cầu phi chức năng (Non-Functional Requirements - NFR)
3. [THIẾT KẾ KIẾN TRÚC TỔNG THỂ (SYSTEM ARCHITECTURE DESIGN)](#3-thiết-kế-kiến-trúc-tổng-thể-system-architecture-design)
   - 3.1 Mô hình kiến trúc phân tầng (High-Level Architecture)
   - 3.2 Sơ đồ luồng dữ liệu (Data Flow Diagrams - DFD Level 0 & Level 1)
   - 3.3 Ngăn xếp công nghệ (Technology Stack)
4. [THIẾT KẾ CHI TIẾT PHÂN HỆ AI MULTI-AGENT & TỐI ƯU HIỆU NĂNG](#4-thiết-kế-chi-tiết-phân-hệ-ai-multi-agent-ai-multi-agent-engine-design)
   - 4.1 Mô hình điều phối Supervisor–Worker tối ưu hóa độ trễ (Direct Worker-to-Responder)
   - 4.2 Thiết kế cấu trúc trạng thái (`AgentState`, `SearchContext`, `PendingAction`)
   - 4.3 Đặc tả chi tiết các Node & Chuyên tác tử (Agent Nodes Specification)
   - 4.4 Thiết kế cơ chế Human-in-the-Loop (2-Tier HITL Architecture)
   - 4.5 Quản lý Bộ nhớ Đa tầng, Cô lập Khách & Checkpointing (`graph` vs `stateless_graph`)
   - 4.6 Sơ đồ tuần tự tương tác (Sequence Diagrams)
5. [THIẾT KẾ CƠ SỞ DỮ LIỆU (DATABASE DESIGN)](#5-thiết-kế-cơ-sở-dữ-liệu-database-design)
   - 5.1 Sơ đồ quan hệ thực thể (Entity Relationship Diagram - ERD)
   - 5.2 Đặc tả chi tiết các bảng dữ liệu (Data Dictionaries)
   - 5.3 Chuẩn hóa cấu trúc JSON Schema (Candidate Profile Attributes)
   - 5.4 Chiến lược Indexing, Ràng buộc toàn vẹn & Phân vùng dữ liệu
6. [THIẾT KẾ GIAO DIỆN LẬP TRÌNH ỨNG DỤNG (API & CONTRACT DESIGN)](#6-thiết-kế-giao-diện-lập-trình-ứng-dụng-api--contract-design)
   - 6.1 Chuẩn thiết kế RESTful & Quy ước chung
   - 6.2 Phân hệ Core & Analysis APIs (Auth, CVs, Profiles, Jobs, Saved Jobs, Analysis)
   - 6.3 Phân hệ Agent Interactive & Multi-Tier Memory APIs
7. [THIẾT KẾ BẢO MẬT & KIỂM SOÁT RỦI RO (SECURITY & GUARDRAIL DESIGN)](#7-thiết-kế-bảo-mật--kiểm-soát-rủi-ro-security--guardrail-design)
   - 7.1 Bảo mật dữ liệu người dùng & Cô lập Guest Memory
   - 7.2 Cơ chế an toàn ghi dữ liệu (Database Mutation Guard via HITL)
   - 7.3 Guardrails bảo vệ mô hình AI (Out-of-Domain & Anti-Hallucination)
   - 7.4 Khả năng chống chịu lỗi & Phục hồi sự cố (Resilience & Fallback)
8. [THIẾT KẾ TRIỂN KHAI VÀ VẬN HÀNH (DEPLOYMENT & OPERATIONS)](#8-thiết-kế-triển-khai-và-vận-hành-deployment--operations)
   - 8.1 Sơ đồ kiến trúc triển khai (Deployment Architecture)
   - 8.2 Cấu hình môi trường Đa Nhà cung cấp LLM (Multi-Provider `.env`)
   - 8.3 Tổng kết các Tối ưu hóa Kiến trúc & Tính năng V2

---

# 1. TỔNG QUAN HỆ THỐNG (SYSTEM OVERVIEW)

### 1.1 Bối cảnh & Tuyên bố vấn đề (Problem Statement)
Trong kỷ nguyên số, quy trình tìm kiếm việc làm của ứng viên ngành công nghệ và các ngành nghề chuyên môn cao gặp nhiều rào cản lớn:
1. **Quản lý CV phân tán và thiếu tính chuẩn hóa:** Người tìm việc thường duy trì nhiều phiên bản CV khác nhau (cho từng vị trí như Frontend, Backend, Fullstack, AI Engineer) nhưng không có công cụ hợp nhất dữ liệu năng lực cốt lõi.
2. **Tìm kiếm việc làm thủ công, rời rạc & thiếu quản lý tiến trình ứng tuyển:** Việc tra cứu tiêu chí việc làm đòi hỏi ứng viên phải thao tác lặp lại nhiều lần và thiếu công cụ theo dõi trạng thái từng công việc đã nộp (`SAVED`, `APPLIED`, `INTERVIEWING`, `OFFERED`, `REJECTED`).
3. **Thiếu công cụ đánh giá CV–JD, tạo CV chuẩn ATS và luyện phỏng vấn thực tế:** Ứng viên khó biết mức độ khớp với JD, thiếu kinh nghiệm viết CV/Cover Letter chuẩn ATS và thiếu môi trường luyện phỏng vấn giả lập (Mock Interview).
4. **Chi phí Token, Độ trễ và Rủi ro rò rỉ bộ nhớ trong hệ thống Multi-Agent:** Các kiến trúc Agent truyền thống thường gọi LLM điều phối nhiều vòng lặp không cần thiết, nhồi toàn bộ JSON lớn vào prompt và tạo checkpoint rác cho người dùng vãng lai (Guest).

Hệ thống **AI Job Search & Career Assistant (JobAgent)** được kiến trúc để giải quyết triệt để các bài toán trên thông qua nền tảng quản trị hồ sơ chuẩn hóa độc lập kết hợp hệ thống Multi-Agent tối ưu hóa độ trễ, hỗ trợ đa nhà cung cấp LLM, quản lý bộ nhớ đa tầng cô lập quyền riêng tư và cơ chế **Human-in-the-Loop (HITL)** an toàn.

### 1.2 Tầm nhìn & Mục tiêu (Product Vision & Goals)
* **Tầm nhìn:** Trở thành nền tảng nghề nghiệp thông minh, tốc độ phản hồi nhanh và chi phí tối ưu hàng đầu, cung cấp trải nghiệm hội thoại mượt mà, tự động tìm kiếm, phân tích độ phù hợp, tạo tài liệu ứng tuyển và huấn luyện phỏng vấn.
* **Mục tiêu cốt lõi:**
  1. *Quản lý hồ sơ độc lập (Profile Independence):* Cho phép quản lý nhiều CV cá nhân nhưng duy trì một hồ sơ năng lực ứng viên chuẩn hóa duy nhất (`candidate_profiles`), không bị phụ thuộc vòng đời vào file vật lý.
  2. *Hệ thống AI Đa tác tử Tối ưu Hiệu năng (Optimized LangGraph Multi-Agent):* Triển khai kiến trúc Supervisor–Worker kèm Tier-0 Pre-Router và Direct Worker-to-Responder routing giúp giảm 50% số lần gọi LLM và giảm ~72% lượng token tiêu thụ.
  3. *Quản trị Bộ nhớ Đa tầng & Cô lập Khách (Multi-Tier Memory & Guest Isolation):* Phân tách rõ ràng giữa đồ thị có trạng thái (`graph`) và đồ thị phi trạng thái (`stateless_graph`), đảm bảo Guest không tốn bộ nhớ SQLite và không truy cập/ghi đè Long-Term Memory.
  4. *An toàn dữ liệu tuyệt đối (Zero Unintended Profile Overwrites):* Mọi thao tác ghi đè hồ sơ năng lực ứng viên từ CV đều phải qua cơ chế duyệt chủ động (Human-in-the-Loop).

### 1.3 Phạm vi hệ thống (System Scope)

```mermaid
graph TD
    subgraph IN_SCOPE ["Trong phạm vi Hệ thống (MVP + V2 AI)"]
        A1[Quản lý Đa CV & Độc lập Profile]
        A2[Tìm kiếm Việc làm Đa tiêu chí, Slash Commands & Gợi ý theo Profile]
        A3[Quản lý Việc làm Đã lưu & Tiến trình Ứng tuyển Kanban]
        A4[LangGraph Multi-Agent Tối ưu: 23 Use Cases AG-01..AG-23]
        A5[Phân tích Match Score, Skill Gap & So sánh Nhiều Job]
        A6[Tạo CV chuẩn ATS, Cover Letter & Cold Outreach]
        A7[Luyện Phỏng vấn Giả lập AI Mock Interview & Tư vấn Lương]
        A8[Multi-Tier Memory, Guest Stateless Isolation & Multi-Provider LLM]
    end

    subgraph OUT_OF_SCOPE ["Ngoài phạm vi Hệ thống (Non-Goals)"]
        B1[Tự động Nộp đơn hàng loạt không kiểm duyệt - Auto-Apply Spam Bot]
        B2[Tự động gửi Email/Tin nhắn trực tiếp tới Recruiter không qua người dùng]
        B3[Lưu lịch sử hoặc bộ nhớ dài hạn cho người dùng chưa đăng nhập]
    end
```

### 1.4 Chân dung người dùng (User Personas)
* **Persona 1: Junior/Fresher Developer:** Cần tìm kiếm các công việc phù hợp với kỹ năng hiện có, muốn hiểu rõ bản thân đang thiếu kỹ năng gì (Skill Gap) kèm lộ trình học 30/60/90 ngày và luyện phỏng vấn thử (Mock Interview) trước khi đi phỏng vấn thật.
* **Persona 2: Mid-level Engineer chuyển hướng nghề nghiệp:** Có nhiều CV cho các định hướng khác nhau, muốn trích xuất dữ liệu tổng hợp vào một Profile chuẩn hóa, tạo CV chuẩn ATS / Cover Letter riêng cho từng JD và tham khảo phân vị lương thị trường để đàm phán lương.

---

# 2. PHÂN TÍCH YÊU CẦU HỆ THỐNG (SYSTEM REQUIREMENTS ANALYSIS)

### 2.1 Yêu cầu chức năng nền tảng (Platform Functional Requirements)
* **FR-PL-01 (Authentication & Authorization):** Đăng ký, đăng nhập tài khoản bằng Email/Password, cấp phát JWT Bearer Token, mã hóa mật khẩu an toàn bằng thuật toán Bcrypt.
* **FR-PL-02 (Multi-CV Storage):** Cho phép upload nhiều file CV (.pdf, .docx), lưu trữ file tại local/object storage, lưu metadata tại cơ sở dữ liệu.
* **FR-PL-03 (Candidate Profile CRUD):** Mỗi user sở hữu duy nhất 1 hồ sơ năng lực dạng JSON cấu trúc. Hỗ trợ xem, chỉnh sửa độc lập mà không làm thay đổi các file CV đã tải lên.
* **FR-PL-04 (CV-to-Profile Sync):** Cho phép người dùng tùy chọn trích xuất nội dung từ một file CV cụ thể để ghi đè hoặc bổ sung vào Profile cá nhân.
* **FR-PL-05 (Job Catalog & Search):** Lưu trữ và truy vấn danh mục việc làm theo vị trí, địa điểm, hình thức làm việc (remote/onsite/hybrid), dải lương, yêu cầu kinh nghiệm và danh sách kỹ năng.
* **FR-PL-06 (Saved Jobs & Application Pipeline):** Cho phép đánh dấu quan tâm (save), bỏ quan tâm (unsave) và cập nhật trạng thái ứng tuyển (`SAVED`, `APPLIED`, `INTERVIEWING`, `OFFERED`, `REJECTED`) với ràng buộc toàn vẹn `UNIQUE(user_id, job_id)`.

### 2.2 Yêu cầu chức năng phân hệ AI Agent (AI Multi-Agent Requirements — 23 Use Cases)
Phân hệ Agent đáp ứng toàn diện **23 Use Cases (`AG-01` đến `AG-23`)**, đồng bộ tuyệt đối với [agent-use-cases.md](file:///d:/JobAgent/docs/agent-use-cases.md):

| Mã UC | Tên Use Case | Tác tử chịu trách nhiệm | Mô tả chi tiết hành vi |
| :--- | :--- | :--- | :--- |
| **AG-01** | Tìm kiếm việc làm qua hội thoại | `job_search_agent` | Trích xuất tiêu chí từ câu hỏi tự nhiên, lọc DB, hỗ trợ tinh chỉnh đa lượt và nới lỏng tiêu chí khi kết quả rỗng. |
| **AG-02** | Tìm kiếm việc làm theo Profile | `job_search_agent` | Đọc `target_roles`, `skills`, `location` từ `CandidateProfile` để tự động gợi ý việc làm phù hợp. |
| **AG-03** | Xem chi tiết việc làm trong chat | `job_search_agent` | Giải quyết tham chiếu thứ tự ("job số 2") qua `search_ctx.result_job_ids` và hiển thị toàn bộ JD. |
| **AG-04** | Quản lý việc làm đã lưu qua chat | `job_search_agent` | Xem danh sách đã lưu, lưu mới (`save_job`) hoặc bỏ lưu (`unsave_job`) ngay trong hội thoại. |
| **AG-05** | Phân tích CV & Cập nhật Profile (HITL) | `cv_analyzer_agent` | Bóc tách file PDF/DOCX và gọi `interrupt()` yêu cầu người dùng xác nhận trước khi ghi đè Profile. |
| **AG-06** | Xem & Chỉnh sửa Profile qua chat | `cv_analyzer_agent` | Đọc thông tin Profile hiện tại hoặc cập nhật trực tiếp các mục (kỹ năng, mục tiêu, tóm tắt). |
| **AG-07** | Đánh giá độ phù hợp CV ↔ Job | `career_advisor_agent` | Chấm điểm Match Score (0–100%), phân tích điểm mạnh (`strengths`) và điểm thiếu hụt (`gaps`). |
| **AG-08** | Phân tích khoảng cách kỹ năng | `career_advisor_agent` | Chỉ ra kỹ năng còn thiếu theo mức độ ưu tiên và lập lộ trình học tập 30/60/90 ngày. |
| **AG-09** | So sánh nhiều việc làm | `career_advisor_agent` | So sánh 2–3 công việc theo bảng tiêu chí (Lương, Tech stack, Địa điểm, Match Score) và khuyến nghị. |
| **AG-10** | Tư vấn định hướng nghề nghiệp | `career_advisor_agent` | Giải đáp thắc mắc thị trường, định hướng lộ trình phát triển và cách viết CV/phỏng vấn. |
| **AG-11** | Hỏi lại khi thông tin mơ hồ | `clarify_agent` | Dừng đồ thị bằng `interrupt()` để hỏi bổ sung thông tin khi yêu cầu thiếu tham số cốt lõi. |
| **AG-12** | Từ chối yêu cầu ngoài phạm vi | `supervisor` + `responder` | Nhận diện và từ chối lịch sự các yêu cầu ngoài lĩnh vực tuyển dụng/nghề nghiệp (Guardrails). |
| **AG-13** | Tạo bản nháp CV chuẩn ATS | `cv_analyzer_agent` | Sinh bản nháp CV định dạng Markdown chuẩn ATS được tối ưu hóa từ khóa theo một JD mục tiêu. |
| **AG-14** | Lệnh nhanh (Quick Slash Commands) | `supervisor` (Tier-0) | Nhận diện `/search`, `/match`, `/gap`, `/saved`, `/profile`, `/interview`, `/salary` không tốn LLM routing. |
| **AG-15** | Phối hợp đa tác vụ tuần tự | `supervisor` + Workers | Tự động thực thi chuỗi tác vụ đa bước (ví dụ: Tìm việc $\rightarrow$ Đánh giá Match Score job đầu tiên). |
| **AG-16** | Giải quyết tham chiếu ngữ cảnh đa lượt | Toàn bộ Agents | Duy trì `search_ctx` để hiểu chính xác các đại từ chỉ định ("job đầu tiên", "công việc vừa xem"). |
| **AG-17** | Nén & Tóm tắt lịch sử hội thoại | `supervisor` + `responder` | Tự động tóm tắt vào `conversation_summary` khi hội thoại vượt quá 12 tin nhắn để tiết kiệm token. |
| **AG-18** | Ghi nhớ sở thích dài hạn & Cô lập Khách | `supervisor` + `long_term_store` | Ghi nhớ sở thích xuyên phiên cho User đã đăng nhập; cô lập hoàn toàn bộ nhớ đối với Guest (`user_id=None`) và truy vấn không `thread_id`. |
| **AG-19** | Quản lý trạng thái ứng tuyển (Kanban) | `job_search_agent` | Cập nhật trạng thái `SAVED` $\rightarrow$ `APPLIED` $\rightarrow$ `INTERVIEWING` $\rightarrow$ `OFFERED` / `REJECTED` kèm ghi chú. |
| **AG-20** | Phỏng vấn thử tương tác (Mock Interview) | `career_advisor_agent` | Đóng vai Tech Lead hỏi 3–5 câu hỏi sát JD và kỹ năng yếu, chấm điểm và góp ý theo phương pháp STAR. |
| **AG-21** | Tạo Cover Letter & Tin nhắn Recruiter | `cv_analyzer_agent` | Soạn thảo Cover Letter (180–250 từ) và Cold Outreach message (< 100 từ) cá nhân hóa theo JD. |
| **AG-22** | Tự động quét & Cảnh báo việc làm mới | Background Worker | Tính điểm khớp sơ bộ cho Job mới và tạo thông báo `JOB_ALERT` khi độ khớp $\ge 75\%$. |
| **AG-23** | Phân tích lương & Tư vấn đàm phán | `career_advisor_agent` | Thống kê phân vị lương (Min/Median/Max) từ DB và gợi ý mức lương đề xuất kèm kịch bản đàm phán. |

### 2.3 Yêu cầu phi chức năng (Non-Functional Requirements)
1. **Tính nhất quán dữ liệu (Data Integrity):** Không để xảy ra tình trạng "orphan write" (thao tác ghi dữ liệu ngầm khi chưa có người dùng xác nhận).
2. **Khả năng chịu lỗi và tính bền vững trạng thái (Fault Tolerance & State Persistence):** Mọi phiên trò chuyện và trạng thái gián đoạn (interrupt) phải được lưu trữ bền vững trong cơ sở dữ liệu (`SqliteSaver` / database checkpoint). Khi server khởi động lại, phiên hội thoại vẫn tiếp tục từ điểm dừng.
3. **Độ trễ phản hồi (Response Latency):** Thời gian phản hồi cho các truy vấn tra cứu trực tiếp hoặc passthrough đạt dưới 2.5s. Hỗ trợ stream phản hồi token tới giao diện người dùng.
4. **Bảo mật và cô lập tài nguyên (Multi-Tenancy Isolation):** Ngăn chặn tuyệt đối việc người dùng này truy cập hoặc can thiệp vào Profile, CV hay Saved Jobs của người dùng khác.

---

# 3. THIẾT KẾ KIẾN TRÚC TỔNG THỂ (SYSTEM ARCHITECTURE DESIGN)

### 3.1 Mô hình kiến trúc phân tầng (High-Level Architecture)

```mermaid
flowchart TB
    subgraph PRESENTATION_LAYER ["Tầng Giao Diện (Presentation Tier)"]
        UI_WEB["Web Client (React / Next.js)"]
        UI_DASHBOARD["Candidate Dashboard"]
        UI_CHAT["Interactive Agent Chat Panel"]
        UI_CONFIRM["HITL Action Confirmation Modal"]
    end

    subgraph GATEWAY_API_LAYER ["Tầng Dịch Vụ Ứng Dụng (Application API Tier)"]
        API_GATEWAY["FastAPI Application Server"]
        AUTH_ROUTER["/api/v1/auth Router"]
        CV_ROUTER["/api/v1/cvs Router"]
        PROFILE_ROUTER["/api/v1/profiles Router"]
        JOB_ROUTER["/api/v1/jobs Router"]
        AGENT_ROUTER["/api/v1/agent Router (LangGraph Engine)"]
    end

    subgraph AGENT_INTELLIGENCE_LAYER ["Tầng Trí Tuệ Tác Tử (AI Multi-Agent Tier)"]
        LANGGRAPH_GRAPH["LangGraph Orchestrator"]
        SUPERVISOR_NODE["Supervisor Router Node"]
        SEARCH_WORKER["Job Search Agent (ReAct)"]
        ANALYSIS_WORKER["Analysis Agent (Evaluation & Gap)"]
        WRITE_WORKER["Write Agent (HITL Staging & Execution)"]
        CLARIFY_WORKER["Clarify Agent (Conversational Interrupt)"]
        RESPONDER_NODE["Responder Node (Synthesis & Guardrails)"]
        CHECKPOINTER["SqliteSaver (Thread Checkpoints)"]
    end

    subgraph DATA_PERSISTENCE_LAYER ["Tầng Dữ Liệu & Lưu Trữ (Data Persistence Tier)"]
        DB_RELATIONAL[("PostgreSQL / SQLite Database\n(Users, Profiles, Jobs, Saved, Notifications)")]
        FILE_STORAGE[("File Storage Service\n(PDF, DOCX CV Resumes)")]
        CHECKPOINT_DB[("Checkpointer DB\n(chat_history.sqlite)")]
    end

    subgraph EXTERNAL_SERVICES ["Dịch Vụ Ngoại Vi (External Integrations)"]
        GEMINI_LLM["Google Gemini API (Flash Model)"]
        JOB_CRAWLER["External Job Aggregator Service"]
    end

    UI_WEB --> API_GATEWAY
    API_GATEWAY --> AUTH_ROUTER & CV_ROUTER & PROFILE_ROUTER & JOB_ROUTER & AGENT_ROUTER

    AGENT_ROUTER --> LANGGRAPH_GRAPH
    LANGGRAPH_GRAPH --> SUPERVISOR_NODE
    SUPERVISOR_NODE --> SEARCH_WORKER & ANALYSIS_WORKER & WRITE_WORKER & CLARIFY_WORKER & RESPONDER_NODE

    SEARCH_WORKER & WRITE_WORKER & ANALYSIS_WORKER --> DB_RELATIONAL
    CV_ROUTER --> FILE_STORAGE
    LANGGRAPH_GRAPH --> CHECKPOINTER
    CHECKPOINTER --> CHECKPOINT_DB

    SUPERVISOR_NODE & SEARCH_WORKER & ANALYSIS_WORKER & WRITE_WORKER & RESPONDER_NODE --> GEMINI_LLM
```

### 3.2 Sơ đồ luồng dữ liệu (Data Flow Diagrams)

#### Sơ đồ DFD Mức 0 (Context Diagram)
```mermaid
flowchart LR
    USER((Người tìm việc\nCandidate))
    SYSTEM[Hệ Thống AI Job Search & Career Assistant]
    JOB_SRC[(Nguồn Dữ Liệu Việc Làm)]

    USER -- "Đăng ký, Đăng nhập, Upload CV" --> SYSTEM
    USER -- "Yêu cầu tìm kiếm, Đánh giá, Thao tác Profile" --> SYSTEM
    USER -- "Phê duyệt hành động ghi (HITL Resume)" --> SYSTEM
    SYSTEM -- "Kết quả tìm kiếm, Báo cáo Fit, Hỏi xác nhận" --> USER
    JOB_SRC -- "Dữ liệu JD, Doanh nghiệp" --> SYSTEM
```

#### Sơ đồ DFD Mức 1 (Decomposition Diagram)
```mermaid
flowchart TD
    U((Người dùng))
    P1[1.0 Quản trị Xác thực & Tài khoản]
    P2[2.0 Quản lý CV & Chuẩn hóa Hồ sơ]
    P3[3.0 Tra cứu & Quản lý Danh mục Việc làm]
    P4[4.0 Điều phối AI Tác tử LangGraph]
    P5[5.0 Kiểm soát Phê duyệt HITL]

    D1[("Users Store")]
    D2[("Candidate Profiles Store")]
    D3[("CV Files & Metadata")]
    D4[("Jobs & Saved Jobs Store")]
    D5[("Thread Checkpoint Store")]

    U -->|Credentials| P1
    P1 -->|Account Data| D1

    U -->|Upload CV File| P2
    P2 -->|Save File| D3
    P2 -->|Sync/Edit Profile| D2

    U -->|Natural Language Query| P4
    P4 <-->|Query State / Criteria| D2
    P4 <-->|Search & Filter| D4
    P4 -->|Pause on Mutation / Need Info| P5
    P5 -->|Interactive Confirm Prompt| U
    U -->|Confirmation / Resume Signal| P5
    P5 -->|Execute Commit Tool| D2
    P5 -->|Execute Commit Tool| D4
    P4 <-->|Persist State| D5
    P4 -->|Synthesized Answer| U
```

### 3.3 Ngăn xếp công nghệ (Technology Stack)

| Thành phần | Công nghệ lựa chọn | Lý do kiến trúc & Ưu điểm |
| :--- | :--- | :--- |
| **Ngôn ngữ Backend** | Python 3.11+ | Hệ sinh thái AI/NLP và LangChain mạnh mẽ nhất. |
| **API Framework** | FastAPI | Tốc độ cao, asynchronous native, tự động sinh chuẩn OpenAPI và Pydantic V2 validation. |
| **Agent Orchestration** | LangGraph 0.2+ | Hỗ trợ đồ thị chu trình (Cyclic StateGraph), native `interrupt()` cho HITL, biên dịch kép (`graph` có checkpointer & `stateless_graph` phi trạng thái). |
| **Multi-Provider LLM** | Google Gemini, OpenAI, OpenRouter, Anthropic Claude, Groq, Mistral AI, Mock | Tầng trừu tượng hóa `get_llm_model()` cấu hình qua `.env`, hỗ trợ native Tool Calling & Structured Output. |
| **Cơ sở dữ liệu chính** | PostgreSQL (Production) / SQLite (Dev) | Hỗ trợ JSON/JSONB indexing, ACID compliance, toàn vẹn dữ liệu quan hệ. |
| **Short-Term Checkpointing** | `SqliteSaver` (`checkpoints.sqlite`) | Lưu trữ trạng thái hội thoại theo `thread_id` (chỉ kích hoạt khi client truyền `thread_id`). |
| **Long-Term Memory Store** | `SQLiteLangGraphStore` (`long_term_memory_store`) | Lưu trữ sở thích nghề nghiệp xuyên phiên theo namespace `("user_memory", str(user_id))`. |
| **ORM / Data Access** | SQLAlchemy 2.0 + Alembic | Type-safe queries, migration tự động, bảo vệ SQL Injection. |

---

# 4. THIẾT KẾ CHI TIẾT PHÂN HỆ AI MULTI-AGENT (AI MULTI-AGENT ENGINE DESIGN)

### 4.1 Mô hình điều phối Supervisor–Worker tối ưu hóa độ trễ (Direct Worker-to-Responder)
Hệ thống sử dụng mô hình **Supervisor–Worker kết hợp Tier-0 Pre-Router và Direct Worker-to-Responder Routing**:

```mermaid
stateDiagram-v2
    [*] --> supervisor: START
    
    supervisor --> job_search: Route = "job_search"
    supervisor --> cv_analyzer: Route = "cv_analyzer"
    supervisor --> career_advisor: Route = "career_advisor"
    supervisor --> clarify: Route = "clarify"
    supervisor --> responder: Route = "FINISH"
    
    job_search --> responder: Single-intent (Direct Fast Exit)
    cv_analyzer --> responder: Single-intent (Direct Fast Exit)
    career_advisor --> responder: Single-intent (Direct Fast Exit)
    
    job_search --> supervisor: Multi-intent (hops < max_hops)
    cv_analyzer --> supervisor: Multi-intent (hops < max_hops)
    career_advisor --> supervisor: Multi-intent (hops < max_hops)
    clarify --> supervisor: Resumed via Command(goto="supervisor")
    
    responder --> [*]: END
```

* **Tier-0 Fast Pre-Router (`supervisor.py`):** Nhận diện tức thì (< 1ms, **0 LLM call**) các lệnh Slash Command (`/search`, `/match`, `/gap`, `/saved`, `/profile`, `/interview`, `/salary`) và các mẫu câu đơn ý định rõ ràng để điều hướng thẳng tới Worker.
* **Direct Worker-to-Responder Edge:** Đối với 90% truy vấn đơn ý định (`is_multi_intent == False`), sau khi Worker hoàn thành Tool Calling và sinh câu trả lời, đồ thị chuyển thẳng tới `responder` (`Command(goto="responder")`) thay vì quay lại `supervisor`, giúp **cắt bỏ hoàn toàn lệnh gọi LLM thứ 4** (tiết kiệm ~800ms–1.2s độ trễ và ~1,000 tokens mỗi lượt).
* **Multi-Intent Chaining (`AG-15`):** Chỉ khi câu hỏi chứa liên từ đa tác vụ (ví dụ: *"Tìm việc Python rồi chấm điểm Match cho job đầu tiên"*), Worker mới quay về `supervisor` để điều phối sang Worker tiếp theo.

### 4.2 Thiết kế cấu trúc trạng thái (`AgentState` Specification)

Trạng thái toàn cục `AgentState` kế thừa từ `MessagesState` của LangGraph:

```python
class SearchContext(TypedDict, total=False):
    """Lưu trữ tiêu chí tìm kiếm và kết quả của lượt tìm kiếm gần nhất."""
    criteria: dict[str, Any]        # Bộ lọc đang kích hoạt (title, location, min_salary...)
    result_job_ids: list[str]       # Danh sách UUID công việc hiển thị gần nhất theo thứ tự 1-indexed
    source: Literal["user", "cv"]   # Nguồn tiêu chí (từ người dùng nhập hay từ CV Profile)


class PendingAction(TypedDict):
    """Lưu trữ thao tác ghi dữ liệu đang tạm hoãn chờ người dùng phê duyệt."""
    tool_name: str                  # Tên tool chuẩn bị chạy (update_user_profile_by_id)
    description: str                # Mô tả dễ hiểu cho người dùng về nội dung sẽ thay đổi
    args: dict[str, Any]            # Tham số chi tiết truyền vào tool


class AgentState(MessagesState):
    """Cấu trúc dữ liệu trạng thái xuyên suốt phiên làm việc của đồ thị."""
    user_query: Optional[str]
    user_id: Optional[str]              # None nếu là Guest chưa đăng nhập
    final_answer: Optional[str]
    search_ctx: Optional[SearchContext]
    hops: int
    is_multi_intent: Optional[bool]     # True nếu câu hỏi yêu cầu phối hợp nhiều Worker
    error: Optional[str]
    missing_fields: Optional[List[str]]
    next: Optional[str]
    pending_action: Optional[PendingAction]
    hitl_confirmed: Optional[bool]
    # Structured Cards trả về cho Frontend UI
    job_cards: Optional[List[dict]]
    analysis_cards: Optional[List[dict]]
    profile_card: Optional[dict]
    # Multi-Tier Memory & Turn-Level Cache
    conversation_summary: Optional[str]
    user_memory: Optional[dict]         # Cache LTM trong 1 lượt để không query DB lặp lại 3 lần
    persist_memory: Optional[bool]      # True khi có cả user_id VÀ thread_id
```

### 4.3 Đặc tả chi tiết các Node & Chuyên tác tử

#### A. Supervisor Agent (`supervisor.py`)
* **Chức năng:** Quản lý bộ nhớ đầu lượt (Turn-Level LTM Cache), thực thi Tier-0 Fast Pre-Router hoặc gọi LLM `with_structured_output(Route)` khi câu hỏi phức tạp.
* **Định dạng đầu ra có cấu trúc (Pydantic Schema):**
  ```python
  class Route(BaseModel):
      next: Literal["job_search", "cv_analyzer", "career_advisor", "clarify", "FINISH"]
      missing_fields: list[str] = []
      reason: str
      analysis_mode: Literal["match", "gap", "both"] = "both"
      job_ref: Optional[str] = None
      is_multi_intent: bool = False
  ```

#### B. Job Search Agent (`job_search_agent.py`)
* **Chức năng:** Khám phá việc làm (`AG-01`, `AG-02`), xem chi tiết JD (`AG-03`), quản lý việc làm đã lưu (`AG-04`) và cập nhật trạng thái ứng tuyển Kanban (`AG-19`).
* **Open Taxonomy Query Normalization & Single-SQL Execution:**
  - Nhận diện các từ khóa kỹ năng và chức danh trong truy vấn của người dùng, chuyển đổi tức thì thành mảng `canonical_skills` / `role_id` qua **In-memory Open Taxonomy Cache** (ví dụ: `k8s` -> `kubernetes`, `reactjs` -> `react`, `backend dev` -> `role_be_dev`).
  - Thực thi đúng **1 câu truy vấn SQL duy nhất** lọc theo mảng JSONB (`required_skills`), loại bỏ toàn bộ các truy vấn quét chuỗi `ILIKE` chậm chạp nhiều lần.
* **Tối ưu hóa Compact Tool Projection:** Công cụ `search_jobs_in_db` giới hạn mặc định `page_size=5` cho Agent và rút gọn trường `description` xuống `description_snippet` (180 ký tự) trong `ToolMessage` gửi cho LLM, giúp giảm ~75% lượng input token ở bước tổng hợp trong khi `job_cards` trả về UI vẫn giữ đủ thông tin.

#### C. CV Analyzer Agent (`cv_analyzer_agent.py`)
* **Chức năng:** Phân tích file CV & cập nhật Profile có xác nhận HITL (`AG-05`), xem/chỉnh sửa Profile (`AG-06`), tạo bản nháp CV chuẩn ATS (`AG-13`) và tạo Cover Letter / Cold Outreach (`AG-21`).
* **Trích xuất & Chuẩn hóa Thuần Open AI/IT Taxonomy & Modern Roles:** Bóc tách danh mục kỹ năng và vị trí công việc từ file PDF/DOCX, tự động map qua từ điển **Open Taxonomy** (Lightcast Open Skills + Modern AI/IT Roles, gồm `name`, `canonical_name`, `taxonomy_id`, `category_id`, `is_hot_tech`, `category`, `level`; và `role_id` cho `target_roles`). Nếu gặp kỹ năng/công nghệ mới tinh ngoài In-memory Cache (ví dụ DeepSeek-V3, LangGraph 0.3), hệ thống tự động kích hoạt cơ chế AI Dynamic Extraction (on-the-fly) lưu vào DB với `source = 'AI_EXTRACTED'` và nạp vào Cache để các lần sau tra cứu tức thì $O(1)$.
* **Cơ chế HITL:** Khi trích xuất CV sang Profile, tạo `PendingAction` và gọi `interrupt(pending_action)` để chờ người dùng xác nhận trước khi ghi vào bảng `candidate_profiles`.

#### D. Career Advisor Agent (`career_advisor_agent.py`)
* **Chức năng:** Đánh giá Match Score (`AG-07`), phân tích Skill Gap (`AG-08`), so sánh nhiều việc làm (`AG-09`), tư vấn lộ trình nghề nghiệp (`AG-10`), luyện phỏng vấn thử AI Mock Interview (`AG-20`) và phân tích lương / tư vấn đàm phán (`AG-23`).
* **Hierarchical Taxonomy Matching:** Tích hợp bộ đối sánh kỹ năng phân cấp dựa trên mã nhóm `category_id` của Open Taxonomy. Nếu JD yêu cầu nhóm kỹ năng cha (như "Database Management Systems" hoặc "Vector Databases"), ứng viên có "PostgreSQL" hay "Qdrant/Milvus" vẫn được tính là đáp ứng với trọng số cao (`0.95`), đồng thời ưu tiên gợi ý các công nghệ có cờ `is_hot_tech = true` khi lập lộ trình bổ sung kỹ năng.
* **Tối ưu hóa Structured Tool Fast-Exit:** Khi gọi các công cụ phân tích đã tích hợp sẵn bộ chấm điểm (`evaluate_cv_job_match`, `analyze_skill_gap`, `compare_jobs`), Agent trích xuất trực tiếp `analysis_cards` và định dạng câu trả lời Markdown mà không tốn thêm 1 lượt gọi LLM thứ hai trong ReAct loop.

#### E. Clarify Agent (`clarify_agent.py`) & Responder Node (`responder.py`)
* **Clarify Agent (`AG-11`):** Sử dụng `interrupt({"message": question_text, "missing_fields": missing_fields})` để dừng lại hỏi bổ sung thông tin khi yêu cầu quá mơ hồ.
* **Direct Worker-to-Responder Fast Edge:** Worker nodes (`job_search`, `write_db_agent`, `analysis`) sau khi hoàn tất tác vụ đơn nhiệm (`is_multi_intent=False`) sẽ điều hướng thẳng tới `responder` thông qua `Command(goto="responder", update={"next": "FINISH", ...})`, triệt tiêu hoàn toàn vòng lặp trung gian quay lại Supervisor lần 2.
* **Responder Node:**
  - *Single-Worker Passthrough:* Lấy trực tiếp câu trả lời của Worker mà không gọi lại LLM.
  - *Lazy Post-Response Summarization (`AG-17`):* Chỉ tóm tắt hội thoại khi vượt ngưỡng 12 tin nhắn ở cuối lượt trả lời (sau khi đã có `final_answer`), không làm chặn đường đi của câu hỏi tìm việc.

### 4.4 Thiết kế cơ chế Human-in-the-Loop (2-Tier HITL Architecture)

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng (Client)
    participant UI as Giao diện Frontend
    participant Graph as LangGraph Orchestrator
    participant Node as CV Analyzer / Clarify Node
    participant DB as Checkpointer & Business DB

    Note over User,DB: TẦNG 1: PROGRAMMATIC HITL (Xác nhận trước khi ghi đè Candidate Profile)
    User->>UI: "Phân tích file CV số 1 và cập nhật vào Profile giúp tôi"
    UI->>Graph: invoke(query, thread_id)
    Graph->>Node: cv_analyzer_agent trích xuất CV & tạo PendingAction
    Node->>Graph: interrupt(PendingAction: update_user_profile_by_id)
    Graph->>DB: Lưu Checkpoint (Frozen State)
    Graph-->>UI: Trả về status="interrupted" + pending_action
    UI-->>User: Hiển thị thẻ xác nhận cập nhật Profile
    
    alt Người dùng bấm "XÁC NHẬN"
        User->>UI: Bấm Đồng ý
        UI->>Graph: invoke(Command(resume="yes"), thread_id)
        Graph->>Node: Resume & thực thi update_user_profile_by_id()
        Node->>DB: Ghi vào bảng candidate_profiles
        Graph-->>UI: Trả về thông báo cập nhật thành công + profile_card
    else Người dùng bấm "HỦY BỎ"
        User->>UI: Bấm Từ chối
        UI->>Graph: invoke(Command(resume="no"), thread_id)
        Graph->>Node: Hủy thao tác ghi đè
        Graph-->>UI: "Đã hủy thao tác cập nhật hồ sơ."
    end
```

### 4.5 Quản lý Bộ nhớ Đa tầng, Cô lập Khách & Checkpointing (`graph` vs `stateless_graph`)

Hệ thống biên dịch đồng thời 2 thực thể đồ thị từ cùng một `StateGraph`:
1. **`graph = builder.compile(checkpointer=memory, store=long_term_store)`**: Dùng khi client truyền `thread_id` hợp lệ.
2. **`stateless_graph = builder.compile(store=long_term_store)`**: Dùng khi client **không** truyền `thread_id` (`thread_id=None`), tuyệt đối không tự sinh `thread_id` giả và không ghi bản ghi nào vào `checkpoints.sqlite`.

| Trạng thái người dùng | Giá trị `user_id` | Giá trị `thread_id` | Đồ thị thực thi | Short-Term Memory (`SqliteSaver`) | Long-Term Memory (`long_term_store`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Guest (Chưa đăng nhập)** | `None` | `None` (hoặc bất kỳ) | `stateless_graph` | **TẮT** (Không lưu lịch sử) | **TẮT** (Cô lập hoàn toàn, không đọc/ghi) |
| **2. Đã đăng nhập — Truy vấn lẻ** | `current_user.id` | `None` | `stateless_graph` | **TẮT** (Tiết kiệm bộ nhớ SQLite) | **CHỈ ĐỌC (Read-Only)** để cá nhân hóa kết quả |
| **3. Đã đăng nhập — Trong phiên chat** | `current_user.id` | `<uuid>` | `graph` | **BẬT** (Lưu lịch sử & tóm tắt) | **ĐỌC & GHI (Read + Write)** sở thích nghề nghiệp |

---

# 5. THIẾT KẾ CƠ SỞ DỮ LIỆU (DATABASE DESIGN)

### 5.1 Sơ đồ quan hệ thực thể (Entity Relationship Diagram - ERD)

```mermaid
erDiagram
    USERS ||--o{ CVS : "owns (1..N)"
    USERS ||--|| CANDIDATE_PROFILES : "maintains (1..1)"
    USERS ||--o{ SAVED_JOBS : "bookmarks (1..N)"
    USERS ||--o{ NOTIFICATIONS : "receives (1..N)"
    JOBS ||--o{ SAVED_JOBS : "is_bookmarked (1..N)"

    USERS {
        uuid id PK "DEFAULT gen_random_uuid()"
        varchar email UK "NOT NULL, Unique login"
        varchar password_hash "NOT NULL, Bcrypt"
        varchar full_name "Full name"
        boolean is_active "DEFAULT true"
        timestamptz created_at "DEFAULT now()"
        timestamptz updated_at "DEFAULT now()"
    }

    CVS {
        uuid id PK "DEFAULT gen_random_uuid()"
        uuid user_id FK "NOT NULL -> users(id) ON DELETE CASCADE"
        varchar file_name "Original file name"
        varchar file_path "Physical file location"
        varchar file_type "pdf / docx"
        integer file_size "Bytes"
        varchar status "UPLOADED / PROCESSING / COMPLETED / FAILED"
        timestamptz created_at "DEFAULT now()"
        timestamptz updated_at "DEFAULT now()"
    }

    CANDIDATE_PROFILES {
        uuid id PK "DEFAULT gen_random_uuid()"
        uuid user_id FK,UK "NOT NULL -> users(id) ON DELETE CASCADE"
        text summary "Executive biography"
        jsonb target_roles "Target job titles array"
        jsonb educations "Array of degrees & schools"
        jsonb skills "Array of technical & soft skills"
        jsonb experiences "Array of work experiences"
        jsonb projects "Array of side/commercial projects"
        jsonb certifications "Array of certificates"
        jsonb languages "Array of spoken languages"
        timestamptz created_at "DEFAULT now()"
        timestamptz updated_at "DEFAULT now()"
    }

    JOBS {
        uuid id PK "DEFAULT gen_random_uuid()"
        varchar title "Job position title"
        varchar company "Hiring company name"
        varchar location "City / Province"
        varchar job_type "FULL_TIME / PART_TIME / INTERNSHIP"
        varchar workplace_type "REMOTE / ONSITE / HYBRID"
        varchar experience_level "INTERN / FRESHER / JUNIOR / MID / SENIOR"
        integer salary_min "Minimum monthly salary (indexed, nullable)"
        integer salary_max "Maximum monthly salary (indexed, nullable)"
        varchar salary_currency "VND / USD (DEFAULT 'VND')"
        jsonb required_skills "Mandatory skills array"
        jsonb preferred_skills "Optional skills array"
        text description "Full Job Description"
        varchar source_url "Original posting link"
        boolean is_active "DEFAULT true"
        timestamptz posted_at "Date posted"
        timestamptz created_at "DEFAULT now()"
    }

    SAVED_JOBS {
        uuid id PK "DEFAULT gen_random_uuid()"
        uuid user_id FK "NOT NULL -> users(id) ON DELETE CASCADE"
        uuid job_id FK "NOT NULL -> jobs(id) ON DELETE CASCADE"
        text note "Personal note"
        timestamptz created_at "DEFAULT now()"
    }

    NOTIFICATIONS {
        uuid id PK "DEFAULT gen_random_uuid()"
        uuid user_id FK "NOT NULL -> users(id) ON DELETE CASCADE"
        varchar title "Notification title"
        text content "Full message content"
        varchar type "SYSTEM / JOB_ALERT / CV_PARSED / MATCH_READY"
        boolean is_read "DEFAULT false"
        varchar link "Navigation target link"
        jsonb metadata "Contextual payload"
        timestamptz created_at "DEFAULT now()"
        timestamptz read_at "Read timestamp"
    }
```

### 5.2 Đặc tả chi tiết các bảng dữ liệu

#### A. Bảng `users`
| Tên cột | Kiểu dữ liệu | Ràng buộc | Mục đích sử dụng |
| :--- | :--- | :--- | :--- |
| `id` | UUID | PRIMARY KEY | Khóa chính nhận diện người dùng. |
| `email` | VARCHAR(255) | UNIQUE, NOT NULL | Địa chỉ email đăng nhập và nhận thông báo. |
| `password_hash` | VARCHAR(255) | NOT NULL | Chuỗi băm mật khẩu bảo mật. |
| `full_name` | VARCHAR(255) | NULL | Tên hiển thị người dùng. |
| `is_active` | BOOLEAN | DEFAULT TRUE | Trạng thái kích hoạt tài khoản. |
| `created_at` | TIMESTAMPTZ | DEFAULT NOW() | Thời gian tạo tài khoản. |
| `updated_at` | TIMESTAMPTZ | DEFAULT NOW() | Thời gian cập nhật tài khoản gần nhất. |

#### B. Bảng `cvs`
| Tên cột | Kiểu dữ liệu | Ràng buộc | Mục đích sử dụng |
| :--- | :--- | :--- | :--- |
| `id` | UUID | PRIMARY KEY | Khóa chính của tệp CV. |
| `user_id` | UUID | FOREIGN KEY -> `users(id)` | Khóa ngoại xác định chủ sở hữu (xóa cascade). |
| `file_name` | VARCHAR(255) | NOT NULL | Tên file gốc người dùng tải lên. |
| `file_path` | VARCHAR(1024)| NOT NULL | Đường dẫn lưu trữ vật lý trên server hoặc S3. |
| `file_type` | VARCHAR(50)  | NOT NULL | Định dạng tệp (`pdf`, `docx`). |
| `file_size` | INTEGER      | NOT NULL | Kích thước tệp tính theo bytes. |
| `status`    | VARCHAR(50)  | DEFAULT 'UPLOADED' | Trạng thái phân tích: `UPLOADED`, `PROCESSING`, `COMPLETED`, `FAILED`. |
| `created_at`| TIMESTAMPTZ  | DEFAULT NOW() | Thời điểm tải lên. |
| `updated_at`| TIMESTAMPTZ  | DEFAULT NOW() | Thời điểm cập nhật cuối. |

#### C. Bảng `candidate_profiles`
* **Tính độc lập thiết kế:** Không có trường khóa ngoại trỏ sang `cvs`. Khi tất cả các file CV bị xóa, bản ghi này vẫn tồn tại nguyên vẹn.
* Mỗi `user_id` chỉ có tối đa 1 bản ghi duy nhất (`UNIQUE KEY`).

#### D. Bảng `jobs`
Lưu trữ thông tin chi tiết các bài tuyển dụng việc làm. Các trường kỹ năng (`required_skills`, `preferred_skills`) được lưu dạng `JSONB` hỗ trợ toán tử truy vấn mảng nhanh (`?`, `?|`, `@>`).

#### E. Bảng `saved_jobs`
Bảng liên kết quản lý danh sách việc làm quan tâm:
* Ràng buộc duy nhất: `UNIQUE(user_id, job_id)` ngăn chặn lưu trùng lặp một công việc nhiều lần.
* Ràng buộc khóa ngoại: Xóa user hoặc xóa job sẽ tự động dọn dẹp liên kết tương ứng (`ON DELETE CASCADE`).

#### F. Bảng `notifications`
Quản lý các thông báo trong ứng dụng gửi tới từng người dùng cụ thể (quan hệ N - 1 với `users`):
* Khóa ngoại `user_id` liên kết trực tiếp tới bảng `users(id)` kèm quy tắc xóa `ON DELETE CASCADE`.
* Phân loại đa dạng theo trường `type`:
  - `SYSTEM`: Thông báo cập nhật hệ thống, bảo trì hoặc chào mừng người dùng.
  - `CV_PARSED`: Thông báo kết quả trích xuất tệp CV vào Candidate Profile hoàn tất.
  - `JOB_ALERT`: Thông báo phát hiện cơ hội việc làm mới tương thích cao.
  - `MATCH_READY`: Thông báo kết quả phân tích mức độ phù hợp / lỗ hổng kỹ năng đã hoàn tất.
* Cờ `is_read` và mốc thời gian `read_at` giúp quản lý số lượng thông báo chưa đọc hiển thị trên biểu tượng chuông thông báo (Notification Badge).

| Tên cột | Kiểu dữ liệu | Ràng buộc | Mục đích sử dụng |
| :--- | :--- | :--- | :--- |
| `id` | UUID | PRIMARY KEY | Khóa chính của thông báo. |
| `user_id` | UUID | FOREIGN KEY -> `users(id)` | Khóa ngoại xác định người nhận (xóa cascade). |
| `title` | VARCHAR(255) | NOT NULL | Tiêu đề ngắn gọn của thông báo. |
| `content` | TEXT | NOT NULL | Nội dung đầy đủ của thông báo. |
| `type` | VARCHAR(50) | DEFAULT 'SYSTEM' | Phân loại thông báo (`SYSTEM`, `CV_PARSED`, `JOB_ALERT`, `MATCH_READY`). |
| `is_read` | BOOLEAN | DEFAULT FALSE | Trạng thái đọc (chưa đọc / đã đọc). |
| `link` | VARCHAR(1024)| NULL | Đường dẫn điều hướng khi người dùng nhấn vào thông báo. |
| `metadata` | JSONB | DEFAULT '{}' | Metadata ngữ cảnh (job_id, cv_id, v.v.). |
| `created_at`| TIMESTAMPTZ | DEFAULT NOW() | Thời gian phát sinh thông báo. |
| `read_at` | TIMESTAMPTZ | NULL | Thời gian người dùng mở xem thông báo. |

### 5.3 Chuẩn hóa cấu trúc JSON Schema cho Candidate Profile
Các trường JSONB trong bảng `candidate_profiles` tuân theo chuẩn Pydantic Schema đồng nhất:

```json
{
  "target_roles": ["Backend Developer", "Python Engineer"],
  "skills": [
    {"name": "Python", "level": "ADVANCED", "years": 3},
    {"name": "FastAPI", "level": "INTERMEDIATE", "years": 2},
    {"name": "Docker", "level": "INTERMEDIATE", "years": 1}
  ],
  "educations": [
    {
      "school": "Đại học Bách Khoa",
      "degree": "Kỹ sư",
      "field_of_study": "Khoa học máy tính",
      "start_year": 2020,
      "end_year": 2024,
      "gpa": 3.5
    }
  ],
  "experiences": [
    {
      "company": "Công ty Công nghệ ABC",
      "position": "Junior Backend Developer",
      "start_date": "2023-01",
      "end_date": "2024-06",
      "description": "Xây dựng hệ thống REST API microservices, tối ưu truy vấn PostgreSQL."
    }
  ],
  "projects": [
    {
      "name": "E-Commerce Microservice",
      "role": "Backend Lead",
      "technologies": ["Python", "FastAPI", "RabbitMQ"],
      "description": "Hệ thống xử lý đơn hàng chịu tải 500 req/s."
    }
  ],
  "certifications": [
    {"name": "AWS Certified Solutions Architect Associate", "year": 2024}
  ],
  "languages": [
    {"language": "Tiếng Anh", "proficiency": "TOEIC 850"}
  ]
}
```

### 5.4 Chiến lược Indexing và Toàn vẹn dữ liệu
1. **B-Tree Indexes:**
   - `idx_users_email` trên `users(email)`
   - `idx_cvs_user_id` trên `cvs(user_id)`
   - `idx_profiles_user_id` trên `candidate_profiles(user_id)`
   - `idx_saved_jobs_user_id` trên `saved_jobs(user_id)`
   - `idx_saved_jobs_job_id` trên `saved_jobs(job_id)`
   - `idx_notifications_user_id` trên `notifications(user_id)`
   - `idx_notifications_user_read` trên `notifications(user_id, is_read)`
   - `idx_notifications_created_at` trên `notifications(created_at DESC)`
2. **GIN Indexes (JSONB & Full-Text Search):**
   - `idx_jobs_required_skills` sử dụng `GIN(required_skills jsonb_path_ops)`
   - `idx_jobs_title_location` trên các cột tìm kiếm thường xuyên `jobs(title, location)`
3. **Composite Unique Index:**
   - `uq_saved_jobs_user_job` trên `saved_jobs(user_id, job_id)`

---

# 6. THIẾT KẾ GIAO DIỆN LẬP TRÌNH ỨNG DỤNG (API & CONTRACT DESIGN)

### 6.1 Chuẩn thiết kế RESTful & Quy ước chung
* **Base URL:** `/api/v1`
* **Authentication:** Chuẩn HTTP Authorization Header: `Bearer <jwt_token>`
* **Mã trạng thái phản hồi HTTP chuẩn:**
  - `200 OK`: Truy vấn hoặc cập nhật thành công.
  - `201 Created`: Tạo mới tài nguyên thành công.
  - `400 Bad Request`: Dữ liệu đầu vào không hợp lệ.
  - `401 Unauthorized`: Chưa cung cấp hoặc Token hết hạn.
  - `403 Forbidden`: Không có quyền truy cập tài nguyên của người dùng khác.
  - `404 Not Found`: Không tìm thấy tài nguyên.
  - `422 Unprocessable Entity`: Lỗi định dạng Pydantic validation.
  - `500 Internal Server Error`: Lỗi máy chủ không mong muốn.

### 6.2 Phân hệ Core & Analysis APIs

```mermaid
classDiagram
    class AuthController {
        +POST /api/v1/auth/register
        +POST /api/v1/auth/login
        +GET /api/v1/auth/me
    }

    class CVController {
        +POST /api/v1/cvs/upload
        +GET /api/v1/cvs
        +GET /api/v1/cvs/{cv_id}
        +DELETE /api/v1/cvs/{cv_id}
    }

    class ProfileController {
        +GET /api/v1/profile/me
        +PUT /api/v1/profile/me
    }

    class JobController {
        +POST /api/v1/jobs/search
        +GET /api/v1/jobs/{job_id}
    }

    class SavedJobController {
        +GET /api/v1/saved-jobs
        +POST /api/v1/saved-jobs
        +PATCH /api/v1/saved-jobs/{job_id}/status
        +DELETE /api/v1/saved-jobs/{job_id}
    }

    class AnalysisController {
        +POST /api/v1/analysis/match
        +POST /api/v1/analysis/skill-gap
        +POST /api/v1/analysis/compare
    }

    class AgentController {
        +POST /api/v1/agent/chat
        +POST /api/v1/agent/resume
        +GET /api/v1/agent/threads/{thread_id}
        +DELETE /api/v1/agent/threads/{thread_id}
        +GET /api/v1/agent/memory
        +DELETE /api/v1/agent/memory
    }
```

#### Chi tiết các Endpoint chính:

| Phương thức | Đường dẫn API | Mô tả | Payload / Tham số |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Đăng ký tài khoản | `{"email", "password", "full_name"}` |
| `POST` | `/api/v1/auth/login` | Đăng nhập nhận Token | `{"email", "password"}` |
| `POST` | `/api/v1/cvs/upload` | Tải lên file CV & tùy chọn cập nhật Profile | `multipart/form-data` (`file`, `update_profile`) |
| `GET` | `/api/v1/profile/me` | Lấy Profile của tôi | Không có payload |
| `PUT` | `/api/v1/profile/me` | Cập nhật thủ công Profile | `CandidateProfileUpdateSchema` |
| `POST` | `/api/v1/jobs/search` | Tìm kiếm việc làm | `JobSearchRequest(query, target_role, location, skills, remote, min_salary, max_salary, salary_currency, search_mode, page, page_size)` |
| `POST` | `/api/v1/saved-jobs` | Lưu việc làm | `{"job_id": 12}` |
| `PATCH` | `/api/v1/saved-jobs/{job_id}/status` | Cập nhật trạng thái ứng tuyển | `{"status": "APPLIED", "notes": "..."}` |
| `DELETE`| `/api/v1/saved-jobs/{job_id}` | Bỏ lưu việc làm | Path parameter: `job_id` |
| `POST` | `/api/v1/analysis/match` | Chấm điểm Match Score CV ↔ Job | `{"job_id": 12}` |
| `POST` | `/api/v1/analysis/skill-gap` | Phân tích khoảng cách kỹ năng | `{"job_id": 12}` |
| `POST` | `/api/v1/analysis/compare` | So sánh 2–3 việc làm | `{"job_ids": [12, 15]}` |

### 6.3 Phân hệ Agent Interactive & Multi-Tier Memory APIs

#### A. Endpoint Trò chuyện Đa chế độ: `POST /api/v1/agent/chat`
* **Xác thực tùy chọn (`get_optional_current_user`):**
  - Nếu có JWT Bearer Token hợp lệ: `effective_user_id = str(current_user.id)`.
  - Nếu không đăng nhập (Guest): `effective_user_id = None` (bỏ qua mọi `user_id` gửi trong body để chống giả mạo và cô lập hoàn toàn Long-Term Memory).
* **Quản lý phiên (`thread_id`):**
  - Nếu truyền `thread_id`: thực thi trên `graph` (lưu lịch sử vào `SqliteSaver` và cập nhật Long-Term Memory nếu đã đăng nhập).
  - Nếu không truyền `thread_id` (`thread_id = null`): thực thi trên `stateless_graph`, **không** tự sinh `thread_id` mới và **không** lưu lịch sử ngắn hạn.
* **Request Payload:**
  ```json
  {
    "query": "Tìm cho tôi job backend tại Hà Nội",
    "thread_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d"
  }
  ```
* **Response Payload:**
  ```json
  {
    "status": "completed",
    "thread_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "response": "Dưới đây là 5 vị trí Backend Developer phù hợp tại Hà Nội: ...",
    "job_cards": [...],
    "analysis_cards": null,
    "profile_card": null,
    "conversation_summary": null,
    "user_memory": {"preferred_roles": ["Backend"], "preferred_locations": ["Hà Nội"]}
  }
  ```

#### B. Endpoint Phê duyệt HITL (`POST /api/v1/agent/resume`) & Quản lý Bộ nhớ (`/api/v1/agent/memory`, `/api/v1/agent/threads/{thread_id}`)
* `POST /api/v1/agent/resume`: Khôi phục đồ thị đang tạm dừng (`interrupt`) tại `thread_id` với `Command(resume=request.resume_value)` và định dạng kết quả cập nhật Profile thân thiện kèm `profile_card`.
* `GET / DELETE /api/v1/agent/threads/{thread_id}`: Xem hoặc xóa lịch sử hội thoại ngắn hạn (Short-Term Memory) của một phiên chat.
* `GET / DELETE /api/v1/agent/memory`: Xem hoặc xóa toàn bộ sở thích nghề nghiệp dài hạn (Long-Term Memory) của tài khoản đang đăng nhập.

---

# 7. THIẾT KẾ BẢO MẬT & KIỂM SOÁT RỦI RO (SECURITY & GUARDRAIL DESIGN)

### 7.1 Bảo mật dữ liệu người dùng & Cô lập Bộ nhớ Khách (Tenant & Guest Memory Isolation)
* **JWT Token Validation & Guest Isolation:** Tại tầng API (`agent.py`), `user_id` chỉ được phép lấy từ JWT Token đã xác thực (`current_user.id`). Khi `current_user is None` (Guest), `effective_user_id` bị khóa cứng là `None` — tuyệt đối không đọc hay ghi vào `long_term_store` của bất kỳ tài khoản nào.
* **Stateless Memory Protection:** Khi người dùng không truyền `thread_id`, hệ thống sử dụng `stateless_graph` để không phát sinh dữ liệu rác trong `checkpoints.sqlite` và đặt `persist_memory = False` để tránh ghi đè sở thích dài hạn từ các truy vấn thử nghiệm.

### 7.2 Cơ chế an toàn ghi đè Hồ sơ (Profile Mutation Guard via HITL)
* Khi trích xuất dữ liệu từ file CV (`update_user_profile_by_id`), `cv_analyzer_agent` bắt buộc tạo `PendingAction` và tạm dừng đồ thị thông qua hàm `interrupt()`. Nếu không nhận được tín hiệu phê duyệt (`resume="yes"`), thao tác ghi đè hồ sơ ứng viên sẽ bị hủy bỏ ngay lập tức.

### 7.3 Guardrails bảo vệ mô hình AI (Out-of-Domain & Anti-Hallucination)
1. **Phòng vệ ngoài phạm vi (`AG-12`):** Supervisor nhận diện các truy vấn không liên quan (thơ ca, chính trị, code trò chơi, đố vui) và chuyển thẳng về `responder` để từ chối lịch sự.
2. **Chống ảo giác (Anti-Hallucination):** Agent chỉ được lấy thông tin công việc có thật trong cơ sở dữ liệu thông qua các tool `search_jobs_in_db` và `get_job_by_id`; khi tạo CV chuẩn ATS (`AG-13`), tuyệt đối không bịa đặt kỹ năng hay kinh nghiệm không có trong `CandidateProfile`.

### 7.4 Khả năng chống chịu lỗi & Phục hồi sự cố (Resilience & Fallback)
* **Hỗ trợ Đa Nhà cung cấp LLM & Deterministic Fallback:** Nếu chưa cấu hình API key hoặc chọn `LLM_PROVIDER=mock`, hoặc khi API gặp lỗi hạn ngạch (`429 RESOURCE_EXHAUSTED`), hệ thống tự động kích hoạt nhánh xử lý tất định (Deterministic Fallback) dựa trên cơ sở dữ liệu và thuật toán chấm điểm nội bộ để không làm gián đoạn trải nghiệm người dùng.

---

# 8. THIẾT KẾ TRIỂN KHAI VÀ VẬN HÀNH (DEPLOYMENT & OPERATIONS)

### 8.1 Sơ đồ kiến trúc triển khai (Deployment Architecture)

```mermaid
flowchart TD
    subgraph CLIENT_ZONE ["Người Dùng Cuối (Client Tier)"]
        BROWSER["Web Browser / Mobile View"]
    end

    subgraph INGRESS_ZONE ["Tầng Cổng & Cân Bằng Tải (Ingress Tier)"]
        NGINX["Nginx Reverse Proxy / Cloudflare\n(SSL Termination, Rate Limiting)"]
    end

    subgraph APPLICATION_ZONE ["Tầng Ứng Dụng (Container Cluster)"]
        FASTAPI_APP["FastAPI Application Pods (Uvicorn Workers)"]
        LANGGRAPH_WORKER["LangGraph Execution Engine\n(graph + stateless_graph)"]
    end

    subgraph STORAGE_ZONE ["Tầng Dữ Liệu Bền Vững (Storage Tier)"]
        PG_DB[("PostgreSQL / SQLite\nBusiness & Long-Term Memory Store")]
        SQLITE_CHECKPOINT[("Persistent Volume\ncheckpoints.sqlite")]
        LOCAL_STORAGE[("Volume Mount / S3\nCV Documents Storage")]
    end

    subgraph AI_CLOUD_ZONE ["Đa Nhà Cung Cấp AI (Multi-Provider LLM Cloud)"]
        LLM_PROVIDERS["Google Gemini / OpenAI / OpenRouter / Anthropic / Groq / Mistral AI"]
    end

    BROWSER -->|HTTPS :443| NGINX
    NGINX -->|HTTP :8000| FASTAPI_APP
    FASTAPI_APP --> LANGGRAPH_WORKER
    FASTAPI_APP --> PG_DB
    FASTAPI_APP --> LOCAL_STORAGE
    LANGGRAPH_WORKER --> SQLITE_CHECKPOINT
    LANGGRAPH_WORKER -->|HTTPS| LLM_PROVIDERS
```

### 8.2 Cấu hình môi trường Đa Nhà cung cấp LLM (Multi-Provider `.env`)
Tệp `.env` chuẩn hóa hỗ trợ chuyển đổi linh hoạt giữa các nhà cung cấp LLM (`gemini` | `openai` | `openrouter` | `anthropic` | `groq` | `mistral` | `mock`):

```ini
# Cấu hình Ứng dụng & API
APP_NAME="AI Job Search & Career Assistant"
SECRET_KEY="your-production-super-secret-key-jwt"
ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Cấu hình Cơ sở dữ liệu & Lưu trữ
DATABASE_URL="sqlite:///./app.db"
UPLOAD_DIR="uploads/cvs"
CHECKPOINT_DB_PATH="checkpoints.sqlite"

# ==========================================
# Multi-Provider LLM Configuration
# Chọn 1 trong: gemini | openai | openrouter | anthropic | groq | mistral | mock
# ==========================================
LLM_PROVIDER="gemini"
LLM_TEMPERATURE=0.2

# 1. Google Gemini
GEMINI_API_KEY="your-gemini-api-key"
GEMINI_MODEL="gemini-2.5-flash"

# 2. OpenAI
OPENAI_API_KEY="your-openai-api-key"
OPENAI_MODEL="gpt-4o-mini"
OPENAI_BASE_URL=""

# 3. OpenRouter (Claude, DeepSeek, Llama, Qwen, Gemini...)
OPENROUTER_API_KEY="your-openrouter-api-key"
OPENROUTER_MODEL="openai/gpt-4o-mini"
OPENROUTER_BASE_URL="https://openrouter.ai/api/v1"

# 4. Anthropic Claude
ANTHROPIC_API_KEY="your-anthropic-api-key"
ANTHROPIC_MODEL="claude-3-5-haiku-latest"

# 5. Groq (Llama 3 High-speed Inference)
GROQ_API_KEY="your-groq-api-key"
GROQ_MODEL="llama-3.1-8b-instant"
GROQ_BASE_URL="https://api.groq.com/openai/v1"

# 6. Mistral AI
MISTRAL_API_KEY="your-mistral-api-key"
MISTRAL_MODEL="mistral-small-latest"
MISTRAL_BASE_URL="https://api.mistral.ai/v1"
```

### 8.3 Tổng kết các Tối ưu hóa Kiến trúc & Tính năng V2
Chi tiết phân tích chuyên sâu về hiệu năng, độ trễ và chi phí token được trình bày tại tài liệu [Architecture Review & Optimization.md](file:///d:/JobAgent/docs/Architecture%20Review%20&%20Optimization.md):
1. **Giảm 50% số lần gọi LLM & ~72% lượng Token tiêu thụ:** Nhờ Tier-0 Fast Pre-Router, Direct Worker-to-Responder routing, Compact Tool Projection (`page_size=5` + 180-char description snippet) và Structured Analysis Fast-Exit.
2. **Giảm 67% truy vấn SQL phụ trợ mỗi lượt chat:** Nhờ Turn-Level LTM Caching (`user_memory` nạp 1 lần tại `supervisor` và tái sử dụng xuyên suốt lượt).
3. **Cô lập tuyệt đối Guest & Stateless Execution:** Truy vấn không truyền `thread_id` chạy trên `stateless_graph` (0 byte ghi vào SQLite checkpointer); khách chưa đăng nhập không truy cập hoặc ghi vào bất kỳ tầng bộ nhớ nào.
4. **Mở rộng 5 nhóm tính năng thực tiễn (`AG-19`..`AG-23`):** Quản lý tiến trình ứng tuyển Kanban (`AG-19`), Luyện phỏng vấn thử AI Mock Interview (`AG-20`), Tạo Cover Letter & Cold Outreach (`AG-21`), Cảnh báo việc làm mới tự động `JOB_ALERT` (`AG-22`) và Phân tích lương & Tư vấn đàm phán (`AG-23`).

---

## LỜI KẾT
Tài liệu Phân tích và Thiết kế Hệ thống này đóng vai trò là kim chỉ nam kỹ thuật (Technical Baseline) cho toàn bộ quy trình phát triển, kiểm thử và vận hành dự án **AI Job Search & Career Assistant**. Toàn bộ cấu trúc mã nguồn backend, định nghĩa StateGraph và thiết kế cơ sở dữ liệu đều phản ánh trung thực và tuân thủ chặt chẽ các đặc tả trong tài liệu này.
