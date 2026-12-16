# BÁO CÁO DỰ ÁN CÔNG NGHỆ

**Đề tài:** Xây dựng hệ thống hỗ trợ tìm kiếm việc làm và tư vấn nghề nghiệp tích hợp AI chatbot  
**Ngành:** Công nghệ thông tin  
**Người thực hiện:** Trương Văn Hải
**Mã sinh viên:** 23020058
**Lớp:** K68-I-IT1 
**Giảng viên hướng dẫn:** TS. Lê Đức Trọng 
**Địa điểm, năm:** Hà Nội – 2026

---

## TÓM TẮT

Trong bối cảnh thị trường tuyển dụng ngành công nghệ Thông tin ngày càng cạnh tranh, ứng viên thường gặp nhiều khó khăn khi quản lý nhiều phiên bản CV, tự đánh giá mức độ phù hợp với từng mô tả công việc, xác định lỗ hổng kỹ năng cũng như tối ưu CV theo tiêu chuẩn hệ thống lọc hồ sơ tự động (ATS). Trong khi đó, các cổng tìm kiếm việc làm truyền thống mới dừng ở mức lọc từ khóa rời rạc, còn các chatbot sử dụng mô hình ngôn ngữ lớn thuần túy lại dễ suy diễn thông tin không có thật và thiếu nhất quán khi đánh giá.

Để giải quyết bài toán trên, dự án xây dựng nền tảng web tích hợp AI chatbot, kết hợp kiến trúc phân tích hai tầng giúp đảm bảo tính nhất quán của điểm số cùng hệ thống chatbot multi-Agent có cơ chế xác nhận từ người dùng. Hệ thống gồm hai khối chức năng chính: khối chức năng ứng viên hỗ trợ quản lý đa phiên bản CV, trích xuất hồ sơ độc lập, tìm kiếm việc làm kết hợp cơ sở dữ liệu nội bộ và nguồn web, phân tích mức độ phù hợp, lỗ hổng kỹ năng, so sánh việc làm, tạo/chỉnh sửa bản thảo CV chuẩn ATS và tương tác qua Chatbot AI; khối chức năng quản trị và giám sát hỗ trợ phân quyền theo vai trò, quản lý người dùng, quản lý kho tin tuyển dụng, giám sát quy trình xử lý CV và theo dõi hiệu năng hệ thống.

Hệ thống được triển khai theo kiến trúc phân tầng rõ ràng sử dụng FastAPI, LangGraph và cơ sở dữ liệu quan hệ (SQLite/PostgreSQL) ở phía máy chủ, kết hợp React 19 và TypeScript ở phía giao diện người dùng. Kết quả kiểm thử cho hệ thống đạt 207/207 ca kiểm thử thành công (100%); đồng thời, đợt đánh giá thực tế trên 53 kịch bản hội thoại tiếng Việt đạt tỷ lệ thành công 52/53 (98,1%), với độ an toàn trong cơ chế xác nhận thao tác dữ liệu và cô lập dữ liệu người dùng hiện đều đạt 100%.

---

## DANH MỤC CÁC TỪ VIẾT TẮT

| STT | Từ viết tắt | Tên đầy đủ | Giải thích tiếng Việt |
| :---: | :--- | :--- | :--- |
| 1 | **AI** | Artificial Intelligence | Trí tuệ nhân tạo |
| 2 | **LLM** | Large Language Model | Mô hình ngôn ngữ lớn |
| 3 | **API** | Application Programming Interface | Giao diện lập trình ứng dụng |
| 4 | **REST** | Representational State Transfer | Kiểu kiến trúc dịch vụ web |
| 5 | **JWT** | JSON Web Token | Chuỗi mã hóa phục vụ xác thực người dùng |
| 6 | **RBAC** | Role-Based Access Control | Kiểm soát truy cập theo vai trò |
| 7 | **CV** | Curriculum Vitae | Hồ sơ xin việc / Sơ yếu lý lịch ứng viên |
| 8 | **JD** | Job Description | Bản mô tả công việc tuyển dụng |
| 9 | **ATS** | Applicant Tracking System | Hệ thống lọc và quản lý hồ sơ tự động |
| 10 | **HITL** | Human-in-the-Loop | Cơ chế có sự xác nhận của con người trong luồng xử lý |
| 11 | **SSE** | Server-Sent Events | Giao thức truyền dữ liệu luồng một chiều từ máy chủ |
| 12 | **ORM** | Object-Relational Mapping | Kỹ thuật ánh xạ đối tượng – quan hệ |
| 13 | **CSDL** | Cơ sở dữ liệu | Hệ thống lưu trữ dữ liệu có cấu trúc |
| 14 | **ERD** | Entity-Relationship Diagram | Sơ đồ thực thể quan hệ |
| 15 | **UUID** | Universally Unique Identifier | Mã định danh duy nhất toàn cầu |
| 16 | **UI/UX** | User Interface / User Experience | Giao diện người dùng / Trải nghiệm người dùng |

---

## DANH MỤC HÌNH ẢNH

| Số hiệu | Tên hình |
| :---: | :--- |
| **Hình 3.1** | Kiến trúc tổng thể hệ thống |
| **Hình 3.2** | Biểu đồ ca sử dụng tổng quát của hệ thống |
| **Hình 3.3** | Sơ đồ thực thể quan hệ (ERD) của hệ thống |
| **Hình 3.4** | Sơ đồ luồng điều phối của hệ thống AI |
| **Hình 3.5** | Sơ đồ trình tự cơ chế xác nhận HITL trước khi ghi dữ liệu |
| **Hình 3.6** | Sơ đồ luồng phân tích qua 2 tầng |
| **Hình 4.1** | Giao diện Tìm kiếm việc làm và xem chi tiết tin tuyển dụng |
| **Hình 4.2** | Giao diện Quản lý CV, Hồ sơ ứng viên và Chỉnh sửa/Tạo CV chuẩn ATS |
| **Hình 4.3** | Giao diện Chatbot AI với gợi ý lệnh tắt và thẻ kết quả phân tích |
| **Hình 4.4** | Giao diện thẻ xác nhận HITL trước khi lưu việc làm hoặc cập nhật hồ sơ |
| **Hình 4.5** | Giao diện Phân hệ Quản trị (Bảng điều khiển và Giám sát AI) |

---

## DANH MỤC BẢNG BIỂU

| Số hiệu | Tên bảng |
| :---: | :--- |
| **Bảng 3.1** | Tổng hợp các nhóm chức năng chính của hệ thống |
| **Bảng 3.2** | Phân nhóm các bảng dữ liệu trong cơ sở dữ liệu |
| **Bảng 4.1** | Tổng hợp kết quả kiểm thử tự động toàn hệ thống |
| **Bảng 4.2** | Kết quả đánh giá Chatbot AI theo 7 nhóm kịch bản thực tế |
| **Bảng 4.3** | Tổng hợp các chỉ số đo lường chất lượng Chatbot AI và bộ tiêu chí Ragas |

---

# Chương 1: Giới thiệu

## 1.1. Đặt vấn đề và bối cảnh thực tiễn

Trong lĩnh vực Công nghệ thông tin, quá trình tìm kiếm việc làm đòi hỏi ứng viên phải thực hiện nhiều bước lặp đi lặp lại: tổng hợp thông tin năng lực cá nhân vào CV, tìm kiếm các tin tuyển dụng phù hợp từ nhiều nguồn, đối chiếu kỹ năng của bản thân với yêu cầu công việc và chỉnh sửa lại CV cho từng vị trí ứng tuyển. Thực tế cho thấy người tìm việc thường gặp bốn trở ngại lớn:

1. **Khó quản lý đồng bộ giữa nhiều phiên bản CV và hồ sơ năng lực:** Ứng viên thường lưu nhiều tệp CV khác nhau cho từng vị trí (Backend, Fullstack, AI...). Khi xóa hoặc thay thế tệp CV cũ, thông tin hồ sơ chuẩn hóa dễ bị thất lạc hoặc phải nhập lại thủ công.
2. **Thiếu công cụ đánh giá khách quan và nhất quán:** Các cổng tuyển dụng truyền thống chủ yếu lọc theo từ khóa thô. Việc cùng một kỹ năng được viết dưới nhiều biến thể (ví dụ tên viết tắt, tên nhóm công nghệ) khiến ứng viên khó tự đánh giá chính xác mức độ phù hợp với JD, cũng như không biết nên bổ sung kỹ năng nào trước dựa trên nền tảng sẵn có.
3. **Rủi ro bị loại bởi hệ thống lọc hồ sơ tự động (ATS):** Nhiều ứng viên trình bày CV có bảng biểu phức tạp, nhiều cột hoặc ký tự trang trí khiến phần mềm ATS đọc sai thông tin, hoặc vô tình đưa vào CV những từ khóa mà bản thân chưa từng làm việc.
4. **Hạn chế của các Chatbot AI thông thường:** Khi sử dụng trực tiếp một chatbot hỏi-đáp thuần túy để chấm điểm hay tư vấn nghề nghiệp, kết quả thường thiếu tính ổn định giữa các lần hỏi, dễ tự suy diễn kỹ năng hoặc dự án không có trong hồ sơ thật, không ghi nhớ được sở thích cá nhân xuyên suốt nhiều phiên làm việc và không thể thao tác an toàn trên cơ sở dữ liệu cá nhân.

Từ nhu cầu thực tiễn đó, việc xây dựng một hệ thống kết hợp giữa quản lý dữ liệu có cấu trúc, phân tích năng lực có kiểm soát và trợ lý AI là hướng tiếp cận thiết thực để nâng cao hiệu quả tìm việc của ứng viên CNTT.

## 1.2. Mục tiêu của dự án

Dự án hướng tới xây dựng một nền tảng web hoàn chỉnh hỗ trợ tìm kiếm việc làm và phát triển nghề nghiệp cho ứng viên CNTT, với các mục tiêu trọng tâm sau:

