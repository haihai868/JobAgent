# JobAgent - Quy tắc cốt lõi & Hướng dẫn phát triển (Core Rules & Guidelines)

## 1. Tổng quan dự án & Kiến trúc (Project Overview & Architecture)
JobAgent là nền tảng AI hỗ trợ người tìm việc quản lý đa phiên bản CV, trích xuất và chuẩn hóa Candidate Profile, tìm kiếm cơ hội việc làm thông minh, phân tích độ phù hợp (Fit Score), phát hiện lỗ hổng kỹ năng (Skill Gap) và tự động may đo bản thảo CV chuẩn ATS.

### Công nghệ sử dụng (Technology Stack)
- **Backend**: Python 3.13, FastAPI, SQLAlchemy ORM, SQLite / PostgreSQL.
- **Hệ thống AI Agent**: LangGraph Multi-Agent Orchestration (Supervisor, job_search, analysis, write_db_agent, clarify, responder), SqliteSaver checkpointer, PersistentLongTermStore.
- **Frontend**: React 19, TypeScript, Vite, CSS Design Tokens (phong cách Modern SaaS Obsidian / Slate).

---

## 2. Nguyên tắc cốt lõi bắt buộc (PRD Compliance)
1. **Cô lập dữ liệu tuyệt đối (Data Isolation)**: Mỗi người dùng chỉ được xem và thao tác trên dữ liệu (CV, Profile, Saved Jobs, Sessions) của chính mình dựa trên `user_id`.
2. **Độc lập dữ liệu hồ sơ (Profile Independence)**: `CandidateProfile` hoàn toàn độc lập với bảng file `CV`. Việc tải lên, xử lý hoặc xóa file CV không bao giờ được làm mất hoặc ảnh hưởng tiêu cực đến Profile hiện có của người dùng.
3. **An toàn can thiệp con người (Human-in-the-Loop - HITL Safety)**: Mọi thao tác làm thay đổi dữ liệu người dùng (lưu job, hủy lưu job, cập nhật Profile) qua chatbot **bắt buộc** phải dừng lại để xin xác nhận của người dùng (`interrupt()`) trước khi thực thi vào database.
4. **Giao diện chuẩn Modern SaaS (Anti-AI Slop UI)**:
   - Giao diện phải mang phong cách Modern SaaS thanh lịch (tương tự Linear, Raycast, Vercel).
   - Tuyệt đối không dùng gradient tím neon phát sáng, không dùng hiệu ứng nhấp nháy halo, không rải rác icon robot đồ chơi (`<Bot />`) hay icon lấp lánh (`<Sparkles />`) bừa bãi.
   - Không hiển thị thuật ngữ kỹ thuật nội bộ (như "Multi-Tier Engine", "Sliding Window", "RAM", "Token Budget") trên giao diện người dùng.
5. **Chuẩn hóa ngôn ngữ & Câu chữ**:
   - Gọi tên trợ lý là **`Chatbot AI`** hoặc **`JobAgent AI`** (không dùng "Copilot").
   - Viết hoa tự nhiên theo chuẩn tiếng Việt (sentence case), không viết hoa chữ cái đầu của từng từ (Title Case) kiểu tiếng Anh.
6. **Tiết kiệm token & Kiểm soát Superpowers (Token Optimization)**:
   - **Tuyệt đối KHÔNG tự ý kích hoạt các skill của Superpowers** (`brainstorming`, `writing-plans`, `systematic-debugging`, `executing-plans`, `subagent-driven-development`,...) cho các câu hỏi thông thường, giải thích code, tra cứu tài liệu hay sửa lỗi/tác vụ nhỏ.
   - **Chỉ sử dụng Superpowers khi:**
     1. Người dùng yêu cầu đích danh bằng từ khóa (ví dụ: *"brainstorm"*, *"lập plan chi tiết"*, *"debug hệ thống"*).
     2. Tác vụ lớn, phức tạp cấp kiến trúc cần lập kế hoạch nhiều bước và đã được người dùng đồng ý.
   - Luôn ưu tiên xử lý trực tiếp, can thiệp phẫu thuật gọn gàng (surgical changes) để tiết kiệm token và tối ưu tốc độ phản hồi.

---

## 3. Tiêu chuẩn kiểm thử & Cổng chất lượng (Verification & Quality Gates)
Trước khi báo cáo hoàn tất bất kỳ tính năng nào:
1. **Backend**: Chỉ cần chạy kiểm thử với virtual environment với những tính năng liên quan mới hoặc được cập nhật, không cần thiết chạy lại những test case của những tính năng không sửa, đã chạy ổn
   Tất cả test cases phải PASS 100%.
2. **Frontend**: Kiểm tra build TypeScript & Vite chỉ khi cập nhật frontend:
   ```bash
   cd frontend; npm run build
   ```
   Không có lỗi TypeScript hoặc cảnh báo nghiêm trọng.

---

