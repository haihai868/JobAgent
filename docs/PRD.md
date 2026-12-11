# Product Requirements Document (PRD)
## JobAgent — Hệ thống tìm kiếm việc làm & trợ lý sự nghiệp Multi-Agent AI

- **Tài liệu:** `docs/PRD.md`
- **Phiên bản:** 2.1
- **Cập nhật lần cuối:** 2026-11-20
- **Tài liệu liên kết:**
  - [Tóm tắt dự án (Project brief.md)](file:///d:/JobAgent/docs/Project%20brief.md)
  - [Kế hoạch triển khai tổng thể (IMPLEMENTATION_PLAN.md)](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
  - [Đặc tả chuẩn ATS & phân tích năng lực (ATS Standard & CV Tailoring Specification.md)](file:///d:/JobAgent/docs/ATS%20Standard%20&%20CV%20Tailoring%20Specification.md)
  - [Đặc tả Hybrid Semantic Analysis IMP-14B (spec-imp-14b-hybrid-semantic-analysis.md)](file:///d:/JobAgent/docs/specs/spec-imp-14b-hybrid-semantic-analysis.md)
  - [Đặc tả Open AI/IT Taxonomy IMP-27 (spec-imp-27-lightcast-open-taxonomy.md)](file:///d:/JobAgent/docs/specs/spec-imp-27-lightcast-open-taxonomy.md)
  - [Đặc tả Admin Portal & RBAC (spec-admin-portal-and-rbac.md)](file:///d:/JobAgent/docs/specs/spec-admin-portal-and-rbac.md)
  - [Chiến lược kiểm thử & đánh giá AI (docs/specs/test_plan/00-test-strategy-overview.md)](file:///d:/JobAgent/docs/specs/test_plan/00-test-strategy-overview.md)

---

## 1. Tổng quan sản phẩm (Product overview)

**JobAgent** là nền tảng web hiện đại kết hợp hệ thống **`Chatbot AI`** đa tác tử (Multi-Agent) giúp người tìm việc quản lý đa phiên bản CV, duy trì một hồ sơ năng lực chuẩn hóa (`CandidateProfile`), tìm kiếm việc làm theo ngữ nghĩa kỹ năng, đánh giá mức độ phù hợp kèm bằng chứng thực tế, xác định khoảng cách kỹ năng cùng lộ trình học bắc cầu, so sánh đánh đổi giữa nhiều vị trí và tạo bản thảo CV chuẩn hệ thống lọc hồ sơ (ATS).

Hệ thống kết hợp giữa **ứng dụng Web React 19 SaaS** (gồm màn hình Tổng quan 2 chế độ trước/sau đăng nhập, thanh công cụ thông báo toàn cục, bộ tìm kiếm việc làm, danh sách việc làm đã lưu & bảng so sánh, kho lưu trữ đa phiên bản CV, trình chỉnh sửa hồ sơ và ngăn `Chatbot AI` tích hợp) với **Backend FastAPI + LangGraph Multi-Agent Orchestrator**, hỗ trợ bộ nhớ 3 tầng cho người dùng đã xác thực (`graph` có checkpointer và `PersistentLongTermStore`, đồng thời giữ `stateless_graph` khi gọi API không truyền `thread_id`). Khách chưa đăng nhập vẫn duyệt được trang Tổng quan và kho việc làm công khai, còn toàn bộ API `Chatbot AI` yêu cầu đăng nhập (`HTTP 401`).

---

## 2. Bài toán & nỗi đau thực tế cần giải quyết (Problem statement)

Người tìm việc ngành công nghệ thông tin (đặc biệt là sinh viên năm cuối, người mới tốt nghiệp và kỹ sư junior/mid) đang gặp **6 vấn đề hiện hữu trong quá trình tìm việc thực tế**:

| Vấn đề hiện hữu | Hệ quả thực tế đối với ứng viên / hệ thống | Cách JobAgent giải quyết |
| :--- | :--- | :--- |
| **1. Rải 1 CV đại trà & lỗi định dạng ATS ("ATS Black-Hole")** | Gửi cùng 1 file CV cho nhiều JD khác nhau hoặc dùng mẫu có nhiều cột/emoji dẫn tới trượt từ vòng lọc máy tự động mà không nhận được phản hồi. | Chấm khớp theo từ khóa mục tiêu của từng JD, hướng tới tạo bản thảo CV 1 cột chuẩn parser (`IMP-14C`) tối ưu từ khóa có thật trong hồ sơ. |
| **2. Lệch chuẩn tên kỹ năng/vai trò & tìm kiếm phân mảnh** | CV ghi `K8s`, `ReactJS 18`, `PostgreSQL`; JD ghi `Kubernetes`, `React`, `Relational Database` hoặc `MySQL`. Bộ lọc chuỗi thô bỏ sót công việc phù hợp. | Chuẩn hóa tên kỹ năng & chức danh qua **Open Taxonomy RAM Cache ($O(1)$)**, tìm kiếm bằng 1 truy vấn SQL duy nhất và tính điểm chuyển đổi tương đương 3 tầng (`1.0` / `0.95` / `0.70`). |
| **3. Tự dùng chatbot LLM phổ thông gây nhảy số & bịa kỹ năng** | Hỏi ChatGPT mỗi lần ra một điểm khác nhau; AI tự nhồi kỹ năng chưa từng làm vào CV; lời khuyên thiếu căn cứ vào dự án thật. | Áp dụng **kiến trúc lai 2 tầng (`IMP-14B`)**: Tầng 1 tính điểm tất định và trích xuất bằng chứng từ dự án/kinh nghiệm thật; Tầng 2 LLM chỉ làm giàu diễn giải, cấm sửa điểm hay bịa kỹ năng. |
| **4. Quản lý nhiều bản CV phân tán & mất hồ sơ khi xóa file** | Phải giữ nhiều file CV cho từng định hướng nghề nghiệp nhưng khi thay thế hoặc xóa file dễ mất thông tin hồ sơ đã khai báo. | Lưu trữ đa phiên bản CV (PDF/DOCX), tách biệt hoàn toàn bảng file `CV` và bảng `CandidateProfile` trong cơ sở dữ liệu. |
| **5. Khó ra quyết định khi có nhiều cơ hội & thiếu chuẩn bị sát lỗ hổng** | Đứng giữa nhiều JD nhưng không biết nên ưu tiên vị trí dễ trúng tuyển ngay hay vị trí mở rộng năng lực dài hạn; chưa nắm rõ thứ tự học bù và quy trình ứng tuyển. | Cung cấp ma trận đánh đổi **Immediate Fit vs Long-Term Growth (`growth_skills`)**, lộ trình học bắc cầu từ kỹ năng sẵn có, bảng theo dõi trạng thái và luyện phỏng vấn giả lập (V2). |
| **6. Rủi ro AI tự ý ghi dữ liệu & thiếu giám sát vận hành hệ thống** | Trợ lý AI tự ghi đè hồ sơ/xóa job gây sai lệch dữ liệu; quản trị viên không kiểm soát được lỗi parse CV, job trùng lặp hay chi phí/lỗi LLM. | Chặn xác nhận con người (`HITL interrupt()`) cho mọi thao tác ghi DB qua chat; phân hệ **Admin Portal & Observability** (Giai đoạn 2) quản trị tập trung và tôn trọng quyền riêng tư. |

---

## 3. Tầm nhìn sản phẩm (Product vision)

Xây dựng nền tảng trợ lý sự nghiệp minh bạch, độ trễ thấp và đáng tin cậy — nơi mọi đánh giá mức độ phù hợp, lộ trình phát triển kỹ năng và tài liệu ứng tuyển đều **có căn cứ từ năng lực thực tế của ứng viên**, giúp ứng viên tiết kiệm thời gian tìm việc, chuẩn bị đúng trọng tâm và nâng cao tỷ lệ trúng tuyển bền vững.

---

## 4. Mục tiêu sản phẩm (Goals)

### 4.1. Mục tiêu nền tảng cốt lõi (Core platform goals)
1. **Xác thực & cô lập dữ liệu tuyệt đối:** Bảo đảm mỗi người dùng chỉ truy cập và thao tác trên dữ liệu cá nhân (CV, hồ sơ, việc làm đã lưu, thông báo và bộ nhớ AI) thuộc về mình.
2. **Quản lý đa phiên bản CV & bảo toàn hồ sơ độc lập:** Hỗ trợ tải lên/lưu trữ nhiều CV (PDF, DOCX); người dùng toàn quyền chọn trích xuất đồng bộ vào `CandidateProfile` hay không; xóa file CV không ảnh hưởng đến hồ sơ.
3. **Chuẩn hóa hồ sơ & tìm kiếm việc làm tức thì:** Chuẩn hóa kỹ năng và vai trò qua Open AI/IT Taxonomy ($O(1)$ trong RAM), hỗ trợ tìm kiếm đa tiêu chí và gợi ý theo hồ sơ bằng truy vấn tối ưu.
4. **Quản lý danh sách quan tâm & thông báo thống nhất:** Lưu/hủy lưu việc làm, chống trùng lặp, xem thông báo tập trung tại thanh công cụ toàn cục trên mọi màn hình.

### 4.2. Mục tiêu phân tích AI, ATS & tối ưu kiến trúc (AI & optimization goals)
1. **Phân tích năng lực Hybrid 2 tầng không phụ thuộc API ngoài:** Tầng 1 tính điểm tất định, trích xuất `evidence_mappings`, quét sâu JD, tạo lộ trình bắc cầu (`bridge_strategy`) và phân tích đánh đổi (`growth_skills`); Tầng 2 (`with_structured_output`) làm giàu diễn giải và tự động fallback an toàn khi LLM hoặc Lightcast API không khả dụng.
2. **Tạo tài liệu chuẩn ATS trung thực (Zero-Fabrication):** Biên soạn bản nháp CV chuẩn parser (không emoji ở section header, một cột, viết lại theo XYZ/STAR), tuyệt đối không nhồi kỹ năng thiếu vào CV và trả kèm bộ kiểm định ATS (`IMP-14C`).
3. **Hội thoại đa tác tử chi phí thấp, an toàn cao:** LangGraph Orchestrator tối ưu lượt gọi LLM (Tier-0 Slash Router, Direct Worker-to-Responder Edge, Compact Tool Projection, Multi-Provider LLM) kèm xác nhận HITL cho mọi thao tác thay đổi DB.
4. **Mở rộng quy trình ứng tuyển & vận hành quản trị (V2):** Bảng Kanban theo dõi ứng tuyển, Cover Letter, Mock Interview theo chuẩn STAR, tư vấn lương, bộ đánh giá chất lượng AI (Ragas & Ablation Study) và Admin Portal phân quyền 2 cấp.

---

## 5. Ngoài phạm vi hệ thống (Non-goals / Out of scope)

Hệ thống chủ đích **không** triển khai các tính năng sau để giữ đúng trọng tâm hỗ trợ ứng viên và đảm bảo chất lượng ứng tuyển:

* **Không tự động nộp đơn ứng tuyển (No Auto-Apply Bot):** Hệ thống chỉ chuẩn bị hồ sơ, phân tích mức độ phù hợp và cung cấp liên kết gốc để người dùng tự quyết định nộp đơn, tránh spam nhà tuyển dụng.
* **Không trực tiếp gửi email hay nhắn tin tự động tới nhà tuyển dụng:** Mọi bản nháp Cover Letter hay tin nhắn tiếp cận chỉ dừng ở bước tạo nội dung để người dùng kiểm duyệt và tự gửi.
* **Không xây dựng cổng tuyển dụng hai chiều cho nhà tuyển dụng (No Recruiter / Employer Portal).**
* **Không mở `Chatbot AI` ẩn danh cho khách chưa đăng nhập (`Guest Chatbot Auth Gate`):** Khách chưa đăng nhập chỉ duyệt trang khám phá & kho việc làm công khai; mọi endpoint `/api/v1/agent/*` của `Chatbot AI` bắt buộc xác thực JWT (`HTTP 401`) để chống lạm dụng quota LLM, đồng thời giữ `stateless_graph` cho phiên đã đăng nhập khi không truyền `thread_id`.
* **Không đánh giá công việc dựa trên danh sách "hot tech" cảm tính cố định:** Việc đánh giá phát triển dài hạn dựa trên tập kỹ năng ưu tiên và kỹ năng bắc cầu thực chất (`growth_skills`), tránh thiên vị xu hướng nhất thời.
* **Không phụ thuộc cứng vào kết nối API kỹ năng bên ngoài ở thời gian thực (Runtime Offline Resilience):** Mọi tác vụ tìm kiếm, chấm điểm Match và Skill Gap hoạt động 100% trên bộ nhớ đệm và cơ sở dữ liệu nội bộ kể cả khi không có internet hoặc API key Lightcast.

---

## 6. Đối tượng người dùng mục tiêu (Target users)

* **Người dùng chính (Primary users):** Sinh viên CNTT tìm kiếm cơ hội thực tập (Internship), sinh viên mới tốt nghiệp (Fresh Graduate) và kỹ sư phần mềm cấp độ Junior cần chuẩn hóa hồ sơ, tìm việc sát năng lực và tối ưu CV qua vòng lọc ATS.
* **Người dùng thứ cấp (Secondary users):** Kỹ sư có kinh nghiệm muốn chuyển hướng sang mảng kỹ thuật khác hoặc nâng cấp lên vai trò mới (ví dụ Backend $\rightarrow$ Platform / AI Engineer) cần lộ trình học bắc cầu từ kỹ năng hiện tại.
* **Quản trị viên hệ thống (`ADMIN` — Giai đoạn 2):** Nhân sự vận hành chịu trách nhiệm quản lý tài khoản, kiểm duyệt kho việc làm (gộp job trùng), giám sát xử lý CV lỗi, theo dõi Telemetry AI và quản trị danh mục kỹ năng mở.

---

## 7. Phạm vi chức năng chi tiết (Product scope)

### 7.1. Xác thực & quản lý tài khoản `[Release 1 — Đã triển khai]`
* Đăng ký tài khoản bằng email, mật khẩu (băm `bcrypt`) và họ tên.
* Đăng nhập, cấp/làm mới JWT Token (`/api/v1/auth/register`, `/login`, `/me`).
* Hỗ trợ xem công khai màn hình Tổng quan & kho việc làm cho khách chưa đăng nhập, kèm cổng xác thực bắt buộc trước khi sử dụng `Chatbot AI` và cơ chế cô lập dữ liệu theo tài khoản.

### 7.2. Quản lý đa phiên bản CV `[Release 1 — Đã triển khai]`
* Tải lên nhiều tệp CV (`.pdf`, `.docx`, giới hạn $\le 10\text{MB}$), lưu trữ cô lập theo thư mục riêng của từng người dùng.
* Phân tích nội dung văn bản đa trang/bảng biểu an toàn (`pypdf`, `python-docx`).
* Cho phép chọn **Option A** (chỉ lưu file) hoặc **Option B** (lưu file đồng thời trích xuất cập nhật `CandidateProfile`), hoặc kích hoạt trích xuất từ CV có sẵn bất kỳ lúc nào.
* Theo dõi trạng thái xử lý (`UPLOADED`, `PROCESSING`, `COMPLETED`, `FAILED`) và xóa tệp CV độc lập mà không làm mất hồ sơ năng lực.

### 7.3. Quản lý hồ sơ ứng viên & Open AI/IT Taxonomy `[Release 1 — Đã triển khai]`
* Mỗi tài khoản duy trì **duy nhất 1 `CandidateProfile`** không có ràng buộc khóa ngoại với bảng `CV`.
* Cấu trúc dữ liệu đầy đủ: Tóm tắt chuyên môn (`summary`), Vị trí mục tiêu (`target_roles`), Học vấn (`educations`), Kỹ năng (`skills` gắn `canonical_name`, `taxonomy_id`, `category_id`, `category_title`, `category`, `source`), Kinh nghiệm làm việc (`experiences`), Dự án (`projects`), Chứng chỉ (`certifications`) và Ngoại ngữ (`languages`).
* **Open AI/IT Taxonomy (`IMP-27`):**
  * Nạp vào bộ nhớ đệm RAM ($O(1)$) từ bảng `taxonomy_skills`, `taxonomy_aliases`, `taxonomy_roles` và bộ dữ liệu đóng gói sẵn (`lightcast_open_skills_seed.json`, `modern_it_roles_seed.json`).
  * Hỗ trợ cơ chế tự học On-the-fly (`source = 'AI_EXTRACTED'`) qua LLM hoặc chuẩn hóa chuỗi khi gặp kỹ năng mới lạ.
  * Hoạt động hoàn toàn độc lập với Lightcast API ở runtime (`LightcastOpenSkillClient` chỉ phục vụ đồng bộ nền khi cấu hình).

### 7.4. Tìm kiếm việc làm & chi tiết công việc `[Release 1 — Đã triển khai]`
* Tìm kiếm theo từ khóa/vị trí (`target_role` / `query`), địa điểm (`location`), cấp độ kinh nghiệm, hình thức làm việc, chế độ từ xa (`remote`), danh sách kỹ năng (`skills`) và nút tự điền tiêu chí từ hồ sơ (`use_candidate_profile=True`).
* Tiền xử lý truy vấn qua Open Taxonomy Cache (ánh xạ biến thể như `"k8s"` $\rightarrow$ `"kubernetes"`, `"react 18"` $\rightarrow$ `"react"`) và thực thi truy vấn **Single-SQL** tối ưu hiệu năng.
* Xem danh sách phân trang kèm đánh số thứ tự (`#1..#N`), trạng thái đã lưu (`is_saved`), chi tiết đầy đủ bài đăng (Slide-over) và liên kết gốc tới nguồn tuyển dụng.

### 7.5. Việc làm đã lưu & quy trình ứng tuyển `[Release 1 (Saved Jobs) & Release 2 (Kanban Pipeline)]`
* **Release 1 (Đã triển khai):** Lưu việc làm, hủy lưu, chặn lưu trùng lặp, ghi chú ứng tuyển cá nhân và chọn 2–5 việc làm để so sánh cạnh nhau.
* **Release 2 (Kế hoạch — `IMP-28`):** Nâng cấp thành bảng **Kanban Application Pipeline** quản lý 5 trạng thái (`SAVED` $\rightarrow$ `APPLIED` $\rightarrow$ `INTERVIEWING` $\rightarrow$ `OFFERED` / `REJECTED`), ghi nhận thời điểm nộp đơn (`applied_at`) và cập nhật qua lệnh `/status` trên `Chatbot AI`.

### 7.6. Hệ thống thông báo toàn cục & cảnh báo việc làm `[Release 1 (Global Notifications) & Release 2 (Job Alerts)]`
* **Release 1 (Đã triển khai):** Tự động tạo thông báo khi xử lý CV (`CV_PARSED`), API liệt kê/lọc chưa đọc/đếm badge/đánh dấu đã đọc/xóa; hiển thị tập trung qua **1 nút Chuông thông báo toàn cục (Popover)** cố định trên thanh công cụ đầu trang xuyên suốt mọi màn hình.
* **Release 2 (Kế hoạch — `IMP-32`):** Tự động đối sánh việc làm mới đăng với `CandidateProfile` đang hoạt động và gửi thông báo `JOB_ALERT` khi độ phù hợp đạt ngưỡng cao.

### 7.7. Phân tích năng lực Hybrid 2 tầng & tạo tài liệu chuẩn ATS `[Release 1 (IMP-14B Done) & Release 1.5 (IMP-14C) & Release 2]`
* **Đánh giá độ phù hợp & bằng chứng thực tế (`AG-12` — Đã triển khai):**
  * Tính điểm tất định `0–100` (55% Required Skills + 20% Preferred Skills + 15% Role/Domain + 10% Readiness) kết hợp so khớp phân bậc 3 tầng (Exact `1.0`, Umbrella Category `0.95`, Sibling Equivalence `0.70`).
  * Đối chiếu thực tế các mục `projects` và `experiences` trong hồ sơ với yêu cầu JD để sinh `evidence_mappings` và `interview_talking_points`.
* **Phân tích khoảng cách kỹ năng & lộ trình bắc cầu (`AG-13` — Đã triển khai):**
  * Quét mở rộng từ khóa công nghệ trong `job.description` (`EXTENDED_TECH_KEYWORDS` + Open Taxonomy Cache), tự động hạ cấp độ nghiêm trọng cho kỹ năng có thể chuyển đổi tương đương (`sibling`).
  * Cung cấp cho mỗi lỗ hổng kỹ năng: nền tảng ứng viên đã sở hữu (`existing_foundation`), chiến lược chuyển tiếp (`bridge_strategy`), gợi ý nâng cấp dự án sẵn có (`project_upgrade_suggestion`) và ý tưởng dự án tổng hợp (`capstone_project_idea`).
* **So sánh đa công việc theo ma trận đánh đổi (`AG-14` — Đã triển khai):**
  * Đối chiếu 2–5 công việc cùng lúc; tính danh sách kỹ năng mở rộng tiềm năng **`growth_skills`** (gồm `preferred_skills` chưa đạt và các kỹ năng thiếu có nền tảng bắc cầu) cùng xác suất trúng tuyển ngắn hạn (`immediate_win_probability`).
  * Tách bạch khuyến nghị `best_immediate_fit` (phù hợp nộp ngay) và `best_long_term_growth` (đòn bẩy phát triển dài hạn theo `len(growth_skills) * 12 + score * 0.5`) kèm kế hoạch hành động (`application_strategy`).
* **Làm giàu ngữ nghĩa Tầng 2 (`_enrich_with_llm`) — Đã triển khai:** Tích hợp `with_structured_output` làm sâu sắc câu từ giải thích, đồng thời khóa bất biến các giá trị số/tập kỹ năng/ranking từ Tầng 1 và fallback tức thì về `hybrid_deterministic` nếu LLM không khả dụng hoặc lỗi.
* **Động cơ tạo CV chuẩn ATS thực thụ (`AG-17` — Đã có khung, nâng cấp toàn diện ở `IMP-14C`):**
  * *Đã có:* Tạo bản thảo CV Markdown từ hồ sơ, mô tả ngôn ngữ tự nhiên hoặc kết hợp theo công việc mục tiêu; xem trước, sao chép và tải file `.md`.
  * *Nâng cấp ở `IMP-14C`:* Loại bỏ hoàn toàn emoji khỏi tiêu đề mục, ép chuẩn cấu trúc đơn cột parser-safe, thực thi **Zero-Fabrication** (tách kỹ năng thiếu sang `missing_keywords_warnings`), viết lại kinh nghiệm theo công thức XYZ/STAR (chỉ dùng placeholder `[X]%` khi thiếu số liệu) và trả kèm báo cáo kiểm định `ats_compliance_report`.
* **Tạo Cover Letter & tin nhắn tiếp cận (`IMP-29` — Kế hoạch Release 2):** Biên soạn thư ứng tuyển và tin nhắn LinkedIn/Email cá nhân hóa theo dự án thật và JD mục tiêu.

### 7.8. Hệ thống `Chatbot AI` Multi-Agent, an toàn HITL & Smart Job Resolver `[Release 1 & Release 1.5 & Release 2]`
* **Kiến trúc LangGraph Multi-Agent (Đã triển khai):**
  * Nút điều phối **`supervisor`** kết hợp 5 tác tử/nút thực thi: **`job_search`** (tìm kiếm việc làm), **`analysis`** (chấm Match, Skill Gap, Compare, CV Draft), **`write_db_agent`** (xem/lưu/hủy lưu job, cập nhật Profile), **`clarify`** (hỏi làm rõ tiêu chí thiếu) và **`responder`** (tổng hợp phản hồi), kèm giới hạn `hops < 6`.
  * Tối ưu chi phí & độ trễ: **Tier-0 Regex/Slash Command Pre-Router** (`/search`, `/match`, `/gap`, `/compare`, `/cv`, `/profile`, `/saved`, `/memory`, `/clear`, `/help`), **Direct Worker-to-Responder Fast Edge** khi `is_multi_intent = False`, **Compact Tool Payload Projection** (tối đa 5 job, snippet $\le 150$ ký tự), và **Multi-Provider LLM Abstraction** (`gemini`, `openai`, `openrouter`, `anthropic`, `groq`, `mistral`, `mock`).
* **An toàn can thiệp con người (HITL Safety — Đã triển khai):**
  * Mọi thao tác làm thay đổi dữ liệu DB trong hội thoại (`save_job`, `unsave_job`, `update_user_profile_by_id`) bắt buộc phải dừng tại `interrupt()` trong `write_db_agent` để hiển thị thẻ xác nhận, chỉ thực thi khi người dùng phê duyệt qua `POST /api/v1/agent/resume`.
* **Bộ nhớ 3 tầng & cô lập tài khoản (Đã triển khai):** Bắt buộc đăng nhập JWT cho toàn bộ `Chatbot AI`; phân tách `graph` có Checkpointer SQLite (khi có `thread_id`) và `stateless_graph` (khi gọi API không truyền `thread_id`); tự động trích xuất sở thích vào `PersistentLongTermStore` theo từng `user_id`.
* **Nâng cấp ưu tiên (`IMP-15B`, `IMP-23..26` — Release 1.5):**
  * `Smart Job Resolver`: Giải mã tham chiếu công việc theo 4 chế độ (công việc đang mở `active_job_id`, số thứ tự `#1..#5` trong phiên chat, tên công ty/vị trí gần đúng và danh sách chọn nhanh fallback).
  * `Artifact Passthrough` qua `graph.invoke`, LTM Cache TTL 60 giây, tóm tắt hội thoại bất đồng bộ và SSE Streaming `/agent/chat/stream`.
* **Tính năng hội thoại V2 (`IMP-30..31` — Release 2):** Phỏng vấn giả lập AI (`/interview` chấm điểm theo khung STAR dựa trên Skill Gap) và tư vấn phân vị lương.

### 7.9. Giao diện ứng dụng Web & trải nghiệm người dùng `[Release 1 — Đã triển khai]`
* **Ngôn ngữ thiết kế Modern SaaS:** Nền tảng React 19 + TypeScript + Vite; tông màu tối giản Trắng – Đen – Xám kết hợp xanh Navy `#2E51A2` và bảng màu ngữ nghĩa dịu (Emerald, Amber, Teal) cho cả **Light Mode** và **Dark Mode**; không dùng gradient neon, không hiệu ứng phát sáng hay thuật ngữ kỹ thuật nội bộ trên UI; viết hoa tự nhiên theo tiếng Việt chuẩn.
* **Khung ứng dụng đồng nhất:**
  * Sidebar điều hướng 5 màn hình chính (**Tổng quan**, **Tìm kiếm việc làm**, **Việc làm đã lưu**, **Quản lý CV**, **Hồ sơ năng lực**), nút chuyển Sáng/Tối và khu vực tài khoản.
  * **Thanh công cụ toàn cục cố định phía trên (`workspace-header-bar`):** Hiển thị ngữ cảnh màn hình đang mở, nút **Chuông thông báo (Popover)** duy nhất toàn hệ thống và nút **Mở / Ẩn `Chatbot AI`**.
* **Màn hình Tổng quan 2 chế độ (`OverviewView`):**
  * *Khi chưa đăng nhập:* Trang khám phá & giới thiệu gồm Hero tìm việc nhanh, quy trình 3 bước, gợi ý tìm nhanh và danh sách việc làm nổi bật từ hệ thống.
  * *Khi đã đăng nhập:* Bảng điều khiển cá nhân gồm 4 thẻ KPI ngữ nghĩa (*Độ hoàn thiện hồ sơ*, *Kỹ năng đã chuẩn hóa*, *Việc làm đã lưu*, *Hồ sơ CV đã lưu*), việc làm gợi ý kèm ước tính khớp sơ bộ và nút phân tích 1 chạm, checklist 6 tiêu chí hoàn thiện hồ sơ, phân bổ nhóm kỹ năng và danh sách việc làm đã lưu gần đây.
* **Trải nghiệm tương tác AI:** Ngăn **`Chatbot AI`** hỗ trợ menu tự động gợi ý `/` và `@job`, thẻ kết quả phân tích tương tác trực quan (hiển thị `evidence_mappings`, `bridge_strategy`, `capstone_project_idea`, `tradeoff_analysis`), thẻ xác nhận thao tác HITL (`PendingActionCard`) và bảng xem/xóa bộ nhớ dài hạn.

### 7.10. Phân hệ quản trị hệ thống, RBAC & giám sát vận hành `[Release 2 — Đã hoàn tất đặc tả]`
Chi tiết tại [spec-admin-portal-and-rbac.md](file:///d:/JobAgent/docs/specs/spec-admin-portal-and-rbac.md):
* Phân quyền RBAC 2 cấp (`USER`/`ADMIN`), chống tự khóa/tự hạ quyền và luôn duy trì tối thiểu 1 Admin hoạt động.
* Admin Dashboard KPI, Quản lý người dùng (tôn trọng quyền riêng tư), Quản lý kho việc làm (nhập hàng loạt, ẩn/hết hạn, phát hiện & gộp job trùng), Giám sát & xử lý lại CV lỗi, Telemetry `Chatbot AI` nội bộ (`ai_agent_logs`, HITL rate, feedback), Quản trị kỹ năng tự học `AI_EXTRACTED` & đồng bộ Lightcast, Notification Broadcast (`SYSTEM`) và Cấu hình hệ thống động Hybrid (`system_configs`) kèm `audit_logs`.

---

## 8. Hành trình người dùng cốt lõi (Core user journey)

```text
Người dùng truy cập JobAgent
  │
  ├── 1. Màn hình Tổng quan (Mặc định)
  │       ├── [Chưa đăng nhập] Tìm việc nhanh, xem quy trình 3 bước & việc làm nổi bật (Chatbot AI yêu cầu đăng nhập)
  │       └── [Đã đăng nhập] Xem 4 KPI cá nhân, việc làm gợi ý sát hồ sơ & checklist sẵn sàng
  │
  ├── 2. Đăng nhập / Đăng ký (JWT Auth)
  │
  ├── 3. Quản lý CV & Chuẩn hóa Hồ sơ năng lực
  │       ├── Tải lên nhiều CV (PDF/DOCX) ──> Chọn đồng bộ sang Profile hoặc chỉ lưu file
  │       ├── Chỉnh sửa trực tiếp CandidateProfile độc lập (Xóa CV không làm mất Profile)
  │       └── Xem phân bổ kỹ năng đã chuẩn hóa qua Open AI/IT Taxonomy
  │
  ├── 4. Tìm kiếm & Theo dõi Việc làm
  │       ├── Tìm theo bộ lọc UI, nút "Điền tiêu chí từ hồ sơ" hoặc lệnh /search
  │       ├── Xem chi tiết JD (Slide-over), Lưu / Hủy lưu công việc
  │       └── Quản lý danh sách đã lưu (Ghi chú cá nhân; Kanban trạng thái ở V2)
  │
  ├── 5. Phân tích Hybrid & So sánh Chiến lược (1 chạm trên UI hoặc Chatbot AI)
  │       ├── Đánh giá Match Score + Evidence Map dự án thật & gợi ý phỏng vấn (AG-12)
  │       ├── Phân tích Skill Gap + Lộ trình bắc cầu cá nhân hóa & Capstone Idea (AG-13)
  │       ├── So sánh 2–5 việc làm: Ngắn hạn (Immediate Fit) vs Dài hạn theo growth_skills (AG-14)
  │       └── Tạo bản thảo CV chuẩn ATS (AG-17; nâng cấp Validator ở IMP-14C)
  │
  ├── 6. Tương tác Chatbot AI an toàn
  │       ├── Gõ lệnh nhanh (/match, /gap, /cv, /compare) hoặc @job để tham chiếu công việc
  │       └── Xác nhận / Từ chối qua thẻ HITL trước khi AI thay đổi dữ liệu cá nhân
  │
  └── 7. Thông báo tập trung
          └── Theo dõi kết quả xử lý CV, thông báo hệ thống & Job Alert qua Chuông thông báo toàn cục
```

---

## 9. Quy tắc sản phẩm bất biến (Product rules)

* **Rule 1 — Tính độc lập giữa CV và Profile:** CV là tài liệu lưu trữ; `CandidateProfile` là thực thể dữ liệu độc lập thuộc sở hữu của User, không có khóa ngoại ràng buộc với bảng `CV`. Việc xóa bất kỳ CV nào tuyệt đối không làm mất hay ảnh hưởng đến Profile.
* **Rule 2 — Quyền kiểm soát cập nhật dữ liệu (UI & HITL Safety):** Khi upload CV, người dùng tự quyết định có đồng bộ sang Profile hay không. Trong hội thoại `Chatbot AI`, mọi thao tác làm thay đổi dữ liệu cá nhân (`save_job`, `unsave_job`, `update_user_profile_by_id`) **bắt buộc** phải dừng lại xin xác nhận (`interrupt()`) của người dùng trước khi thực thi vào database.
* **Rule 3 — Giới hạn 1 Profile mỗi tài khoản:** Mỗi người dùng sở hữu duy nhất 1 `CandidateProfile` chuẩn hóa.
* **Rule 4 — Bảo mật & cô lập dữ liệu và bộ nhớ AI:** Mỗi tài khoản chỉ đọc/ghi dữ liệu và bộ nhớ AI của chính mình theo `user_id`. Khách chưa đăng nhập bị chặn `HTTP 401` tại mọi endpoint `Chatbot AI`.
* **Rule 5 — Tiết kiệm tài nguyên cho truy vấn không phiên (`thread_id = None`):** Khi người dùng đã xác thực gọi API chat không truyền `thread_id`, hệ thống chạy `stateless_graph`, không ghi checkpoint rác vào SQLite và bảo vệ nhánh `clarify` không bị kẹt `interrupt()`.
* **Rule 6 — Minh bạch nguồn việc làm:** Mọi bản ghi việc làm phải bảo toàn nguồn gốc và liên kết đến tin tuyển dụng ban đầu.
* **Rule 7 — Chuẩn hóa Open Taxonomy & hoạt động độc lập offline-first:** Kỹ năng và chức danh trong Profile và Job được chuẩn hóa theo bộ danh mục mở từ bộ nhớ đệm RAM nội bộ; mọi tác vụ tìm kiếm, Match Score và Skill Gap không được phụ thuộc sống còn vào kết nối mạng tới Lightcast API hay LLM bên ngoài.
* **Rule 8 — Bảo mật quản trị & quyền riêng tư (Admin RBAC & Privacy):** Admin không được tự khóa hoặc tự hạ quyền chính mình, luôn duy trì tối thiểu 1 Admin hoạt động, chỉ tiếp cận metadata và log lỗi vận hành (không đọc tự do CV/hội thoại riêng tư), và mọi thao tác thay đổi phải ghi nhận vào `audit_logs`.
* **Rule 9 — Chống bịa đặt & tất định điểm số (Zero-Fabrication & Score Determinism):** Điểm số Match Score phải hoàn toàn tất định tại Tầng 1; hệ thống không tự ý đưa kỹ năng ứng viên chưa có vào CV (`IMP-14C`) hoặc `existing_foundation` (`IMP-14B`).

---

## 10. Yêu cầu phi chức năng (Non-functional requirements)

* **Hiệu năng & độ trễ:**
  * Phép tra cứu và chuẩn hóa kỹ năng qua In-Memory Taxonomy Cache đạt $O(1)$ ($< 1\text{ms}$/truy vấn).
  * Tầng 1 phân tích Match Score / Skill Gap / Trade-off hoàn thành tức thì ($< 50\text{ms}$ không tính độ trễ LLM), đảm bảo phản hồi mượt ngay cả khi chạy chế độ tất định.
* **Độ tin cậy & khả năng chịu lỗi (Resilience & Graceful Fallback):**
  * Nếu LLM không được cấu hình, hết hạn mức hoặc timeout, cả trích xuất CV, phân tích Hybrid 2 tầng (`analyze_match`, `analyze_skill_gap`, `compare_multiple_jobs`) và sinh bản thảo CV đều tự động fallback an toàn về chế độ Deterministic / Template mà không văng lỗi `500`.
  * Nếu Lightcast Open Skills API không cấu hình hoặc mất kết nối, `LightcastOpenSkillClient` chuyển sang `offline_seed_mode` và các nghiệp vụ ứng viên vẫn chạy 100% bình thường.
* **Bảo mật & toàn vẹn dữ liệu:** Mật khẩu băm `bcrypt`, xác thực Bearer JWT, phân tách quyền truy cập API theo `current_user.id`, xác nhận đầu vào qua Pydantic Schema.
* **Chuẩn mực giao diện & kiểm định kỹ thuật:**
  * Giao diện hỗ trợ đầy đủ Light & Dark Mode với độ tương phản rõ ràng, responsive trên màn hình desktop và tablet/mobile.
  * Trước khi hoàn tất thay đổi, Backend phải pass 100% bộ kiểm thử `pytest` (`49/49` test cases hiện tại) và Frontend phải biên dịch sạch `tsc -b && vite build`.

---

## 11. Chỉ số đo lường thành công & tiêu chuẩn đánh giá AI (Success metrics & evaluation KPIs)

| Nhóm chỉ số | Thước đo cụ thể | Hiện trạng / Ngưỡng mục tiêu |
| :--- | :--- | :--- |
| **Chất lượng mã nguồn & kiểm thử chức năng** | Tỷ lệ pass test Backend (`pytest`) & build Frontend (`tsc -b && vite build`) | **Backend `49/49` PASSED; Frontend build 0 lỗi** *(Đã kiểm chứng)* |
| **Tính tất định điểm Match Score** | Độ lệch chuẩn ($\sigma_{\text{score}}$) khi chạy lặp lại trên cùng Profile + JD | **$\sigma = 0.00$** *(Đã đạt & kiểm chứng qua unit test)* |
| **Độ tin cậy trích xuất bằng chứng & nền tảng** | Không bịa đặt kỹ năng ngoài hồ sơ trong `existing_foundation` & CV | **Groundedness 100%** ở Tầng 1 & Guard Tầng 2 *(100% pass ở `test_imp14b_*`)* |
| **Hiệu năng tối ưu Agent** | Giảm số lượt LLM & token đầu vào thông qua Direct Edge & Compact Payload | Cắt 1 lượt Supervisor LLM (~1.000 tokens/turn đơn ý định); giảm ~78% token `ToolMessage` search |
| **Đánh giá AI toàn diện V2 (`IMP-33`)** | Bộ Ragas Chatbot, Golden CV Benchmark & Thực nghiệm Ablation Study 4 biến thể | Faithfulness $\ge 0.90$, Answer Relevance $\ge 0.85$, CV Extraction F1 $\ge 0.88$, Hybrid Match Spearman $\rho \ge 0.90$, Skill Gap F1 $\ge 0.92$ |

---

## 12. Các thành phần phụ thuộc (Dependencies)

* **Backend Framework & ORM:** Python 3.13, FastAPI, SQLAlchemy ORM, Alembic, Pydantic v2.
* **Cơ sở dữ liệu:** SQLite (môi trường phát triển / kiểm thử + LangGraph `SqliteSaver`) / PostgreSQL (production với JSONB GIN index).
* **Hệ thống AI Multi-Agent:** LangGraph, LangChain Core, Persistent Long-Term Memory (`PersistentLongTermStore`), hỗ trợ đa nhà cung cấp LLM (`langchain-google-genai`, `langchain-openai`, `langchain-anthropic`, `langchain-groq`, `langchain-mistralai`, OpenRouter và chế độ `mock`).
* **Open Skills & Roles Taxonomy:** Dữ liệu seed đóng gói sẵn (`lightcast_open_skills_seed.json`, `modern_it_roles_seed.json`) nạp vào `TaxonomyService` In-Memory Cache + `LightcastOpenSkillClient` (tùy chọn OAuth2 scope `emsi_open` đồng bộ nền).
* **Trình phân tích tài liệu:** `pypdf` (PDF) và `python-docx` (DOCX).
* **Frontend Stack:** React 19, TypeScript, Vite, Lucide React Icons, CSS Design Tokens.

---

## 13. Ma trận phạm vi theo giai đoạn phát hành (Release scope matrix)

| Phân hệ / Năng lực | Release 1 *(Đã triển khai)* | Release 1.5 *(Ưu tiên tiếp theo)* | Release 2 *(Mở rộng V2 & Admin)* | Ngoài phạm vi *(Out of Scope)* |
| :--- | :--- | :--- | :--- | :--- |
| **Xác thực & Tài khoản** | Đăng ký, đăng nhập JWT, `/me`, cô lập dữ liệu | — | Phân quyền RBAC (`USER`/`ADMIN`), khóa/mở khóa user (`IMP-35..36`) | SSO doanh nghiệp phức tạp không cần thiết ở MVP |
| **Quản lý CV** | Upload nhiều PDF/DOCX, trích xuất Profile tùy chọn, xóa độc lập | — | Giám sát & xử lý lại CV lỗi ở Admin (`IMP-38`), Golden CV Eval (`IMP-33`) | Chỉnh sửa đồ họa PDF WYSIWYG trực tiếp |
| **Candidate Profile & Taxonomy** | 1 Profile/User, Open Taxonomy RAM Cache $O(1)$, tự học `AI_EXTRACTED` | — | Admin duyệt/gộp kỹ năng `AI_EXTRACTED` & đồng bộ Lightcast (`IMP-40`) | Phụ thuộc cứng vào Lightcast API tại runtime |
| **Tìm kiếm Việc làm** | Tìm đa tiêu chí, điền từ Profile, Single-SQL Taxonomy Search, Slide-over JD | — | Bulk import JSON/CSV, ẩn/hết hạn/gộp job trùng (`IMP-37`), Alert (`IMP-32`) | Tự động crawl không kiểm soát bản quyền / Cổng Recruiter |
| **Saved Jobs & Pipeline** | Lưu, hủy lưu, chặn trùng, ghi chú cá nhân | — | Kanban Pipeline 5 trạng thái (`IMP-28`) | Nộp đơn tự động (Auto-Apply Bot) |
| **Thông báo** | `CV_PARSED`, API CRUD, Chuông Popover toàn cục cố định đầu trang | — | Cảnh báo việc làm phù hợp (`JOB_ALERT`), Broadcast `SYSTEM` | Gửi SMS/Push ngoài Web |
| **Phân tích năng lực & Tạo CV** | `IMP-14B` (Match + Evidence Map, Deep Skill Gap + Bridge + Capstone, Compare `growth_skills`, LLM Structured Output + Fallback); Bản thảo CV Markdown (`AG-17`) | **True ATS CV Engine (`IMP-14C`):** Bỏ emoji header, Zero-Fabrication, XYZ/STAR, `ATSComplianceValidator` | Cover Letter & Cold Outreach (`IMP-29`), Ablation Study (`IMP-33`) | Tự bịa kinh nghiệm/kỹ năng ứng viên không có |
| **Chatbot AI (LangGraph)** | Supervisor + 5 nút (`job_search`, `analysis`, `write_db_agent`, `clarify`, `responder`), Direct Edge, Compact Payload, HITL `interrupt()`, 3-Tier Memory, Auth Gate 401 | **Smart Job Resolver (`IMP-15B`)**, Artifact Passthrough, LTM Cache 60s, Async Summary, SSE Streaming (`IMP-23..26`) | Mock Interview (`IMP-30`), Salary Advisor (`IMP-31`), AI Telemetry (`IMP-39`) | Tự động ghi DB bỏ qua xác nhận người dùng; mở chat ẩn danh không cần đăng nhập |
| **Giao diện Web (Frontend)** | React 19 UI (Light/Dark, `#2E51A2` + Emerald/Amber/Teal), Tổng quan 2 chế độ (Guest/User), Global Top Bar, Chatbot AI Drawer `/` & `@job` | UI hiển thị cảnh báo từ khóa thiếu & báo cáo điểm ATS (`IMP-14C`), luồng streaming SSE (`IMP-26`) | Bảng Kanban UI, Giao diện Mock Interview, Admin Portal `/admin/*` (`IMP-41`) | Ứng dụng di động Native (iOS/Android) |