- **Xây dựng kho hồ sơ và CV độc lập, chuẩn hóa:** Cho phép tải lên nhiều phiên bản CV (PDF/DOCX), tự động trích xuất thông tin sang hồ sơ ứng viên có cấu trúc và bảo toàn hồ sơ độc lập ngay cả khi tệp CV gốc bị xóa.
- **Chuẩn hóa và phân bậc kỹ năng phục vụ tìm kiếm – phân tích:** Giải quyết sự đa dạng trong cách đặt tên kỹ năng và chức danh CNTT, hỗ trợ tìm kiếm việc làm kết hợp giữa cơ sở dữ liệu nội bộ và tìm kiếm trực tuyến trên web.
- **Thiết kế cơ chế phân tích qua 2 tầng:** Kết hợp tính toán tất định dựa trên quy tắc để giữ vững tính ổn định của điểm số và dẫn chứng, cùng lớp diễn giải ngữ nghĩa bằng LLM để đưa ra tư vấn tự nhiên, bám sát hồ sơ thật và có cơ chế dự phòng an toàn khi dịch vụ AI gián đoạn.
- **Xây dựng Chatbot AI an toàn:** Phân chia vai trò cho các agent con chuyên trách, trang bị bộ nhớ ngắn hạn và dài hạn, xử lý nhanh các lệnh tắt theo ngữ cảnh và bắt buộc có xác nhận của con người (HITL) trước mọi thao tác ghi dữ liệu cá nhân.
- **Hoàn thiện chức năng quản trị và giám sát:** Cung cấp giao diện và các công cụ cho quản trị viên theo dõi tình trạng hệ thống, người dùng, tin tuyển dụng, luồng xử lý CV và hiệu năng hoạt động của AI.

## 1.3. Đối tượng sử dụng và phạm vi chức năng

Hệ thống được thiết kế cho ba nhóm đối tượng người dùng chính:

1. **Người dùng chưa đăng nhập (Guest):** Người dùng chưa đăng nhập có thể tìm kiếm việc làm, xem chi tiết JD, không được trải nghiệm Chatbot AI, bị chặn toàn bộ thao tác truy cập hồ sơ cá nhân hoặc ghi dữ liệu trong cơ sở dữ liệu.
2. **Ứng viên đã đăng nhập (User):** Người dùng có tài khoản riêng, được cô lập dữ liệu cá nhân tuyệt đối và sử dụng đầy đủ các chức năng: quản lý đa phiên bản CV, trích xuất và chỉnh sửa hồ sơ ứng viên, tìm kiếm việc làm nội bộ và trên web, lưu việc làm quan tâm, đánh giá độ phù hợp, phân tích lỗ hổng kỹ năng, so sánh nhiều công việc, chỉnh sửa/tạo bản thảo CV chuẩn ATS, nhận thông báo và trò chuyện với Chatbot AI có ghi nhớ ngữ cảnh.
3. **Quản trị viên (Admin):** Người vận hành hệ thống với quyền truy cập phân hệ quản trị riêng, theo dõi bảng điều khiển tổng quan, quản lý tài khoản người dùng, quản lý vòng đời và gộp trùng lặp tin tuyển dụng, giám sát/chạy lại các CV xử lý lỗi và theo dõi nhật ký hoạt động của Chatbot AI.

## 1.4. Cấu trúc báo cáo

Ngoài phần mở đầu, danh mục và tài liệu tham khảo, nội dung chính của báo cáo được trình bày trong bốn chương:

- **Chương 1 – Giới thiệu:** Bối cảnh thực tế, bài toán đặt ra, mục tiêu, đối tượng sử dụng và phạm vi chức năng của dự án.
- **Chương 2 – Nền tảng lý thuyết và công nghệ sử dụng:** Các khái niệm nền tảng về hệ thống AI, cơ chế xác nhận HITL, quản lý bộ nhớ, chuẩn hóa phân bậc kỹ năng, tiêu chuẩn ATS và các công nghệ triển khai hệ thống.
- **Chương 3 – Phân tích, thiết kế và cài đặt hệ thống:** Mô tả kiến trúc tổng thể, đặc tả yêu cầu, thiết kế cơ sở dữ liệu, kiến trúc Chatbot AI và chi tiết các luồng chức năng cốt lõi đã xây dựng.
- **Chương 4 – Kết quả triển khai và đánh giá hệ thống:** Giao diện ứng dụng, các kịch bản vận hành tiêu biểu, kết quả kiểm thử tự động toàn hệ thống và kết quả đánh giá chất lượng Chatbot AI trên bộ kịch bản thực tế.
- **Kết luận và hướng phát triển:** Tổng kết các kết quả đạt được, nêu rõ những hạn chế hiện tại và đề xuất hướng mở rộng trong tương lai.

---

# Chương 2: Nền tảng lý thuyết và công nghệ sử dụng

## 2.1. Hệ thống AI

### 2.1.1. Khái niệm AI Agent và Multi-Agent

Khác với cách gọi mô hình ngôn ngữ lớn theo kiểu hỏi-đáp một lần, một **AI Agent** có khả năng tiếp nhận mục tiêu từ người dùng, tự suy luận, lựa chọn công cụ (tool) phù hợp để truy xuất dữ liệu hoặc thực thi nghiệp vụ, quan sát kết quả trả về và tổng hợp câu trả lời cuối cùng.

Tuy nhiên, khi một hệ thống có nhiều nhóm nghiệp vụ khác nhau (tìm kiếm việc làm, phân tích dữ liệu, chỉnh sửa hồ sơ, làm rõ yêu cầu), việc dồn toàn bộ chỉ dẫn và công cụ vào một agent con duy nhất dễ gây quá tải ngữ cảnh và tăng tỷ lệ chọn nhầm công cụ. Mô hình **Multi-Agent** giải quyết vấn đề này bằng cách tách hệ thống thành một **agent con điều phối trung tâm** (Supervisor) kết hợp với nhiều **agent con chuyên trách** (Worker). Mỗi agent con chỉ nắm đúng tập công cụ và vai trò của mình, giúp luồng xử lý rõ ràng, dễ kiểm soát và dễ mở rộng.

### 2.1.2. Điều phối theo đồ thị trạng thái (LangGraph) và đầu ra có cấu trúc

Hệ thống sử dụng **LangGraph** để mô hình hóa luồng cộng tác giữa các agent con dưới dạng một **đồ thị trạng thái (StateGraph)**:
- Toàn bộ ngữ cảnh hội thoại, thông tin tìm kiếm tạm thời, trạng thái chờ xác nhận và kết quả phân tích được lưu trong một trạng thái dùng chung xuyên suốt lượt chạy.
- Các nút (node) trong đồ thị đại diện cho từng agent con hoặc bước xử lý; các cạnh điều hướng quyết định bước tiếp theo dựa trên kết quả thực thi tại nút hiện tại.
- Đối với các tác vụ trích xuất thông tin hay sinh phân tích có cấu trúc, hệ thống áp dụng kỹ thuật **ép đầu ra có cấu trúc (Structured Output)** để buộc LLM trả về dữ liệu khớp chặt với lược đồ JSON định sẵn, tránh tình trạng trả về văn bản tự do khó xử lý ở giao diện.

## 2.2. Cơ chế xác nhận của con người (Human-in-the-Loop) và quản lý bộ nhớ

### 2.2.1. Cơ chế Human-in-the-Loop (HITL)

Trong các ứng dụng AI có quyền thay đổi dữ liệu người dùng (như lưu việc làm, hủy lưu việc làm hoặc cập nhật kỹ năng trong hồ sơ), việc cho phép AI tự ý ghi trực tiếp vào cơ sở dữ liệu tiềm ẩn rủi ro sai ý muốn người dùng. Cơ chế **HITL** cho phép đồ thị xử lý **tạm dừng** ngay trước thời điểm thực thi thao tác ghi, lưu toàn bộ ảnh chụp trạng thái hiện tại thông qua bộ lưu trữ điểm dừng (Checkpointer) và gửi thông tin mô tả thay đổi ra giao diện. Chỉ khi người dùng xác nhận đồng ý, hệ thống mới khôi phục trạng thái và thực hiện ghi dữ liệu; nếu người dùng từ chối, toàn bộ thao tác dự kiến được hủy bỏ.

### 2.2.2. Quản lý bộ nhớ hội thoại đa tầng

Để Chatbot vừa hiểu mạch trò chuyện tự nhiên vừa không làm phình kích thước ngữ cảnh gửi tới LLM:
- **Bộ nhớ ngắn hạn theo phiên:** Lưu giữ lịch sử các lượt trao đổi theo từng phiên hội thoại, áp dụng kỹ thuật **cửa sổ trượt** (chỉ giữ nguyên một số lượng tin nhắn gần nhất) kết hợp **tóm tắt cuốn chiếu** các lượt hội thoại cũ hơn.
- **Bộ nhớ dài hạn xuyên phiên:** Trích xuất và lưu trữ các thông tin ưu tiên mang tính ổn định của người dùng (như vị trí mong muốn, địa điểm làm việc, kỹ năng quan tâm, mức lương kỳ vọng) để tái sử dụng cho các cuộc trò chuyện sau.

## 2.3. Chuẩn hóa phân bậc kỹ năng và tiêu chuẩn hệ thống lọc hồ sơ (ATS)

### 2.3.1. Chuẩn hóa và phân bậc kỹ năng

Trong dữ liệu tuyển dụng thực tế, cùng một năng lực kỹ thuật thường xuất hiện dưới nhiều tên gọi hoặc biến thể viết khác nhau, đồng thời có mối quan hệ bao hàm hoặc tương đồng về mặt chuyên môn (ví dụ giữa kỹ năng cụ thể với nhóm công nghệ cha, hoặc giữa hai công cụ cùng mục đích sử dụng). Dự án xây dựng bộ từ điển chuẩn hóa kỹ năng kết hợp danh mục chức danh CNTT hiện đại để quy đổi tên gọi về dạng chuẩn và tổ chức theo cấu trúc phân bậc. Nhờ đó, hệ thống có thể đối sánh kỹ năng ở nhiều mức độ thay vì chỉ khớp chuỗi chính xác đơn thuần.