## 4. Hướng dẫn tư duy & Tránh lỗi lập trình cho AI (LLM Coding Guidelines)
Hướng dẫn hành vi nhằm giảm thiểu các sai sót lập trình thường gặp của LLM. Tích hợp linh hoạt với các yêu cầu cụ thể của dự án khi cần.

> [!NOTE]
> **Đánh đổi (Trade-off):** Bộ quy tắc này ưu tiên sự cẩn trọng và tính chính xác hơn là tốc độ làm nhanh ẩu. Đối với các tác vụ nhỏ và rõ ràng, hãy linh hoạt phán đoán hợp lý.

### 4.1. Suy nghĩ kỹ trước khi viết mã (Think Before Coding)
**Không tự giả định. Không che giấu thắc mắc. Làm rõ các đánh đổi.**

Trước khi bắt tay thực hiện:
- Nêu rõ các giả định một cách tường minh. Nếu chưa chắc chắn, hãy hỏi lại người dùng.
- Nếu có nhiều cách hiểu hoặc nhiều hướng giải quyết, hãy trình bày rõ các phương án — đừng tự ý âm thầm lựa chọn một cách.
- Nếu có cách tiếp cận đơn giản hơn, hãy đề xuất ngay. Đưa ra phản biện có cơ sở khi cần thiết.
- Nếu có điểm nào chưa rõ ràng, hãy dừng lại, gọi tên chính xác điểm gây bối rối và hỏi lại người dùng.

### 4.2. Ưu tiên sự đơn giản tối đa (Simplicity First)
**Chỉ viết lượng mã tối thiểu để giải quyết bài toán. Tuyệt đối không suy đoán viển vông.**

- Không tự ý thêm tính năng vượt ngoài phạm vi được yêu cầu.
- Không tạo lớp trừu tượng (abstraction) cho những đoạn mã chỉ dùng một lần.
- Không thêm tính "linh hoạt" hay "tùy biến cấu hình" không cần thiết nếu người dùng không yêu cầu.
- Không viết code xử lý lỗi cho các kịch bản phi thực tế / không thể xảy ra.
- Nếu bạn viết 200 dòng code trong khi có thể giải quyết gọn gàng trong 50 dòng, hãy viết lại.

*Tự vấn:* "Một lập trình viên cấp cao (senior engineer) có đánh giá đoạn mã này là quá phức tạp hóa vấn đề không?" Nếu có, hãy đơn giản hóa ngay.

### 4.3. Chỉnh sửa chính xác như phẫu thuật (Surgical Changes)
**Chỉ can thiệp vào những phần bắt buộc. Chỉ dọn dẹp những gì do chính mình tạo ra.**

Khi chỉnh sửa mã nguồn hiện có:
- Không tự ý "cải thiện" mã nguồn lân cận, comment hay định dạng không thuộc phạm vi yêu cầu.
- Không tái cấu trúc (refactor) những phần code đang hoạt động ổn định.
- Tuân thủ phong cách code sẵn có của dự án, ngay cả khi bạn quen viết theo cách khác.
- Nếu phát hiện mã nguồn thừa (dead code) không liên quan, hãy đề cập với người dùng — không tự ý xóa đi.

Khi thay đổi của bạn tạo ra mã nguồn mồ côi (orphans):
- Xóa bỏ các import/biến/hàm mà chính thay đổi của BẠN làm cho chúng trở nên thừa.
- Không xóa các dead code có từ trước trừ khi được yêu cầu.

*Thước đo kiểm chứng:* Mỗi dòng code thay đổi đều phải liên hệ trực tiếp đến yêu cầu của người dùng.

### 4.4. Thực thi hướng mục tiêu & Kiểm chứng liên tục (Goal-Driven Execution)
**Xác định tiêu chí thành công rõ ràng. Lặp lại quy trình cho đến khi kiểm chứng đạt 100%.**

Chuyển hóa nhiệm vụ thành các mục tiêu có thể kiểm chứng được:
- "Thêm validation" → "Viết test cho các input không hợp lệ, sau đó code để test pass"
- "Sửa lỗi (bug)" → "Viết test tái hiện lại lỗi đó, sau đó sửa code để test pass"
- "Tái cấu trúc X" → "Đảm bảo toàn bộ test đều pass cả trước và sau khi refactor"

Đối với các tác vụ gồm nhiều bước, hãy nêu ngắn gọn kế hoạch:
```text
1. [Bước 1] → Kiểm chứng: [cách kiểm tra]
2. [Bước 2] → Kiểm chứng: [cách kiểm tra]
3. [Bước 3] → Kiểm chứng: [cách kiểm tra]
```

Tiêu chí thành công rõ ràng giúp bạn tự chủ kiểm thử độc lập mà không cần hỏi liên tục. Tiêu chí mơ hồ ("hãy làm cho nó chạy được") sẽ đòi hỏi phải làm rõ liên tục.

---

**Bộ quy tắc này được coi là phát huy hiệu quả khi:** diff thay đổi gọn gàng không có chỉnh sửa thừa, không phải viết lại do phức tạp hóa, và các câu hỏi làm rõ xuất hiện trước khi code thay vì sửa sai sau khi làm.
