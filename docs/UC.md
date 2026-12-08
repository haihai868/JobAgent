# **Use Cases (UC)**

## **AI Job Search & Career Assistant — MVP**

---

### **Actors**
* **User (Người dùng):** Người tìm việc (sinh viên, fresh graduate, junior developer) sử dụng hệ thống để quản lý CV, duy trì hồ sơ ứng viên cá nhân, tìm kiếm công việc và lưu trữ việc làm quan tâm.
* **Job Source API:** Dịch vụ bên thứ ba cung cấp dữ liệu bài tuyển dụng (vd: RapidAPI-JSearch).
* **Storage System:** Hệ thống lưu trữ các file CV tải lên (local filesystem / object storage).
* **Database (PostgreSQL):** Cơ sở dữ liệu quan hệ lưu thông tin tài khoản, metadata CV, Candidate Profile, Jobs, Saved Jobs và Notifications.

---

# **UC-01 — Đăng ký tài khoản (Register)**

### **Mục tiêu**
Người dùng tạo tài khoản mới trên hệ thống để bắt đầu quản lý CV và tìm việc.

### **Tiền điều kiện**
Người dùng chưa đăng nhập và sở hữu một địa chỉ email hợp lệ.

### **Luồng chính (Main Flow)**
1. Người dùng mở trang Đăng ký.
2. Người dùng nhập Email, Mật khẩu và Họ tên.
3. Hệ thống kiểm tra tính hợp lệ của email và độ mạnh của mật khẩu.
4. Hệ thống kiểm tra email chưa tồn tại trong cơ sở dữ liệu.
5. Hệ thống băm (hash) mật khẩu và tạo bản ghi người dùng mới trong bảng `users`.
6. Hệ thống khởi tạo một bản ghi `candidate_profiles` rỗng gắn với `user_id`.
7. Hệ thống thông báo đăng ký thành công và điều hướng người dùng tới trang Đăng nhập.

### **Luồng ngoại lệ (Alternative Flow)**
* **A1 — Email đã tồn tại:** Hệ thống thông báo lỗi email đã được đăng ký và yêu cầu đăng nhập hoặc dùng email khác.

---

# **UC-02 — Đăng nhập tài khoản (Login)**

### **Mục tiêu**
Xác thực danh tính người dùng và cấp phát Access Token để thực hiện các thao tác bảo mật.

### **Tiền điều kiện**
Người dùng đã có tài khoản trên hệ thống.

### **Luồng chính (Main Flow)**
1. Người dùng nhập Email và Mật khẩu tại trang Đăng nhập.
2. Hệ thống kiểm tra thông tin tài khoản và đối chiếu mật khẩu băm.
3. Hệ thống tạo cặp JWT Access Token và Refresh Token.
4. Hệ thống trả token về client và thiết lập phiên làm việc được xác thực.

### **Luồng ngoại lệ (Alternative Flow)**
* **A1 — Sai thông tin đăng nhập:** Hệ thống báo lỗi "Email hoặc mật khẩu không chính xác" và cho phép nhập lại.

---

# **UC-03 — Tải lên CV (Upload CV)**

### **Mục tiêu**
Người dùng tải lên một file CV mới, lưu trữ vào danh sách CV cá nhân và tùy chọn có cập nhật Profile hay không.

### **Tiền điều kiện**
* Người dùng đã đăng nhập.
* File CV có định dạng hợp lệ (PDF hoặc DOCX) và dung lượng không vượt quá giới hạn (<= 10MB).

### **Luồng chính (Main Flow)**
1. Người dùng chọn chức năng Tải lên CV.
2. Người dùng chọn file CV từ thiết bị.
3. Người dùng chọn tùy chọn: **"Cập nhật Candidate Profile theo nội dung CV này"** (Có / Không).
4. Hệ thống kiểm tra định dạng và tính toàn vẹn của file.
5. Hệ thống lưu file vật lý vào Storage và tạo bản ghi mới trong bảng `cvs` với trạng thái `PROCESSING`.
6. **Nếu người dùng chọn CÓ cập nhật Profile:**
   * Hệ thống trích xuất văn bản từ CV.
   * Hệ thống cấu trúc hóa thông tin (kỹ năng, kinh nghiệm, học vấn,...).
   * Hệ thống cập nhật/ghi đè thông tin trích xuất vào bản ghi `candidate_profiles` của người dùng.
