# Tóm tắt dự án: JobAgent — Nền tảng tìm kiếm việc làm & trợ lý sự nghiệp AI

- **Tài liệu:** `docs/Project brief.md`
- **Phiên bản:** 2.0
- **Cập nhật lần cuối:** 2026-11-20
- **Tài liệu liên kết:**
  - [Tài liệu yêu cầu sản phẩm (PRD.md)](file:///d:/JobAgent/docs/PRD.md)
  - [Kế hoạch triển khai tổng thể (IMPLEMENTATION_PLAN.md)](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
  - [Đặc tả chuẩn ATS & phân tích năng lực (ATS Standard & CV Tailoring Specification.md)](file:///d:/JobAgent/docs/ATS%20Standard%20&%20CV%20Tailoring%20Specification.md)

---

## 1. Tổng quan dự án (Executive overview)

**JobAgent** là nền tảng web kết hợp hệ thống **`Chatbot AI`** đa tác tử (Multi-Agent) hỗ trợ người tìm việc ngành công nghệ thông tin quản lý đa phiên bản CV, chuẩn hóa hồ sơ năng lực cá nhân (`CandidateProfile`), tìm kiếm cơ hội việc làm thông minh, phân tích mức độ phù hợp kèm bằng chứng thực tế từ dự án và soạn thảo bản thảo CV chuẩn hệ thống lọc hồ sơ tự động (ATS).

Khác với các trang tuyển dụng truyền thống chỉ tìm kiếm theo từ khóa rời rạc hoặc các chatbot AI tổng quát dễ bịa đặt kỹ năng và cho điểm cảm tính, JobAgent sử dụng **kiến trúc lai 2 tầng (2-Tier Hybrid Architecture)**:
1. **Tầng 1 — Động cơ tất định & chuẩn hóa kỹ năng mở (Deterministic Open Taxonomy & Evidence Engine):** Chấm điểm nhất quán, ánh xạ bằng chứng từ dự án/kinh nghiệm có thật và chuẩn hóa kỹ năng theo từ điển mở ($O(1)$ RAM Cache, hoạt động hoàn toàn nội bộ không phụ thuộc kết nối API bên ngoài).
2. **Tầng 2 — Tổng hợp ngữ nghĩa có kiểm soát (Grounded Structured LLM):** Làm giàu lập luận chuyên sâu, gợi ý câu chuyện phỏng vấn và thiết kế lộ trình học bắc cầu trên nền dữ liệu đã được Tầng 1 kiểm chứng.

---

## 2. Vấn đề thực tế cần giải quyết (Real-world pain points)

Trên thị trường tuyển dụng hiện nay, sinh viên IT, người mới tốt nghiệp và kỹ sư phần mềm cấp độ junior/mid đang gặp phải **5 nỗi đau hiện hữu và trực diện**:

1. **Hội chứng "hố đen ATS" khi gửi một bản CV đại trà:**
   Ứng viên thường dùng chung một file CV cho hàng chục vị trí khác nhau, hoặc dùng mẫu CV nhiều cột, bảng biểu, icon trang trí khiến bộ phân tích cú pháp của các hệ thống ATS (Workday, Greenhouse, Lever, Taleo...) đọc sai cấu trúc và loại hồ sơ ngay từ vòng tự động mà ứng viên không hề hay biết.
2. **Lệch chuẩn tên kỹ năng và tìm kiếm việc làm phân mảnh:**
   Cùng một công nghệ nhưng CV và tin tuyển dụng (JD) viết khác nhau (ví dụ: `K8s` vs `Kubernetes`, `ReactJS 18` vs `React`, `PostgreSQL` vs `Relational Database` hay `MySQL`). Các thanh tìm kiếm truyền thống dựa trên chuỗi thô thường bỏ sót cơ hội phù hợp hoặc không nhận ra các kỹ năng có thể chuyển đổi tương đương.
3. **Bịa đặt kỹ năng, nhảy điểm cảm tính và lời khuyên sáo rỗng khi tự dùng chatbot phổ thông:**
   Khi tự sao chép CV và JD vào các chatbot LLM phổ thông (ChatGPT, Claude Web), ứng viên gặp 4 rủi ro lớn: hỏi hai lần ra hai mức điểm khác nhau; LLM tự ý nhồi thêm kỹ năng trong JD mà ứng viên chưa từng làm vào CV (trượt ngay khi phỏng vấn kỹ thuật); lời khuyên học kỹ năng thiếu còn chung chung; và phải nhập lại toàn bộ ngữ cảnh hồ sơ qua mỗi phiên mới.
4. **Quản lý đa phiên bản CV rời rạc và rủi ro mất dữ liệu hồ sơ gốc:**
   Người tìm việc thường có nhiều bản CV cho từng hướng (Backend, Fullstack, AI Engineer...), nhưng việc sửa hoặc xóa file CV trên các nền tảng thông thường dễ làm mất thông tin hồ sơ đã nhập, buộc phải thao tác lại từ đầu.
5. **Thiếu dữ liệu ra quyết định khi đứng giữa nhiều cơ hội việc làm:**
   Khi có trong tay 2–5 tin tuyển dụng tiềm năng, ứng viên khó đánh giá sự đánh đổi giữa **công việc khớp cao dễ trúng tuyển ngắn hạn** (*Immediate Fit*) và **công việc giúp mở rộng kỹ năng phát triển dài hạn** (*Long-Term Growth* theo `growth_skills`).

---

## 3. Điểm khác biệt cốt lõi (Value proposition)

| Tiêu chí so sánh | Cổng việc làm truyền thống | Chatbot LLM phổ thông | Nền tảng **JobAgent** |
| :--- | :--- | :--- | :--- |
| **Độ nhất quán khi chấm điểm** | Không hỗ trợ hoặc chỉ đếm từ khóa thô | Nhảy điểm cảm tính giữa các lần hỏi | **Tất định 100%** ở Tầng 1 ($\sigma = 0.00$), LLM chỉ làm giàu diễn giải |
| **Trung thực nội dung CV** | Ứng viên tự chỉnh sửa thủ công | Dễ tự ý nhồi kỹ năng từ JD vào CV | **Zero-Fabrication**: Bám sát hồ sơ thật, tách riêng từ khóa còn thiếu |
| **Hiểu ngữ nghĩa & chuyển đổi kỹ năng** | Khớp chuỗi cứng (bỏ sót `K8s`, `Postgres`) | Hiểu ngữ nghĩa nhưng không theo chuẩn nhất quán | **Phân bậc 3 tầng (1.0 / 0.95 / 0.70)** trên Open Taxonomy, hoạt động cả khi offline |
| **Khả năng hành động của Skill Gap** | Thường chỉ báo "thiếu X" | Khuyên chung chung "hãy học khóa học X" | **Lộ trình bắc cầu cá nhân hóa** từ nền tảng & dự án sẵn có của ứng viên |
| **An toàn thao tác & chi phí vận hành** | Không có trợ lý hội thoại | Không kiểm soát ghi DB, tốn token khi hỏi dài | **Xác nhận con người (HITL)** trước mọi thay đổi dữ liệu & kiến trúc tối ưu token |

---

## 4. Đối tượng người dùng mục tiêu (Target users)

- **Người dùng chính (Primary):** Sinh viên CNTT tìm kiếm vị trí thực tập, sinh viên mới tốt nghiệp (Fresh Graduate) và kỹ sư phần mềm cấp độ Junior/Mid cần chuẩn hóa hồ sơ và tối ưu tỷ lệ qua vòng lọc CV.
- **Người dùng thứ cấp (Secondary):** Kỹ sư đã có kinh nghiệm muốn chuyển sang vai trò công nghệ mới (ví dụ Backend chuyển sang Platform hoặc AI Engineer) và cần lộ trình học bắc cầu thực tế.
- **Quản trị viên hệ thống (`ADMIN` — giai đoạn vận hành):** Người kiểm duyệt kho việc làm, giám sát đường ống xử lý CV lỗi, theo dõi hiệu năng/lỗi/chi phí `Chatbot AI` và quản trị danh mục kỹ năng mở.

---

## 5. Phạm vi dự án phân tầng chuẩn (Tiered project scope)

### 5.1. In scope — Giai đoạn 1: Nền tảng lõi, phân tích hybrid & giao diện web *(Đã triển khai)*
- **Xác thực & cô lập dữ liệu:** Đăng ký, đăng nhập JWT (`/api/v1/auth/*`), cô lập tuyệt đối CV, hồ sơ, việc làm đã lưu, thông báo và bộ nhớ hội thoại theo từng `user_id`.
- **Quản lý đa phiên bản CV (PDF/DOCX):** Tải lên nhiều file CV, chọn đồng bộ hoặc giữ nguyên hồ sơ khi tải lên, xóa file CV không ảnh hưởng tới `CandidateProfile`.
- **Hồ sơ năng lực chuẩn hóa & Open AI/IT Taxonomy (`IMP-27`):** Mỗi tài khoản có 1 `CandidateProfile` duy nhất; chuẩn hóa kỹ năng/vai trò qua bộ nhớ đệm $O(1)$ từ dữ liệu seed đóng gói sẵn (Lightcast Open Skills + Modern IT Roles), tự học kỹ năng mới (`AI_EXTRACTED`), tìm kiếm việc làm bằng truy vấn Single-SQL và hoàn toàn độc lập với trạng thái API bên ngoài.
- **Phân tích năng lực Hybrid 2 tầng (`IMP-14B`):**
  - *Đánh giá độ phù hợp (`AG-12`):* Điểm tất định (55/20/15/10), trích xuất bằng chứng thực tế từ `projects`/`experiences` (`evidence_mappings`) và gợi ý điểm nhấn phỏng vấn.
  - *Phân tích khoảng cách kỹ năng (`AG-13`):* Quét sâu mô tả JD, áp dụng hạ cấp tương đương nhóm, thiết kế lộ trình bắc cầu (`existing_foundation`, `bridge_strategy`, `project_upgrade_suggestion`) và đề xuất dự án nâng cấp (`capstone_project_idea`).
  - *So sánh nhiều công việc (`AG-14`):* Ma trận đánh đổi giữa cơ hội trúng tuyển ngắn hạn (`best_immediate_fit`) và tiềm năng mở rộng năng lực dài hạn (`best_long_term_growth` theo `growth_skills`).
  - *Bổ trợ ngữ nghĩa Tầng 2:* Hỗ trợ `with_structured_output` và tự động lùi về Tầng 1 (`hybrid_deterministic`) khi chạy offline hoặc LLM gặp sự cố.
- **Bản thảo CV chuẩn hóa bước đầu (`AG-17`), Việc làm đã lưu & Thông báo toàn cục:** Sinh bản thảo CV Markdown theo hồ sơ hoặc mô tả tự nhiên; lưu/hủy lưu việc làm; thanh công cụ thông báo toàn cục cố định trên mọi màn hình.
- **`Chatbot AI` đa tác tử (LangGraph):** Điều phối 6 nút (`supervisor`, `job_search`, `analysis`, `write_db_agent`, `clarify`, `responder`), lệnh tắt Tier-0 (`/search`, `/match`, `/gap`, `/compare`, `/cv`), chặn xác nhận HITL (`interrupt`/`resume`) trước khi ghi DB, bộ nhớ 3 tầng và cô lập Guest Stateless.
- **Giao diện ứng dụng Web (React 19, TypeScript, Vite):** Thiết kế Modern SaaS tối giản Trắng – Đen – Xám kết hợp xanh Navy `#2E51A2` và bảng màu ngữ nghĩa dịu (Emerald, Amber, Teal) hỗ trợ cả chế độ Sáng/Tối; bao gồm màn hình **Tổng quan** 2 chế độ (Chưa đăng nhập / Bảng điều khiển cá nhân), Tìm kiếm việc làm, Việc làm đã lưu & So sánh, Quản lý CV, Hồ sơ năng lực và Ngăn `Chatbot AI` có gợi ý `/` & `@job`.

### 5.2. In scope — Giai đoạn 1.5: Hoàn thiện chất lượng lõi *(Ưu tiên triển khai tiếp)*
- **Động cơ CV chuẩn ATS thực thụ & Bộ kiểm định `ATSComplianceValidator` (`IMP-14C`):** Gỡ bỏ toàn bộ icon/emoji khỏi tiêu đề mục CV, khóa tuyệt đối việc nhồi kỹ năng thiếu (tách sang `missing_keywords_warnings`), viết lại kinh nghiệm theo công thức XYZ/STAR và trả kèm báo cáo điểm kiểm định ATS.
- **Bộ phân giải tham chiếu việc làm thông minh (`IMP-15B`):** Cho phép tham chiếu `/match`, `/gap`, `/cv` theo công việc đang mở trên màn hình (`active_job_id`), theo số thứ tự `#1..#5` của phiên chat, theo tên công ty/vị trí hoặc gợi ý chọn nhanh khi thiếu ngữ cảnh.
- **Tối ưu đường ống AI (`IMP-23..26`):** Đồng bộ artifact có cấu trúc qua `graph.invoke`, bộ nhớ đệm LTM TTL 60 giây, tóm tắt hội thoại bất đồng bộ sau lượt trả lời và truyền phản hồi thời gian thực qua SSE Streaming.

### 5.3. In scope — Giai đoạn 2: Mở rộng V2, đánh giá AI & phân hệ quản trị *(Đã hoàn tất đặc tả)*
- **Bộ công cụ ứng tuyển nâng cao (`IMP-28..32`):** Bảng Kanban theo dõi tiến trình (`SAVED` $\rightarrow$ `APPLIED` $\rightarrow$ `INTERVIEWING` $\rightarrow$ `OFFERED`/`REJECTED`), tạo Cover Letter & tin nhắn tiếp cận, phỏng vấn giả lập AI (chấm điểm theo khung STAR), tư vấn phân vị lương và cảnh báo việc làm mới khớp cao tự động (`JOB_ALERT`).
- **Đánh giá chất lượng AI & đóng gói vận hành (`IMP-33..34`):** Bộ test chuẩn Ragas, benchmark trích xuất CV, thực nghiệm Ablation Study chứng minh mô hình lai vượt trội LLM thuần, và cấu hình `docker-compose.yml`.
- **Phân hệ quản trị Admin Portal & RBAC (`IMP-35..41`):** Phân quyền `USER`/`ADMIN`, Admin Dashboard KPI, quản lý User/Job (gộp job trùng)/CV lỗi, giám sát telemetry AI (`ai_agent_logs`, HITL, feedback), quản trị kỹ năng `AI_EXTRACTED` và cấu hình hệ thống.

### 5.4. Out of scope (Ngoài phạm vi hệ thống)
- **Không làm bot tự động nộp đơn hàng loạt (No Auto-Apply Bot):** Hệ thống chỉ chuẩn bị tài liệu ứng tuyển và mở liên kết gốc để ứng viên chủ động nộp hồ sơ, tránh gửi hồ sơ rác.
- **Không tự động gửi email hoặc tin nhắn tới nhà tuyển dụng:** Chỉ tạo bản nháp để người dùng kiểm duyệt trước khi gửi.
- **Không xây dựng cổng tuyển dụng hai chiều cho doanh nghiệp (Recruiter ATS Portal).**
- **Không lưu lịch sử hội thoại hoặc bộ nhớ dài hạn cho khách chưa đăng nhập (`Guest Isolation`).**

---

## 6. Kết quả kỳ vọng & tiêu chí đo lường thành công (Expected outcomes & success metrics)

| Khía cạnh | Tiêu chí thành công cụ thể | Trạng thái / Mục tiêu |
| :--- | :--- | :--- |
| **Tính nhất quán điểm số** | Độ lệch điểm Match Score trên cùng cặp hồ sơ – JD ở mọi chế độ | **$\sigma = 0.00$** *(Đã đạt ở Tầng 1)* |
| **Trung thực dữ liệu (Zero-Fabrication)** | Không tự ý đưa kỹ năng ngoài hồ sơ vào `existing_foundation` hoặc CV | **100% có căn cứ kiểm chứng** |
| **Hiệu năng tra cứu & chịu lỗi** | Chuẩn hóa Open Taxonomy trong RAM; không fail khi mất mạng/thiếu LLM hoặc thiếu Lightcast API | **$< 1\text{ms}$ / từ khóa; Graceful fallback 100%** |
| **An toàn thao tác AI (HITL)** | Mọi thao tác ghi DB qua chat đều tạm dừng xin xác nhận của người dùng | **100% bắt buộc qua `interrupt()`** |
| **Cổng chất lượng mã nguồn** | Kiểm thử tự động Backend & biên dịch Frontend TypeScript/Vite | **Backend `49/49` tests PASS; Frontend build 0 lỗi** |
| **Chuẩn mực đánh giá V2 (Ragas/Ablation)** | Faithfulness chatbot, F1 trích xuất CV và thực nghiệm đối chứng mô hình lai | **Faithfulness $\ge 0.90$; Skill Gap F1 $\ge 0.92$** *(Giai đoạn 2)* |

---

## 7. Ràng buộc cốt lõi & rủi ro cần kiểm soát

1. **Cô lập dữ liệu tuyệt đối:** Không rò rỉ dữ liệu CV, hồ sơ, thông báo hay bộ nhớ hội thoại giữa các tài khoản hoặc từ phiên Guest.
2. **Độc lập dữ liệu hồ sơ với file CV:** Xóa file CV không làm thay đổi hay xóa `CandidateProfile`.
3. **Vận hành độc lập trước biến động dịch vụ ngoài:** Không để lỗi kết nối Lightcast API hoặc giới hạn rate limit của LLM làm gián đoạn luồng tìm việc, tính Match Score hay phân tích Skill Gap của người dùng.
4. **Quyền riêng tư quản trị:** Ở giai đoạn Admin Portal, quản trị viên chỉ tiếp cận metadata vận hành và log lỗi để xử lý sự cố, không đọc tự do nội dung CV hoặc hội thoại riêng tư của ứng viên.