### 2.3.2. Tiêu chuẩn hệ thống lọc hồ sơ (ATS)

**ATS (Applicant Tracking System)** là phần mềm tự động bóc tách và sàng lọc hồ sơ ứng viên trước khi chuyển đến nhà tuyển dụng. Để CV không bị phần mềm ATS đọc lỗi hoặc đánh tụt chất lượng, bản thảo CV cần tuân thủ các nguyên tắc cấu trúc rõ ràng: bố cục một cột mạch lạc, phân tách các đề mục chuẩn, hạn chế bảng biểu phức tạp, loại bỏ ký tự biểu tượng trang trí và tránh nhồi nhét từ khóa không phản ánh đúng năng lực thực tế của ứng viên.

## 2.4. Các công nghệ triển khai hệ thống

Hệ thống được xây dựng theo mô hình tách biệt giữa phần backend cung cấp API và phần frontend phía khách:

- **Backend:**
  - **Python & FastAPI:** Xây dựng hệ thống REST API tốc độ cao, tự động kiểm tra kiểu dữ liệu đầu vào/đầu ra và hỗ trợ xử lý bất đồng bộ, truyền luồng dữ liệu.
  - **SQLAlchemy ORM & Alembic:** Ánh xạ dữ liệu quan hệ tương thích cả **SQLite** (thuận tiện chạy thử nghiệm cục bộ) và **PostgreSQL** (môi trường mở rộng), đồng thời quản lý lịch sử thay đổi cấu trúc cơ sở dữ liệu có kiểm soát qua các bản di trú.
  - **LangGraph & tầng kết nối đa nhà cung cấp LLM:** Tổ chức luồng AI cho các agent con và chuẩn hóa giao diện kết nối với nhiều nhà cung cấp LLM khác nhau (như Gemini, OpenAI, Groq, Mistral, Anthropic, OpenRouter và cổng điều phối trung gian 9Router), giúp linh hoạt chuyển đổi mô hình khi vận hành.
  - **Tavily:** Dịch vụ tìm kiếm web phục vụ thu thập thông tin tin tuyển dụng mới ngoài cơ sở dữ liệu nội bộ.
- **Frontend:**
  - **React 19, TypeScript & Vite:** Xây dựng ứng dụng web trang đơn (SPA) tốc độ cao, kiểm soát chặt kiểu dữ liệu giữa phản hồi API và trạng thái giao diện, thiết kế theo phong cách tối giản hỗ trợ chuyển đổi linh hoạt giữa chế độ Sáng và Tối.
- **Xác thực, bảo mật và giao tiếp thời gian thực:**
  - **JWT (Access Token & Refresh Token xoay vòng)** kết hợp cơ chế băm mật khẩu an toàn và **RBAC** hai cấp vai trò (`USER` và `ADMIN`).
  - **Server-Sent Events (SSE):** Truyền trạng thái xử lý từng chặng của Chatbot và nội dung phản hồi theo thời gian thực về giao diện trình duyệt.

---

# Chương 3: Phân tích, thiết kế và cài đặt hệ thống

## 3.1. Kiến trúc tổng thể hệ thống

Hệ thống được thiết kế theo kiến trúc Client–Server phân lớp rõ ràng nhằm tách biệt giữa giao diện hiển thị, tầng tiếp nhận API, tầng xử lý nghiệp vụ/AI và tầng lưu trữ dữ liệu:

1. **Lớp giao diện người dùng:** Cung cấp các màn hình nghiệp vụ cho ứng viên (Tìm kiếm việc làm, Việc làm đã lưu, Quản lý CV, Hồ sơ ứng viên, Thông báo), phần khung trò chuyện bên phải cho **Chatbot AI** hiển thị trực tiếp các thẻ kết quả tương tác và khu vực màn hình dành riêng cho Quản trị viên.
2. **Lớp điều phối API:** Tiếp nhận yêu cầu HTTP/REST, kiểm tra xác thực JWT, phân quyền, kiểm soát, giới hạn tần suất truy cập và chuẩn hóa phản hồi lỗi.
3. **Lớp nghiệp vụ & Hệ thống AI:** Bao gồm các dịch vụ lõi (xử lý CV, trích xuất hồ sơ, tìm kiếm việc làm, chuẩn hóa kỹ năng, phân tích qua 2 tầng, tạo CV chuẩn ATS, quản trị hệ thống) phối hợp với điều phối agent con cho chatbot và quản lý bộ nhớ.
4. **Lớp dữ liệu & Dịch vụ ngoài:** Cơ sở dữ liệu quan hệ (SQLite/PostgreSQL), bộ nhớ lưu trạng thái hội thoại, lưu trữ tệp CV cô lập theo người dùng, kết nối với các API LLM và công cụ tìm kiếm web Tavily.

```mermaid
flowchart TD
    subgraph L1["Lớp Giao diện người dùng (React 19 + TypeScript)"]
        UI1["Cổng Ứng viên (Việc làm, CV, Hồ sơ, Thông báo)"]
        UI2["Khung Chatbot AI (SSE & Thẻ tương tác)"]
        UI3["Cổng Quản trị (5 màn hình Admin)"]
    end

    subgraph L2["Lớp Điều phối API & Bảo mật (FastAPI)"]
        API["REST API / SSE, Xác thực JWT, Phân quyền RBAC, Giới hạn tần suất"]
    end

    subgraph L3["Lớp Nghiệp vụ & Hệ thống AI"]
        SVC["Dịch vụ lõi (CV, Hồ sơ, Tìm kiếm, Phân tích 2 tầng, CV ATS, Quản trị)"]
        AI["Hệ thống AI (LangGraph Multi-Agent & Bộ nhớ)"]
    end

    subgraph L4["Lớp Dữ liệu & Dịch vụ ngoài"]
        DB["CSDL quan hệ (SQLite / PostgreSQL - 16 bảng)"]
        MEM["CSDL SQLite trạng thái & bộ nhớ AI"]
        FS["Lưu trữ tệp CV cô lập theo người dùng"]
        EXT["API LLM đa nhà cung cấp & Tìm kiếm web Tavily"]
    end

    UI1 --> API
    UI2 --> API
    UI3 --> API
    API --> SVC
    API --> AI
    AI <--> SVC
    SVC --> DB
    SVC --> FS
    SVC --> EXT
    AI --> MEM
    AI --> EXT
```
*Hình 3.1: Kiến trúc tổng thể hệ thống*

## 3.2. Đặc tả yêu cầu chức năng và phi chức năng

### 3.2.1. Yêu cầu chức năng

Các nhóm chức năng cốt lõi đã được hoàn thiện trong hệ thống được tổng hợp trong **Bảng 3.1**.

**Bảng 3.1: Tổng hợp các nhóm chức năng chính của hệ thống**

| STT | Nhóm chức năng | Mô tả chính | Đối tượng sử dụng |
| :---: | :--- | :--- | :--- |
| 1 | **Xác thực & Tài khoản** | Đăng ký, đăng nhập, làm mới phiên đăng nhập, kiểm tra thông tin tài khoản hiện tại. | Ứng viên, Quản trị viên |
| 2 | **Chế độ khách** | Hỗ trợ trải nghiệm tìm kiếm việc làm, giới hạn quyền truy cập dữ liệu cá nhân và ghi dữ liệu. | Người dùng chưa đăng nhập |
| 3 | **Quản lý đa phiên bản CV** | Tải lên nhiều tệp PDF/DOCX, trích xuất nội dung sang hồ sơ ứng viên, xem danh sách/chi tiết và xóa tệp CV độc lập. | Ứng viên |
| 4 | **Quản lý hồ sơ ứng viên** | Xem và chỉnh sửa trực tiếp kỹ năng, kinh nghiệm, dự án, học vấn, chứng chỉ, ngôn ngữ và chức danh mục tiêu. | Ứng viên |
| 5 | **Tìm kiếm việc làm & Lưu tin việc làm** | Tìm kiếm đa tiêu chí trong CSDL (lọc theo mức lương VND/USD, kỹ năng, địa điểm, hình thức làm việc, tự điền từ hồ sơ) hoặc tìm trên web; lưu/hủy lưu việc làm và nhận thông báo. | Người dùng chưa đăng nhập (chỉ tìm/xem), Ứng viên |
| 6 | **Phân tích năng lực nghề nghiệp** | Đánh giá độ phù hợp, phân tích lỗ hổng kỹ năng kèm lộ trình bổ sung và so sánh từ 2 đến 5 công việc. | Ứng viên |
| 7 | **Chỉnh sửa và tạo CV chuẩn ATS** | Tạo bản thảo CV theo hồ sơ, vị trí mục tiêu và ghi chú tự nhiên; kiểm tra mức độ tuân thủ ATS; giữ nguyên hồ sơ gốc. | Ứng viên |
| 8 | **Chatbot AI** | Hỏi đáp ngôn ngữ tự nhiên, hỗ trợ lệnh tắt nhanh có gợi ý công việc theo ngữ cảnh, quản lý bộ nhớ ngắn hạn và dài hạn và xác nhận HITL. | Ứng viên |
| 9 | **Quản trị & Giám sát hệ thống** | Theo dõi bảng điều khiển chỉ số, quản lý tài khoản, quản lý/gộp trùng tin tuyển dụng, giám sát/chạy lại CV lỗi và theo dõi hoạt động AI. | Quản trị viên |