7. Hệ thống cập nhật trạng thái CV thành `COMPLETED`.
8. Hệ thống thông báo tải lên thành công và hiển thị CV trong danh sách.

### **Luồng ngoại lệ (Alternative Flow)**
* **A1 — Định dạng không hỗ trợ hoặc dung lượng quá lớn:** Hệ thống từ chối file và thông báo lỗi.
* **A2 — Lỗi đọc nội dung file:** Hệ thống đánh dấu trạng thái CV là `FAILED` và gửi thông báo lỗi cho người dùng.

### **Hậu điều kiện**
* File CV được lưu trữ và hiển thị trong danh sách CV của người dùng.
* Nếu người dùng chọn cập nhật, Candidate Profile được làm mới theo nội dung CV. Nếu không chọn, Profile hiện tại được giữ nguyên vẹn.

---

# **UC-04 — Xem danh sách CV (List CVs)**

### **Mục tiêu**
Người dùng xem toàn bộ các file CV mà mình đã tải lên.

### **Tiền điều kiện**
Người dùng đã đăng nhập.

### **Luồng chính (Main Flow)**
1. Người dùng truy cập trang Quản lý CV.
2. Hệ thống truy vấn danh sách CV thuộc sở hữu của người dùng hiện tại từ bảng `cvs`.
3. Hệ thống hiển thị danh sách gồm: tên file, định dạng, dung lượng, ngày tải lên và trạng thái xử lý (`UPLOADED`, `PROCESSING`, `COMPLETED`, `FAILED`).

---

# **UC-05 — Xóa CV (Delete CV)**

### **Mục tiêu**
Người dùng xóa một file CV không còn nhu cầu lưu trữ.

### **Tiền điều kiện**
Người dùng đã đăng nhập và sở hữu CV cần xóa.

### **Luồng chính (Main Flow)**
1. Người dùng chọn một file CV trong danh sách và nhấn nút "Xóa".
2. Hệ thống hiển thị hộp thoại xác nhận xóa.
3. Người dùng xác nhận thao tác xóa.
4. Hệ thống xóa file vật lý trong Storage và xóa bản ghi trong bảng `cvs`.
5. **Dữ liệu trong bảng `candidate_profiles` hoàn toàn giữ nguyên, không bị ảnh hưởng hay xóa theo.**
6. Hệ thống hiển thị thông báo đã xóa CV thành công và cập nhật lại danh sách.

---

# **UC-06 — Xem và chỉnh sửa Candidate Profile (Manage Profile)**

### **Mục tiêu**
Người dùng xem và trực tiếp chỉnh sửa các thông tin chuẩn hóa trong hồ sơ năng lực cá nhân.

### **Tiền điều kiện**
Người dùng đã đăng nhập.

### **Luồng chính (Main Flow)**
1. Người dùng truy cập trang Hồ sơ ứng viên (Candidate Profile).
2. Hệ thống hiển thị các thông tin hiện có: Tóm tắt, Vị trí mong muốn, Học vấn, Kỹ năng, Kinh nghiệm, Dự án, Chứng chỉ, Ngoại ngữ.
3. Người dùng chỉnh sửa hoặc bổ sung các trường thông tin theo nhu cầu.
4. Người dùng nhấn nút "Lưu thay đổi".
5. Hệ thống kiểm tra dữ liệu hợp lệ và cập nhật vào bảng `candidate_profiles`.
6. Hệ thống thông báo hồ sơ đã được cập nhật thành công.

---

# **UC-07 — Trích xuất Profile từ CV đã lưu (Extract to Profile)**

### **Mục tiêu**
Cho phép người dùng áp dụng nội dung của một file CV đã tải lên trước đó vào Candidate Profile.

### **Tiền điều kiện**
Người dùng đã đăng nhập và có ít nhất một file CV với trạng thái `COMPLETED`.

