# **Functional Requirements**

## **AI Job Search & Career Assistant**

---

## **1. Quy ước Định danh Yêu cầu (Requirement Conventions)**

Mỗi yêu cầu chức năng trong tài liệu được định danh duy nhất theo cấu trúc:
* **FR-XXX** (Functional Requirement - Số thứ tự 3 chữ số).
* Mức độ ưu tiên của yêu cầu:
  * **[MUST]** — Yêu cầu bắt buộc hệ thống phải đáp ứng.
  * **[SHOULD]** — Yêu cầu khuyến nghị nên có nhằm hoàn thiện trải nghiệm người dùng.
  * **[MAY]** — Yêu cầu nâng cao hoặc tùy chọn mở rộng của hệ thống.

---

## **2. Nhóm Yêu cầu Xác thực & Quản lý Người dùng (Authentication & User Management)**

### **FR-001 — Đăng ký Tài khoản (User Registration) [MUST]**
Hệ thống phải cho phép người dùng đăng ký tài khoản mới bằng email và mật khẩu hợp lệ. Hệ thống phải đảm bảo email là duy nhất trên toàn hệ thống và mật khẩu được mã hóa an toàn (băm mật khẩu bằng thuật toán an toàn) trước khi lưu trữ vào cơ sở dữ liệu.

### **FR-002 — Đăng nhập & Xác thực Token (User Login & Token Authentication) [MUST]**
Hệ thống phải xác thực thông tin đăng nhập của người dùng và phát hành bộ JSON Web Token (Access Token và Refresh Token) để bảo mật và duy trì các phiên làm việc tiếp theo.

### **FR-003 — Xác định Danh tính Người dùng Hiện tại (Current User Identification) [MUST]**
Hệ thống phải cung cấp thông tin tài khoản người dùng đang đăng nhập dựa trên token xác thực được gửi kèm qua header HTTP (`Authorization: Bearer <token>`).

### **FR-004 — Phân quyền & Cô lập Dữ liệu (Data Isolation & Authorization) [MUST]**
Hệ thống phải đảm bảo cơ chế kiểm soát truy cập và cô lập dữ liệu nghiêm ngặt: mỗi người dùng chỉ có quyền truy cập, chỉnh sửa và xóa các tài nguyên (CV, Candidate Profile, danh sách Saved Jobs) thuộc sở hữu của chính mình.

---

## **3. Nhóm Yêu cầu Quản lý CV (CV Management)**

### **FR-005 — Tải lên Nhiều CV (Multi-CV Upload) [MUST]**
Hệ thống phải cho phép người dùng tải lên và lưu trữ nhiều file CV khác nhau trong cùng một tài khoản. Hệ thống hỗ trợ các định dạng tệp phổ biến gồm: `PDF` và `DOCX`.

### **FR-006 — Tùy chọn Cập nhật Hồ sơ khi Tải CV (Profile Update Option on Upload) [MUST]**
Khi người dùng tải lên một CV mới, hệ thống phải cung cấp tùy chọn rõ ràng cho phép người dùng quyết định:
* Có cập nhật dữ liệu Candidate Profile của mình dựa trên nội dung trích xuất từ CV mới hay không.
* Nếu người dùng chọn không cập nhật, hệ thống chỉ lưu trữ file CV vào danh sách quản lý mà không ghi đè dữ liệu Profile hiện tại.

### **FR-007 — Kiểm tra Tính Hợp lệ của File (File Validation) [MUST]**
Hệ thống phải kiểm tra tính hợp lệ của file tải lên trước khi xử lý, bao gồm: kiểm tra phần mở rộng định dạng file, giới hạn dung lượng tối đa cho phép (tối đa 10MB) và khả năng trích xuất nội dung văn bản từ file.

### **FR-008 — Lưu trữ Tệp & Metadata CV (CV Storage & Metadata) [MUST]**
Hệ thống phải lưu trữ an toàn file CV vật lý tại hệ thống tệp lưu trữ và ghi nhận metadata vào cơ sở dữ liệu (tên file gốc, đường dẫn lưu trữ, dung lượng, định dạng tệp, trạng thái xử lý).

### **FR-009 — Theo dõi Trạng thái Xử lý CV (CV Processing Status) [MUST]**
Hệ thống phải theo dõi và phản hồi trạng thái xử lý theo chu trình sống của từng CV:
* `UPLOADED` — Tệp đã được tải lên thành công.
* `PROCESSING` — Hệ thống đang phân tích và trích xuất nội dung.
* `COMPLETED` — Đã hoàn tất xử lý và trích xuất dữ liệu.
* `FAILED` — Quá trình phân tích tệp gặp lỗi.

### **FR-010 — Xem Danh sách CV (CV Listing) [MUST]**
Hệ thống phải cho phép người dùng xem danh sách toàn bộ các file CV đã tải lên trong tài khoản của mình kèm thông tin chi tiết: tên file, ngày giờ tải lên, dung lượng và trạng thái xử lý.

### **FR-011 — Xóa CV (CV Deletion) [MUST]**
Hệ thống phải cho phép người dùng xóa bất kỳ file CV nào trong danh sách của mình khỏi hệ thống tệp lưu trữ và xóa bản ghi metadata tương ứng trong cơ sở dữ liệu.

### **FR-012 — Bảo toàn Dữ liệu Profile khi Xóa CV (Profile Preservation on CV Deletion) [MUST]**
Hệ thống phải đảm bảo việc xóa một hoặc toàn bộ file CV hoàn toàn không làm ảnh hưởng, không chỉnh sửa và không xóa bỏ dữ liệu Candidate Profile của người dùng, do Candidate Profile là thực thể độc lập với tệp CV.

---