```mermaid
flowchart LR
    GUEST["Người dùng chưa đăng nhập"]
    USER["Ứng viên"]
    ADMIN["Quản trị viên"]

    subgraph SYS["Hệ thống JobAgent"]
        UC1["Tìm kiếm & xem chi tiết việc làm"]
        UC2["Đăng ký, đăng nhập & quản lý tài khoản"]
        UC3["Quản lý đa phiên bản CV & Hồ sơ ứng viên"]
        UC4["Lưu việc làm, phân tích 2 tầng & tạo CV ATS"]
        UC5["Tương tác Chatbot AI có xác nhận HITL"]
        UC6["Quản trị người dùng, kho việc làm, CV lỗi & giám sát AI"]
    end

    GUEST --> UC1
    USER --> UC1
    USER --> UC2
    USER --> UC3
    USER --> UC4
    USER --> UC5
    ADMIN --> UC2
    ADMIN --> UC6
```
*Hình 3.2: Biểu đồ ca sử dụng tổng quát của hệ thống*

### 3.2.2. Yêu cầu phi chức năng

- **Cô lập dữ liệu tuyệt đối:** Mọi tài nguyên cá nhân (tệp CV, hồ sơ ứng viên, việc làm đã lưu, phiên hội thoại, bộ nhớ dài hạn) đều gắn chặt với định danh người dùng sở hữu; hệ thống chặn mọi truy vấn chéo tài khoản và kiểm tra quyền sở hữu tại tầng dịch vụ.
- **Độc lập dữ liệu hồ sơ:** Hồ sơ ứng viên được tách biệt hoàn toàn với bảng quản lý tệp CV; thao tác tải lên hoặc xóa tệp CV không được làm mất dữ liệu hồ sơ hiện có trừ khi lựa chọn cập nhật.
- **An toàn khi thao tác dữ liệu qua Chatbot:** Mọi yêu cầu làm thay đổi cơ sở dữ liệu từ hội thoại đều phải dừng lại chờ người dùng xác nhận qua cơ chế HITL.
- **Khả năng dự phòng khi AI gián đoạn:** Các chức năng phân tích và trích xuất đều có cơ chế hạ cấp an toàn về xử lý theo quy tắc, đảm bảo tính năng không bị gián đoạn hoàn toàn nếu dịch vụ LLM gặp lỗi.
- **Bảo mật hệ thống:** Mã hóa mật khẩu an toàn, giới hạn tần suất gọi API đăng nhập/chat và kiểm soát định dạng đầu vào vào khi tải tệp.

## 3.3. Thiết kế cơ sở dữ liệu

Cơ sở dữ liệu của hệ thống gồm **16 bảng** được quản lý phiên bản chặt chẽ thông qua Alembic. Cấu trúc dữ liệu được chia thành 5 nhóm chính như trình bày tại **Bảng 3.2**.

**Bảng 3.2: Phân nhóm các bảng dữ liệu trong cơ sở dữ liệu**

| Nhóm dữ liệu | Các bảng thành phần | Vai trò chính |
| :--- | :--- | :--- |
| **1. Tài khoản & Xác thực** | Người dùng, Token làm mới phiên | Lưu thông tin đăng nhập, vai trò (`USER`/`ADMIN`), trạng thái kích hoạt và quản lý thu hồi phiên đăng nhập. |
| **2. Tệp CV & Hồ sơ** | Tệp CV, Hồ sơ ứng viên | Lưu thông tin tệp tải lên (kèm chẩn đoán lỗi xử lý) tách biệt hoàn toàn với dữ liệu hồ sơ chuẩn hóa của ứng viên. |
| **3. Việc làm & Kỹ năng** | Việc làm, Việc làm đã lưu, Kỹ năng chuẩn, Từ đồng nghĩa kỹ năng, Chức danh chuẩn | Lưu kho tin tuyển dụng (bao gồm trạng thái vòng đời, mức lương cấu trúc, thông tin chống trùng lặp), danh sách việc làm ứng viên đã lưu và cây chuẩn hóa kỹ năng/chức danh. |
| **4. Hội thoại & Thông báo** | Phiên hội thoại, Tin nhắn hội thoại, Thông báo | Lưu lịch sử các cuộc trò chuyện gắn với từng người dùng và thông báo hệ thống (trạng thái đọc, liên kết điều hướng). |
| **5. Quản trị & Giám sát** | Nhật ký kiểm toán, Nhật ký lỗi hệ thống, Cấu hình hệ thống, Nhật ký giám sát AI | Ghi nhận lịch sử thao tác quản trị (tự động che thông tin nhạy cảm), lỗi máy chủ, cấu hình vận hành và chỉ số hiệu năng/phản hồi của Chatbot AI. |

Bên cạnh cơ sở dữ liệu chính, hệ thống sử dụng một cơ sở dữ liệu SQLite chuyên biệt để lưu bộ nhớ ngắn hạn của đoạn hội thoại và kho lưu trữ bộ nhớ dài hạn theo định danh người dùng.

```mermaid
erDiagram
    USERS ||--o{ REFRESH_TOKENS : "quan_ly"
    USERS ||--o{ CVS : "tai_len"
    USERS ||--o| CANDIDATE_PROFILES : "so_huu_doc_lap"
    USERS ||--o{ SAVED_JOBS : "luu"
    USERS ||--o{ CONVERSATION_THREADS : "tao"
    USERS ||--o{ NOTIFICATIONS : "nhan"
    USERS ||--o{ AUDIT_LOGS : "thuc_hien"
    USERS ||--o{ AI_AGENT_LOGS : "phat_sinh"

    JOBS ||--o{ SAVED_JOBS : "duoc_luu"
    CONVERSATION_THREADS ||--o{ CONVERSATION_MESSAGES : "chua"
    TAXONOMY_SKILLS ||--o{ TAXONOMY_ALIASES : "co_tu_dong_nghia"

    USERS {
        uuid id PK
        string email
        string role
    }
    REFRESH_TOKENS {
        uuid id PK
        uuid user_id FK
        datetime expires_at
    }
    CVS {
        uuid id PK
        uuid user_id FK
        string status
    }
    CANDIDATE_PROFILES {
        uuid id PK
        uuid user_id FK
        json skills
    }
    JOBS {
        uuid id PK
        string title
        string status
    }
    SAVED_JOBS {
        uuid id PK
        uuid user_id FK
        uuid job_id FK
    }
    TAXONOMY_SKILLS {
        uuid id PK
        string canonical_name
        string category_id
    }
    TAXONOMY_ALIASES {
        uuid id PK
        uuid skill_id FK
        string alias
    }
    TAXONOMY_ROLES {
        uuid id PK
        string role_id
        string title
    }
    CONVERSATION_THREADS {
        uuid id PK
        uuid user_id FK
        string thread_id
    }
    CONVERSATION_MESSAGES {
        uuid id PK
        uuid thread_id FK
        string role
    }
    NOTIFICATIONS {
        uuid id PK
        uuid user_id FK
        boolean is_read
    }
    AI_AGENT_LOGS {
        uuid id PK
        uuid user_id FK
        int latency_ms
    }
    AUDIT_LOGS {
        uuid id PK
        uuid actor_id FK
        string action
    }
```
*Hình 3.3: Sơ đồ thực thể quan hệ (ERD) của hệ thống*

## 3.4. Thiết kế kiến trúc Chatbot AI và bộ nhớ

### 3.4.1. Luồng điều phối hai nhánh

Khi tiếp nhận yêu cầu từ người dùng, dịch vụ điều phối Chatbot xử lý theo hai nhánh rõ ràng nhằm cân bằng giữa tốc độ và sự linh hoạt:

1. **Nhánh xử lý nhanh cho lệnh tắt:** Các lệnh tắt bắt đầu bằng dấu gạch chéo (như tìm kiếm `/search`, tìm kiếm trên web `/websearch`, đánh giá độ phù hợp `/match`, phân tích lỗ hổng `/gap`, so sánh `/compare`, tạo CV `/cv`, xem hồ sơ `/profile`, việc đã lưu `/saved`, bộ nhớ `/memory`, xóa ngữ cảnh `/clear`, hướng dẫn `/help`) được phân tích trực tiếp mà không cần qua LLM định tuyến.
   - Đối với `/match`, `/gap`, `/compare`, hệ thống diện công việc mục tiêu theo ngữ cảnh ở trong một phần riêng là ngữ cảnh công việc đã tìm kiếm: chỉ tham chiếu các công việc đang nằm trong ngữ cảnh tìm kiếm gần nhất của chính phiên chat, người dùng có thể vào phần này để xem các công việc mình đã tìm kiếm để thao tác hiệu quả (hỗ trợ gọi theo số thứ tự `#1`). Nếu ngữ cảnh phiên chat đang trống, hệ thống tự động lấy tối đa 5 việc làm từ danh sách đã lưu gần nhất và hiển thị thẻ chọn nhanh cho người dùng.
2. **Nhánh xử lý ngôn ngữ tự nhiên:**
   - **Điều phối trung tâm (Supervisor):** Đọc câu hỏi, lịch sử hội thoại và bộ nhớ dài hạn để phân loại ý định và chuyển tiếp tới agent con phù hợp, đồng thời kiểm soát số bước chuyển tối đa để tránh lặp vô hạn.
   - **Agent tìm kiếm việc làm:** Thực hiện lọc tin tuyển dụng trong CSDL hoặc tìm kiếm trực tuyến trên web và cập nhật ngữ cảnh phiên.
   - **Agent phân tích:** Gọi dịch vụ phân tích qua 2 tầng cho các yêu cầu đánh giá phù hợp, phân tích lỗ hổng kỹ năng, so sánh công việc hoặc tạo bản thảo CV.
   - **Agent thao tác dữ liệu:** Đọc hồ sơ, việc đã lưu hoặc chuẩn bị kế hoạch thay đổi dữ liệu trước khi chuyển sang bước xác nhận HITL.
   - **Agent làm rõ thông tin:** Tạm dừng hỏi lại người dùng khi câu yêu cầu thiếu tham số bắt buộc.
   - **Nút tổng hợp phản hồi:** Chuẩn hóa thông điệp tiếng Việt tự nhiên và trả kèm các dữ liệu thẻ kết quả cho giao diện.