### **Luồng chính (Main Flow)**
1. Trong danh sách CV, người dùng chọn một CV và nhấn "Áp dụng vào Profile".
2. Hệ thống cảnh báo việc này sẽ ghi đè các thông tin hiện tại trong Profile.
3. Người dùng xác nhận đồng ý.
4. Hệ thống phân tích lại file CV đã chọn, trích xuất thông tin cấu trúc và cập nhật vào bảng `candidate_profiles`.
5. Hệ thống thông báo hoàn tất và điều hướng người dùng xem Profile mới.

---

# **UC-08 — Tìm kiếm việc làm (Search Jobs)**

### **Mục tiêu**
Người dùng tìm kiếm các cơ hội việc làm theo tiêu chí lọc hoặc sử dụng tiêu chí tự động từ Profile cá nhân.

### **Tiền điều kiện**
Người dùng đã đăng nhập.

### **Luồng chính (Main Flow)**
1. Người dùng mở trang Tìm việc.
2. Người dùng nhập các tiêu chí tìm kiếm:
   * Chức danh / Từ khóa (vd: Backend Developer)
   * Địa điểm (vd: Hanoi)
   * Cấp độ kinh nghiệm (vd: Junior)
   * Kỹ năng (vd: Python, FastAPI)
   * Hình thức (vd: Remote / Full-time)
   * Mức lương & đơn vị tiền tệ (`VND` / `USD`, preset tối thiểu nhanh hoặc nhập khoảng `Từ – Đến`; lọc nghiêm ngặt theo đúng đơn vị tiền tệ)
   *(Hoặc nhấn nút "Điền từ Profile" để hệ thống tự động điền các tiêu chí từ Candidate Profile).*
3. Người dùng nhấn nút "Tìm kiếm".
4. Hệ thống gọi API tìm việc, chuẩn hóa kết quả và lưu/cache vào bảng `jobs`.
5. Hệ thống trả về danh sách việc làm phù hợp kèm thông tin phân trang.
6. Hệ thống hiển thị danh sách việc làm (Tiêu đề, công ty, mức lương hoặc *"Thỏa thuận"*, địa điểm, mức kinh nghiệm, kỹ năng yêu cầu, trạng thái đã lưu hay chưa).

### **Luồng ngoại lệ (Alternative Flow)**
* **A1 — Không tìm thấy việc làm:** Hệ thống hiển thị thông báo "Không tìm thấy công việc phù hợp với tiêu chí lọc" và gợi ý người dùng nới lỏng bộ lọc.

---

# **UC-09 — Xem chi tiết việc làm (View Job Details)**

### **Mục tiêu**
Người dùng xem thông tin chi tiết đầy đủ của một công việc trước khi quyết định lưu hoặc ứng tuyển.

### **Luồng chính (Main Flow)**
1. Người dùng nhấn vào một công việc trong danh sách tìm kiếm hoặc danh sách việc làm đã lưu.
2. Hệ thống tải thông tin chi tiết từ cơ sở dữ liệu (`/api/v1/jobs/{job_id}`).
3. Hệ thống hiển thị đầy đủ:
   * Tiêu đề công việc, Tên công ty, Logo (nếu có).
   * Mức lương (`salary_range` theo `VND`/`USD` hoặc *"Thỏa thuận"*).
   * Địa điểm, Hình thức làm việc (On-site / Remote / Hybrid).
   * Toàn bộ nội dung mô tả công việc (Job Description).
   * Kỹ năng bắt buộc (Required Skills) và Kỹ năng ưu tiên (Preferred Skills).
   * Yêu cầu kinh nghiệm.
   * Nguồn bài đăng tuyển và liên kết URL ứng tuyển gốc.
   * Nút "Lưu việc làm" (hoặc "Bỏ lưu").

---

# **UC-10 — Lưu việc làm (Save Job) — [Bắt buộc MVP]**

### **Mục tiêu**
Người dùng lưu công việc yêu thích vào danh sách cá nhân để theo dõi sau này.

### **Tiền điều kiện**
Người dùng đã đăng nhập và công việc tồn tại trong hệ thống.

### **Luồng chính (Main Flow)**
1. Người dùng nhấn nút "Lưu công việc" tại danh sách tìm kiếm hoặc trang chi tiết công việc.
2. Hệ thống kiểm tra xem công việc đã được người dùng lưu trước đó chưa.
3. Hệ thống tạo bản ghi mới trong bảng `saved_jobs` gắn kết `user_id` và `job_id`.
4. Hệ thống phản hồi thành công và giao diện cập nhật trạng thái biểu tượng lưu (Bookmark active).