## **4. Nhóm Yêu cầu Quản lý Hồ sơ Ứng viên (Candidate Profile Management)**

### **FR-013 — Hồ sơ Ứng viên Duy nhất (Single Candidate Profile per User) [MUST]**
Hệ thống phải đảm bảo mỗi người dùng có duy nhất một bản ghi Candidate Profile gắn kết chặt chẽ với tài khoản người dùng (`user_id`).

### **FR-014 — Chuẩn hóa Dữ liệu Hồ sơ Ứng viên theo Open AI/IT Taxonomy (Structured Candidate Profile Data) [MUST]**
Candidate Profile phải được cấu trúc và chuẩn hóa với các trường thông tin:
* Tóm tắt mục tiêu nghề nghiệp (Summary)
* Vị trí / chức danh mong muốn (Target roles): Chuẩn hóa qua danh mục vai trò mở mới độc lập (**Modern AI & IT Roles Taxonomy**, vd: "AI Engineer", "MLOps Engineer", "Prompt Engineer", "Backend Developer").
* Học vấn (Educations)
* Kỹ năng chuyên môn, công cụ & kỹ năng mềm (Skills): Mỗi kỹ năng bắt buộc phải được chuẩn hóa qua bộ dữ liệu mở **Lightcast Open Skills & AI Tech Taxonomy** thành đối tượng có cấu trúc:
  * `name`: Tên kỹ năng hiển thị nguyên bản (vd: "React.js", "K8s", "LangGraph").
  * `canonical_name`: Tên chuẩn hóa (vd: "react", "kubernetes", "langgraph").
  * `taxonomy_id`: Mã định danh mở (vd: Lightcast Skill ID, nếu có).
  * `category_id`: Mã nhóm phân cấp công nghệ (vd: `ai_machine_learning`, `web_frameworks`).
  * `is_hot_tech`: Cờ đánh dấu công nghệ đang được thị trường săn đón (Hot Technology).
  * `category`: Phân loại kỹ năng (`technical` hoặc `soft`).
  * `level`: Cấp độ thành thạo (`beginner`, `intermediate`, `advanced`).
* Kinh nghiệm làm việc (Experiences)
* Dự án nổi bật (Projects)
* Chứng chỉ nghề nghiệp (Certifications)
* Ngoại ngữ (Languages)

### **FR-015 — Trích xuất Dữ liệu CV vào Profile & Chuẩn hóa Open Taxonomy (Extraction & Taxonomy Normalization) [MUST]**
Khi người dùng tải lên CV kèm tùy chọn cập nhật hồ sơ (hoặc chủ động yêu cầu phân tích từ một CV cụ thể), hệ thống phải tự động bóc tách các thông tin có cấu trúc từ văn bản CV. Toàn bộ kỹ năng và chức danh trích xuất được phải chạy qua bộ chuẩn hóa Hybrid (tra cứu In-memory Taxonomy Cache trước ở tốc độ $O(1)$; nếu gặp kỹ năng/công cụ AI mới chưa có trong từ điển, tự động dùng LLM trích xuất `canonical_name`, ghi nhận nguồn `AI_EXTRACTED` vào bảng `taxonomy_skills` / `taxonomy_aliases` và nạp vào RAM on-the-fly để tái sử dụng) trước khi điền vào bản ghi Candidate Profile của người dùng.

### **FR-016 — Xem & Chỉnh sửa Thủ công Profile (Candidate Profile Review & Manual Update) [MUST]**
Hệ thống phải cho phép người dùng xem chi tiết toàn bộ hồ sơ hiện tại và trực tiếp chỉnh sửa thủ công bất kỳ trường thông tin nào vào bất kỳ thời điểm nào mà không bắt buộc phải tải lên CV mới. Khi người dùng nhập thêm kỹ năng hoặc vị trí mới, hệ thống tự động chuẩn hóa theo danh mục Open Taxonomy.

### **FR-017 — Tính Độc lập của Hồ sơ (Profile Independence) [MUST]**
Bản ghi Candidate Profile không phụ thuộc khóa ngoại cứng vào bất kỳ file CV cụ thể nào trong cơ sở dữ liệu, đảm bảo vòng đời dữ liệu của Profile hoạt động độc lập và ổn định.

---

## **5. Nhóm Yêu cầu Tìm kiếm & Chi tiết Việc làm (Job Search & Details)**

### **FR-018 — Tìm kiếm Việc làm Đa tiêu chí (Criteria-Based Job Search) [MUST]**
Hệ thống phải cho phép người dùng tìm kiếm danh sách việc làm dựa trên các tiêu chí lọc linh hoạt:
* Vị trí / Chức danh / Từ khóa (Target Role / Keyword)
* Địa điểm làm việc (Location: Hà Nội, TP.HCM, Đà Nẵng, v.v.)
* Mức kinh nghiệm (Experience Level: Intern, Fresher, Junior, Mid, Senior)
* Hình thức làm việc (Employment Type: Full-time, Part-time, Remote, Hybrid)
* Kỹ năng yêu cầu (Skills)
* Mức lương (Salary Range & Currency: `min_salary`, `max_salary`, `salary_currency` tách biệt theo `VND` hoặc `USD`, không tự quy đổi chéo tỷ giá, loại bỏ tin *"Thỏa thuận"* khi đang bật bộ lọc lương và kiểm tra hợp lệ `min_salary <= max_salary`)

