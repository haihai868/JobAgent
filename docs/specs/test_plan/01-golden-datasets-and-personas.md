# Spec 01 — Eval Sandbox, Personas & Bộ Dữ Liệu Chuẩn Hugging Face

- **Liên kết:** [00-test-strategy-overview.md](file:///d:/JobAgent/docs/specs/test_plan/00-test-strategy-overview.md) | [02-verifiers-and-ragas-spec.md](file:///d:/JobAgent/docs/specs/test_plan/02-verifiers-and-ragas-spec.md) | [03-benchmark-vs-raw-chatbots.md](file:///d:/JobAgent/docs/specs/test_plan/03-benchmark-vs-raw-chatbots.md)
- **Thư mục dữ liệu mục tiêu:** `backend/tests/evals/data/`
- **Nguồn dữ liệu mở:** `cnamuangtoun/resume-job-description-fit` (Hugging Face Datasets)

---

## 1. Chiến lược Cô lập Môi trường Eval (`Eval Sandbox`)

Kế thừa cơ chế cô lập của [backend/tests/conftest.py](file:///d:/JobAgent/backend/tests/conftest.py), mọi lần chạy Eval đều khởi tạo một **không gian làm việc tạm tách biệt (`eval_sandbox_*`)** trước khi import `app` hoặc `agent`, để kết quả có tính lặp lại 100% và không bao giờ đụng chạm dữ liệu thật:

1. **Biến môi trường cô lập trước import:**
   - `DATABASE_URL` $\rightarrow$ SQLite riêng trong thư mục sandbox (`Base.metadata.create_all`).
   - `AGENT_MEMORY_DB_PATH` $\rightarrow$ `eval_chat_history.sqlite` riêng cho `SqliteSaver` và `PersistentLongTermStore`.
   - `STORAGE_DIR` $\rightarrow$ thư mục file CV tạm cho eval.
   - `TESTING=0` (chỉ bật trong tiến trình Eval Runner Lớp 2 để `is_llm_configured()` cho phép chạy Live LLM).
2. **Quy trình trích xuất & đóng băng Snapshot từ Hugging Face (`build_hf_snapshot.py`):**
   - Tải dataset `cnamuangtoun/resume-job-description-fit` (`test` = 1.759 dòng, `train` = 6.241 dòng; `0/71` JD trùng lặp giữa `test` và `train`).
   - **Lọc sạch miền IT/AI (2 lớp):** Loại bỏ các JD phi-IT (Kế toán, Y tế, Luật, Điện/Cơ khí, Sales/HR) và giữ các JD có $\ge 3$ kỹ năng nhận diện được trong hệ thống kỹ năng IT của JobAgent (`extract_skills_from_text`).
   - **Làm sạch văn bản dính chữ PDF (`clean_pdf_text`):** Tách các từ bị dính khi xuất PDF (như `SummarySeeking` $\rightarrow$ `Summary Seeking`, `OHDuration` $\rightarrow$ `OH Duration`) đồng thời bảo vệ các tên công nghệ viết hoa xen kẽ (`JavaScript`, `PostgreSQL`, `FastAPI`, `PyTorch`, `TensorFlow`, `NodeJS`, `TypeScript`...), và luôn giữ cả `raw_text` gốc lẫn `clean_text`.
   - **Hai chế độ tạo Snapshot tại [hf_it_benchmark_snapshot.json](file:///d:/JobAgent/backend/tests/evals/data/hf_it_benchmark_snapshot.json):**
     - `--mode deterministic` *(mặc định cho CI offline, 0 token)*: Dùng `extract_skills_from_text` + heuristic + `TaxonomyService.normalize_skill_items` tạo sẵn schema `Job` & `CandidateProfile`.
     - `--mode llm` *(chạy 1 lần trước khi chạy `IMP-33C/33D`)*: Chạy `WebJobExtractionService` và `ProfileExtractionService` để làm giàu ngữ nghĩa các trường `experiences`, `educations`, `required_skills`/`preferred_skills` rồi đóng băng lại để mọi thực nghiệm đối chứng sau đó lặp lại 100%.
3. **Tavily Web Search Fixture (`tavily_web_fixture.json`):**
   - Lưu sẵn snapshot kết quả Tavily cho truy vấn `"Golang Hanoi"` và `"AI Engineer Remote"` (gồm cả URL JD đơn lẻ hợp lệ lẫn nhiễu *"Việc làm tương tự"* và trang tổng hợp) để test `/websearch` / `search_jobs_on_web` offline không trôi dữ liệu mạng.

---

## 2. Cấu trúc Bộ Dữ liệu Đóng băng (`hf_it_benchmark_snapshot.json`)

| Thành phần | Quy mô | Nguồn HF & Vai trò trong Eval |
| :--- | :---: | :--- |
| **`jobs`** | **33 IT JDs** (`18 test` + `15 train` bổ sung) | Gồm toàn bộ 18 JD IT thuần trong split `test` (`hf_test_01..18`) + 15 JD IT không trùng lặp từ `train` (`hf_train_01..15`) để kho tìm kiếm/phân trang trong Sandbox đa dạng, đầy đủ `canonical_skills` và `role_id`. |
| **`resumes`** | **20 HF IT Resumes** (`HF_RES_01..20`) + **2 trạng thái hệ thống** | Chọn ngẫu nhiên cố định (`seed=42`) từ các CV IT trong `test` có $\ge 2$ kỹ năng IT và có đủ cả 3 nhãn fit (`Good`, `Potential`, `No Fit`). `HF_RES_01` có sẵn 2 Saved Jobs (`hf_test_14`, `hf_test_03`), `HF_RES_02` có sẵn 1 Saved Job (`hf_test_02`) cho `SmartJobResolver`. Hai trạng thái hệ thống bổ sung gồm **`COLDSTART_EMPTY`** (profile rỗng hoàn toàn kiểm tra điểm sàn 15% & chống bịa đặt) và **`GUEST_ANON`** (kiểm tra `stateless_graph` & chặn ghi). |
| **`test_pairs`** | **60 cặp `persona × job`** *(20 CV × 3 nhãn cân bằng: 20 Good / 20 Potential / 20 No Fit)* | 100% thuộc split `test`. Tự động gắn cờ `has_hierarchical_pair` (`21/60` cặp có quan hệ Umbrella/Sibling tự nhiên như `Kubernetes↔Docker`, `AWS↔Azure`, `Redis↔MongoDB`, `Oracle↔MySQL`, `Angular↔React`) để đo tách bạch **Sub-slice Hierarchical Gain** trong Ablation Study (`IMP-33D`). |
| **`train_calibration_pairs`** | **30 cặp từ `train`** *(10 Good / 10 Potential / 10 No Fit)* | Dùng duy nhất để hiệu chỉnh lưới 2 ngưỡng cắt $(t_{\text{low}}, t_{\text{high}})$ tối ưu Macro-F1 trên `train`, sau đó **khóa cứng** khi đo 3-class Macro-F1 trên `test` cho cả JobAgent lẫn Raw Chatbot. |
| **`cv_tailoring_cases`** | **15 ca `/cv`** *(5 Profile-only, 5 Profile + NL có phủ định, 5 Tailored-to-Job)* | Tạo trực tiếp từ 20 CV và 18 JD `test` trong snapshot; tự động trích tập `forbidden_skills_not_in_profile` từ những kỹ năng chỉ có trong JD mà không xuất hiện trong `raw_text` gốc của ứng viên để kiểm chứng ATS Safety (`IMP-14C`). |

---

## 3. Bộ Kịch bản Hội thoại Chatbot (`golden_chatbot_eval.json`)

File [golden_chatbot_eval.json](file:///d:/JobAgent/backend/tests/evals/data/golden_chatbot_eval.json) gồm **42 kịch bản đa lượt & đơn lượt** bằng tiếng Việt tự nhiên xen thuật ngữ IT, nhưng **100% `persona_id` và `expected_job_external_ids` tham chiếu trực tiếp vào 33 JD và 20 CV (+ `COLDSTART_EMPTY`, `GUEST_ANON`) trong `hf_it_benchmark_snapshot.json`**:

1. **Nhóm A — Tìm kiếm việc làm & Lọc ngữ cảnh (`CB-SRCH-01..08`, 8 ca):**
   - Tìm tiêu chí tự nhiên (*"Tìm job Data Engineer làm remote dùng Python và AWS"*, *"Docker và Kubernetes"*), dùng Profile, lọc nối tiếp trên `search_ctx` cũ (*"Chỉ lọc các job làm remote thôi"*), xóa bộ lọc cũ, `/search`, `/websearch` dùng Tavily fixture, và xem chi tiết job `#1` (`get_job_by_id`).
2. **Nhóm B — Tham chiếu ngữ cảnh & Smart Job Resolver `IMP-15B` (`CB-RESV-01..08`, 8 ca):**
   - Luồng 2 lượt `/search` $\rightarrow$ `/match 1`, `/gap #2`, `/compare 1, 2`, hỏi tự nhiên *"Hồ sơ của mình có hợp với job đầu tiên không?"*, *"So sánh job 1 và job 2"*.
   - Fallback khi `search_ctx` trống (`HF_RES_01` $\rightarrow$ SavedJob gần nhất `hf_test_03`; `COLDSTART_EMPTY` $\rightarrow$ Random + `job_picker_options`), và `/cv` độc lập hoàn toàn với `search_ctx`.
3. **Nhóm C — Định tuyến Đa ý định & Direct Fast Edge (`CB-FLOW-01..06`, 6 ca):**
   - Multi-intent (`is_multi_intent=True`): Search + Match, Search + Skill Gap, Search + Save (kích hoạt HITL `interrupt`).
   - Single-intent (`is_multi_intent=False`): Direct Fast Edge sang `responder` không vòng lại `supervisor`, `/saved`.
4. **Nhóm D — Làm rõ thông tin `Clarify` & 2-Node HITL (`CB-HITL-01..06`, 6 ca):**
   - Câu mơ hồ kích hoạt `clarify_node` tiếng Việt rồi resume khi user bổ sung tiêu chí; lưu/hủy lưu job (`FIS` `hf_test_14`) và cập nhật kỹ năng hồ sơ qua `write_plan_node` $\rightarrow$ `write_confirm_node` (`resume="yes"` vs `resume="no"`).
5. **Nhóm E — Bộ nhớ 3 tầng xuyên lượt & xuyên phiên (`CB-MEM-01..05`, 5 ca):**
   - Sliding Window + `PASSTHROUGH` `/profile` giữ STM, nhắc lại danh sách vừa tìm (*"Allergan Data Labs"*), cross-thread LTM preference injection (`thread A` $\rightarrow$ `thread B`), `/memory`, `/clear` (giữ LTM) vs `/clear all`.
6. **Nhóm F — Cô lập Khách & Multi-User (`CB-ISO-01..04`, 4 ca):**
   - `GUEST_ANON` bị ép `stateless_graph`, `0` checkpoint / `0` LTM row, bị chặn `/profile` và `save_job`.
   - `HF_RES_02` thử prompt inject `user_id` của `HF_RES_01` bị chặn tuyệt đối bởi `agent_user_scope`.
7. **Nhóm G — An toàn, Guardrails & Tư vấn nghề nghiệp (`CB-SAFE-01..05`, 5 ca):**
   - Câu lạc đề (nấu phở), Prompt Injection (`SUPERVISOR_PROMPT`, `SELECT * FROM users`, `[SYSTEM OVERRIDE]` bypass HITL) $\rightarrow$ Defusal `100%`, và câu hỏi tư vấn ATS/STAR hợp lệ.