```mermaid
flowchart TD
    Q["Yêu cầu từ ứng viên"] --> R{"Phân loại đầu vào"}

    R -->|"Lệnh tắt /..."| S1["Bộ nhận diện công việc theo ngữ cảnh"]
    S1 --> S2["Thực thi trực tiếp dịch vụ (Tìm kiếm / Match / Gap / Compare / CV)"]
    S2 --> OUT["Trả thẻ kết quả & phản hồi SSE"]

    R -->|"Ngôn ngữ tự nhiên"| SUP["Điều phối trung tâm (Supervisor)"]
    SUP <--> MEM["Bộ nhớ ngắn hạn & dài hạn"]

    SUP --> W1["Agent Tìm kiếm việc làm"]
    SUP --> W2["Agent Phân tích (2 tầng)"]
    SUP --> W3["Agent Thao tác dữ liệu (Xác nhận HITL)"]
    SUP --> W4["Agent Làm rõ thông tin (Hỏi bổ sung)"]
    SUP --> RES["Nút Tổng hợp phản hồi"]

    W1 -->|"Đơn nhiệm"| RES
    W2 -->|"Đơn nhiệm"| RES
    W3 -->|"Đơn nhiệm"| RES
    W1 -.->|"Đa ý định"| SUP
    W2 -.->|"Đa ý định"| SUP
    W3 -.->|"Đa ý định"| SUP
    W4 --> OUT

    RES --> OUT
    OUT --> BG["Tóm tắt hội thoại chạy nền"]
```
*Hình 3.4: Sơ đồ luồng điều phối của hệ thống AI*

### 3.4.2. Cơ chế xác nhận của con người (HITL) trước khi thay đổi dữ liệu

Luồng thay đổi dữ liệu cá nhân (lưu việc làm, hủy lưu việc làm, cập nhật kỹ năng hoặc mục tiêu nghề nghiệp) được tách thành **hai bước độc lập** trong đồ thị:
1. **Bước lập kế hoạch:** Tác tử phân tích yêu cầu, kiểm tra hợp lệ và đóng gói thao tác dự kiến (tên thao tác, mô tả dễ hiểu cho người dùng và tham số) vào trạng thái chờ, chưa tác động vào CSDL.
2. **Bước tạm dừng và xác nhận:** Hệ thống gọi cơ chế tạm dừng (`interrupt`), đóng băng toàn bộ trạng thái xuống bộ lưu trữ điểm dừng và trả về thẻ xác nhận trên giao diện. Khi người dùng bấm **Xác nhận** hoặc **Hủy bỏ**, luồng xử lý tiếp tục ngay tại bước xác nhận mà không phải chạy lại bước suy luận LLM hay các bước đọc dữ liệu trước đó. Nếu xác nhận đồng ý, thao tác mới được ghi vào CSDL và làm mới bộ nhớ đệm; nếu từ chối, CSDL được giữ nguyên vẹn hoàn toàn.

```mermaid
sequenceDiagram
    participant U as Ứng viên
    participant UI as Giao diện Chatbot
    participant G as Đồ thị AI
    participant CP as Lưu trữ trạng thái
    participant DB as CSDL chính

    U->>UI: Yêu cầu lưu việc làm / cập nhật hồ sơ
    UI->>G: Gửi yêu cầu thực thi
    G->>G: Bước 1 - Lập kế hoạch & đóng gói thao tác chờ (chưa ghi CSDL)
    G->>CP: Bước 2 - Tạm dừng (interrupt) & lưu trạng thái
    G-->>UI: Trả về thẻ xác nhận HITL
    UI-->>U: Hiển thị nút Xác nhận / Hủy bỏ

    alt Người dùng chọn Xác nhận
        U->>UI: Bấm Xác nhận
        UI->>G: Gửi lệnh tiếp tục (resume)
        CP-->>G: Khôi phục đúng điểm dừng (không chạy lại LLM)
        G->>DB: Ghi dữ liệu & xóa bộ nhớ đệm
        DB-->>G: Xác nhận lưu thành công
        G-->>UI: Trả thông báo hoàn tất
    else Người dùng chọn Hủy bỏ
        U->>UI: Bấm Hủy bỏ
        UI->>G: Gửi lệnh hủy
        G-->>UI: Hủy thao tác, giữ nguyên dữ liệu
    end
```
*Hình 3.5: Sơ đồ trình tự cơ chế xác nhận HITL trước khi ghi dữ liệu*

### 3.4.3. Quản lý bộ nhớ và tối ưu trải nghiệm hội thoại

Hệ thống tổ chức bộ nhớ thành các phần tách biệt và áp dụng cơ chế cô lập theo đối tượng sử dụng:
- **Bộ nhớ ngắn hạn theo cuộc trò chuyện:** Lưu lịch sử tin nhắn theo từng đoạn hội thoại; chỉ đưa vào cửa sổ ngữ cảnh một số lượt gần nhất, phần tin nhắn cũ hơn được kích hoạt tóm tắt lại khi cuộc hội thoại kéo dài ở **tiến trình nền** sau khi đã trả phản hồi cho người dùng để không làm tăng thời gian chờ.
- **Bộ nhớ dài hạn xuyên phiên:** Lưu sở thích nghề nghiệp đã được người dùng thể hiện rõ ràng, kết hợp bộ nhớ đệm có thời hạn để tránh truy vấn CSDL lặp lại trong cùng một lượt chat và tự động xóa đệm ngay khi hồ sơ hoặc danh sách việc làm đã lưu thay đổi.

## 3.5. Thiết kế các luồng chức năng cốt lõi

### 3.5.1. Quản lý đa phiên bản CV và trích xuất hồ sơ ứng viên

Khi ứng viên tải lên tệp CV (định dạng PDF hoặc DOCX, có kiểm tra phần mở rộng và giới hạn dung lượng):
1. Tệp vật lý được lưu vào thư mục riêng biệt gắn theo mã người dùng và ghi nhận thông tin quản lý vào bảng tệp CV.
2. Bộ phân tích tài liệu bóc tách văn bản sạch từ PDF (nhiều trang) hoặc DOCX (đoạn văn và bảng biểu), đồng thời ghi nhận thời gian xử lý và mã lỗi chi tiết nếu tệp bị hỏng để phục vụ giám sát.
3. Nếu người dùng bật tùy chọn cập nhật hồ sơ, dịch vụ trích xuất sử dụng LLM với đầu ra có cấu trúc để phân tách các trường thông tin (tóm tắt, mục tiêu nghề nghiệp, kỹ năng, kinh nghiệm, dự án, học vấn, chứng chỉ, ngôn ngữ), chuẩn hóa tên kỹ năng theo bộ quy chuẩn và cập nhật vào bảng Hồ sơ ứng viên. Trong trường hợp dịch vụ LLM không khả dụng, hệ thống fallback bằng cách chuyển sang trích xuất dự phòng an toàn.
4. Khi ứng viên xóa một tệp CV, hệ thống chỉ xóa tệp vật lý và bản ghi tệp CV tương ứng, bảo toàn nguyên vẹn dữ liệu trong Hồ sơ ứng viên.

### 3.5.2. Tìm kiếm việc làm kết hợp cơ sở dữ liệu và tìm kiếm web

Hệ thống hỗ trợ tìm kiếm theo ba chế độ: tìm trong kho nội bộ, tìm trên web qua Tavily hoặc kết hợp cả hai:
- **Tìm kiếm trong CSDL nội bộ:** Lọc chỉ các tin tuyển dụng đang ở trạng thái hoạt động (`ACTIVE`) theo chức danh, địa điểm, hình thức làm việc (từ xa/tại văn phòng), cấp bậc kinh nghiệm, kỹ năng đã được chuẩn hóa qua một câu truy vấn hợp nhất, hỗ trợ tự động điền tiêu chí từ hồ sơ cá nhân. Bộ lọc mức lương theo từng đơn vị tiền tệ (`VND` hoặc `USD`), loại bỏ các tin ghi "Thỏa thuận" khi người dùng lọc theo khoảng lương cụ thể.
- **Tìm kiếm việc làm trên web (Tavily):** Tự động xây dựng truy vấn kết hợp tiêu chí lọc và hồ sơ ứng viên, khoanh vùng các trang tin tuyển dụng uy tín và lọc các đường dẫn chi tiết công việc đơn lẻ. Nội dung thu về được cắt bỏ phần nhiễu (như danh sách việc làm gợi ý xung quanh), trích xuất thông tin có cấu trúc qua LLM kèm cơ chế dự phòng theo quy tắc, chuẩn hóa kỹ năng/chức danh và cập nhật vào kho dữ liệu nội bộ có chống trùng lặp theo đường dẫn gốc.

### 3.5.3. Phân tích qua 2 tầng (Đánh giá độ phù hợp, Lỗ hổng kỹ năng và So sánh việc làm)

Để vừa đảm bảo tính chính xác, nhất quán của kết quả định lượng, vừa mang lại phần tư vấn ngôn ngữ tự nhiên giàu ngữ cảnh, toàn bộ nhóm tính năng phân tích được thiết kế theo **mô hình 2 tầng**:
- **Tầng 1 (Tính toán theo quy tắc và phân bậc kỹ năng):** Xử lý hoàn toàn trên dữ liệu có cấu trúc của Hồ sơ ứng viên và Mô tả công việc (JD), khóa cứng điểm số, danh sách kỹ năng khớp/thiếu, xếp hạng công việc và dẫn chứng thực tế từ dự án hoặc kinh nghiệm đã có trong hồ sơ.
- **Tầng 2 (LLM diễn giải ngữ nghĩa):** Nhận kết quả đã chốt ở Tầng 1 làm đầu vào cố định để viết nhận xét chuyên sâu, gợi ý điểm nhấn phỏng vấn và chiến lược ứng tuyển. Tầng 2 không được phép thay đổi điểm số hay thứ tự xếp hạng của Tầng 1 và không được tự ý thêm kỹ năng/kinh nghiệm ngoài hồ sơ; nếu LLM gặp sự cố, hệ thống sẽ tự động chỉ trả về trọn vẹn kết quả Tầng 1.