### **FR-043 — Chuẩn hóa Query Kỹ năng/Chức danh & Tối ưu Truy vấn Đơn SQL (Open Taxonomy Normalization & Single-SQL Search) [MUST]**
Hệ thống phải giải quyết triệt để vấn đề truy vấn SQL tốn kém nhiều lần khi tìm kiếm việc làm:
* **Pre-parse & Canonicalize tại Backend:** Khi người dùng nhập chuỗi tìm kiếm tự do (hoặc qua Agent), hệ thống bóc tách các từ khóa kỹ năng và chức danh rồi ánh xạ ngay lập tức sang `canonical_name` thông qua **In-memory Taxonomy Cache** (ví dụ: người dùng gõ "cần tuyển dev reactjs hoặc k8s" -> bóc tách `['react', 'kubernetes']`).
* **Truy vấn SQL Đơn lẻ (Single-SQL Execution):** Sau khi chuẩn hóa, hệ thống chỉ phát sinh duy nhất **1 câu truy vấn SQL** với điều kiện lọc mảng chỉ mục JSONB (`jobs.required_skills @> ...` hoặc toán tử `?|` trên mảng canonical skills), tuyệt đối không chạy nhiều vòng lặp truy vấn `ILIKE` quét toàn bảng.

### **FR-019 — Tìm kiếm Việc làm Tự động từ Profile (Profile-Driven Job Search) [SHOULD]**
Hệ thống phải hỗ trợ tính năng tự động trích xuất các tiêu chí phù hợp từ Candidate Profile của người dùng (như vị trí mục tiêu, danh mục kỹ năng chính) để điền nhanh vào bộ lọc tìm kiếm việc làm chỉ với một thao tác.

### **FR-020 — Phân trang Kết quả Tìm kiếm (Paginated Job Results) [MUST]**
Hệ thống phải hỗ trợ phân trang kết quả tìm kiếm với các tham số điều khiển (`page`, `page_size`, `total_items`, `total_pages`), đảm bảo tốc độ phản hồi nhanh khi danh mục việc làm lớn.

### **FR-021 — Xử lý Kết quả Tìm kiếm Rỗng (Empty Search Handling) [MUST]**
Khi không có công việc nào thỏa mãn đầy đủ các tiêu chí lọc, hệ thống phải thông báo trạng thái không có kết quả rõ ràng và chủ động đưa ra các gợi ý giúp người dùng nới lỏng hoặc mở rộng bộ lọc tìm kiếm.

### **FR-022 — Xem Chi tiết Tin Tuyển dụng (Job Detail Inspection) [MUST]**
Hệ thống phải hiển thị đầy đủ thông tin chi tiết của một tin tuyển dụng bao gồm: tiêu đề vị trí, tên công ty, địa điểm, hình thức làm việc, mức lương (nếu có), mô tả chi tiết công việc (Job Description), danh sách kỹ năng bắt buộc, kỹ năng ưu tiên, yêu cầu kinh nghiệm, nguồn tin và liên kết ứng tuyển gốc (Job URL).

---

## **6. Nhóm Yêu cầu Quản lý Việc làm Đã lưu (Saved Jobs Management)**

### **FR-023 — Lưu Việc làm Quan tâm (Save Job) [MUST]**
Hệ thống phải cho phép người dùng đã xác thực lưu bất kỳ việc làm nào vào danh sách theo dõi cá nhân từ trang tìm kiếm hoặc trang chi tiết công việc.

### **FR-024 — Ngăn chặn Lưu Trùng lặp (Duplicate Prevention) [MUST]**
Hệ thống phải ngăn chặn việc người dùng lưu trùng lặp một công việc nhiều lần thông qua ràng buộc duy nhất `UNIQUE(user_id, job_id)` trong cơ sở dữ liệu và phản hồi trạng thái hợp lý trên giao diện.

### **FR-025 — Hủy Lưu Việc làm (Unsave Job) [MUST]**
Hệ thống phải cho phép người dùng nhanh chóng gỡ bỏ công việc ra khỏi danh sách việc làm đã lưu.

### **FR-026 — Xem Danh sách Việc làm Đã lưu (Saved Jobs Listing) [MUST]**
Hệ thống phải cung cấp danh sách toàn bộ các việc làm mà người dùng hiện tại đã lưu kèm thông tin tóm tắt của công việc, thời gian lưu và hỗ trợ phân trang danh sách.

### **FR-040 — Quản lý Trạng thái Tiến trình Ứng tuyển (Application Pipeline Tracking) [SHOULD]**
Hệ thống phải cho phép người dùng cập nhật và theo dõi vòng đời ứng tuyển của từng việc làm đã lưu (`SAVED` $\rightarrow$ `APPLIED` $\rightarrow$ `INTERVIEWING` $\rightarrow$ `OFFERED` / `REJECTED`), kèm theo ghi chú cá nhân (`notes`) và thời gian ứng tuyển (`applied_at`), thông qua giao diện quản lý hoặc ra lệnh trực tiếp cho AI Agent (`AG-19`).

---

## **7. Nhóm Yêu cầu Phân tích & So khớp Năng lực (AI Matching & Career Analysis)**

### **FR-027 — So khớp & Chấm điểm Độ phù hợp CV ↔ Job theo Phân cấp Open Taxonomy (Candidate–Job Matching & Scoring) [SHOULD]**
Hệ thống phải hỗ trợ đối sánh nội dung giữa Candidate Profile (hoặc CV được chọn) với Job Description của vị trí tuyển dụng dựa trên danh mục kỹ năng & nghề nghiệp chuẩn hóa **Open AI/IT Taxonomy**:
* **Hierarchical Matching (Kỹ năng con match nhóm công nghệ cha):** Hệ thống không chỉ so khớp exact match tên chuỗi mà còn duyệt theo phân cấp nhóm công nghệ (ví dụ: JD yêu cầu nhóm kỹ năng cha `"database_systems"` hoặc `"ai_machine_learning"`, ứng viên có kỹ năng con `"PostgreSQL"`, `"LangGraph"` hoặc `"PyTorch"` vẫn được hệ thống ghi nhận là đáp ứng với trọng số điểm tương thích cao).
* Tính toán điểm số phần trăm phù hợp tổng thể (Match Score) và phân loại rõ ràng:
  * Danh sách kỹ năng và kinh nghiệm đáp ứng (Matched Skills / Strengths) kèm chú thích match trực tiếp hay match phân cấp cha-con (và cờ `is_hot_tech`).
  * Mức độ tương thích về cấp bậc kinh nghiệm và chức danh công việc (`taxonomy_roles`).

