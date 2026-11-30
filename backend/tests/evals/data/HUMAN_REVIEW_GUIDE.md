# Hướng dẫn Review & Chấm Mù Golden Datasets (`backend/tests/evals/data/`)

Tài liệu này giúp bạn rà soát nhanh và hoàn thiện các phần **cần con người hiệu chỉnh hoặc chấm mù** trong 4 bộ Golden Datasets vừa khởi tạo ở `IMP-33B`.

## 1. Quy ước đánh dấu trong JSON
Mỗi item trong 4 file JSON đều có block `"_human_review"` (các script Eval runner sẽ bỏ qua key bắt đầu bằng `_` khi chạy):
- `"status": "NEEDS_REVIEW"` — Đã có bản nháp chạy được ngay, bạn chỉ cần đọc qua và sửa lại văn phong (`user_query`, `natural_language_input`) cho giống cách người dùng thật hay gõ.
- `"status": "NEEDS_HUMAN_LABEL"` — Có trường đang để **`null`** hoặc **`"__TODO_HUMAN__ ..."`** bắt buộc bạn điền mù trước khi dùng cho phép đo chính thức (như `MAE`, `Spearman rho`).
- Sau khi duyệt xong item nào, bạn đổi `"status": "APPROVED"`.

---

## 2. Danh mục việc cần bạn làm theo từng file

### A. [golden_chatbot_eval.json](file:///d:/JobAgent/backend/tests/evals/data/golden_chatbot_eval.json) *(55 ca — ưu tiên cho `IMP-33C`)*
- Toàn bộ 55 ca (7 nhóm A–G, bao gồm 4 ca Tư vấn CV/nghề nghiệp chung ở `CB-SAFE-07..10`) đều đã sẵn sàng chạy thử ngay.
- **Việc cần làm (~10–15 phút):**
  - Tìm các item có `"fields_to_edit": ["turns[0].user_query"]` (đặc biệt Nhóm A, B, C, D, G).
  - Sửa khoảng **15–20 câu hỏi** theo đúng cách gõ tự nhiên của người tìm việc thật (viết tắt như `"tìm job be python hn remote"`, thiếu dấu, nói lấp lửng, hoặc đổi ý giữa chừng ở lượt 2).
  - Rà lại `expected_route_sequence` và `expected_tools` nếu bạn thay đổi ý định của câu hỏi.

### B. [golden_match_gap_eval.json](file:///d:/JobAgent/backend/tests/evals/data/golden_match_gap_eval.json) *(40 cặp — QUAN TRỌNG NHẤT cho `IMP-33D`)*
- **Tuyệt đối không chạy `AnalysisService` rồi chép điểm vào đây** — hãy chấm mù theo đánh giá kỹ sư/HR của bạn dựa trên [eval_personas.json](file:///d:/JobAgent/backend/tests/evals/data/eval_personas.json) và [eval_jobs.json](file:///d:/JobAgent/backend/tests/evals/data/eval_jobs.json).
- **Việc cần làm (~15–20 phút):**
  1. Điền `expert_score` (số nguyên `15..98`) cho 40 cặp (`MG-EXACT-01..10`, `MG-HIER-01..15`, `MG-EVID-01..10`, `MG-COLD-01..05`).
  2. Điền `expert_rank_in_group` (`1`, `2`, `3`...) trong từng nhóm `expert_rank_group` (`RG-01`..`RG-10`) để tính Spearman $\rho$ và Rank-Flip Rate.
  3. Điền `expert_missing_skills` (`critical`, `important`, `nice_to_have`): chú ý các cặp **Umbrella (`ext_trap_a`)** không đánh thiếu nếu ứng viên đã có kỹ năng con, và các cặp **Sibling (`ext_trap_b`)** hạ mức từ `critical` xuống `important`.
  4. `allowed_foundations` và `allowed_project_sources` đã được điền sẵn chính xác từ `eval_personas.json` để chống bịa đặt.

### C. [golden_cv_tailoring_eval.json](file:///d:/JobAgent/backend/tests/evals/data/golden_cv_tailoring_eval.json) *(15 ca)*
- Các tập `forbidden_skills_not_in_profile` và `allowed_anchors` đã được tính khách quan từ `eval_personas.json` & `eval_jobs.json`.
- **Việc cần làm (~5 phút):** Kiểm tra và chỉnh văn phong ở 4 ca có `natural_language_input` (`CVT-03`, `CVT-07`, `CVT-10`, `CVT-12`), đặc biệt các mẫu câu phủ định tự nhiên.

### D. [golden_cv_extraction_eval.json](file:///d:/JobAgent/backend/tests/evals/data/golden_cv_extraction_eval.json) *(15 ca)*
- `CVE-01`..`CVE-05`: Đã có 5 mẫu CV đầy đủ (VN, EN, PDF 2 cột, DOCX bảng, Intern không kinh nghiệm) để chạy smoke benchmark ngay.
- `CVE-06`..`CVE-15`: Đang để placeholder `"__TODO_HUMAN__ ..."` và `null` cho nhãn — bạn dán text từ **10 CV thật đã ẩn danh** (xóa tên, SĐT, email thật) rồi điền `golden_skills`, `golden_experiences`, `golden_educations`, `golden_certifications`.
