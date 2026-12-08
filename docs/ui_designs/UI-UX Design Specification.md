# TÀI LIỆU THIẾT KẾ GIAO DIỆN NGƯỜI DÙNG (UI/UX DESIGN SPECIFICATION)
## AI Job Search & Career Assistant (JobAgent System)

---

| Thông tin tài liệu | Chi tiết |
| :--- | :--- |
| **Dự án** | AI Job Search & Career Assistant (JobAgent) |
| **Phiên bản** | 1.0 (MVP Implementation Ready) |
| **Loại tài liệu** | UI/UX Design Specification & Frontend Engineering Guide |
| **Đối tượng áp dụng** | Frontend Developers, UI/UX Designers, Product Managers, QA/Testers |
| **Công nghệ mục tiêu** | React 18+ / Next.js 14+, TypeScript, TailwindCSS / CSS Design Tokens, Lucide Icons |

---

## MỤC LỤC
1. [TỔNG QUAN THIẾT KẾ & NGUYÊN TẮC TRẢI NGHIỆM (DESIGN PRINCIPLES)](#1-tổng-quan-thiết-kế--nguyên-tắc-trải-nghiệm)
2. [HỆ THỐNG THIẾT KẾ & DESIGN TOKENS (DESIGN SYSTEM)](#2-hệ-thống-thiết-kế--design-tokens)
   - 2.1 Bảng màu chủ đạo (Color Palette)
   - 2.2 Kiểu chữ & Typography
   - 2.3 Spacing, Border Radius & Elevation (Shadows & Glassmorphism)
   - 2.4 Hệ thống biểu tượng (Iconography)
3. [KIẾN TRÚC THÔNG TIN & SƠ ĐỒ ĐIỀU HƯỚNG (INFORMATION ARCHITECTURE)](#3-kiến-trúc-thông-tin--sơ-đồ-điều-hướng)
   - 3.1 Cấu trúc Sitemap & Định tuyến (Routing Structure)
   - 3.2 Sơ đồ luồng người dùng (User Flows)
4. [ĐẶC TẢ CHI TIẾT TỪNG MÀN HÌNH & WIREFRAMES (SCREEN SPECIFICATIONS)](#4-đặc-tả-chi-tiết-từng-màn-hình--wireframes)
   - 4.1 Màn hình Xác thực (Login / Register / Auth Layout)
   - 4.2 Màn hình Tổng quan (Candidate Dashboard)
   - 4.3 Màn hình Quản lý CV (CV Management & Upload Modal)
   - 4.4 Màn hình Hồ sơ Ứng viên (Candidate Profile Editor)
   - 4.5 Màn hình Tìm kiếm Việc làm & Chi tiết JD (Job Search & Details)
   - 4.6 Màn hình Việc làm đã lưu (Saved Jobs Shortlist)
   - 4.7 Phân hệ AI Agent Chat & Khung tương tác HITL (AI Assistant Panel)
5. [ĐẶC TẢ CÁC COMPONENT TƯƠNG TÁC HITL ĐẶC THÙ (HITL COMPONENTS)](#5-đặc-tả-các-component-tương-tác-hitl-đặc-thù)
   - 5.1 Programmatic Confirmation Card / Modal (Save / Unsave / Update Profile)
   - 5.2 Conversational Clarification Chip / Input Card
   - 5.3 Candidate-Job Fit & Skill Gap Visual Card
6. [HỆ THỐNG COMPONENT DÙNG CHUNG (REUSABLE UI COMPONENTS)](#6-hệ-thống-component-dùng-chung)
7. [QUẢN LÝ TRẠNG THÁI & HƯỚNG DẪN TRIỂN KHAI FRONTEND (IMPLEMENTATION GUIDE)](#7-quản-lý-trạng-thái--hướng-dẫn-triển-khai-frontend)

---

# 1. TỔNG QUAN THIẾT KẾ & NGUYÊN TẮC TRẢI NGHIỆM

### 1.1 Mục tiêu thiết kế (Design Goals)
1. **Hiện đại, Chuyên nghiệp & Đậm chất Công nghệ (Tech-Savvy & Modern):** Thiết kế hướng tới đối tượng người tìm việc ngành IT/Tech (sinh viên, fresher, junior/mid developer). Giao diện mang phong cách Clean Modern, hỗ trợ Dark/Light Theme với độ tương phản cao, typography sắc nét.
2. **Tính độc lập & Minh bạch dữ liệu:** Người dùng luôn nhận biết rõ sự phân định giữa file CV vật lý và hồ sơ năng lực cá nhân (`Candidate Profile`). Mọi hành động đồng bộ hay ghi đè đều có cảnh báo rõ ràng.
3. **An tâm tuyệt đối với AI (Trustworthy AI with HITL):** Người dùng không bị động trước các tác vụ của AI. Giao diện trực quan hóa trạng thái AI đang "suy nghĩ", "cần làm rõ", hoặc "chờ bạn phê duyệt" (Human-in-the-Loop) bằng các visual cue chuyên biệt.

### 1.2 Nguyên tắc trải nghiệm (Core UX Principles)
* **Zero Accidental Writes:** Mọi thao tác làm thay đổi dữ liệu (lưu job, gỡ job, sửa profile) từ cả giao diện trực tiếp lẫn qua câu lệnh chat AI đều có hộp thoại hoặc card xác nhận (Confirmation Dialog/Card).
* **Relative Indexing Continuity:** Khi AI liệt kê việc làm (ví dụ: Job #1, Job #2, Job #3), giao diện đánh số thứ tự nổi bật để người dùng có thể nhấp chuột trực tiếp hoặc gõ chat tương đối ("lưu job 1", "đánh giá job 2") mà không bị nhầm lẫn.
* **Instant Feedback & State Recovery:** Hỗ trợ skeleton loading khi tải dữ liệu, streaming token mượt mà khi AI phản hồi, và tự động khôi phục ngữ cảnh phiên làm việc nếu người dùng refresh trang (thông qua `thread_id` bền vững).

---

# 2. HỆ THỐNG THIẾT KẾ & DESIGN TOKENS (DESIGN SYSTEM)

### 2.1 Bảng màu chủ đạo (Color Palette)

Hệ thống thiết kế hỗ trợ cả **Light Mode** và **Dark Mode** với bảng màu HSL/Tailwind chuẩn hóa:

```mermaid
flowchart LR
    subgraph BRAND_COLORS ["Primary Brand (Indigo / Electric Blue)"]
        P50["#EEF2FF (50)"]
        P500["#6366F1 (500 Primary)"]
        P600["#4F46E5 (600 Hover)"]
        P900["#312E81 (900 Deep)"]
    end

    subgraph SEMANTIC_COLORS ["Semantic Feedback"]
        SUCCESS["#10B981 (Success - Emerald)"]
        WARNING["#F59E0B (Warning - Amber)"]
        DANGER["#EF4444 (Danger / Destructive - Rose)"]
        INFO["#0EA5E9 (Info - Sky)"]
        HITL_PURPLE["#8B5CF6 (HITL Action - Violet)"]
    end

    subgraph NEUTRALS ["Neutrals & Dark Surfaces"]
        BG_LIGHT["#F8FAFC (Slate 50)"]
        SURFACE_LIGHT["#FFFFFF (White)"]
        BG_DARK["#0F172A (Slate 900)"]
        SURFACE_DARK["#1E293B (Slate 800)"]
        BORDER_DARK["#334155 (Slate 700)"]
    end
```

| Token Name | Light Value | Dark Value | Mục đích sử dụng |
| :--- | :--- | :--- | :--- |
| `--color-primary` | `#4F46E5` (Indigo-600) | `#6366F1` (Indigo-500) | Nút bấm chính, active tab, logo icon, primary links |
| `--color-primary-hover` | `#4338CA` (Indigo-700) | `#4F46E5` (Indigo-600) | Trạng thái hover của nút bấm chính |
| `--color-bg-app` | `#F8FAFC` (Slate-50) | `#0B0F19` (Deep Charcoal) | Nền toàn bộ ứng dụng |
| `--color-surface` | `#FFFFFF` (White) | `#151E2E` (Surface Navy) | Nền Card, Sidebar, Modal, Chat Bubble |
| `--color-surface-hover` | `#F1F5F9` (Slate-100) | `#1E293B` (Slate-800) | Trạng thái hover của bảng, danh sách việc làm |
| `--color-border` | `#E2E8F0` (Slate-200) | `#283548` (Slate-700) | Đường viền card, input, ngăn cách khối |
| `--color-text-main` | `#0F172A` (Slate-900) | `#F8FAFC` (Slate-50) | Tiêu đề chính, văn bản đọc quan trọng |
| `--color-text-muted` | `#64748B` (Slate-500) | `#94A3B8` (Slate-400) | Văn bản phụ, ngày tháng, placeholder, helper |
| `--color-hitl-border` | `#8B5CF6` (Violet-500) | `#A78BFA` (Violet-400) | Viền phát sáng cảnh báo hành động cần duyệt |
| `--color-hitl-bg` | `#F5F3FF` (Violet-50) | `#2E1065` (Violet-950) | Nền khối tác vụ chờ xác nhận (Pending Action) |

### 2.2 Kiểu chữ & Typography

Hệ thống sử dụng bộ font hình học hiện đại **Inter** hoặc **Plus Jakarta Sans**:

* **Font Family:** `'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`
* **Scale & Hierarchy:**
  - `Display / Hero Title`: 32px / Line-height: 40px / Font-weight: 700 (Bold)
  - `Heading 1 (Page Title)`: 24px / Line-height: 32px / Font-weight: 700 (Bold)
  - `Heading 2 (Card / Section Title)`: 18px / Line-height: 26px / Font-weight: 600 (SemiBold)
  - `Heading 3 (Sub-section / Modal Title)`: 16px / Line-height: 24px / Font-weight: 600 (SemiBold)
  - `Body Regular`: 14px / Line-height: 22px / Font-weight: 400 (Regular)
  - `Body Medium (Interactive / Badges)`: 14px / Line-height: 20px / Font-weight: 500 (Medium)
  - `Caption / Meta / Timestamps`: 12px / Line-height: 16px / Font-weight: 400 (Regular)
  - `Code / Job ID / Keys`: 12px / Font-family: `'JetBrains Mono', 'Fira Code', monospace`

### 2.3 Spacing, Border Radius & Elevation
* **Base Grid Unit:** 4px (Spacing scale: `4px`, `8px`, `12px`, `16px`, `24px`, `32px`, `48px`).
* **Border Radii:**
  - `Small (Badge, Tag, Checkbox)`: `6px` (`rounded-md`)
  - `Medium (Button, Input, Dropdown)`: `8px` (`rounded-lg`)
  - `Large (Card, Sidebar, Modal, Chat Bubble)`: `12px` - `16px` (`rounded-xl` / `rounded-2xl`)
* **Elevation & Glassmorphism:**
  - `Card Shadow (Light)`: `0 1px 3px 0 rgba(0,0,0,0.08), 0 1px 2px -1px rgba(0,0,0,0.06)`
  - `Modal / Floating Shadow`: `0 20px 25px -5px rgba(0,0,0,0.2), 0 8px 10px -6px rgba(0,0,0,0.15)`
  - `Glass Effect`: `backdrop-filter: blur(12px); background: rgba(21, 30, 46, 0.85); border: 1px solid rgba(255, 255, 255, 0.08);`

### 2.4 Hệ thống biểu tượng (Iconography)
Sử dụng thư viện biểu tượng vector **Lucide Icons** (`lucide-react`):
* `Briefcase` (Việc làm, JD)
* `Bookmark` / `BookmarkCheck` (Lưu việc làm)
* `FileText` / `FileSpreadsheet` (CV, Hồ sơ)
* `User` / `UserCheck` (Candidate Profile)
* `Bot` / `Sparkles` (Trợ lý AI, Tác tử)
* `Search` / `Filter` / `SlidersHorizontal` (Tìm kiếm, Bộ lọc)
* `AlertTriangle` / `HelpCircle` (Cảnh báo HITL, Clarify)
* `CheckCircle2` / `XCircle` (Duyệt / Từ chối thao tác)
* `Trash2` / `Edit3` / `UploadCloud` (Hành động quản lý)

---

# 3. KIẾN TRÚC THÔNG TIN & SƠ ĐỒ ĐIỀU HƯỚNG

### 3.1 Cấu trúc Sitemap & Định tuyến (Routing Structure)

```text
├── /login                            (Trang Đăng nhập)
├── /register                         (Trang Đăng ký)
│
└── / (Protected Layout: Main App)
    ├── /dashboard                    (Bảng điều khiển tổng quan)
    ├── /cvs                          (Quản lý danh sách CV cá nhân)
    ├── /profile                      (Hồ sơ ứng viên chuẩn hóa duy nhất)
    ├── /jobs                         (Tìm kiếm & Khám phá việc làm)
    │   └── /jobs/:id                 (Chi tiết bài tuyển dụng)
    ├── /saved-jobs                   (Danh sách việc làm đã lưu)
    │
    └── [Global Drawer / Side Panel]
        └── /assistant (AI Career Chat Panel & Khung duyệt HITL)
```

### 3.2 Sơ đồ luồng người dùng (User Flows)

#### A. Luồng Tải lên CV & Tùy chọn Đồng bộ Profile (`UC-03`, `UC-06`, `UC-07`)

```mermaid
sequenceDiagram
    actor User as Người tìm việc
    participant Page as Trang Quản lý CV (/cvs)
    participant Modal as Upload Modal
    participant API as Backend Core API
    participant Profile as Trang Hồ sơ (/profile)

    User->>Page: Nhấn nút "Tải lên CV mới"
    Page->>Modal: Mở Modal Upload CV
    User->>Modal: Kéo thả file PDF/DOCX
    User->>Modal: Tích chọn: "Đồng bộ và ghi đè vào Candidate Profile" (Yes/No)
    User->>Modal: Bấm "Xác nhận tải lên"
    Modal->>API: POST /api/v1/cvs/upload (FormData + sync_profile flag)
    API-->>Modal: 201 Created (CV Record + Status PROCESSING)
    Modal-->>Page: Đóng Modal & hiển thị Toast thành công
    
    alt Nếu chọn CÓ đồng bộ Profile
        API-->>Profile: Tự động cập nhật bảng candidate_profiles
        Page-->>User: Gợi ý xem lại Profile vừa được làm mới
    else Nếu KHÔNG chọn đồng bộ Profile
        Page-->>User: Lưu CV vào danh mục, Candidate Profile giữ nguyên vẹn
    end
```

#### B. Luồng Tìm kiếm Việc làm & Đánh dấu Bookmark (`UC-08`, `UC-10`, `UC-11`)

```mermaid
flowchart TD
    A[Mở trang /jobs] --> B{Cách thức tìm kiếm}
    B -->|Nhập thủ công| C[Điền chức danh, địa điểm, chọn bộ lọc kỹ năng, lương]
    B -->|1-Click AI Fill| D[Bấm nút 'Điền nhanh từ Profile']
    D --> E[Hệ thống tự nạp target_roles, skills, location từ Profile]
    C --> F[Bấm 'Tìm kiếm']
    E --> F
    F --> G[Hiển thị danh sách Job Cards có đánh số #1, #2, #3...]
    G --> H{Thao tác người dùng}
    H -->|Click Card| I[Mở Slide-over xem đầy đủ JD & Yêu cầu]
    H -->|Click Bookmark Icon| J[Gọi API Lưu / Bỏ lưu việc làm]
    H -->|Click 'Hỏi AI về Job này'| K[Mở AI Drawer, truyền job_id vào ngữ cảnh]
```

#### C. Luồng Trò chuyện AI & Phê duyệt Human-in-the-Loop (`AG-01` -> `AG-11b`)

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant ChatUI as AI Chat Drawer
    participant HITL_Card as HITL Modal / Action Card
    participant AgentEngine as Backend LangGraph Engine

    User->>ChatUI: "Lưu công việc số 2 cho tôi"
    ChatUI->>AgentEngine: POST /api/v1/agent/chat (query, thread_id)
    Note over AgentEngine: Supervisor -> write_db_agent -> Staging Action
    AgentEngine-->>ChatUI: 200 OK (Status: INTERRUPTED, Action: save_job)
    ChatUI->>HITL_Card: Kích hoạt Card xác nhận phát sáng Violet
    HITL_Card-->>User: Hiển thị: "Xác nhận lưu 'Senior Python Dev' tại 'Công ty VNG'?"
    
    alt Người dùng bấm "XÁC NHẬN"
        User->>HITL_Card: Click nút [Đồng ý Lưu]
        HITL_Card->>AgentEngine: POST /api/v1/agent/resume { resume_value: true }
        AgentEngine-->>ChatUI: Hoàn tất thao tác -> "Đã lưu việc làm vào danh mục!"
    else Người dùng bấm "HỦY BỎ"
        User->>HITL_Card: Click nút [Hủy bỏ]
        HITL_Card->>AgentEngine: POST /api/v1/agent/resume { resume_value: false }
        AgentEngine-->>ChatUI: Hủy bỏ -> "Đã hủy thao tác lưu theo yêu cầu của bạn."
    end
```

---

# 4. ĐẶC TẢ CHI TIẾT TỪNG MÀN HÌNH & WIREFRAMES

### 4.1 Bố cục Ứng dụng Chuẩn (Global Application Layout)

Tất cả các trang sau khi đăng nhập đều sử dụng khung sườn thống nhất: **Sidebar cố định bên trái**, **Header thanh điều hướng bên trên**, **Khu vực nội dung chính ở giữa**, và **Nút Floating / Drawer AI Assistant cố định bên phải**.

```text
+---------------------------------------------------------------------------------------------------------+
|  [Logo JobAgent]       |  (Search Bar / Quick Actions)               | [Theme Toggle] [Avatar: Hai Tran v] |
+------------------------+---------------------------------------------+----------------------------------+
|  NAVIGATION SIDEBAR    |  MAIN CONTENT VIEWPORT                                                         |
|                        |                                                                                 |
|  [>] Dashboard         |  (Dynamic Page Content: Dashboard / CVs / Profile / Jobs / Saved)              |
|  [>] My CVs (3)        |                                                                                 |
|  [>] Candidate Profile |                                                                                 |
|  [>] Job Search        |                                                                                 |
|  [>] Saved Jobs (12)   |                                                                                 |
|                        |                                                                                 |
|  --------------------  |                                                                                 |
|  [Sparkles] AI Career  |                                                                                 |
|             Assistant  |                                                                                 |
|                        |                                            +-----------------------------------+|
|  [Settings]            |                                            | [AI ASSISTANT DOCKED / EXPANDED]  ||
|  [Logout]              |                                            | Chat history / HITL Action Card   ||
+------------------------+--------------------------------------------+-----------------------------------+|
```

---

### 4.2 Màn hình Xác thực (Auth: Login & Register)
* **URL:** `/login`, `/register`
* **Mục đích:** Đăng ký, đăng nhập tài khoản an toàn với JWT, bảo đảm cách ly dữ liệu ứng viên.

#### Wireframe Giao diện Đăng nhập
```text
+---------------------------------------------------------------------------------------------------------+
|                                                                                                         |
|       +------------------------------------+--------------------------------------------------+          |
|       | [BRAND BANNER]                     | [FORM CONTAINER]                                 |          |
|       |                                    |                                                  |          |
|       |   JobAgent AI                      |   Đăng Nhập Tài Khoản                            |          |
|       |   Trợ lý nghề nghiệp & tìm việc     |   Chào mừng bạn quay trở lại!                    |          |
|       |   thông minh dành cho Tech Dev     |                                                  |          |
|       |                                    |   Email                                          |          |
|       |   * Quản lý đa CV chuẩn hóa        |   [ hai.tran@example.com                   ]     |          |
|       |   * Đánh giá độ phù hợp với JD     |                                                  |          |
|       |   * Trợ lý AI có kiểm soát HITL    |   Mật khẩu                      [Quên mật khẩu?]     |          |
|       |                                    |   [ ****************                     (o) ]   |          |
|       |   [Illustration / Tech Artwork]    |                                                  |          |
|       |                                    |   [X] Ghi nhớ đăng nhập 30 ngày                  |          |
|       |                                    |                                                  |          |
|       |                                    |   [      ĐĂNG NHẬP VỚI EMAIL (Primary)     ]     |          |
|       |                                    |                                                  |          |
|       |                                    |   Chưa có tài khoản? [Đăng ký ngay tại đây]      |          |
|       +------------------------------------+--------------------------------------------------+          |
|                                                                                                         |
+---------------------------------------------------------------------------------------------------------+
```

---

### 4.3 Màn hình Quản lý CV (CV Management)
* **URL:** `/cvs`
* **Mục đích:** Hiển thị danh mục các file CV đã tải lên, tình trạng xử lý, hỗ trợ xóa file độc lập (không xóa Profile) và kích hoạt trích xuất lại sang Profile (`UC-03`, `UC-04`, `UC-05`, `UC-07`).

#### Wireframe Giao diện Quản lý CV
```text
+---------------------------------------------------------------------------------------------------------+
|  Quản Lý CV Của Tôi (3 CVs)                                  [ + Tải Lên CV Mới (Primary Button) ]      |
|  Lưu trữ nhiều phiên bản CV phục vụ cho các định hướng công việc khác nhau                              |
+---------------------------------------------------------------------------------------------------------+
|                                                                                                         |
|  +---------------------------------------------------------------------------------------------------+  |
|  | [FILE ICON] CV_Backend_Python_2026.pdf                          [Trạng thái: COMPLETED (Badge)]     |  |
|  | Dung lượng: 1.8 MB  |  Ngày tải lên: 10/10/2026 14:30                                             |  |
|  |                                                                                                   |  |
|  | [Xem file gốc]    [ Áp dụng vào Profile (Ghi đè) ]                [ Thùng rác (Xóa file) ]         |  |
|  +---------------------------------------------------------------------------------------------------+  |
|                                                                                                         |
|  +---------------------------------------------------------------------------------------------------+  |
|  | [FILE ICON] CV_Fullstack_React_Node.docx                       [Trạng thái: COMPLETED (Badge)]     |  |
|  | Dung lượng: 2.1 MB  |  Ngày tải lên: 05/10/2026 09:15                                             |  |
|  |                                                                                                   |  |
|  | [Xem file gốc]    [ Áp dụng vào Profile (Ghi đè) ]                [ Thùng rác (Xóa file) ]         |  |
|  +---------------------------------------------------------------------------------------------------+  |
|                                                                                                         |
|  +---------------------------------------------------------------------------------------------------+  |
|  | [FILE ICON] CV_Data_Engineer_Draft.pdf                         [Trạng thái: PROCESSING (Spinner)]  |  |
|  | Dung lượng: 3.4 MB  |  Đang trích xuất nội dung...                                                |  |
|  +---------------------------------------------------------------------------------------------------+  |
+---------------------------------------------------------------------------------------------------------+
```

#### Modal Tải lên CV (Upload CV Modal with Sync Switch)
```text
+-----------------------------------------------------------------------------+
|  Tải Lên CV Mới                                                         [X] |
+-----------------------------------------------------------------------------+
|                                                                             |
|   + - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - +   |
|   |                      [ UploadCloud Icon ]                           |   |
|   |         Kéo và thả file CV của bạn vào đây (PDF hoặc DOCX)           |   |
|   |         hoặc [ Duyệt file từ máy tính ]                             |   |
|   |         Dung lượng tối đa: 10 MB                                    |   |
|   + - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - +   |
|                                                                             |
|   Tùy chọn cấu hình hồ sơ:                                                  |
|   +---------------------------------------------------------------------+   |
|   | [TOGGLE: ON]  Tự động trích xuất và cập nhật vào Candidate Profile  |   |
|   |               (Lưu ý: Nội dung trích xuất sẽ cập nhật vào Profile   |   |
|   |               chuẩn hóa duy nhất của tài khoản này)                 |   |
|   +---------------------------------------------------------------------+   |
|                                                                             |
|   [ Hủy bỏ ]                                          [ Bắt đầu tải lên ]   |
+-----------------------------------------------------------------------------+
```

---

### 4.4 Màn hình Hồ sơ Ứng viên Chuẩn hóa (Candidate Profile Editor)
* **URL:** `/profile`
* **Mục đích:** Xem và chỉnh sửa trực tiếp hồ sơ ứng viên cá nhân duy nhất (`UC-06`). Hồ sơ tồn tại độc lập hoàn toàn với file CV.

#### Wireframe Giao diện Chỉnh sửa Profile
```text
+---------------------------------------------------------------------------------------------------------+
|  Hồ Sơ Ứng Viên Chuẩn Hóa (Candidate Profile)                           [ Lưu Thay Đổi (Primary) ]      |
|  Hồ sơ được dùng để AI tự động so khớp, tìm việc và phân tích lỗ hổng kỹ năng (Skill Gap)                |
+---------------------------------------------------------------------------------------------------------+
|                                                                                                         |
|  [1. TÓM TẮT GIỚI THIỆU BẢN THÂN (Summary)]                                                             |
|  +---------------------------------------------------------------------------------------------------+  |
|  | Lập trình viên Backend với 2+ năm kinh nghiệm phát triển hệ thống với Python, FastAPI và Docker.   |  |
|  | Đam mê xây dựng hệ thống chịu tải cao và kiến trúc microservices...                               |  |
|  +---------------------------------------------------------------------------------------------------+  |
|                                                                                                         |
|  [2. VỊ TRÍ MỤC TIÊU (Target Roles)]                                                                    |
|  [ Backend Developer (x) ]  [ Python Engineer (x) ]  [ Cloud / DevOps Junior (x) ]  [+ Thêm vị trí]     |
|                                                                                                         |
|  [3. KỸ NĂNG CHUYÊN MÔN (Skills Grid)]                                                                  |
|  +---------------------------------------------------------------------------------------------------+  |
|  | Python [Advanced v] [x]  |  FastAPI [Intermediate v] [x]  |  PostgreSQL [Intermediate v] [x]       |  |
|  | Docker [Intermediate v] [x]  |  Redis [Basic v] [x]       |  Git [Advanced v] [x]                  |  |
|  | [+ Thêm kỹ năng mới...]                                                                           |  |
|  +---------------------------------------------------------------------------------------------------+  |
|                                                                                                         |
|  [4. KINH NGHIỆM LÀM VIỆC (Experiences)]                               [+ Thêm Kinh Nghiệm Mới]         |
|  +---------------------------------------------------------------------------------------------------+  |
|  | Công ty: VNG Corporation          |  Vị trí: Junior Software Engineer      |  01/2023 - Hiện tại     |  |
|  | Mô tả: Xây dựng REST APIs, tối ưu hóa câu truy vấn cơ sở dữ liệu, viết unit tests đạt 85% coverage... |  |
|  +---------------------------------------------------------------------------------------------------+  |
|                                                                                                         |
|  [5. HỌC VẤN (Educations)]                                             [+ Thêm Học Vấn Mới]             |
|  +---------------------------------------------------------------------------------------------------+  |
|  | Trường: Đại học Bách Khoa Hà Nội  |  Bằng cấp: Kỹ sư CNTT                  |  2019 - 2024 (GPA: 3.5) |  |
|  +---------------------------------------------------------------------------------------------------+  |
|                                                                                                         |
|  [6. DỰ ÁN NỔI BẬT (Projects)]   |   [7. CHỨNG CHỈ (Certifications)]   |   [8. NGOẠI NGỮ (Languages)]   |
+---------------------------------------------------------------------------------------------------------+
```

---

### 4.5 Màn hình Tìm kiếm Việc làm & Chi tiết JD (Job Search & Details)
* **URL:** `/jobs`
* **Mục đích:** Tra cứu việc làm bằng bộ lọc đa chiều hoặc 1-click điền từ Profile (`UC-08`), đánh dấu lưu việc làm (`UC-10`, `UC-11`), và hiển thị số thứ tự nổi bật (1-indexed) để đồng bộ với Trợ lý AI.

#### Wireframe Giao diện Tìm kiếm Việc làm
```text
+---------------------------------------------------------------------------------------------------------+
|  [ Search Bar: Nhập chức danh, từ khóa...       ]  [ Địa điểm: Hà Nội   ]  [ Điền từ hồ sơ ] [ Tìm kiếm ]|
|  Nguồn: [ Kho nội bộ* ] [ Tìm trên Web ] [ Kết hợp tự động ]                                            |
|  Mức lương: [ VND* | USD ]  [ Tất cả* ] [ >= 15tr ] [ >= 25tr ] [ >= 40tr ]  [ Từ (tr) ] - [ Đến (tr) ] |
|  Bộ lọc nhanh: [ Python ] [ FastAPI ] [ Docker ] [ PostgreSQL ] [ React ] [ Remote ]     [ Xóa bộ lọc ] |
+---------------------------------------------------------------------------------------------------------+
|  Tìm thấy 14 công việc phù hợp • Đánh số # để tham chiếu nhanh trong Chatbot AI           Trang 1 / 2   |
|                                                                                                         |
|  +---------------------------------------------------------------------------------------------------+  |
|  | [#1] SENIOR PYTHON DEVELOPER                                    [ JSearch ] [ Lưu việc làm ]      |  |
|  | VNPT Technology  •  [ 25 - 40 triệu VND (Emerald) ]  •  Hà Nội  •  Full-time                      |  |
|  | Kỹ năng yêu cầu: [Python] [FastAPI] [PostgreSQL] [Docker]                                          |  |
|  | Mô tả ngắn: Chịu trách nhiệm thiết kế kiến trúc backend cho nền tảng xử lý dữ liệu lớn...          |  |
|  | [ Xem chi tiết JD ]  [ Đánh giá độ phù hợp ]  [ Phân tích khoảng cách kỹ năng ] [ Tạo bản thảo CV ]|  |
|  +---------------------------------------------------------------------------------------------------+  |
|                                                                                                         |
|  +---------------------------------------------------------------------------------------------------+  |
|  | [#2] BACKEND ENGINEER (NODEJS / PYTHON)                         [ JSearch ] [ Lưu việc làm ]      |  |
|  | FPT Software  •  [ Thỏa thuận (Neutral) ]  •  Hà Nội  •  Full-time                                |  |
|  | Kỹ năng yêu cầu: [Node.js] [Python] [MongoDB] [RESTful API]                                        |  |
|  | Mô tả ngắn: Tham gia các dự án phát triển dịch vụ phần mềm cho khách hàng Nhật Bản và Singapore...  |  |
|  | [ Xem chi tiết JD ]  [ Đánh giá độ phù hợp ]  [ Phân tích khoảng cách kỹ năng ] [ Tạo bản thảo CV ]|  |
|  +---------------------------------------------------------------------------------------------------+  |
|                                                                                                         |
|  [ < Trang trước ]               Trang 1 / 2                 [ Trang sau > ]                            |
+---------------------------------------------------------------------------------------------------------+
```

> **Quy tắc bộ lọc lương trên UI (`JobsView`):** Chuyển đổi `VND` / `USD` sẽ tự động đổi bộ preset (`≥ 15tr / ≥ 25tr / ≥ 40tr` ↔ `≥ $1,000 / ≥ $2,000 / ≥ $3,000`) và nhãn đơn vị (`triệu VND` ↔ `USD`), lọc nghiêm ngặt theo từng đơn vị tiền tệ (không tự quy đổi chéo tỷ giá), kiểm tra hợp lệ inline khi `Từ > Đến`, và hiển thị badge mức lương đồng bộ trên `OverviewView`, `JobsView`, `JobDetailSlideOver`, `SavedJobsView`, `JobPickerCard` và `ChatbotDrawer`.

#### Slide-Over Drawer Chi tiết JD (Job Details Slide-Over)
```text
+-----------------------------------------------------------------------------+
|  CHI TIẾT CÔNG VIỆC: SENIOR PYTHON DEVELOPER                            [X] |
+-----------------------------------------------------------------------------+
|  Công ty Cổ phần Công nghệ VNPT                                             |
|  Địa điểm: Cầu Giấy, Hà Nội (Hình thức: Hybrid)                             |
|  Mức lương: 25.000.000 - 40.000.000 VND / tháng                             |
|  Hạn nộp hồ sơ: 30/11/2026                                                  |
|                                                                             |
|  [ Bookmark: Đã lưu việc làm ]        [ Ứng tuyển ngay tại trang gốc -> ]   |
|  -------------------------------------------------------------------------  |
|  1. MÔ TẢ CÔNG VIỆC (JOB DESCRIPTION):                                      |
|  - Xây dựng hệ thống microservices phục vụ 500.000 người dùng hoạt động...  |
|  - Thiết kế tối ưu hóa database queries, message queues với Redis/RabbitMQ. |
|                                                                             |
|  2. YÊU CẦU CÔNG VIỆC (REQUIREMENTS):                                       |
|  - Kỹ năng bắt buộc: Python, FastAPI, Docker, PostgreSQL, REST API.         |
|  - Kỹ năng ưu tiên: Kubernetes, CI/CD, Microservices architecture.          |
|  - Kinh nghiệm: Từ 2 năm kinh nghiệm thực tế tại vị trí tương đương.        |
|                                                                             |
|  3. CHẾ ĐỘ PHÚC LỢI (BENEFITS):                                             |
|  - Thưởng lương tháng 13 + thưởng hiệu quả kinh doanh từ 2-4 tháng lương.   |
|  - Bảo hiểm sức khỏe PVI cao cấp, du lịch công ty 2 lần/năm.                |
|  -------------------------------------------------------------------------  |
|  [Sparkles AI Action] [ Đánh giá độ phù hợp của tôi với JD này (AI Fit) ]   |
+-----------------------------------------------------------------------------+
```

---

### 4.6 Màn hình Việc làm đã lưu (Saved Jobs Shortlist)
* **URL:** `/saved-jobs`
* **Mục đích:** Danh sách công việc người dùng quan tâm theo dõi (`UC-12`). Cho phép ghi chú cá nhân và bỏ lưu việc làm (`UC-11`).

#### Wireframe Giao diện Việc làm đã lưu
```text
+---------------------------------------------------------------------------------------------------------+
|  Việc Làm Đã Lưu (Shortlist) — 12 Công việc                                                             |
|  Theo dõi danh sách các cơ hội nghề nghiệp bạn đang cân nhắc ứng tuyển                                  |
+---------------------------------------------------------------------------------------------------------+
|                                                                                                         |
|  +---------------------------------------------------------------------------------------------------+  |
|  | Senior Python Developer — VNPT Technology                 Đã lưu ngày: 11/10/2026                   |  |
|  | Mức lương: 25M - 40M VND  |  Địa điểm: Hà Nội (Hybrid)                                            |  |
|  | Ghi chú cá nhân: [ Đã chuẩn bị CV bản tiếng Anh, dự kiến nộp vào thứ Năm tuần này...       (Edit) ] |  |
|  |                                                                                                   |  |
|  | [ Xem lại chi tiết JD ]   [ Phân tích Skill Gap (AI) ]               [ Bỏ lưu khỏi danh sách (X) ]|  |
|  +---------------------------------------------------------------------------------------------------+  |
|                                                                                                         |
|  +---------------------------------------------------------------------------------------------------+  |
|  | Cloud Infrastructure Junior — FPT Smart Cloud             Đã lưu ngày: 08/10/2026                   |  |
|  | Mức lương: 15M - 22M VND  |  Địa điểm: Hà Nội (On-site)                                           |  |
|  | Ghi chú cá nhân: [ Chưa có ghi chú...                                                      (Add) ] |  |
|  |                                                                                                   |  |
|  | [ Xem lại chi tiết JD ]   [ Phân tích Skill Gap (AI) ]               [ Bỏ lưu khỏi danh sách (X) ]|  |
|  +---------------------------------------------------------------------------------------------------+  |
+---------------------------------------------------------------------------------------------------------+
```

---

### 4.7 Phân hệ AI Agent Chat & Khung tương tác HITL (AI Assistant Panel)
* **Vị trí:** Drawer có thể thu gọn/mở rộng ở cạnh phải màn hình hoặc mở toàn màn hình tại `/assistant`.
* **Mục đích:** Cung cấp trải nghiệm hội thoại tự nhiên với AI để tìm việc (`AG-01`), làm rõ tiêu chí (`AG-02`), đánh giá độ tương thích (`AG-08`, `AG-09`, `AG-11`), và đặc biệt là **kích hoạt khối phê duyệt HITL (`AG-05`, `AG-06`, `AG-10`)**.

#### Wireframe Giao diện Khung Hội thoại AI Agent
```text
+-----------------------------------------------------------------------------+
|  [Bot Icon] TRỢ LÝ NGHỀ NGHIỆP AI                             [_] [^] [X]   |
|  Sẵn sàng hỗ trợ tìm việc, phân tích hồ sơ và quản lý danh mục             |
+-----------------------------------------------------------------------------+
|                                                                             |
|  [BOT]: Xin chào Hải! Tôi có thể giúp bạn tìm việc làm Python/FastAPI       |
|         phù hợp với hồ sơ, hoặc đánh giá kỹ năng của bạn với một JD.        |
|                                                                             |
|  [USER]: Lưu công việc số 1 vào danh sách cho tôi                           |
|                                                                             |
|  +-----------------------------------------------------------------------+  |
|  | [VIOLET BORDER GLOW - HITL CONFIRMATION ACTION REQUIRED]              |  |
|  | [AlertTriangle Icon] XÁC NHẬN THAO TÁC CƠ SỞ DỮ LIỆU                   |  |
|  |                                                                       |  |
|  | Hệ thống chuẩn bị thực hiện hành động sau vào tài khoản của bạn:      |  |
|  | * Hành động: LƯU VIỆC LÀM VÀO SHORTLIST                               |  |
|  | * Công việc: Senior Python Developer (#1)                             |  |
|  | * Công ty: VNPT Technology                                            |  |
|  | * Mã định danh: 3fa85f64-5717-4562-b3fc-2c963f66afa6                  |  |
|  |                                                                       |  |
|  | Bạn có chắc chắn muốn thực hiện hành động này không?                  |  |
|  |                                                                       |  |
|  | [ XÁC NHẬN LƯU (Button Primary) ]         [ HỦY BỎ (Button Outline) ] |  |
|  +-----------------------------------------------------------------------+  |
|                                                                             |
|  [BOT]: (Sau khi bấm Xác nhận)                                              |
|         Tuyệt vời! Tôi đã lưu công việc 'Senior Python Developer' vào       |
|         danh sách việc làm đã lưu của bạn thành công.                       |
|                                                                             |
+-----------------------------------------------------------------------------+
|  [ Nhập câu hỏi hoặc yêu cầu cho AI (vd: Đánh giá job 2)...        ] [Gửi] |
+-----------------------------------------------------------------------------+
```

---

# 5. ĐẶC TẢ CÁC COMPONENT TƯƠNG TÁC HITL ĐẶC THÙ

Đây là các thành phần giao diện bắt buộc phải cài đặt chính xác để phục vụ cơ chế **Human-in-the-Loop** của LangGraph.

### 5.1 Programmatic Confirmation Card (`PendingActionCard.tsx`)
Hiển thị khi API trả về trạng thái `status: "INTERRUPTED"` và `hitl_type: "PROGRAMMATIC"`.

```tsx
interface PendingActionPayload {
  tool_name: "save_job" | "unsave_job" | "update_user_profile_by_id";
  description: string;
  args: Record<string, any>;
}

interface PendingActionCardProps {
  action: PendingActionPayload;
  onConfirm: () => void; // Gửi Command(resume=True)
  onCancel: () => void;  // Gửi Command(resume=False)
  isLoading?: boolean;
}
```

* **Visual Style:**
  - Viền phát sáng màu Violet (`border-2 border-violet-500 shadow-lg shadow-violet-500/20`).
  - Nền tím nhạt ở Light mode (`bg-violet-50`) hoặc tím than ở Dark mode (`bg-violet-950/40`).
  - Nút **[Xác nhận]**: Màu tím Indigo đậm (`bg-indigo-600 hover:bg-indigo-700 text-white`).
  - Nút **[Hủy bỏ]**: Nền trong suốt viền xám (`border border-slate-300 text-slate-700`).

---

### 5.2 Conversational Clarification Component (`ClarifyInputCard.tsx`)
Hiển thị khi Supervisor phát hiện thông tin còn thiếu và kích hoạt `clarify_agent` (`AG-02`).

```text
+-----------------------------------------------------------------------------+
|  [HelpCircle Icon] CẦN LÀM RÕ THÊM TIÊU CHÍ                                 |
|  Để tìm việc chính xác nhất, bạn vui lòng chọn hoặc bổ sung thông tin sau:   |
|                                                                             |
|  Địa điểm làm việc mong muốn của bạn:                                       |
|  [ Chip: Hà Nội ]   [ Chip: TP. Hồ Chí Minh ]   [ Chip: Làm việc Remote ]   |
|                                                                             |
|  Mức kinh nghiệm của bạn:                                                   |
|  [ Chip: Intern ]   [ Chip: Fresher ]   [ Chip: Junior (1-2 năm) ]          |
|                                                                             |
|  [ Nhập câu trả lời cụ thể...                              ] [ Gửi bổ sung ]|
+-----------------------------------------------------------------------------+
```

---

### 5.3 Candidate-Job Fit & Skill Gap Visual Card (`FitEvaluationCard.tsx`)
Trực quan hóa kết quả phân tích mức độ phù hợp và lỗ hổng kỹ năng từ `analysis_agent` (`AG-08`, `AG-09`).

```text
+-----------------------------------------------------------------------------+
|  ĐÁNH GIÁ ĐỘ TƯƠNG THÍCH: CANDIDATE vs SENIOR PYTHON DEVELOPER              |
|                                                                             |
|  Điểm Đánh Giá Dự Kiến:  [============== 75% ==============] (KHÁ PHÙ HỢP)  |
|                                                                             |
|  [+] KỸ NĂNG ĐÃ ĐÁP ỨNG TỐT (Strengths):                                    |
|  * Python (3 năm kinh nghiệm thực tế) - Khớp 100% yêu cầu                   |
|  * FastAPI & RESTful API Architecture - Khớp 100% yêu cầu                   |
|  * Docker & Quản lý Container - Đạt yêu cầu                                 |
|                                                                             |
|  [-] LỖ HỔNG KỸ NĂNG CẦN BỔ SUNG (Skill Gaps):                              |
|  * Kubernetes (K8s): JD yêu cầu mức độ triển khai thực tế, hồ sơ chưa có.   |
|  * CI/CD Pipelines: Chưa thể hiện rõ kinh nghiệm cấu hình GitHub Actions.   |
|                                                                             |
|  [Sparkles] LỜI KHUYÊN PHÁT TRIỂN (Actionable Advice):                      |
|  Bạn nên bổ sung dự án thực hành triển khai cụm K8s mini trên minikube vào   |
|  mục Projects trong Profile trước khi nộp hồ sơ ứng tuyển vị trí này.       |
+-----------------------------------------------------------------------------+
```

---

# 6. HỆ THỐNG COMPONENT DÙNG CHUNG (REUSABLE UI COMPONENTS)

Để đảm bảo tính nhất quán trên toàn bộ ứng dụng, Frontend Team cần xây dựng các nguyên mẫu component cơ sở tại thư mục `src/components/ui/`:

| Tên Component | File Path | Props chính | Mục đích sử dụng |
| :--- | :--- | :--- | :--- |
| `Button` | `components/ui/Button.tsx` | `variant: 'primary' \| 'secondary' \| 'outline' \| 'danger' \| 'hitl'`, `size`, `loading` | Nút bấm tương tác trên mọi màn hình |
| `Badge` | `components/ui/Badge.tsx` | `color: 'emerald' \| 'amber' \| 'rose' \| 'indigo' \| 'slate'`, `label` | Tag kỹ năng, trạng thái CV, hình thức việc làm |
| `Input` / `Select` | `components/ui/Input.tsx` | `label`, `error`, `icon`, `placeholder` | Nhập liệu form tìm kiếm, profile, đăng nhập |
| `Modal` | `components/ui/Modal.tsx` | `isOpen`, `onClose`, `title`, `children`, `footer` | Khung pop-up tải lên CV, xác nhận xóa |
| `SlideOver` | `components/ui/SlideOver.tsx` | `isOpen`, `onClose`, `title`, `width` | Khung trượt từ cạnh phải xem chi tiết JD |
| `Toast` | `components/ui/Toast.tsx` | `type: 'success' \| 'error' \| 'info'`, `message` | Thông báo nổi khi lưu việc làm, cập nhật thành công |
| `JobCard` | `components/jobs/JobCard.tsx` | `job: Job`, `ordinalIndex: number`, `onSave`, `onView` | Thẻ hiển thị việc làm có kèm số thứ tự `#1, #2` |
| `ChatMessage` | `components/chat/ChatMessage.tsx`| `message: Message`, `isStreaming: boolean` | Bong bóng chat, hỗ trợ render Markdown và HITL Card |

---

# 7. QUẢN LÝ TRẠNG THÁI & HƯỚNG DẪN TRIỂN KHAI FRONTEND

### 7.1 Quản lý Trạng thái (Frontend State Management)
Khuyến nghị sử dụng **Zustand** kết hợp với **TanStack React Query v5**:

```mermaid
graph TD
    subgraph GLOBAL_CLIENT_STORE ["Zustand Stores (Client State)"]
        AUTH_STORE["useAuthStore (Token, User Profile, IsAuthenticated)"]
        CHAT_STORE["useAgentChatStore (thread_id, Messages, PendingAction, IsInterrupted)"]
        UI_STORE["useUIStore (Theme: Dark/Light, SidebarOpen, ActiveModal)"]
    end

    subgraph SERVER_CACHE ["TanStack Query (Server State)"]
        CV_QUERY["useQuery(['cvs']) - Danh sách CVs"]
        PROFILE_QUERY["useQuery(['profile']) - Dữ liệu Candidate Profile"]
        JOBS_QUERY["useQuery(['jobs', filters]) - Kết quả tìm kiếm"]
        SAVED_QUERY["useQuery(['saved-jobs']) - Shortlist việc làm đã lưu"]
    end
```

### 7.2 Xử lý Tương tác với AI Agent API (`useAgentChat`)
Quy trình tích hợp API Agent tại `src/hooks/useAgentChat.ts`:

1. **Khởi tạo phiên hội thoại:**
   - Client sinh mã `thread_id = crypto.randomUUID()` lưu vào `localStorage`.
2. **Gửi tin nhắn thông thường:**
   - Gọi `POST /api/v1/agent/chat` với payload `{ query, thread_id }`.
   - Nếu phản hồi có `status === "INTERRUPTED"`, cập nhật state:
     `setPendingAction(res.data.pending_action)`, hiển thị card xác nhận.
3. **Phê duyệt thao tác HITL:**
   - Khi người dùng click nút Xác nhận:
     Gọi `POST /api/v1/agent/resume` với payload `{ thread_id, resume_value: true }`.
   - Khi người dùng click nút Hủy bỏ:
     Gọi `POST /api/v1/agent/resume` với payload `{ thread_id, resume_value: false }`.
   - Reset `setPendingAction(null)` và cập nhật tin nhắn kết quả vào dòng chat.

### 7.3 Kế hoạch Sprint Triển khai Frontend (Sprint Roadmap)

* **Sprint 1: Nền tảng & Hệ thống Design System (Ngày 1 - Ngày 3)**
  - Cài đặt dự án Next.js 14 / React 18 với Tailwind CSS và Lucide Icons.
  - Xây dựng bảng Tokens, Dark Mode Switcher và các Reusable UI Components cơ sở (`Button`, `Input`, `Badge`, `Modal`).
  - Triển khai Màn hình Xác thực: Login, Register và thiết lập Axios/Fetch Interceptor với JWT.

* **Sprint 2: Quản lý CV & Candidate Profile (Ngày 4 - Ngày 7)**
  - Màn hình `/cvs`: Upload file kéo thả, tiến trình xử lý, nút áp dụng ghi đè Profile.
  - Màn hình `/profile`: Giao diện chỉnh sửa động Tags kỹ năng, học vấn, kinh nghiệm với validate Pydantic Schema.

* **Sprint 3: Khám phá Việc làm & Saved Jobs (Ngày 8 - Ngày 11)**
  - Màn hình `/jobs`: Thanh tìm kiếm, nút "Điền từ Profile", bộ lọc linh hoạt, danh sách Job Cards có đánh số thứ tự `#1, #2...`.
  - Màn hình Slide-over xem chi tiết JD đầy đủ.
  - Màn hình `/saved-jobs`: Bookmark toggle, ghi chú cá nhân.

* **Sprint 4: Tích hợp AI Agent Chat & Khung duyệt HITL (Ngày 12 - Ngày 15)**
  - Màn hình Chat Drawer / Full-page `/assistant`.
  - Tích hợp hook `useAgentChat` quản lý `thread_id` bền vững.
  - Xây dựng component `PendingActionCard` và `ClarifyInputCard` phục vụ 2-Tier HITL.
  - Kiểm thử End-to-End toàn bộ 16 Use Case giao diện.

---

## TỔNG KẾT
Tài liệu Đặc tả Giao diện Người dùng này cung cấp bản thiết kế trực quan và kim chỉ nam kỹ thuật chuẩn xác, kết nối liền mạch giữa các Use Case nghiệp vụ (`docs/UC.md`), Kiến trúc Hệ thống Backend (`docs/System Analysis and Design.md`) và Phân hệ AI Tác tử LangGraph (`docs/agent-use-cases.md`). Đội ngũ phát triển Frontend có thể sử dụng trực tiếp tài liệu này để bắt tay vào triển khai mã nguồn giao diện ngay lập tức.