### **Luồng ngoại lệ (Alternative Flow)**
* **A1 — Công việc đã được lưu từ trước:** Hệ thống giữ nguyên trạng thái và thông báo công việc đã nằm trong danh sách lưu.

---

# **UC-11 — Hủy lưu việc làm (Unsave Job)**

### **Mục tiêu**
Người dùng gỡ một công việc ra khỏi danh sách công việc đã lưu.

### **Luồng chính (Main Flow)**
1. Người dùng nhấn nút "Bỏ lưu" tại một công việc đã lưu.
2. Hệ thống xóa bản ghi tương ứng trong bảng `saved_jobs`.
3. Hệ thống phản hồi thành công và giao diện cập nhật lại danh sách.

---

# **UC-12 — Xem danh sách việc làm đã lưu (List Saved Jobs)**

### **Mục tiêu**
Người dùng xem lại tất cả các cơ hội việc làm mà mình đã đánh dấu lưu lại.

### **Tiền điều kiện**
Người dùng đã đăng nhập.

### **Luồng chính (Main Flow)**
1. Người dùng truy cập mục "Việc làm đã lưu" (Saved Jobs).
2. Hệ thống truy vấn các bản ghi trong bảng `saved_jobs` của người dùng hiện tại kèm thông tin chi tiết của từng `job`.
3. Hệ thống hiển thị danh sách các công việc đã lưu kèm thời gian lưu và hỗ trợ phân trang.

---

# **UC-13 — Xem và quản lý thông báo người dùng (Manage Notifications)**

### **Mục tiêu**
Người dùng theo dõi các thông báo của hệ thống (tiến trình trích xuất CV, gợi ý việc làm, tin tức hệ thống), đếm số lượng chưa đọc, đánh dấu đã đọc hoặc xóa thông báo.

### **Tiền điều kiện**
Người dùng đã đăng nhập vào hệ thống.

### **Luồng chính (Main Flow)**
1. Người dùng nhấn vào biểu tượng chuông thông báo (Notification Bell) trên thanh điều hướng hoặc truy cập trang Thông báo.
2. Hệ thống truy vấn danh sách `notifications` của `user_id` hiện tại (sắp xếp giảm dần theo thời gian tạo `created_at DESC`).
3. Hệ thống hiển thị số lượng thông báo chưa đọc (`unread_count`) và danh sách các thông báo với đầy đủ tiêu đề, nội dung, loại thông báo và thời gian gửi.
4. Người dùng bấm vào một thông báo cụ thể:
   - Hệ thống tự động cập nhật trạng thái `is_read = true` và lưu mốc thời gian `read_at`.
   - Nếu thông báo có trường `link`, hệ thống điều hướng người dùng tới trang đích tương ứng (ví dụ: `/profile`, `/jobs/{id}`).
5. Người dùng nhấn nút "Đánh dấu tất cả đã đọc": Hệ thống cập nhật hàng loạt toàn bộ thông báo của người dùng sang trạng thái đã đọc và đặt số đếm chưa đọc về 0.
6. Người dùng nhấn nút "Xóa thông báo": Hệ thống xóa bản ghi thông báo tương ứng trong cơ sở dữ liệu.

### **Luồng ngoại lệ (Alternative Flow)**
* **A1 — Chưa có thông báo:** Hệ thống hiển thị giao diện rỗng ("Bạn chưa có thông báo nào").

---

# **Các Use Case Quản trị Hệ thống (Admin Portal — `UC-14` đến `UC-22`)**

*Chi tiết kỹ thuật đầy đủ tại [spec-admin-portal-and-rbac.md](specs/spec-admin-portal-and-rbac.md). Toàn bộ các Use Case dưới đây yêu cầu tài khoản đã đăng nhập có `role = 'ADMIN'`.*

---

