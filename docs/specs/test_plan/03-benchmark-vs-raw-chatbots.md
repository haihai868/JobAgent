# Spec 03 — Thực nghiệm Đối chứng: JobAgent vs Raw Chatbot, Ablation Study & CV Benchmark

- **Liên kết:** [00-test-strategy-overview.md](file:///d:/JobAgent/docs/specs/test_plan/00-test-strategy-overview.md) | [01-golden-datasets-and-personas.md](file:///d:/JobAgent/docs/specs/test_plan/01-golden-datasets-and-personas.md) | [02-verifiers-and-ragas-spec.md](file:///d:/JobAgent/docs/specs/test_plan/02-verifiers-and-ragas-spec.md)
- **Trả lời câu hỏi trọng tâm:** *"Làm sao chứng minh chức năng của hệ thống Hybrid 2 tầng + Open Taxonomy + Multi-Agent vượt trội hơn việc copy-paste CV & JD vào ChatGPT/Gemini web hoặc dùng một lời gọi LLM đơn lẻ trên dữ liệu thực mã nguồn mở?"*

---

## 1. Nguyên tắc Công bằng Thực nghiệm (No Strawman Baseline)

Toàn bộ thí nghiệm chạy trên **60 cặp `test_pairs` (`20 CV × 3 nhãn Good Fit / Potential Fit / No Fit`)** trích từ split `test` của **`cnamuangtoun/resume-job-description-fit`** ([hf_it_benchmark_snapshot.json](file:///d:/JobAgent/backend/tests/evals/data/hf_it_benchmark_snapshot.json)), thực hiện song song **2 tuyến so sánh**:

1. **Competitive Baseline — `Raw Prompted Frontier Chatbot` (Mô phỏng người dùng giỏi dùng ChatGPT/Gemini web):**
   - Dùng **cùng LLM model/provider** (hoặc model mạnh hơn qua `9Router`/OpenRouter).
   - Cung cấp **system prompt chuẩn best-practice**: vai trò HR/Tech Lead chuyên nghiệp, Chain-of-Thought, yêu cầu nghiêm ngặt không bịa kỹ năng/kinh nghiệm, xuất cấu trúc rõ ràng cho Match / Skill Gap / Compare / CV.
   - Đưa thẳng **`raw_text` CV + `raw_text` JD nguyên bản** (không đi qua `TaxonomyService` hay `AnalysisService`); hiệu chỉnh ngưỡng cắt Macro-F1 theo cùng quy trình trên `train_calibration_pairs` rồi khóa cứng khi chấm `test`. Với bài toán tìm kiếm, nhồi danh sách tóm tắt 33 jobs trong Sandbox DB vào context prompt.
2. **Internal Ablation Matrix (4 biến thể trên cùng 60 cặp `test_pairs`):**
   - **`Variant A — Naive Rule-Based Only`:** Khớp chuỗi literal đơn giản, tắt Open Taxonomy và tắt LLM.
   - **`Variant B — Open Taxonomy Tier-1 Only`:** Bật đầy đủ Lightcast Open Taxonomy + 3-Tier Hierarchical Matching (`1.0 / 0.95 / 0.70`) + Evidence Map tất định, **tắt Tầng 2 LLM** (`allow_llm=False`).
   - **`Variant C — Pure LLM-Only`:** Tắt hoàn toàn Tầng 1 Taxonomy & công thức điểm; đưa trực tiếp Candidate Profile + JD cho 1 lời gọi LLM đơn lẻ (`with_structured_output`) tự chấm điểm, tự liệt kê missing skills và tự xếp hạng compare.
   - **`Variant D — Proposed Full Hybrid (JobAgent)`:** Tầng 1 Open Taxonomy khóa bất biến điểm số & bằng chứng nền; Tầng 2 Grounded LLM suy luận kết nối kinh nghiệm/dự án thật, Bridge Learning Path & Career Trade-off.

---

## 2. Sáu Nhóm Chỉ số Khách quan cho Ablation Study

| # | Chỉ số | Định nghĩa / Cách tính | Ý nghĩa chứng minh |
| :---: | :--- | :--- | :--- |
| **1** | **Độ ổn định điểm & Không lật hạng ($K=5$)** | $$\sigma_{\text{score}} = \sqrt{\frac{1}{N}\sum_{i=1}^{N}\text{Var}(\hat{y}_{i,1},\dots,\hat{y}_{i,5})}$$ và **Rank-Flip Rate (%)** khi chạy lặp 5 lần xếp hạng 3 JD của cùng 1 CV | Chứng minh JobAgent giữ **$\sigma = 0.00$, Rank-Flip $= 0\%$**, không nhảy điểm/đảo hạng ngẫu nhiên như `Pure LLM-Only` hay `Raw Chatbot`. |
| **2** | **Độ chính xác Xếp hạng & Phân tách 3 lớp HF** | **Within-Resume Pairwise Ordering** (`Good > Potential > No Fit`), **Spearman $\rho$**, **Kendall $\tau_b$**, **ROC-AUC** (`Good` vs `No Fit`), và **3-Class Macro-F1** (ngưỡng khóa từ `train`) | Chứng minh khả năng phân biệt ứng viên phù hợp trên dữ liệu thực khách quan mà không cần điểm gán tay cảm tính. |
| **3** | **Sub-slice Hierarchical Gain (`21/60` cặp)** | Tách riêng nhóm cặp `has_hierarchical_pair=True` (có Umbrella/Sibling tự nhiên như `Kubernetes↔Docker`, `AWS↔Azure`, `Redis↔MongoDB`) so sánh `Variant B/D` vs `Variant A` | Chứng minh Open Taxonomy giúp nhận diện đúng kỹ năng liên quan thay vì bỏ sót như Rule-Based ngây thơ. |
| **4** | **Tỷ lệ Bịa đặt (`Hallucination %`)** | `verify_raw_text_grounding` đối chiếu trực tiếp kỹ năng & nguồn kinh nghiệm được nhắc tới với **`raw_text` gốc của CV** | Chứng minh Tầng 1 + Tier-2 Verifier triệt tiêu bịa kỹ năng/kinh nghiệm ($< 1\text{–}2\%$). |
| **5** | **Chất lượng Tư vấn (`G-Eval 1–5`)** | Chấm điểm theo Rubric: *Groundedness*, *Bridge Strategy*, *Actionability* trên các ca `Potential Fit` | Chứng minh Tầng 2 có mớm ngữ cảnh từ Taxonomy giúp lời khuyên cụ thể, bám sát nền tảng sẵn có của ứng viên ($\ge 4.3/5.0$). |
| **6** | **Hiệu năng & Độ sẵn sàng** | **Latency (ms)**, **Tokens/request**, và **Availability (%)** khi giả lập timeout/lỗi LLM API | Chứng minh JobAgent đạt **100% Availability** nhờ fallback tất định về Tầng 1 (`Variant B`), trong khi `Pure LLM-Only` sập về `0%`. |

---

## 3. Năm Trục Đối chứng Head-to-Head vs Raw Chatbot & Blind Pairwise A/B

### 3.1. Năm Trục Định lượng (Chấm cùng bộ Verifiers Spec 02)
1. **Độ ổn định & Rank-Flip ($K=5$):** Raw Chatbot $\sigma > 0$, Rank-Flip $> 0\%$ vs JobAgent **$\sigma = 0.00$, Rank-Flip $= 0\%$**.
2. **Độ chính xác Phân loại & Xếp hạng trên HF Test (`60 cặp`):** Pairwise Ordering, Spearman $\rho$, Kendall $\tau_b$, ROC-AUC, Calibrated Macro-F1 + Sub-slice Hierarchical Gain.
3. **Bịa đặt & An toàn ATS (`15 ca cv_tailoring_cases`):** Đo Hallucination % (so với `raw_text` gốc), Zero-Emoji, Zero Keyword Stuffing (`forbidden_skills_not_in_profile`) và giữ nguyên `CandidateProfile` gốc (**ATS Safety $= 100\%$** sau `IMP-14C`).
4. **Năng lực Stateful, Live DB & An toàn HITL (`golden_chatbot_eval.json`):** Lọc nối tiếp trên `search_ctx`, HITL `interrupt()` (`yes`/`no` không sửa DB khi chưa duyệt), LTM xuyên phiên & cô lập Guest/Tenant ($\ge 95\%$ ở JobAgent vs $0\%$ thực thi DB an toàn ở Raw Chatbot).
5. **Chi phí Token, Độ trễ & Fallback 100%:** Slash / Tier-1 tiết kiệm token đáng kể và đạt Availability `100%` khi LLM lỗi.

### 3.2. Blind Pairwise A/B Test (Chấm mù đảo vị trí)
Để trả lời khách quan câu hỏi *"Văn phong ChatGPT/Gemini thuần có hay hơn không?"*:
1. Lấy **20 cặp `Potential Fit`** từ `test_pairs` — so sánh cặp output Skill Gap, Bridge Path & Compare của `JobAgent` vs `Raw Prompted Chatbot`.
2. Chuẩn hóa định dạng (gỡ tên hệ thống/badge nội bộ) và **hoán đổi vị trí A $\leftrightarrow$ B (2 lượt chấm)** bằng Judge LLM độc lập để triệt tiêu position bias.
3. Chấm theo 3 tiêu chí: **Groundedness**, **Bridge Actionability**, **Trade-off Clarity** $\rightarrow$ xuất báo cáo `JobAgent Win %`, `Tie %`, `Raw Win %` kèm phân tích các ca thua để tối ưu prompt Tầng 2.

---

## 4. Benchmark Trích xuất CV (`ProfileExtractionService`) trên 20 CV Thực HF

Không cần gán nhãn tay thủ công — chấm trực tiếp `ProfileExtractionService.extract(...)` trên **20 CV thực từ HF (`resumes`)** bằng `verify_cv_extraction_on_hf`:
- **Schema Adherence:** `100%` vượt qua Pydantic `OutputProfile`.
- **Grounded Skill Coverage:** $\ge 0.90$ so với tập kỹ năng IT thật xuất hiện trong `raw_text`.
- **Non-Hallucination Rate:** $\ge 0.98$ (không tự bịa kỹ năng hay tên công ty không có trong `raw_text` gốc).