### **FR-028 — Phân tích Khoảng cách Kỹ năng & Khuyến nghị Lộ trình (Skill-Gap Analysis & Recommendations) [SHOULD]**
Hệ thống phải phân tích và chỉ ra các kỹ năng còn thiếu hoặc chưa đạt yêu cầu so với tin tuyển dụng (Missing Skills) sau khi đã loại trừ các kỹ năng con đã bao hàm, đồng thời cung cấp gợi ý khắc phục và định hướng lộ trình học tập 30/60/90 ngày cho ứng viên.

### **FR-029 — So sánh Đối sánh Nhiều Công việc (Multi-Job Comparison) [MAY]**
Hệ thống hỗ trợ tính năng so sánh trực quan từ 2 đến 5 công việc cùng lúc, đối chiếu về mức độ phù hợp, yêu cầu kỹ năng, chế độ đãi ngộ và môi trường làm việc để hỗ trợ ứng viên ra quyết định ứng tuyển tối ưu.

### **FR-036 — Tạo Bản nháp CV Chuẩn ATS, Cover Letter & Tin nhắn Ứng tuyển (ATS CV & Cover Letter Generation) [SHOULD]**
Hệ thống phải hỗ trợ tự động biên soạn tài liệu ứng tuyển cá nhân hóa dựa trên `CandidateProfile` của người dùng và `Job` mục tiêu:
* **CV chuẩn ATS (`AG-13`):** Định dạng Markdown một cột, sắp xếp lại kỹ năng ưu tiên từ khóa trong JD và viết lại kinh nghiệm theo cấu trúc động từ hành động + kết quả định lượng (tuyệt đối không bịa đặt kỹ năng/kinh nghiệm không có thật).
* **Thư ứng tuyển & Cold Outreach (`AG-21`):** Tạo Cover Letter (180–250 từ) và tin nhắn ngắn (LinkedIn/Email < 100 từ) gửi nhà tuyển dụng.

---

## **8. Nhóm Yêu cầu Trợ lý AI Hội thoại & Tư vấn Nghề nghiệp (Conversational AI Assistant)**

### **FR-030 — Trợ lý Hội thoại Tự nhiên (Conversational AI Interaction) [SHOULD]**
Hệ thống phải cung cấp giao diện trò chuyện cho phép người dùng trao đổi bằng ngôn ngữ tự nhiên với Trợ lý AI để tìm kiếm việc làm, tra cứu chi tiết JD, giải đáp thắc mắc về thị trường tuyển dụng và nhận tư vấn định hướng nghề nghiệp.

### **FR-031 — Làm rõ Ý định & Xác nhận Tác vụ Nhạy cảm (Clarification & Human-in-the-Loop) [MUST]**
Hệ thống AI phải tích hợp cơ chế tương tác an toàn với người dùng:
* **Hội thoại làm rõ (Clarification):** Khi yêu cầu của người dùng còn mơ hồ hoặc thiếu các tham số quan trọng, hệ thống phải đặt câu hỏi làm rõ trước khi thực hiện.
* **Xác nhận người dùng (Human-in-the-Loop Confirmation):** Trước khi thực hiện các hành động ghi đè dữ liệu quan trọng (như cập nhật Candidate Profile từ CV trích xuất), hệ thống AI bắt buộc phải hiển thị bản tóm tắt dữ liệu sẽ thay đổi (`interrupt`) và yêu cầu người dùng xác nhận đồng ý rõ ràng trước khi ghi vào cơ sở dữ liệu.

### **FR-032 — Quản lý Ngữ cảnh Đa lượt & Giới hạn An toàn (Context Management & Guardrails) [MUST]**
Hệ thống Trợ lý AI phải duy trì mạch hội thoại liền mạch qua nhiều lượt tương tác (Multi-turn Context) thông qua cơ chế lưu trữ phiên làm việc, hỗ trợ hiểu các tham chiếu ngầm định (ví dụ: "công việc thứ hai", "công việc ở công ty vừa xem"). Đồng thời, hệ thống phải tích hợp bộ quy tắc an toàn (Guardrails) nhằm từ chối lịch sự các nội dung nằm ngoài phạm vi tìm kiếm việc làm và định hướng nghề nghiệp.

### **FR-037 — Lệnh Nhanh Slash Commands & Định tuyến Độ trễ Thấp (Quick Slash Commands & Fast Routing) [SHOULD]**
Hệ thống phải hỗ trợ các lệnh tắt (`/search`, `/match`, `/gap`, `/saved`, `/profile`, `/interview`, `/salary`) và bộ phân loại nhanh Tier-0 Pre-Router kết hợp Direct Worker-to-Responder routing để bỏ qua các bước gọi LLM điều phối dư thừa, giúp giảm tối thiểu 50% số lần gọi LLM và giảm độ trễ phản hồi cho các tác vụ đơn ý định (`AG-14`).