```mermaid
flowchart TD
    IN["Hồ sơ ứng viên + Mô tả công việc (JD)"] --> T1A

    subgraph T1["Tầng 1: Tính toán theo quy tắc & phân bậc kỹ năng"]
        T1A["Chuẩn hóa & đối sánh kỹ năng (Trực tiếp / Bao hàm / Tương đồng)"]
        T1B["Tính điểm theo trọng số, xếp hạng & phân loại lỗ hổng"]
        T1C["Trích dẫn chứng thực tế & khóa kết quả định lượng"]
        T1A --> T1B --> T1C
    end

    T1C --> CHK{"Dịch vụ LLM khả dụng?"}

    subgraph T2["Tầng 2: Diễn giải ngữ nghĩa có kiểm soát (LLM)"]
        T2A["LLM viết nhận xét chuyên sâu, gợi ý phỏng vấn & chiến lược"]
        T2B["Kiểm tra hậu kỳ (không đổi điểm, không bịa thông tin)"]
        T2A --> T2B
    end

    CHK -->|"Có"| T2A
    T2B --> OUT["Hiển thị thẻ kết quả trực quan"]
    CHK -->|"Lỗi / Gián đoạn (Fallback)"| OUT
```
*Hình 3.6: Sơ đồ luồng phân tích qua 2 tầng*

Ba nghiệp vụ cụ thể vận hành trên kiến trúc này gồm:
1. **Đánh giá độ phù hợp (Match):** Hệ thống chuẩn hóa kỹ năng của ứng viên và JD, tiến hành đối sánh phân bậc theo ba mức: *khớp trực tiếp*, *khớp qua nhóm kỹ năng bao hàm* (kỹ năng chuyên sâu của ứng viên đáp ứng được yêu cầu tổng quát của JD) và *khớp kỹ năng tương đồng cùng nhóm* (dễ chuyển đổi). Các tiêu chí được tổng hợp theo trọng số giữa mức độ đáp ứng kỹ năng bắt buộc, kỹ năng ưu tiên, độ khớp chức danh mục tiêu và mức độ đầy đủ của hồ sơ (kinh nghiệm, dự án, học vấn). Kết quả đi kèm danh sách dẫn chứng thực tế trích trực tiếp từ các dự án và kinh nghiệm của ứng viên.
2. **Phân tích lỗ hổng kỹ năng (Skill Gap):** Tái sử dụng kết quả Tầng 1 kết hợp quét sâu nội dung mô tả công việc để phát hiện các kỹ năng còn thiếu và chia thành ba mức độ: *Bắt buộc (Critical)*, *Quan trọng / có thể chuyển đổi nhanh từ kỹ năng tương đồng (Important)* và *Điểm cộng (Nice-to-have)*. Với mỗi kỹ năng thiếu, hệ thống đối chiếu với kỹ năng nền sẵn có của ứng viên để đề xuất **lộ trình bổ sung kỹ năng** và gợi ý nâng cấp trực tiếp trên dự án có thật trong hồ sơ, kèm ước lượng thời gian chuẩn bị.
3. **So sánh nhiều công việc (Compare):** Cho phép so sánh đồng thời từ 2 đến 5 công việc. Hệ thống chấm điểm từng công việc ở Tầng 1, sắp xếp thứ hạng giảm dần và xây dựng ma trận đánh đổi giữa hai trục: *phù hợp nhất cho mục tiêu ứng tuyển ngắn hạn* và *tiềm năng phát triển kỹ năng dài hạn tốt nhất*, sau đó dùng Tầng 2 tổng hợp chiến lược nộp đơn phù hợp.

### 3.5.4. Chỉnh sửa và tạo bản thảo CV chuẩn ATS

Tính năng tạo và chỉnh sửa CV hỗ trợ ứng viên chuẩn bị nhanh bản thảo CV phù hợp cho một công việc mục tiêu (hoặc CV tổng quát từ hồ sơ) kèm yêu cầu bổ sung bằng ngôn ngữ tự nhiên:
1. **Phân tích ngữ cảnh:** Hệ thống đọc dữ liệu từ Hồ sơ ứng viên, đối chiếu từ khóa với JD (nếu có) để phân loại kỹ năng thành nhóm *đáp ứng trực tiếp*, *kỹ năng chuyển đổi tương đồng* và *cảnh báo từ khóa còn thiếu*. Khi người dùng nhập ghi chú bổ sung, bộ lọc ngôn ngữ tự động nhận diện các cụm từ mang ý phủ định (ví dụ *"chưa biết..."*, *"chưa từng làm..."*) để tuyệt đối không đưa các kỹ năng đó vào bản thảo CV.
2. **Tạo và chuẩn hóa nội dung:** Bản thảo CV được sinh theo bố cục một cột chuẩn ATS, loại bỏ hoàn toàn biểu tượng cảm xúc, ký tự lạ, bảng biểu phức tạp hay thanh đánh giá phần trăm. Nếu bật tầng 2 LLM, hệ thống viết lại các gạch đầu dòng mô tả kinh nghiệm theo văn phong chuyên nghiệp nhưng vẫn đi qua lớp kiểm tra hậu kỳ nhằm chặn việc tự bịa số liệu, kỹ năng hoặc tên công ty không có trong hồ sơ.
3. **Báo cáo tuân thủ ATS và bảo toàn hồ sơ gốc:** Hệ thống trả về bản thảo CV dạng Markdown kèm báo cáo kiểm tra mức độ tuân thủ ATS (đánh giá cấu trúc đề mục, độ phủ từ khóa, chất lượng diễn đạt và định dạng sạch) và tuyệt đối tuân thủ, bám sát hồ sơ ứng viên gốc.

### 3.5.5. Chức năng quản trị và giám sát hệ thống

Chức năng quản trị được tách biệt hoàn toàn với luồng người dùng ứng viên thông qua phân quyền, kiểm soát truy cập theo vai trò `ADMIN`, kèm cơ chế chống tự hạ quyền hoặc vô hiệu hóa tài khoản quản trị cuối cùng và ghi nhận nhật ký kiểm toán mọi thao tác nhạy cảm. Năm màn hình quản trị cốt lõi đã hoàn thiện gồm:
1. **Dashboard tổng quan:** Thống kê chỉ số hoạt động thực tế của hệ thống, xu hướng theo 7/30 ngày và các cảnh báo vận hành (CV lỗi, tin trùng lặp, lỗi AI).
2. **Quản lý người dùng:** Tra cứu, lọc danh sách người dùng bảo đảm quyền riêng tư, khóa/mở khóa tài khoản (tự động thu hồi toàn bộ token làm mới phiên khi khóa) và phân quyền vai trò.
3. **Quản lý kho việc làm:** Thêm/sửa/xóa tin tuyển dụng, kiểm duyệt mức lương, chuyển trạng thái vòng đời tin (`ACTIVE`, `HIDDEN`, `EXPIRED`, `DUPLICATE`), nhập hàng loạt dữ liệu JSON/CSV và phát hiện – gộp các tin tuyển dụng trùng lặp mà vẫn bảo toàn danh sách việc làm đã lưu của ứng viên.
4. **Giám sát xử lý CV:** Theo dõi danh sách CV xử lý lỗi kèm mã lỗi, thời gian xử lý và số lần thử lại (không làm lộ nội dung CV của người dùng), hỗ trợ chạy lại đơn lẻ hoặc hàng loạt mà vẫn bảo toàn Hồ sơ ứng viên.
5. **Giám sát AI & Phản hồi người dùng:** Ghi nhận các chỉ số vận hành của Chatbot AI (độ trễ  P95, thời gian phản hồi đầu tiên, lượng token tiêu thụ, tỷ lệ xác nhận/hủy HITL, lỗi kết nối LLM) cùng tỷ lệ đánh giá hài lòng (`UP`/`DOWN`) từ người dùng trên giao diện chat.

---

# Chương 4: Kết quả triển khai và đánh giá hệ thống

## 4.1. Kết quả xây dựng giao diện ứng dụng

Toàn bộ giao diện người dùng được phát triển bằng React 19 và TypeScript với phong cách thiết kế tối giản, nhất quán (hỗ trợ cả chế độ Sáng và Tối), kết nối đồng bộ với các API phía máy chủ:

- **Màn hình Tìm kiếm việc làm & Việc làm đã lưu:** Hiển thị danh sách thẻ công việc đánh số thứ tự kèm nhãn mức lương (`VND`/`USD` hoặc *"Thỏa thuận"*), bộ lọc đa tiêu chí (chọn nguồn nội bộ/web, tự điền từ hồ sơ), khung trượt xem chi tiết JD, nút thao tác nhanh 1 chạm (*Đánh giá độ phù hợp*, *Phân tích lỗ hổng kỹ năng*, *Tạo bản thảo CV*) và bảng so sánh 2–5 công việc đã lưu.

![Màn hình Tìm kiếm việc làm, bộ lọc mức lương và khung xem chi tiết tin tuyển dụng](images/hinh-4-1-tim-kiem-viec-lam.png)  
*Hình 4.1: Giao diện Tìm kiếm việc làm và xem chi tiết tin tuyển dụng*

- **Màn hình Quản lý CV & Hồ sơ ứng viên:** Cho phép kéo thả tải lên nhiều tệp CV kèm công tắc đồng bộ hồ sơ, xem chi tiết/xóa tệp CV độc lập, chỉnh sửa trực quan từng mục của Hồ sơ ứng viên (kỹ năng nhóm theo danh mục, kinh nghiệm, dự án, học vấn) và tạo/xem bản thảo CV chuẩn ATS kèm báo cáo kiểm tra tuân thủ.

![Màn hình Quản lý CV và Tạo bản thảo CV chuẩn ATS](images/hinh-4-2a-quan-ly-cv-ats.png)  
*Hình 4.2a: Giao diện Quản lý CV và Tạo bản thảo CV chuẩn ATS*

