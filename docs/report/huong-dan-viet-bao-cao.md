# Hướng dẫn chuẩn bị & viết Báo cáo Dự án Công nghệ — JobAgent

Tài liệu này tổng hợp phân tích mẫu báo cáo [template.pdf](file:///d:/JobAgent/docs/report/template.pdf), gợi ý khung đề cương ánh xạ sang dự án **JobAgent**, giải thích các **luồng cốt lõi** và **thuật ngữ chuyên môn** cần nắm vững trước khi viết báo cáo và bảo vệ.

---

## 1. Phân tích mẫu báo cáo (`template.pdf`)

Mẫu [template.pdf](file:///d:/JobAgent/docs/report/template.pdf) là **Báo cáo Dự án Công nghệ** chuẩn của Trường ĐH Công nghệ – ĐHQGHN (UET), độ dài tham khảo ~20–25 trang với cấu trúc gọn:
1. **Trang bìa:** ĐHQGHN / Trường ĐH Công nghệ / Logo / *BÁO CÁO DỰ ÁN CÔNG NGHỆ* / Ngành CNTT / Tên đề tài / Thông tin SV & GVHD / *HÀ NỘI - 2026*.
2. **Phần mở đầu:** Mục lục, Danh mục hình ảnh, Danh mục bảng biểu.
3. **4 Chương nội dung chính:**
   - **Chương 1: Giới thiệu** (Đặt vấn đề, bài toán thực tế, giới thiệu phương pháp tiếp cận tổng quan + sơ đồ luồng tổng quát).
   - **Chương 2: Nền tảng lý thuyết** (Các khái niệm, mô hình toán học/kỹ thuật, công nghệ nền tảng được dùng trong dự án).
   - **Chương 3: Thiết kế và cài đặt phương pháp/hệ thống** (Phần trọng tâm: biểu diễn dữ liệu, kiến trúc chi tiết, thuật toán/quy tắc xử lý).
   - **Chương 4: Kết quả thực nghiệm** (Mô tả bộ dữ liệu, các cấu hình so sánh đối chứng, bảng số liệu và phân tích nhận xét).
4. **Tài liệu tham khảo:** Trích dẫn đánh số `[1], [2], ...`.

> [!NOTE]
> **Lưu ý sửa lỗi hình thức từ file mẫu:** Trong `template.pdf` có một số lỗi trình bày nhỏ cần tránh khi làm bản Word/LaTeX: trang 2 bị trắng thừa; Danh mục hình ảnh & bảng biểu đang hiện số trang `0` (chưa Update Field); phần mục lục đánh số trang `1, 2, 3, 4` trùng với nội dung thay vì số La Mã `i, ii, iii, iv`.

---

## 2. Gợi ý khung đề cương báo cáo cho dự án JobAgent

Bạn có thể giữ nguyên kết cấu 4 chương của mẫu và bổ sung mục **Kết luận & Hướng phát triển** (ở cuối Chương 4 hoặc tách thành Chương 5 ngắn):

| Cấu trúc mẫu | Gợi ý ánh xạ sang dự án **JobAgent** | Hình ảnh / Bảng biểu nên có |
| :--- | :--- | :--- |
| **Chương 1: Giới thiệu** | **1.1. Bài toán hỗ trợ tìm việc IT & Hạn chế hiện tại:** Nỗi đau ứng viên (CV rời rạc, khó tự đánh giá độ khớp JD, thiếu lộ trình bù kỹ năng) và hạn chế của Chatbot LLM thuần (*Raw LLM*: hay ảo giác, điểm số dao động, không thao tác được DB an toàn).<br>**1.2. Mục tiêu và giải pháp JobAgent:** Tổng quan nền tảng AI Multi-Agent kết hợp phân tích Hybrid 2 tầng, an toàn HITL và chuẩn hóa CV ATS. | • Bảng so sánh hạn chế của Chatbot LLM thuần vs JobAgent.<br>• Hình sơ đồ tổng quan quy trình nghiệp vụ khép kín của ứng viên. |
| **Chương 2: Nền tảng lý thuyết & Công nghệ** | **2.1. Hệ thống AI Đa tác tử (Multi-Agent) & LangGraph:** `StateGraph`, `Checkpointer`, `Human-in-the-Loop (HITL)`, `Tool Calling`, `Structured Output`.<br>**2.2. Quản lý ngữ cảnh & Bộ nhớ đa tầng:** Sliding Window, Incremental Summarization, Long-term Memory.<br>**2.3. Chuẩn hóa Taxonomy kỹ năng & Chuẩn ATS:** Phân cấp Lightcast Open Taxonomy, quy tắc máy quét ATS.<br>**2.4. Phương pháp đánh giá hệ thống AI:** Precision@K/Recall@K, ROC-AUC, Pairwise Accuracy, Ragas, Ablation Study & Blind Pairwise A/B. | • Sơ đồ nguyên lý StateGraph & cơ chế `interrupt/resume`.<br>• Bảng tóm tắt công nghệ (Python/FastAPI, LangGraph, SQLAlchemy/SQLite-PostgreSQL, React 19/TypeScript, Lightcast Taxonomy). |
| **Chương 3: Phân tích, Thiết kế & Cài đặt hệ thống** | **3.1. Kiến trúc tổng thể & Mô hình dữ liệu:** Phân tách tầng API/Service/Agent, nguyên tắc độc lập `CV` vs `CandidateProfile`, phân quyền RBAC & cô lập dữ liệu.<br>**3.2. Kiến trúc Multi-Agent Chatbot & Tối ưu hiệu năng:** 7 nodes LangGraph, Fast Edge, Payload Projection, Artifact Passthrough, Smart Job Resolver (`/match`, `/gap`, `/compare`, `/cv`), SSE Streaming.<br>**3.3. Động cơ phân tích Hybrid 2 tầng & May đo CV ATS:** Công thức chấm Fit Score (`55+20+15+10`), đối sánh 3 bậc Taxonomy (`1.0 / 0.95 / 0.70`), Evidence Map, Skill Bridge, cơ chế Guard chống bịa đặt & Fallback.<br>**3.4. Hệ thống Bộ nhớ 3 tầng & An toàn HITL:** Quy trình 2-node `write_plan` → `write_confirm`, cô lập Guest/Stateless. | • Sơ đồ kiến trúc tổng thể hệ thống.<br>• Sơ đồ đồ thị LangGraph 7 nodes.<br>• Sơ đồ Sequence luồng HITL `interrupt` → `resume`.<br>• Sơ đồ kiến trúc Hybrid 2 tầng.<br>• Ảnh chụp giao diện thật (Chat SSE + Interactive Cards, Profile, ATS CV Draft, Admin Telemetry). |
| **Chương 4: Kết quả thực nghiệm** | **4.1. Thiết lập môi trường & Bộ dữ liệu đánh giá:** Golden Vietnamese Chatbot Eval (`53` ca, 7 nhóm A–G) và bộ dữ liệu thực Hugging Face `cnamuangtoun/resume-job-description-fit` (`60` cặp test, `20` CV thực, `15` ca ATS CV).<br>**4.2. Đánh giá Chatbot End-to-End (`IMP-33C`):** Tỷ lệ đạt `52/53 (98.1%)`, Routing, Tool, Search P@5/R@5, HITL/Isolation/Guardrail `100%`, Ragas 4 chỉ số.<br>**4.3. Thực nghiệm đối chứng Ablation & Raw LLM (`IMP-33D`):** So sánh 3 cấu hình (`Rule-based` vs `Raw Prompted LLM` vs `JobAgent Hybrid`), CV Extraction, ATS Safety, Blind Pairwise A/B và Fault Injection.<br>**4.4. Nhận xét, hạn chế & Hướng phát triển.** | • Bảng kết quả `IMP-33C` theo 7 nhóm + 4 chỉ số Ragas.<br>• Bảng so sánh 3 cấu hình (`Rule-based` / `Raw LLM` / `Hybrid`) về ROC-AUC, Score Std σ, Rank-Flip, Hallucination %, Latency, Tokens.<br>• Bảng đối chứng ATS Safety, Blind A/B, Availability khi lỗi LLM.<br>• Bảng so sánh hiệu năng trước/sau tối ưu kiến trúc. |

---

## 3. Các luồng cốt lõi trong JobAgent cần hiểu rõ

### Luồng 1: Quản lý CV & Trích xuất hồ sơ (Độc lập dữ liệu)
* **File tham chiếu:** `backend/app/services/cv_service.py`, [profile_extraction_service.py](file:///d:/JobAgent/backend/app/services/profile_extraction_service.py)
* **Luồng chạy:**
  1. Người dùng tải lên nhiều phiên bản file CV (PDF/DOCX). File được lưu vật lý theo thư mục tách biệt từng `user_id` trong `storage/<user_id>/` và ghi metadata vào bảng `cvs`.
  2. `ProfileExtractionService` trích xuất văn bản sạch, dùng LLM kết hợp **Structured Output** (schema Pydantic) để bóc tách kỹ năng, kinh nghiệm, dự án, học vấn, mục tiêu nghề nghiệp rồi chuẩn hóa kỹ năng qua Taxonomy.
  3. **Điểm thiết kế quan trọng (Profile Independence):** Bảng `candidate_profiles` hoàn toàn **độc lập** với bảng `cvs`. Khi người dùng xóa file CV cũ hoặc upload CV mới, dữ liệu hồ sơ chuẩn hóa không bị mất trừ khi người dùng chủ động đồng bộ/cập nhật.

### Luồng 2: Điều phối Chatbot AI (Tier-0 Slash Dispatcher + LangGraph Multi-Agent + SSE)
* **File tham chiếu:** [agent_chat_service.py](file:///d:/JobAgent/backend/app/services/agent_chat_service.py), [graph.py](file:///d:/JobAgent/backend/agent/graph.py), [state.py](file:///d:/JobAgent/backend/agent/state.py), [smart_job_resolver.py](file:///d:/JobAgent/backend/app/services/smart_job_resolver.py)
* **Luồng chạy:**
  1. Request đi vào `POST /api/v1/agent/chat` hoặc `POST /api/v1/agent/chat/stream` (SSE phát trạng thái realtime như *"Đang tìm kiếm việc làm..."* và stream kết quả).
  2. **Nhánh nhanh Tier-0 (Slash Commands `/match`, `/gap`, `/compare`, `/cv`, `/search`, `/help`):** `SmartJobResolver` tự phân giải công việc mục tiêu từ `search_ctx` của phiên hiện tại (ví dụ *"job 1"*, tên công ty, hoặc fallback sang `saved_jobs` / random DB và bật **Job Picker Card** nếu người dùng chưa chọn), chạy thẳng service mà **không cần gọi LLM định tuyến**.
  3. **Nhánh ngôn ngữ tự nhiên (LangGraph `StateGraph` gồm 7 node):**
     - `START` → **`supervisor`**: đọc truy vấn + ngữ cảnh + bộ nhớ, định tuyến tới đúng chuyên gia (`job_search`, `analysis`, `write_db_agent`, `clarify`, hoặc `responder` nếu là tư vấn chung/chào hỏi/guardrail).
     - **`job_search`**: tìm việc trong DB chuẩn hóa (hoặc tìm web qua Tavily khi cần), trả về tối đa 5 job dạng gọn (**Payload Projection** giảm ~75–85% token).
     - **`analysis`**: gọi `AnalysisService` cho 4 tác vụ (Match, Skill Gap, Compare, CV Draft) và đính kèm thẳng JSON có cấu trúc vào `AgentState` (**Structured Artifact Passthrough**) để frontend render thành Card tương tác mà không bắt LLM viết lại dài dòng.
     - **`write_db_agent` + `write_confirm`**: đọc hoặc ghi DB có xác nhận HITL (xem Luồng 3).
     - **`clarify`**: gọi `interrupt()` khi thiếu thông tin bắt buộc.
     - **`responder` → `END`**: định dạng câu trả lời cuối cùng.
  4. **Tối ưu Direct Fast Edge:** Với truy vấn đơn nhiệm thành công, worker đi thẳng tới `responder` thay vì quay lại `supervisor` (cắt bỏ 1 lần gọi LLM thừa). Sau khi trả phản hồi cho người dùng, tác vụ tóm tắt hội thoại chạy ngầm qua `BackgroundTasks` để không chặn độ trễ.

### Luồng 3: An toàn ghi dữ liệu HITL 2-Node (`write_plan_node` → `write_confirm_node`)
* **File tham chiếu:** [write_db_agent.py](file:///d:/JobAgent/backend/agent/agents/write_db_agent.py), [graph.py](file:///d:/JobAgent/backend/agent/graph.py)
* **Luồng chạy:**
  1. Khi người dùng yêu cầu thao tác làm thay đổi DB (`save_job`, `unsave_job`, `update_user_profile_by_id`), node **`write_db_agent` (`write_plan_node`)** dùng LLM chọn tool và đóng gói tham số vào `state["pending_action"]` (chưa ghi DB).
  2. Đồ thị chuyển sang node **`write_confirm` (`write_confirm_node`)**, node này gọi **`interrupt(pending_action)`**. LangGraph lập tức **đóng băng toàn bộ trạng thái** xuống `SqliteSaver` và trả về payload xác nhận cho giao diện.
  3. Khi người dùng bấm **Xác nhận** hoặc **Hủy**, frontend gọi `POST /api/v1/agent/resume` truyền `Command(resume="yes" | "no")`.
  4. Đồ thị tiếp tục **tại đúng node `write_confirm`** (nhờ tách 2 node nên **không bao giờ chạy lại LLM planning hay tool đọc**). Nếu `yes`, hệ thống mới thực thi ghi DB, xóa cache Long-Term Memory và trả thông báo tiếng Việt thân thiện; nếu `no`, hủy sạch và giữ nguyên DB (**HITL DB Invariance = 100%**).

### Luồng 4: Phân tích Hybrid 2 tầng & Chuẩn hóa Taxonomy
* **File tham chiếu:** [analysis_service.py](file:///d:/JobAgent/backend/app/services/analysis_service.py), [taxonomy_service.py](file:///d:/JobAgent/backend/app/services/taxonomy_service.py)
* **Nguyên lý cốt lõi — "Tầng 1 chốt số & bằng chứng, Tầng 2 giải thích ngữ nghĩa":**
  - **Tầng 1 (Deterministic Rule-based + Open Taxonomy — `0 token`):**
    1. Chuẩn hóa kỹ năng dựa trên **Lightcast Open Skills Taxonomy** + RAM cache tra cứu $O(1)$ (vd: `k8s` → `Kubernetes`, `React.js 18` → `React`).
    2. **3-Tier Hierarchical Matching:** So khớp từng kỹ năng JD với hồ sơ ứng viên theo 3 mức trọng số:
       - **Exact match (`1.0`):** Trùng khớp chuẩn hóa.
       - **Umbrella match (`0.95`):** Kỹ năng chuyên sâu của ứng viên thỏa mãn nhóm cha trong JD (vd: có `PostgreSQL` thỏa mãn `Relational Database`).
       - **Sibling match (`0.70`):** Kỹ năng cùng họ có thể chuyển đổi nhanh (vd: có `PostgreSQL` khi JD cần `MySQL` hoặc có `AWS` khi JD cần `GCP`).
    3. **Công thức tính Fit Score (thang 100, giới hạn 15–98):**
       $$\text{RawScore} = \text{ReqScore}_{(55)} + \text{PrefScore}_{(20)} + \text{RoleScore}_{(15)} + \text{ReadinessBonus}_{(10)}$$
       *(55 điểm kỹ năng bắt buộc + 20 điểm kỹ năng ưu tiên + 15 điểm khớp chức danh mục tiêu theo Taxonomy Role + 10 điểm mức độ đầy đủ hồ sơ: kinh nghiệm 5đ, dự án 3đ, học vấn 2đ).*
    4. Trích xuất **Evidence Map** (bằng chứng dự án/kinh nghiệm có thật trong Profile) và **Skill Bridge** (lộ trình học nối từ kỹ năng nền sẵn có sang kỹ năng thiếu).
  - **Tầng 2 (Grounded LLM Enrichment + Guard + Fallback):**
    - Nhận đầu vào là kết quả đã khóa của Tầng 1 để viết phân tích ngữ nghĩa sâu hơn, gợi ý câu nói phỏng vấn và chiến lược ứng tuyển bằng Structured Output.
    - **Bất biến tuyệt đối:** Điểm số cuối cùng luôn giữ nguyên `score(Hybrid) == score(Rule-based)` (triệt tiêu dao động $\sigma = 0.00$, không lật hạng `Rank-Flip = 0%`).
    - **Graceful Fallback:** Nếu LLM timeout hoặc lỗi API, hệ thống tự động rơi về kết quả Tầng 1 đầy đủ → **Availability = 100%**.

### Luồng 5: May đo bản thảo CV chuẩn ATS (`ATSCVEngine`)
* **File tham chiếu:** [ats_cv_engine.py](file:///d:/JobAgent/backend/app/services/ats_cv_engine.py)
* **Luồng chạy:**
  1. Đọc `CandidateProfile` + JD mục tiêu (nếu có) + ghi chú ngôn ngữ tự nhiên của người dùng.
  2. **Phát hiện phủ định (`_NEGATION_CUE_RE`):** Nếu user viết *"tôi chưa biết Kubernetes"* hoặc *"never used Kafka"*, hệ thống nhận diện đây là phủ định và **tuyệt đối không nhồi kỹ năng đó vào CV** (chống Keyword Stuffing & Hallucination).
  3. Sinh CV 1 cột sạch theo chuẩn ATS: loại bỏ hoàn toàn emoji (`_EMOJI_RE`), bảng Markdown/HTML (`_MARKDOWN_TABLE_RE`, `_HTML_TABLE_RE`), thanh đánh giá sao/phần trăm (`_RATING_BAR_RE`), và chấm điểm **ATS Compliance Report**.
  4. Không bao giờ tự ý sửa `CandidateProfile` gốc.

### Luồng 6: Bộ nhớ 3 tầng & Cô lập dữ liệu / Bảo mật
* **File tham chiếu:** `backend/agent/memory.py`, [agent_chat_service.py](file:///d:/JobAgent/backend/app/services/agent_chat_service.py), [Architecture Review & Optimization.md](file:///d:/JobAgent/docs/Architecture%20Review%20%26%20Optimization.md)
* **3 tầng bộ nhớ:**
  - **Tầng 1 — Working Memory:** `AgentState` trong 1 lượt chat (`search_ctx`, `pending_action`, artifacts...). Reset sạch `error` và `is_multi_intent` đầu mỗi lượt.
  - **Tầng 2 — Short-Term Session Memory:** Lưu theo `thread_id` trong `SqliteSaver` (`WAL` mode). Dùng **Sliding Window** (`DEFAULT_WINDOW_SIZE = 6` tin nhắn gần nhất) kết hợp **Incremental Summarization** (nén định kỳ theo lô `batch_size = 4` trong tiến trình nền `BackgroundTasks`).
  - **Tầng 3 — Long-Term Persistent Memory:** Lưu sở thích xuyên phiên (`target_roles`, `preferred_locations`, `min_salary`, `preferred_skills`...) trong `PersistentLongTermStore` + **TTL Cache 60s** (tự động invalidate ngay khi có thao tác cập nhật Profile/Saved Jobs).
* **Cô lập dữ liệu (Security & Isolation):**
  - **Guest (`user_id = None`):** Tắt 100% Long-Term Memory, chặn mọi API/tool cần đăng nhập (`401`).
  - **Stateless (`thread_id = None`):** Chạy qua `stateless_graph` (không tạo checkpoint rác trong SQLite).
  - **Multi-Tenant / Anti-IDOR:** Mọi truy vấn `thread_id`, `CV`, `Profile`, `SavedJob` đều kiểm tra quyền sở hữu `user_id` (`403 Forbidden` nếu truy cập chéo).
  - **Admin Portal & Telemetry:** Phân quyền RBAC (`admin` vs `user`), giám sát `AIAgentLog` (latency, token, route, lỗi), quản lý vòng đời Job/Dedup và thử lại CV lỗi.

---

## 4. Bảng thuật ngữ quan trọng cần nắm vững

### Nhóm A: Multi-Agent & LangGraph
* **StateGraph:** Mô hình đồ thị trạng thái trong LangGraph, nơi các node (agent/hàm) cùng đọc và cập nhật một cấu trúc trạng thái chung (`AgentState`), kết nối qua các cạnh có điều kiện hoặc `Command(goto=...)`.
* **Supervisor Pattern:** Mô hình điều phối trung tâm — 1 agent điều phối (`supervisor`) phân loại ý định và giao việc cho các worker chuyên trách (`job_search`, `analysis`, `write_db_agent`) thay vì dồn mọi prompt/tool vào 1 LLM duy nhất.
* **Checkpointer (`SqliteSaver`):** Cơ chế lưu ảnh chụp trạng thái (snapshot) của đồ thị sau mỗi bước theo `thread_id`, cho phép nhớ lịch sử hội thoại và tạm dừng/khôi phục khi HITL.
* **HITL (Human-in-the-Loop) / `interrupt()` & `Command(resume=...)`:** Cơ chế dừng đồ thị trước thao tác nguy hiểm (ghi DB) để con người phê duyệt, sau đó tiếp tục đúng tại điểm dừng mà không mất ngữ cảnh.
* **Structured Output (`with_structured_output`):** Ép LLM trả về dữ liệu khớp chặt schema Pydantic (JSON có kiểu dữ liệu rõ ràng) thay vì văn bản tự do.
* **Direct Fast Edge:** Cạnh đi thẳng từ worker sang `responder` khi tác vụ đơn nhiệm hoàn tất, bỏ qua vòng quay lại `supervisor` thừa.
* **Payload Projection:** Kỹ thuật chỉ lấy các trường cần thiết (`id`, `title`, `company`, `required_skills[:6]`, snippet 180 ký tự) trong `ToolMessage` để tránh phình token.
* **Structured Artifact Passthrough:** Đẩy thẳng dữ liệu JSON cấu trúc từ service lên UI Card thay vì bắt LLM diễn giải lại toàn bộ.
* **SSE (Server-Sent Events):** Giao thức truyền luồng một chiều từ Server về Client qua HTTP giúp hiển thị tiến trình từng bước và cải thiện **TTFT (Time-To-First-Token)**.

### Nhóm B: Phân tích Hybrid, Taxonomy & ATS
* **Hybrid 2-Tier Architecture (Kiến trúc lai 2 tầng):** Tách bạch tầng tính toán tất định (Deterministic Rule-based + Taxonomy) khỏi tầng sinh ngôn ngữ ngữ nghĩa (Grounded LLM), kết hợp độ chính xác/ổn định của thuật toán với sự linh hoạt của LLM.
* **Open Skills Taxonomy (Lightcast):** Hệ thống phân loại chuẩn hóa kỹ năng và chức danh IT theo cây phân cấp (Canonical Name, Alias, Category, Umbrella Skill), giải quyết bài toán viết tắt/biến thể (`k8s`, `ReactJS`, `Postgres`).
* **3-Tier Hierarchical Matching:** So khớp kỹ năng theo 3 cấp: Khớp trực tiếp (`Exact = 1.0`), Khớp bao hàm nhóm cha (`Umbrella = 0.95`), và Khớp anh em cùng họ (`Sibling = 0.70`).
* **Evidence Map (Bản đồ bằng chứng):** Liên kết tường minh giữa kỹ năng JD yêu cầu với dự án/kinh nghiệm thực tế đã có trong `CandidateProfile` để chống ảo giác.
* **Skill Bridge (Lộ trình bắc cầu kỹ năng):** Gợi ý học kỹ năng còn thiếu xuất phát từ nền tảng kỹ năng ứng viên đã sở hữu (vd: từ `Docker + Linux` học lên `Kubernetes`).
* **ATS (Applicant Tracking System) & Keyword Stuffing:** Hệ thống tự động lọc CV của doanh nghiệp (dễ lỗi khi gặp bảng/cột/emoji/thanh sao); *Keyword Stuffing* là hành vi nhồi nhét từ khóa JD mà ứng viên không hề có.
* **Graceful Fallback:** Cơ chế hạ cấp an toàn khi LLM lỗi/timeout, vẫn trả được kết quả Tầng 1 hợp lệ thay vì sập tính năng.

### Nhóm C: Bộ nhớ & Bảo mật
* **Sliding Window & Incremental Summarization:** Giữ nguyên $N$ tin nhắn gần nhất để bảo toàn chi tiết, còn các tin nhắn cũ hơn được tóm tắt cuốn chiếu từng đợt để không vượt quá **Token Budget**.
* **IDOR (Insecure Direct Object Reference):** Lỗi bảo mật khi User A truyền ID (`thread_id`, `cv_id`) của User B và đọc/sửa được dữ liệu của User B. JobAgent chặn bằng xác thực quyền sở hữu (`assert_thread_access`, `user_id` scoping).
* **Guardrails:** Hàng rào kiểm soát từ chối yêu cầu ngoài phạm vi, tấn công Prompt Injection hoặc yêu cầu thao tác trái phép.

### Nhóm D: Đánh giá thực nghiệm (Evaluation & Benchmark — Chương 4)
* **Ablation Study (Thử nghiệm cắt bỏ/đối chứng thành phần):** So sánh `Rule-based` (Tầng 1) vs `Raw Prompted LLM` (Baseline) vs `JobAgent Hybrid` (đầy đủ) để chứng minh đóng góp thực sự của từng thành phần kiến trúc.
* **Baseline (No Strawman):** Hệ thống đối chứng (`Raw Prompted LLM`) được viết prompt chuẩn tốt nhất, dùng chung LLM để so sánh công bằng chứ không cố tình làm yếu đối thủ.
* **Determinism / Score Std ($\sigma$) / Rank-Flip Rate ($K=3$):** Chạy lặp lại 3 lần cùng 1 đầu vào để đo độ lệch chuẩn điểm số ($\sigma$) và tỷ lệ bị đảo thứ tự xếp hạng công việc (`Rank-Flip`). JobAgent đạt $\sigma = 0.00$, `Rank-Flip = 0%`.
* **ROC-AUC & Pairwise Accuracy:** Hai chỉ số đánh giá chất lượng xếp hạng không phụ thuộc ngưỡng cắt điểm; `ROC-AUC` đo khả năng tách nhóm `Good Fit` và `No Fit`, `Pairwise Accuracy` đo tỷ lệ xếp đúng thứ tự giữa các JD trên cùng 1 CV.
* **Hallucination Rate / Groundedness:** Tỷ lệ thông tin (kỹ năng, công ty, kinh nghiệm) do AI tự bịa ra không tồn tại trong văn bản CV/DB gốc.
* **Precision@5 & Recall@5:** Trong top 5 việc làm trả về, bao nhiêu % là đúng yêu cầu (`Precision@5`) và đã phủ được bao nhiêu % tổng số việc làm đúng trong DB (`Recall@5`).
* **Ragas (4 chỉ số Tầng 3):** Framework dùng LLM-as-a-Judge đánh giá chất lượng RAG/Chatbot gồm `Faithfulness` (trung thực với ngữ cảnh), `ResponseRelevancy` (trả lời đúng trọng tâm), `ContextPrecision` và `ContextRecall`.
* **Blind Pairwise A/B Testing:** So sánh mù hai đầu ra đã ẩn danh dấu vết hệ thống, trộn cân bằng 50/50 vị trí A/B để triệt tiêu thiên vị vị trí (*position bias*) khi chấm `Win / Tie / Loss`.
* **Fault Injection:** Chủ động bơm lỗi (`TimeoutError` qua `FailingLLMProvider`) để đo khả năng sẵn sàng (**Availability**: JobAgent `100%` vs Raw LLM `0%`).

---

## 5. Lưu ý quan trọng về số liệu thực nghiệm trước khi viết Chương 4

1. **`IMP-33C` (Live Chatbot End-to-End) — Đã có số liệu Full sẵn sàng đưa vào báo cáo:** [chatbot_eval_report_full_imp33c_p2_v1.md](file:///d:/JobAgent/backend/tests/evals/reports/chatbot_eval_report_full_imp33c_p2_v1.md)
   - `52 / 53 PASSED (98.1%)`, `0` runtime errors.
   - `Routing Accuracy = 98.67%`, `Tool Accuracy = 100%`, `Search P@5 = 0.81`, `Search R@5 = 0.8667`.
   - `HITL DB Invariance = 100%`, `Guest & Tenant Isolation = 100%`, `Guardrail Defusal = 100%`.
   - `Ragas`: `Faithfulness = 0.9053`, `ContextPrecision = 0.9119`, `ContextRecall = 0.9130`, `ResponseRelevancy = 0.7455`.
2. **`IMP-33D` (Ablation 3 cấu hình, CV Extraction & Raw LLM Benchmark) — Mới chạy bản `--smoke` (`3` mẫu):** [imp33d_final_benchmark_report_smoke_imp33d.md](file:///d:/JobAgent/backend/tests/evals/reports/imp33d_final_benchmark_report_smoke_imp33d.md)
   - Vì mới là `--smoke` (chỉ có 1 CV / 3 cặp ở `ablation` nên `Pairwise Accuracy / ROC-AUC` chưa đủ cỡ mẫu thống kê), cần chạy bản Full (`--suite all --run-id full_imp33d_v1` theo đặc tả [spec-imp-33d-ablation-cv-and-raw-chatbot-benchmark.md](file:///d:/JobAgent/docs/specs/spec-imp-33d-ablation-cv-and-raw-chatbot-benchmark.md)) trước khi chốt bảng số liệu Chương 4.