### **FR-038 — Bộ nhớ Đa tầng & Cô lập Quyền riêng tư Khách (Multi-Tier Memory & Guest Privacy Isolation) [MUST]**
Hệ thống phải quản lý bộ nhớ AI theo đúng trạng thái xác thực và phiên làm việc (`AG-17`, `AG-18`):
* **Guest (`current_user = None`):** Không kích hoạt Short-Term Memory (`stateless_graph`), không tự sinh `thread_id`, và không đọc/ghi Long-Term Memory.
* **Authenticated không truyền `thread_id`:** Không lưu lịch sử hội thoại ngắn hạn vào SQLite (`stateless_graph`), chỉ đọc (Read-Only) Long-Term Memory để cá nhân hóa câu trả lời mà không ghi đè sở thích dài hạn.
* **Authenticated có truyền `thread_id`:** Kích hoạt đầy đủ Short-Term Memory (kèm cơ chế tự động tóm tắt khi vượt ngưỡng 12 tin nhắn) và Long-Term Memory (Đọc & Ghi sở thích nghề nghiệp theo namespace `("user_memory", str(user_id))`).

### **FR-039 — Hỗ trợ Đa Nhà cung cấp Mô hình Ngôn ngữ (Multi-Provider LLM Abstraction) [MUST]**
Hệ thống phải cung cấp tầng trừu tượng hóa cấu hình LLM (`LLM_PROVIDER`) cho phép chuyển đổi linh hoạt qua biến môi trường `.env` giữa các nhà cung cấp: **Google Gemini**, **OpenAI**, **OpenRouter**, **Anthropic Claude**, **Groq** (suy luận siêu tốc độ với Llama 3), **Mistral AI** và chế độ **Mock** phục vụ kiểm thử tự động mà không cần sửa đổi mã nguồn của các Agent.

### **FR-041 — Luyện Phỏng vấn Giả lập & Tư vấn Đàm phán Lương (AI Mock Interview & Salary Advisor) [SHOULD]**
Hệ thống phải hỗ trợ ứng viên chuẩn bị phỏng vấn và thương lượng đãi ngộ:
* **AI Mock Interview (`AG-20`):** Đóng vai người phỏng vấn kỹ thuật hỏi lần lượt 3–5 câu hỏi bám sát JD mục tiêu và các kỹ năng ứng viên còn thiếu, chấm điểm từng câu trả lời (thang 1–10) và góp ý cách trả lời theo cấu trúc STAR.
* **Salary Benchmark & Negotiation Advisor (`AG-23`):** Thống kê phân vị lương (Min / Median / Max) từ cơ sở dữ liệu việc làm theo vị trí, cấp bậc, địa điểm và tư vấn mức lương đề xuất kèm kịch bản đàm phán lương.

---

## **9. Nhóm Yêu cầu Quản lý Thông báo (Notification Management)**

### **FR-033 — Nhận Thông báo Hệ thống & Tiến trình (Notification Reception) [MUST]**
Hệ thống phải tự động phát sinh và lưu trữ thông báo tương ứng cho người dùng (quan hệ N - 1 với User) khi có các sự kiện quan trọng trong hệ thống:
* Hoàn tất trích xuất dữ liệu từ file CV vào Candidate Profile (`CV_PARSED`).
* Phát hiện công việc mới phù hợp cao với hồ sơ ứng viên (`JOB_ALERT`).
* Hoàn thành phân tích đánh giá độ phù hợp hoặc phân tích khoảng cách kỹ năng (`MATCH_READY`).
* Các thông báo cập nhật tính năng hoặc bảo trì hệ thống (`SYSTEM`).

### **FR-034 — Xem & Lọc Danh sách Thông báo (Notification Listing & Filtering) [MUST]**
Hệ thống phải cho phép người dùng xem danh sách thông báo của tài khoản cá nhân, hỗ trợ:
* Đếm nhanh số lượng thông báo chưa đọc để hiển thị biểu tượng thông báo (Badge).
* Lọc danh sách theo trạng thái (tất cả / chỉ xem thông báo chưa đọc).
* Phân trang danh sách thông báo theo thời gian từ mới nhất đến cũ hơn.

### **FR-035 — Đánh dấu Đã đọc & Quản lý Thông báo (Mark Read & Notification Management) [MUST]**
Hệ thống phải hỗ trợ người dùng:
* Đánh dấu một thông báo cụ thể là đã đọc khi bấm vào xem chi tiết hoặc nhấn nút tương tác.
* Đánh dấu toàn bộ thông báo hiện có là đã đọc chỉ với một thao tác ("Đánh dấu tất cả đã đọc").
* Xóa thông báo khỏi danh sách quản lý cá nhân.
* Điều hướng chính xác tới trang chi tiết hoặc tính năng liên quan thông qua trường liên kết (`link`).

### **FR-042 — Tự động Quét & Cảnh báo Việc làm Phù hợp (Proactive Job Match Alert Pipeline) [SHOULD]**
Khi có việc làm mới được thêm hoặc đồng bộ vào hệ thống, tác vụ nền phải tự động tính điểm khớp sơ bộ (dựa trên giao tập kỹ năng, vị trí mục tiêu và sở thích trong Long-Term Memory) và tạo thông báo `JOB_ALERT` cho những ứng viên đạt độ phù hợp $\ge 75\%$ (`AG-22`).

---

## **9B. Nhóm Yêu cầu Quản trị Hệ thống, Phân quyền & Giám sát (Admin Portal & Observability)**

*Đặc tả kỹ thuật chi tiết xem tại [spec-admin-portal-and-rbac.md](specs/spec-admin-portal-and-rbac.md).*

### **FR-044 — Phân quyền RBAC 2 Cấp & Nguyên tắc An toàn Quản trị (RBAC & Anti-Lockout) [MUST]**
Hệ thống phải hỗ trợ cột `role` (`USER` mặc định, `ADMIN`) trong bảng `users` và kiểm soát truy cập tập trung cho toàn bộ tuyến `/api/v1/admin/*` (trả về `403 Forbidden` với `USER`, `401 Unauthorized` với Guest). Đảm bảo Admin không thể tự khóa hoặc tự hạ quyền chính mình, hệ thống luôn duy trì tối thiểu 1 tài khoản `ADMIN` đang hoạt động, và tôn trọng quyền riêng tư ứng viên (chỉ xem metadata và log lỗi, không đọc tự do nội dung CV hoặc lịch sử hội thoại riêng tư).