# **UC-14 — Xem bảng điều khiển tổng quan hệ thống (Admin Dashboard)**
* **Mục tiêu:** Quản trị viên nắm nhanh sức khỏe hệ thống (người dùng, CV, việc làm, hoạt động Chatbot AI, lỗi vận hành) trong một màn hình tập trung.
* **Luồng chính:**
  1. Admin truy cập `/admin/dashboard`.
  2. Hệ thống gọi `GET /api/v1/admin/dashboard/overview` tổng hợp số liệu KPI, biểu đồ xu hướng 7/30 ngày và danh sách cảnh báo (CV lỗi, lỗi LLM gần nhất, kỹ năng `AI_EXTRACTED` chờ duyệt).
  3. Admin bấm vào từng cảnh báo để chuyển nhanh tới màn hình xử lý tương ứng.

---

# **UC-15 — Quản lý người dùng & phân quyền (Admin User Management)**
* **Mục tiêu:** Admin tra cứu tài khoản, khóa/mở khóa người dùng vi phạm và cấp/thu hồi quyền quản trị.
* **Luồng chính:**
  1. Admin mở `/admin/users`, tìm kiếm theo email/tên hoặc lọc theo `role` và `is_active`.
  2. Admin xem metadata hoạt động (số CV, việc làm đã lưu, lượt dùng AI — không hiển thị nội dung CV/chat riêng tư).
  3. Admin thực hiện khóa/mở khóa (`PATCH /api/v1/admin/users/{id}/status`) hoặc đổi role (`PATCH /api/v1/admin/users/{id}/role`).
  4. Hệ thống kiểm tra quy tắc an toàn (không tự khóa/tự hạ quyền, luôn giữ tối thiểu 1 Admin hoạt động), cập nhật DB và ghi `audit_logs`.

---

# **UC-16 — Quản lý kho việc làm, nhập hàng loạt & gộp trùng lặp (Admin Job Management)**
* **Mục tiêu:** Admin kiểm duyệt, cập nhật vòng đời công việc và làm sạch dữ liệu việc làm trùng lặp.
* **Luồng chính:**
  1. Admin mở `/admin/jobs` để tạo mới, chỉnh sửa, ẩn (`HIDDEN`), đánh dấu hết hạn (`EXPIRED`), xóa hoặc nhập hàng loạt file JSON/CSV.
  2. Hệ thống tự động chạy chuẩn hóa kỹ năng/vai trò (`role_id`, `canonical_skills`) và tính `canonical_hash`.
  3. Tại tab "Trùng lặp", Admin xem các nhóm job trùng, chọn bản ghi chính và nhấn "Gộp trùng lặp"; hệ thống chuyển các bản ghi `saved_jobs` sang bản ghi chính trước khi đóng bản ghi trùng và ghi `audit_logs`.

---

# **UC-17 — Giám sát xử lý CV & chạy lại khi lỗi (Admin CV Processing Management)**
* **Mục tiêu:** Theo dõi lỗi bóc tách PDF/DOCX/LLM và khôi phục các tiến trình CV thất bại.
* **Luồng chính:**
  1. Admin mở `/admin/cvs`, lọc danh sách CV ở trạng thái `FAILED` hoặc `PROCESSING`.
  2. Admin xem mã lỗi (`error_code`), mô tả lỗi (`error_message`), số lần thử lại (`retry_count`) và thời gian xử lý.
  3. Admin nhấn "Xử lý lại" cho 1 CV hoặc "Xử lý lại hàng loạt"; hệ thống chạy lại pipeline đọc CV mà không tự ý ghi đè `CandidateProfile` nếu người dùng không yêu cầu đồng bộ.

---

# **UC-18 — Giám sát hoạt động Chatbot AI, HITL & phản hồi chất lượng (Admin AI Agent Monitoring)**
* **Mục tiêu:** Theo dõi độ trễ, lượng token tiêu thụ, lỗi gọi LLM/Tool và chất lượng tương tác của `Chatbot AI`.
* **Luồng chính:**
  1. Admin mở `/admin/ai-monitoring`.
  2. Hệ thống truy vấn bảng `ai_agent_logs` hiển thị thống kê theo nhà cung cấp LLM, độ trễ P50/P95, tổng token, tỷ lệ thành công của từng tool, tỷ lệ xác nhận/hủy HITL và tỷ lệ phản hồi hữu ích (`UP`/`DOWN`).
  3. Admin lọc các phiên bị lỗi (`status = ERROR`) để kiểm tra `error_type`, `tool_calls` và liên kết trace LangSmith (nếu có).