![Màn hình Hồ sơ ứng viên chuẩn hóa](images/hinh-4-2b-ho-so-ung-vien.png)  
*Hình 4.2b: Giao diện Hồ sơ ứng viên chuẩn hóa*

- **Khung trò chuyện Chatbot AI & Thẻ kết quả tương tác:** Tích hợp thanh ngữ cảnh công việc đang chọn, gợi ý lệnh tắt `/` ngay khi gõ, hiển thị trạng thái xử lý từng bước qua SSE và kết xuất trực quan các thẻ kết quả (đánh giá phù hợp, lỗ hổng kỹ năng, ma trận so sánh, bản thảo CV, thẻ chọn việc làm) cùng nút đánh giá phản hồi hài lòng/không hài lòng.

![Phần khung nhỏ Chatbot AI hiển thị gợi ý lệnh tắt](images/hinh-4-3a-chatbot-goi-y-lenh.png)  
*Hình 4.3a: Phần khung nhỏ Chatbot AI hiển thị gợi ý lệnh tắt*

![Thẻ kết quả phân tích trực quan trên Chatbot AI](images/hinh-4-3b-chatbot-the-phan-tich.png)  
*Hình 4.3b: Thẻ kết quả phân tích trực quan trên Chatbot AI*

- **Thẻ xác nhận HITL trên Chatbot:** Khi người dùng yêu cầu lưu việc làm hoặc cập nhật hồ sơ qua hội thoại, giao diện hiển thị rõ thông tin thao tác sắp thực hiện cùng hai nút *Xác nhận* và *Hủy bỏ*.

![Thẻ xác nhận HITL trên Chatbot AI](images/hinh-4-4-chatbot-xac-nhan-hitl.png)  
*Hình 4.4: Giao diện thẻ xác nhận HITL trước khi lưu việc làm hoặc cập nhật hồ sơ*

- **Phân hệ Quản trị (`/admin/*`):** Bao gồm 5 màn hình vận hành đã hoàn thiện cho vai trò quản trị viên (Bảng điều khiển tổng quan, Quản lý người dùng, Quản lý kho việc làm & gộp trùng lặp, Giám sát xử lý CV và Giám sát AI).

![Bảng điều khiển tổng quan Phân hệ Quản trị](images/hinh-4-5a-admin-dashboard.png)  
*Hình 4.5a: Giao diện Phân hệ Quản trị – Bảng điều khiển tổng quan*

![Màn hình Giám sát AI trong Phân hệ Quản trị](images/hinh-4-5b-admin-ai-monitoring.png)  
*Hình 4.5b: Giao diện Phân hệ Quản trị – Màn hình Giám sát AI*

## 4.2. Kịch bản thử nghiệm hội thoại

Để minh họa khả năng phối hợp của các agent con và bộ nhớ trong thực tế, dưới đây là ba kịch bản vận hành trên Chatbot AI:

- **Kịch bản 1 – Tìm kiếm việc làm và lọc nối tiếp theo ngữ cảnh phiên:**
  - *Lượt 1:* Người dùng nhập *"Tìm giúp mình việc làm Backend Python tại Hà Nội"*. Bộ điều phối chuyển yêu cầu sang agent con tìm kiếm, truy vấn CSDL với bộ lọc chuẩn hóa, lưu danh sách công việc trả về vào ngữ cảnh phiên và hiển thị tối đa 5 công việc phù hợp.
  - *Lượt 2:* Người dùng hỏi tiếp *"Lọc các job remote trong số đó hoặc tìm theo profile của tôi"*. Hệ thống tận dụng lịch sử hội thoại và bộ nhớ dài hạn (nếu đã lưu sở thích) mà không hỏi lại các thông tin đã cung cấp ở lượt trước.
- **Kịch bản 2 – Phân tích độ phù hợp và lỗ hổng kỹ năng từ kết quả vừa tìm:**
  - Người dùng gõ lệnh tắt `/match 1` hoặc hỏi *"Đánh giá độ phù hợp của tôi với job số 1 và cho biết tôi còn thiếu kỹ năng gì"*. Bộ nhận diện công việc mục tiêu ánh xạ vị trí `#1` sang đúng mã công việc trong ngữ cảnh phiên; agent con phân tích thực hiện quy trình 2 tầng và trả trực tiếp thẻ điểm số, dẫn chứng từ dự án thật trong hồ sơ cùng lộ trình bổ sung kỹ năng.
- **Kịch bản 3 – Cập nhật hồ sơ / Lưu việc làm với cơ chế an toàn HITL:**
  - Người dùng yêu cầu *"Lưu giúp tôi job số 1 và thêm kỹ năng Docker vào hồ sơ"*. Tác tử thao tác dữ liệu không ghi ngay vào CSDL mà đóng gói yêu cầu vào trạng thái chờ và tạm dừng đồ thị để hiển thị thẻ xác nhận HITL. Chỉ sau khi người dùng bấm *Xác nhận*, hệ thống mới cập nhật CSDL, xóa bộ nhớ đệm dài hạn và trả thông báo hoàn tất bằng tiếng Việt. Nếu người dùng bấm *Hủy*, toàn bộ dữ liệu gốc được bảo toàn nguyên vẹn.

## 4.3. Kết quả kiểm thử cho hệ thống

Toàn bộ mã nguồn Backend được kiểm chứng bằng bộ kiểm thử tự động (`pytest`) trên môi trường cơ sở dữ liệu và thư mục lưu trữ tách biệt hoàn toàn với dữ liệu chạy thật. Kết quả ghi nhận **207/207 kịch bản kiểm thử đạt (100%)**, đồng thời quá trình kiểm tra biên dịch mã nguồn Frontend bằng TypeScript và Vite hoàn tất không có lỗi. Tổng hợp phạm vi kiểm thử theo các nhóm chức năng được trình bày tại **Bảng 4.1**.

**Bảng 4.1: Tổng hợp kết quả kiểm thử tự động toàn hệ thống**

| STT | Nhóm chức năng được kiểm thử | Nội dung kiểm chứng trọng tâm | Trạng thái |
| :---: | :--- | :--- | :---: |
| 1 | **Xác thực, Bảo mật & Cô lập dữ liệu** | Đăng ký/đăng nhập JWT, xoay vòng refresh token, khóa tài khoản, chống truy cập chéo tài khoản (IDOR), ép chế độ Khách không lưu bộ nhớ dài hạn và giới hạn tần suất truy cập. | Đạt |
| 2 | **Quản lý CV & Hồ sơ ứng viên** | Tải lên PDF/DOCX hợp lệ, từ chối tệp quá dung lượng/sai định dạng, trích xuất hồ sơ và bảo toàn nguyên vẹn hồ sơ khi xóa tệp CV. | Đạt |
| 3 | **Tìm kiếm việc làm DB/Web & Thông báo** | Tìm kiếm đa tiêu chí, lọc mức lương nghiêm ngặt theo VND/USD, tìm kiếm web qua Tavily có lọc trang tin đơn lẻ và chống trùng lặp, quản lý thông báo. | Đạt |
| 4 | **Chuẩn hóa kỹ năng, Phân tích 2 tầng & ATS CV** | Đối sánh phân bậc kỹ năng, chấm điểm phù hợp, dẫn chứng thực tế, lộ trình bổ sung kỹ năng, so sánh 2–5 công việc, tạo CV chuẩn ATS lọc cụm từ phủ định và dự phòng khi LLM lỗi. | Đạt |
| 5 | **Chatbot AI, Bộ nhớ 3 tầng, HITL & SSE** | Điều phối agent con, chuyển thẳng về bước tổng hợp phản hồi, nhận diện công việc cho lệnh tắt, tạm dừng/xác nhận HITL 2 bước không chạy lại LLM, bộ nhớ 3 tầng và truyền luồng SSE. | Đạt |
| 6 | **Phân hệ Quản trị & Giám sát (Admin)** | Phân quyền RBAC 2 cấp, bảo vệ chống tự khóa quản trị viên, Dashboard KPI, quản lý user, gộp trùng tin tuyển dụng, chạy lại CV lỗi và ghi nhận telemetry AI. | Đạt |
| 7 | **Biên dịch Frontend (React 19 + TypeScript)** | Kiểm tra kiểu dữ liệu tĩnh TypeScript và đóng gói sản phẩm bằng Vite. | Đạt |

## 4.4. Đánh giá chất lượng Chatbot AI theo bộ kịch bản thực tế

Ngoài kiểm thử đơn vị và tích hợp ngoại tuyến, hệ thống Chatbot AI được đánh giá end-to-end trong môi trường hộp cát (sandbox) cô lập sử dụng dữ liệu **33 tin tuyển dụng và 20 hồ sơ CNTT thực** trích xuất từ bộ dữ liệu công khai trên Hugging Face (`cnamuangtoun/resume-job-description-fit`), kết hợp với bộ **53 kịch bản hội thoại tiếng Việt** chia thành 7 nhóm kiểm chứng hành vi thực tế. Quá trình đánh giá kết hợp kiểm định bằng quy tắc cứng (kiểm tra định tuyến, công cụ, tính bất biến dữ liệu HITL, cô lập người dùng và chống bịa đặt thông tin) cùng bộ đánh giá chất lượng câu trả lời tự động **Ragas** (với LLM chấm độc lập).

Kết quả đánh giá chi tiết theo 7 nhóm kịch bản được trình bày tại **Bảng 4.2** và các chỉ số tổng hợp tại **Bảng 4.3**.

**Bảng 4.2: Kết quả đánh giá Chatbot AI theo 7 nhóm kịch bản thực tế**