### **FR-045 — Bảng điều khiển Tổng quan Hệ thống (Admin Dashboard) [MUST]**
Cung cấp số liệu thống kê tổng quan thời gian thực (`GET /api/v1/admin/dashboard/overview`) gồm: tổng số người dùng/tăng trưởng 7–30 ngày, tổng số CV & tỷ lệ xử lý thành công/lỗi, tổng số việc làm theo trạng thái (`ACTIVE`/`HIDDEN`/`EXPIRED`), lưu lượng & lỗi hoạt động `Chatbot AI`, cùng cảnh báo lỗi hệ thống và kỹ năng tự học đang chờ duyệt (`UC-14`).

### **FR-046 — Quản lý Tài khoản Người dùng & Phân quyền (Admin User Management) [MUST]**
Cho phép Admin xem danh sách người dùng phân trang, tìm kiếm theo email/họ tên, lọc theo `role` và `is_active`, xem metadata hoạt động tổng hợp, khóa/mở khóa tài khoản và thay đổi vai trò (`USER` $\leftrightarrow$ `ADMIN`) kèm ghi nhận `audit_logs` (`UC-15`).

### **FR-047 — Quản lý Kho Việc làm, Nhập Hàng loạt & Gộp Trùng lặp (Admin Job Management) [MUST]**
Cho phép Admin tạo mới, chỉnh sửa, ẩn (`HIDDEN`), đánh dấu hết hạn (`EXPIRED`), xóa, nhập hàng loạt (JSON/CSV) và phát hiện/gộp việc làm trùng lặp theo `external_id` hoặc `canonical_hash`. Mọi thao tác tạo/sửa phải tự động tính lại `role_id` và `canonical_skills` qua `TaxonomyService`; thao tác gộp trùng phải bảo toàn bản ghi `saved_jobs` của người dùng (`UC-16`).

### **FR-048 — Giám sát Xử lý CV & Chạy lại khi Lỗi (CV Processing Management) [MUST]**
Cho phép Admin theo dõi toàn bộ hàng đợi xử lý CV theo trạng thái (`UPLOADED`, `PROCESSING`, `COMPLETED`, `FAILED`), xem mã lỗi (`error_code`), mô tả lỗi kỹ thuật (`error_message`), số lần thử lại (`retry_count`), và kích hoạt xử lý lại đơn lẻ hoặc hàng loạt đối với các CV thất bại mà không tự ý ghi đè `CandidateProfile` (`UC-17`).

### **FR-049 — Giám sát AI Agent, Telemetry Nội bộ, HITL & Phản hồi Chất lượng (AI Agent Monitoring) [MUST]**
Lưu trữ telemetry trực tiếp vào bảng `ai_agent_logs` cho từng lượt tương tác `Chatbot AI` (provider, model, latency, input/output tokens, `tool_calls`, lỗi LLM, trạng thái HITL `APPROVED`/`CANCELLED`, phản hồi hữu ích `UP`/`DOWN`, và liên kết trace LangSmith tùy chọn), cung cấp API thống kê hiệu năng/chi phí và tra cứu lỗi cho Admin (`UC-18`).

### **FR-050 — Quản trị Danh mục Kỹ năng Mở & Đồng bộ Lightcast (Taxonomy Governance) [SHOULD]**
Cho phép Admin xem hàng đợi kỹ năng tự học (`source = 'AI_EXTRACTED'`), duyệt chuẩn hóa, gộp làm bí danh (`taxonomy_aliases`), quản lý vai trò (`taxonomy_roles`), kích hoạt đồng bộ Lightcast Open Skills Free API và tái lập chỉ mục `Job` kèm làm mới In-memory Cache tức thì (`UC-19`).

### **FR-051 — Phát Thông báo Hệ thống Toàn cục (System Notification Broadcast) [SHOULD]**
Cho phép Admin tạo và gửi thông báo loại `SYSTEM` tới toàn bộ người dùng hoạt động hoặc nhóm đối tượng lọc theo tiêu chí thông qua bảng `notifications` hiện có, kèm theo dõi lịch sử gửi và tỷ lệ đã đọc (`UC-20`).

### **FR-052 — Quản lý Cấu hình Vận hành Hybrid (Hybrid Runtime Config) [MUST]**
Cho phép Admin chỉnh sửa trực tiếp các thông số vận hành phi bí mật (`llm.provider`, `llm.model`, `llm.temperature`, `cv.max_upload_size_mb`, `agent.rate_limit_per_minute`, `system.maintenance_mode`) lưu trong bảng `system_configs` ghi đè mặc định `.env`; mọi API Key/Secret chỉ cấu hình trong `.env` và hiển thị trạng thái đã cấu hình dạng che (`masked`) (`UC-21`).

### **FR-053 — Nhật ký Kiểm toán & Nhật ký Lỗi Hệ thống (Audit Logs & System Logs) [MUST]**
Tự động ghi lại toàn bộ thao tác thay đổi của Admin vào bảng `audit_logs` bất biến (kèm `before_state` & `after_state`) và lưu nhật ký lỗi ứng dụng vào bảng `system_logs`, hỗ trợ lọc, tra cứu và xuất JSON/CSV (`UC-22`).

### **FR-054 — Giao diện Quản trị Tích hợp (`/admin/*`) [MUST]**
Cung cấp khu vực quản trị tích hợp ngay trong ứng dụng Frontend React tại tuyến `/admin/*` có cơ chế kiểm tra `user.role === 'ADMIN'`, tuân thủ bộ thiết kế tối giản Trắng – Đen – Xám + `#2E51A2` (Light & Dark mode).