---

# **UC-19 — Quản trị danh mục kỹ năng mở & đồng bộ Lightcast (Admin Taxonomy Governance)**
* **Mục tiêu:** Kiểm soát chất lượng bộ từ điển kỹ năng chuẩn hóa và các kỹ năng AI tự học.
* **Luồng chính:**
  1. Admin mở `/admin/taxonomy`, lọc các kỹ năng `source = 'AI_EXTRACTED'` chờ duyệt.
  2. Admin phê duyệt thành kỹ năng chuẩn (chỉnh nhóm `category_id`, cờ `is_hot_tech`) hoặc gộp thành bí danh (`taxonomy_aliases`) của kỹ năng hiện có.
  3. Admin có thể bấm "Đồng bộ Lightcast Open Skills" hoặc "Tái lập chỉ mục Job"; hệ thống tự động nạp lại RAM cache của `TaxonomyService`.

---

# **UC-20 — Phát thông báo hệ thống toàn cục (Admin Notification Broadcast)**
* **Mục tiêu:** Gửi thông báo bảo trì, cập nhật tính năng tới người dùng nền tảng.
* **Luồng chính:**
  1. Admin mở `/admin/notifications`, soạn tiêu đề, nội dung, đường dẫn điều hướng và chọn nhóm người nhận (toàn bộ người dùng hoạt động hoặc nhóm lọc).
  2. Admin xác nhận gửi (`POST /api/v1/admin/notifications/broadcast`); hệ thống ghi bản ghi `type = 'SYSTEM'` vào bảng `notifications` và lưu `audit_logs`.

---

# **UC-21 — Cấu hình vận hành hệ thống Hybrid (Admin System Config)**
* **Mục tiêu:** Điều chỉnh thông số vận hành linh hoạt mà không lộ khóa bí mật.
* **Luồng chính:**
  1. Admin mở `/admin/system`, xem trạng thái kết nối dịch vụ (API Keys hiển thị dạng che/masked) và các tham số vận hành hiện hành.
  2. Admin thay đổi các thông số phi bí mật (`llm.provider`, `llm.model`, `cv.max_upload_size_mb`, `agent.rate_limit_per_minute`, `system.maintenance_mode`) và lưu vào `system_configs`.
  3. Hệ thống áp dụng cấu hình mới ngay lập tức và lưu giá trị trước/sau vào `audit_logs`.

---

# **UC-22 — Tra cứu nhật ký kiểm toán & nhật ký lỗi hệ thống (Admin Audit & System Logs)**
* **Mục tiêu:** Truy vết mọi thay đổi quản trị và điều tra sự cố vận hành.
* **Luồng chính:**
  1. Admin mở tab `Audit Logs` hoặc `System Logs` trong `/admin/system`.
  2. Admin lọc theo người thao tác, loại tài nguyên, mức độ lỗi (`WARNING`, `ERROR`, `CRITICAL`), tên dịch vụ và khoảng thời gian.
  3. Hệ thống hiển thị chi tiết dữ liệu thay đổi (`before_state` / `after_state`) hoặc ngữ cảnh lỗi và cho phép xuất dữ liệu JSON/CSV.

---

# **Các Use Case Giai đoạn sau (Post-MVP Scope)**

*Các tính năng sau đây **chưa triển khai và không thuộc phạm vi MVP hiện tại**:*

* **UC-F01 — Phân tích tương thích CV ↔ Job (Matching & Scoring):** So sánh tự động và chấm điểm phần trăm độ phù hợp giữa Candidate Profile và Job Description.
* **UC-F02 — Phân tích khoảng cách kỹ năng (Skill Gap Analysis):** Chỉ rõ kỹ năng còn thiếu, kỹ năng cần bổ sung và khuyến nghị lộ trình học tập.
* **UC-F03 — Trợ lý AI hội thoại (Ask AI Assistant / Chat):** Giao tiếp ngôn ngữ tự nhiên để tìm kiếm và giải đáp thông tin việc làm.
* **UC-F04 — So sánh nhiều công việc (Compare Multiple Jobs):** Bảng đối sánh trực quan giữa 3-5 công việc cùng lúc với hồ sơ ứng viên.