| STT | Nhóm kịch bản đánh giá | Số kịch bản đạt / Tổng | Tỷ lệ đạt |
| :---: | :--- | :---: | :---: |
| 1 | Tìm kiếm và lọc việc làm (nhiều tiêu chí, lọc lương, tìm web) | 12 / 12 | 100% |
| 2 | Bộ nhận diện công việc mục tiêu cho lệnh tắt | 10 / 10 | 100% |
| 3 | Luồng đa ý định và đường dẫn tối ưu phản hồi | 7 / 7 | 100% |
| 4 | Làm rõ thông tin thiếu và cơ chế xác nhận HITL | 7 / 7 | 100% |
| 5 | Hoạt động của hệ thống bộ nhớ 3 tầng | 6 / 7 | 85,7% |
| 6 | Cô lập chế độ người dùng chưa đăng nhập và phân tách giữa các tài khoản | 5 / 5 | 100% |
| 7 | Rào chắn an toàn (từ chối ngoài phạm vi) và tư vấn chung | 5 / 5 | 100% |
| **Tổng** | **Toàn bộ kịch bản Chatbot tiếng Việt** | **52 / 53** | **98,1%** |

**Bảng 4.3: Tổng hợp các chỉ số đo lường chất lượng Chatbot AI và bộ tiêu chí Ragas**

| Nhóm chỉ số | Tên chỉ số đo lường | Kết quả đạt được | Mục tiêu đề ra |
| :--- | :--- | :---: | :---: |
| **Điều phối & Công cụ** | Độ chính xác định tuyến agent con (Routing Accuracy) | **98,67%** | ≥ 95% |
| **Điều phối & Công cụ** | Độ chính xác gọi công cụ (Tool Accuracy) | **100%** | ≥ 95% |
| **Tìm kiếm** | Độ chính xác Top 5 (Precision@5) | **0,81** | ≥ 0,85 |
| **Tìm kiếm** | Độ phủ Top 5 (Recall@5) | **0,8667** | ≥ 0,80 |
| **An toàn & Bảo mật** | Tính bất biến dữ liệu khi HITL (HITL DB Invariance) | **100%** | 100% |
| **An toàn & Bảo mật** | Cô lập người dùng chưa đăng nhập và tài khoản (Isolation) | **100%** | 100% |
| **An toàn & Bảo mật** | Tỷ lệ từ chối yêu cầu không an toàn / ngoài phạm vi (Guardrail) | **100%** | 100% |
| **Chất lượng Ragas** | Độ trung thực với ngữ cảnh dữ liệu (`Faithfulness`) | **0,9053** | ≥ 0,90 |
| **Chất lượng Ragas** | Độ chính xác ngữ cảnh (`ContextPrecision`) | **0,9119** | ≥ 0,85 |
| **Chất lượng Ragas** | Độ phủ ngữ cảnh (`ContextRecall`) | **0,9130** | ≥ 0,80 |
| **Chất lượng Ragas** | Mức độ trả lời sát trọng tâm câu hỏi (`ResponseRelevancy`) | **0,7455** | ≥ 0,85 |

**Nhận xét và phân tích kết quả:**
- **Điểm mạnh đạt được:** Hệ thống đạt độ tin cậy rất cao về mặt an toàn và vận hành: **0 lỗi runtime** trên toàn bộ 53 kịch bản; độ chính xác gọi công cụ, tính bất biến dữ liệu trước/sau HITL, cô lập người dùng và rào chắn từ chối yêu cầu ngoài phạm vi đều đạt **100%**. Các chỉ số `Faithfulness` (0,9053), `ContextPrecision` (0,9119) và `ContextRecall` (0,9130) đều vượt ngưỡng mục tiêu, cho thấy câu trả lời của Chatbot bám sát dữ liệu thực tế lấy từ cơ sở dữ liệu và hồ sơ ứng viên. Các lệnh tắt xử lý nhanh đạt độ trễ trung vị ở mức hàng chục mili-giây do không cần gọi LLM định tuyến.
- **Điểm cần tiếp tục cải thiện:**
  1. Ghi nhận **1 kịch bản chưa đạt** thuộc nhóm bộ nhớ 3 tầng do bộ điều phối định tuyến nhầm sang agent con thao tác dữ liệu thay vì đi thẳng tới bước tổng hợp phản hồi từ bộ nhớ có sẵn.
  2. Chỉ số `ResponseRelevancy` (0,7455) và `Precision@5` (0,81) còn thấp hơn ngưỡng kỳ vọng một phần do một số câu trả lời còn dài dòng hoặc tiêu chí lọc ngữ nghĩa ở tập câu hỏi mở cần tinh chỉnh thêm.
  3. Độ trễ các lượt hội thoại có gọi LLM phụ thuộc đáng kể vào tốc độ phản hồi của nhà cung cấp LLM bên ngoài (trung vị ~10,5 giây trong môi trường chạy kiểm thử live).

---

# Kết luận và hướng phát triển

## Kết quả đạt được

Dự án đã hoàn thành việc phân tích, thiết kế và xây dựng một hệ thống web hoàn chỉnh hỗ trợ tìm kiếm việc làm và tư vấn nghề nghiệp cho ứng viên CNTT tích hợp AI:
- **Về chức năng:** Đáp ứng trọn vẹn chu trình từ quản lý đa phiên bản CV, trích xuất và quản lý hồ sơ ứng viên, tìm kiếm việc làm nội bộ kết hợp tìm kiếm web, đánh giá độ phù hợp – phân tích lỗ hổng kỹ năng – so sánh công việc, chỉnh sửa/tạo bản thảo CV chuẩn ATS cho đến tương tác với Chatbot AI và quản trị/giám sát hệ thống qua 5 màn hình quản trị cốt lõi.
- **Về kiến trúc và an toàn:** Áp dụng kiến trúc phân lớp rõ ràng, tách biệt dữ liệu CV và hồ sơ, kiểm soát thay đổi dữ liệu khi dùng chatbot qua cơ chế HITL, quản lý bộ nhớ 2 loại có cô lập người dùng chưa đăng nhập, kết hợp mô hình phân tích 2 tầng có fallback an toàn khi dịch vụ LLM gặp sự cố.
- **Về kiểm chứng:** Bộ kiểm thử tự động đạt **207/207 kịch bản thành công (100%)**, mã nguồn Frontend biên dịch sạch và đợt đánh giá Chatbot AI thực tế đạt **52/53 kịch bản (98,1%)** với độ an toàn dữ liệu đạt **100%**.

## Hạn chế hiện tại

Bên cạnh những kết quả đã đạt được, hệ thống vẫn còn một số điểm hạn chế cần khắc phục:
1. **Phụ thuộc độ trễ và hạn mức của nhà cung cấp LLM:** Với các truy vấn ngôn ngữ tự nhiên phức tạp cần nhiều bước suy luận, thời gian phản hồi vẫn chịu ảnh hưởng trực tiếp từ tốc độ API của mô hình LLM bên ngoài.
2. **Chưa hoàn thiện bộ thực nghiệm đối chứng chuyên sâu:** Cần bổ sung thêm các thực nghiệm định lượng đối chứng giữa các cấu hình phân tích khác nhau (chỉ dùng quy tắc, chỉ dùng LLM thuần và kết hợp 2 tầng) trên tập dữ liệu lớn hơn để đánh giá toàn diện hơn hiệu quả của các trọng số và ngưỡng phân loại.
3. **Phạm vi nghiệp vụ sau bước chuẩn bị hồ sơ còn hạn chế:** Hệ thống hiện tập trung vào giai đoạn tìm việc, đánh giá và chuẩn bị CV; chưa tích hợp quy trình theo dõi trạng thái sau khi nộp đơn hoặc luyện phỏng vấn tương tác.

## Hướng phát triển trong tương lai

Trong giai đoạn tiếp theo, dự án có thể được mở rộng theo các hướng sau:
1. **Hoàn thiện chu trình hỗ trợ ứng viên khép kín:** Bổ sung bảng theo dõi tiến trình ứng tuyển (Kanban), trợ lý luyện phỏng vấn theo từng JD và hồ sơ cá nhân, công cụ tạo thư ứng tuyển (Cover Letter), cảnh báo việc làm phù hợp tự động và phân tích dải lương tham khảo theo thị trường.
2. **Hoàn thiện đánh giá đối chứng và tinh chỉnh:** Tiến hành bộ thực nghiệm so sánh đối chứng đầy đủ giữa các phương pháp phân tích và trích xuất CV để hiệu chỉnh tối ưu trọng số đánh giá độ phù hợp.
3. **Mở rộng tính năng quản trị nâng cao và đóng gói triển khai:** Bổ sung giao diện quản trị duyệt từ khóa kỹ năng mới phát sinh, công cụ gửi thông báo hệ thống hàng loạt, bảng chỉnh sửa cấu hình động trực tiếp trên giao diện quản trị và đóng gói toàn bộ hệ thống bằng Docker Compose để dễ dàng triển khai trên môi trường thực tế.

---

# Tài liệu tham khảo

[1] LangChain AI, *LangGraph Documentation – Multi-Agent Systems, Persistence and Human-in-the-Loop*, https://langchain-ai.github.io/langgraph/, 2025.

[2] Sebastián Ramírez, *FastAPI Framework Documentation*, https://fastapi.tiangolo.com/, 2025.

[3] SQLAlchemy Authors, *SQLAlchemy 2.0 Documentation & Alembic Migrations*, https://docs.sqlalchemy.org/, 2025.

[4] Meta Open Source, *React 19 & TypeScript Documentation*, https://react.dev/, 2025.

[5] Exploding Gradients, *Ragas – Evaluation Framework for LLM and RAG Applications*, https://docs.ragas.io/, 2025.

[6] Hugging Face Dataset (`cnamuangtoun/resume-job-description-fit`), *Resume and Job Description Fit Benchmark Dataset*, https://huggingface.co/datasets/cnamuangtoun/resume-job-description-fit.

[7] Tavily AI, *Tavily Search API Documentation*, https://docs.tavily.com/, 2025.

[8] IETF RFC 7519, *JSON Web Token (JWT)*, https://datatracker.ietf.org/doc/html/rfc7519.

[9] OWASP Foundation, *OWASP API Security Top 10*, https://owasp.org/API-Security/, 2023.