---

## **10. Ma trận Truy vết Yêu cầu (Requirement Traceability Matrix)**

| Nhóm chức năng | Mã Yêu cầu | Tên Yêu cầu Chức năng | Use Case / Tác vụ liên quan | Mức độ ưu tiên |
| :--- | :--- | :--- | :--- | :--- |
| **Xác thực & Người dùng** | **FR-001** | User Registration | UC-01 — Đăng ký tài khoản | [MUST] |
| | **FR-002** | User Login & Token Authentication | UC-02 — Đăng nhập tài khoản | [MUST] |
| | **FR-003** | Current User Identification | Xác thực phiên đăng nhập | [MUST] |
| | **FR-004** | Data Isolation & Authorization | Quản lý phiên & phân quyền | [MUST] |
| **Quản lý CV** | **FR-005** | Multi-CV Upload | UC-03 — Tải lên CV | [MUST] |
| | **FR-006** | Profile Update Option on Upload | UC-03, AG-05 — Tải lên CV | [MUST] |
| | **FR-007** | File Validation | UC-03 — Tải lên CV | [MUST] |
| | **FR-008** | CV Storage & Metadata | UC-03 — Tải lên CV | [MUST] |
| | **FR-009** | CV Processing Status | UC-03, UC-04 | [MUST] |
| | **FR-010** | CV Listing | UC-04 — Xem danh sách CV | [MUST] |
| | **FR-011** | CV Deletion | UC-05 — Xóa CV | [MUST] |
| | **FR-012** | Profile Preservation on CV Deletion | UC-05, UC-06 | [MUST] |
| **Hồ sơ Ứng viên** | **FR-013** | Single Candidate Profile per User | UC-06 — Quản lý Profile | [MUST] |
| | **FR-014** | Structured Candidate Profile Data | UC-06 — Quản lý Profile | [MUST] |
| | **FR-015** | Extraction from CV to Profile | UC-03, UC-06, AG-05 | [MUST] |
| | **FR-016** | Review & Manual Update Profile | UC-06, AG-06 — Quản lý Profile | [MUST] |
| | **FR-017** | Profile Independence | Quản lý Profile | [MUST] |
| **Tìm kiếm Việc làm** | **FR-018** | Criteria-Based Job Search | UC-07, AG-01 — Tìm kiếm việc làm | [MUST] |
| | **FR-019** | Profile-Driven Job Search | UC-07, AG-02 — Gợi ý theo Profile | [SHOULD] |
| | **FR-020** | Paginated Job Results | UC-07 — Tìm kiếm việc làm | [MUST] |
| | **FR-021** | Empty Search Handling | UC-07 — Tìm kiếm việc làm | [MUST] |
| | **FR-022** | Job Detail Inspection | UC-08, AG-03 — Xem chi tiết việc làm | [MUST] |
| | **FR-043** | Open Taxonomy Query Normalization & Single-SQL | UC-07, AG-01 — Chuẩn hóa Query Kỹ năng/Chức danh theo Open Taxonomy & Tối ưu SQL Đơn | [MUST] |
| **Quản lý Việc làm đã lưu** | **FR-023** | Save Job | UC-09, AG-04 — Lưu việc làm | [MUST] |
| | **FR-024** | Duplicate Prevention | UC-09, AG-04 — Lưu việc làm | [MUST] |
| | **FR-025** | Unsave Job | UC-10, AG-04 — Hủy lưu việc làm | [MUST] |
| | **FR-026** | Saved Jobs Listing | UC-11, AG-04 — Xem việc làm đã lưu | [MUST] |
| | **FR-040** | Application Pipeline Tracking | AG-19 — Quản lý trạng thái ứng tuyển | [SHOULD] |
| **Phân tích & Tài liệu Nghề nghiệp** | **FR-027** | Candidate–Job Matching & Scoring | AG-07 — Đánh giá độ phù hợp CV - Job | [SHOULD] |
| | **FR-028** | Skill-Gap Analysis & Recommendations | AG-08 — Phân tích thiếu hụt kỹ năng | [SHOULD] |
| | **FR-029** | Multi-Job Comparison | AG-09 — So sánh nhiều việc làm | [MAY] |
| | **FR-036** | ATS CV & Cover Letter Generation | AG-13, AG-21 — Tạo CV ATS & Cover Letter | [SHOULD] |
| **Trợ lý AI Hội thoại** | **FR-030** | Conversational AI Interaction | AG-10, AG-15 — Tư vấn & Đa tác vụ | [SHOULD] |
| | **FR-031** | Clarification & Human-in-the-Loop | AG-05, AG-11 — Làm rõ & xác nhận HITL | [MUST] |
| | **FR-032** | Context Management & Guardrails | AG-12, AG-16 — Ngữ cảnh & Guardrails | [MUST] |
| | **FR-037** | Quick Slash Commands & Fast Routing | AG-14 — Lệnh tắt & Định tuyến nhanh | [SHOULD] |
| | **FR-038** | Multi-Tier Memory & Guest Isolation | AG-17, AG-18 — Bộ nhớ đa tầng & Cô lập Guest | [MUST] |
| | **FR-039** | Multi-Provider LLM Abstraction | Cấu hình đa LLM Provider (`.env`) | [MUST] |
| | **FR-041** | AI Mock Interview & Salary Advisor | AG-20, AG-23 — Phỏng vấn thử & Tư vấn lương | [SHOULD] |
| **Quản lý Thông báo** | **FR-033** | Notification Reception | Nhận thông báo tiến trình & hệ thống | [MUST] |
| | **FR-034** | Notification Listing & Filtering | UC-13 — Xem & lọc danh sách thông báo | [MUST] |
| | **FR-035** | Mark Read & Notification Management | UC-13 — Đánh dấu đã đọc & xóa thông báo | [MUST] |
| | **FR-042** | Proactive Job Match Alert Pipeline | AG-22 — Tự động cảnh báo việc làm khớp cao | [SHOULD] |
| **Quản trị Hệ thống (Admin)** | **FR-044** | RBAC 2 Cấp & Anti-Lockout Privacy | Phân quyền `USER` / `ADMIN` & bảo mật | [MUST] |
| | **FR-045** | Admin Dashboard Overview | UC-14 — Tổng quan hệ thống & KPI | [MUST] |
| | **FR-046** | Admin User Management | UC-15 — Quản lý người dùng & đổi role | [MUST] |
| | **FR-047** | Admin Job Management & Dedup | UC-16 — Quản lý Job, nhập hàng loạt & gộp trùng | [MUST] |
| | **FR-048** | CV Processing Monitoring & Retry | UC-17 — Giám sát & xử lý lại CV lỗi | [MUST] |
| | **FR-049** | AI Agent Monitoring & HITL Telemetry | UC-18 — Theo dõi tool calls, token, latency & HITL | [MUST] |
| | **FR-050** | Open Taxonomy Governance | UC-19 — Duyệt kỹ năng `AI_EXTRACTED` & Lightcast sync | [SHOULD] |
| | **FR-051** | System Notification Broadcast | UC-20 — Gửi thông báo hệ thống toàn cục | [SHOULD] |
| | **FR-052** | Hybrid Runtime System Config | UC-21 — Cấu hình vận hành động & che bí mật | [MUST] |
| | **FR-053** | Audit Logs & System Logs | UC-22 — Tra cứu nhật ký kiểm toán & lỗi | [MUST] |
| | **FR-054** | Integrated Admin Portal UI (`/admin/*`) | Giao diện quản trị React 19 | [MUST] |

---

## **11. Bảng Tổng Hợp Yêu cầu Chức năng theo Nhóm (Functional Requirements Summary)**

* **Nhóm 1 — Xác thực & Quản lý Người dùng (Authentication & User Management):**
  * FR-001 (User Registration), FR-002 (User Login & Token Authentication), FR-003 (Current User Identification), FR-004 (Data Isolation & Authorization).
* **Nhóm 2 — Quản lý CV (CV Management):**
  * FR-005 (Multi-CV Upload), FR-006 (Profile Update Option on Upload), FR-007 (File Validation), FR-008 (CV Storage & Metadata), FR-009 (CV Processing Status), FR-010 (CV Listing), FR-011 (CV Deletion), FR-012 (Profile Preservation on CV Deletion).
* **Nhóm 3 — Quản lý Hồ sơ Ứng viên (Candidate Profile Management):**
  * FR-013 (Single Candidate Profile per User), FR-014 (Structured Candidate Profile Data), FR-015 (Extraction from CV to Profile), FR-016 (Review & Manual Update Profile), FR-017 (Profile Independence).
* **Nhóm 4 — Tìm kiếm & Khám phá Việc làm (Job Search & Details):**
  * FR-018 (Criteria-Based Job Search), FR-019 (Profile-Driven Job Search), FR-020 (Paginated Job Results), FR-021 (Empty Search Handling), FR-022 (Job Detail Inspection), FR-043 (Open Taxonomy Query Normalization & Single-SQL Search).
* **Nhóm 5 — Quản lý Việc làm Đã lưu & Tiến trình Ứng tuyển (Saved Jobs & Pipeline Management):**
  * FR-023 (Save Job), FR-024 (Duplicate Prevention), FR-025 (Unsave Job), FR-026 (Saved Jobs Listing), FR-040 (Application Pipeline Tracking).
* **Nhóm 6 — Phân tích Năng lực & Tạo Tài liệu Ứng tuyển (AI Matching & Document Generation):**
  * FR-027 (Candidate–Job Matching & Scoring), FR-028 (Skill-Gap Analysis & Recommendations), FR-029 (Multi-Job Comparison), FR-036 (ATS CV & Cover Letter Generation).
* **Nhóm 7 — Trợ lý AI Hội thoại, Bộ nhớ Đa tầng & Phỏng vấn (Conversational AI & Coaching):**
  * FR-030 (Conversational AI Interaction), FR-031 (Clarification & Human-in-the-Loop Confirmation), FR-032 (Multi-turn Context Management & Safety Guardrails), FR-037 (Quick Slash Commands & Fast Routing), FR-038 (Multi-Tier Memory & Guest Privacy Isolation), FR-039 (Multi-Provider LLM Abstraction), FR-041 (AI Mock Interview & Salary Advisor).
* **Nhóm 8 — Quản lý Thông báo & Cảnh báo Tự động (Notification & Alert Management):**
  * FR-033 (Notification Reception), FR-034 (Notification Listing & Filtering), FR-035 (Mark Read & Notification Management), FR-042 (Proactive Job Match Alert Pipeline).
* **Nhóm 9 — Quản trị Hệ thống, Phân quyền & Giám sát (Admin Portal & Observability):**
  * FR-044 (RBAC 2 Cấp & Anti-Lockout), FR-045 (Admin Dashboard), FR-046 (User Management), FR-047 (Job Management & Deduplication), FR-048 (CV Processing Management & Retry), FR-049 (AI Agent Monitoring, HITL & Feedback Telemetry), FR-050 (Taxonomy & Skill Governance), FR-051 (System Notification Broadcast), FR-052 (Hybrid Runtime Config), FR-053 (Audit Logs & System Logs), FR-054 (Admin Portal UI `/admin/*`).
