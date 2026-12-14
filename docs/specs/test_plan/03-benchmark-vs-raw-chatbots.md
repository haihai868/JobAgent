# Spec 03 — Thực nghiệm Đối chứng: JobAgent vs Raw Prompted LLM, Ablation 3 Cấu hình & CV Benchmark

- **Liên kết:** [00-test-strategy-overview.md](file:///d:/JobAgent/docs/specs/test_plan/00-test-strategy-overview.md) | [01-golden-datasets-and-personas.md](file:///d:/JobAgent/docs/specs/test_plan/01-golden-datasets-and-personas.md) | [02-verifiers-and-ragas-spec.md](file:///d:/JobAgent/docs/specs/test_plan/02-verifiers-and-ragas-spec.md) | [spec-imp-33d-ablation-cv-and-raw-chatbot-benchmark.md](file:///d:/JobAgent/docs/specs/spec-imp-33d-ablation-cv-and-raw-chatbot-benchmark.md)
- **Trả lời câu hỏi trọng tâm:** *"Làm sao chứng minh kiến trúc Hybrid 2 tầng + Open Taxonomy + Multi-Agent của JobAgent vượt trội hơn việc copy-paste CV & JD vào ChatGPT/Gemini hoặc chỉ dùng Rule-based đơn lẻ trên dữ liệu thực mã nguồn mở?"*

---

## 1. Nguyên tắc Công bằng Thực nghiệm (No Strawman Baseline)

Toàn bộ thí nghiệm chạy trên **60 cặp `test_pairs` (`20 CV × 3 nhãn Good Fit / Potential Fit / No Fit`)** từ split `test` của **`cnamuangtoun/resume-job-description-fit`** (xuất bản làm giàu riêng ra `hf_it_benchmark_snapshot_llm.json`, **bảo toàn nguyên vẹn** [hf_it_benchmark_snapshot.json](file:///d:/JobAgent/backend/tests/evals/data/hf_it_benchmark_snapshot.json) gốc cho CI & `IMP-33A/B/C`), so sánh trực tiếp **3 cấu hình thống nhất**:

1. **`Rule-based` (Tầng 1 JobAgent đầy đủ):** Bật Lightcast Open Taxonomy Cache ($O(1)$) + 3-Tier Hierarchical Matching (`1.0 / 0.95 / 0.70`) + Evidence Map & Bridge Knowledge tất định, **tắt Tầng 2 LLM** bằng `DisabledLLMProvider()` (`0 token`).
2. **`Raw Prompted LLM` (Baseline — mô phỏng người dùng giỏi dùng ChatGPT/Gemini web):** Dùng **cùng `subject_llm`** (hoặc model mạnh hơn qua `--raw-model`), cấp **system prompt chuẩn best-practice** (*Senior Technical Recruiter & Staff Engineer*, CoT ngắn, cấm bịa kỹ năng/kinh nghiệm), nhận thẳng **`raw_text` CV + `raw_text` JD nguyên bản** (không đi qua Tầng 1 JobAgent).
3. **`JobAgent Hybrid` (Hệ thống đề xuất đầy đủ):** Tầng 1 khóa bất biến điểm số & bằng chứng nền + Tầng 2 Grounded LLM suy luận kết nối kinh nghiệm/dự án thật, Bridge Learning Path & Post-Validation Guard.

---

## 2. Năm Nhóm Chỉ số Engineering cho Ablation 3 Cấu hình

| # | Chỉ số | Phạm vi & Cách tính | Ý nghĩa chứng minh |
| :---: | :--- | :--- | :--- |
| **1** | **Độ ổn định điểm & Không lật hạng ($K=3$)** | Chạy lặp `K=3` trên **`5` CV phân tầng** (`15` cặp Match + `5` bộ Compare 3 JDs): đo **`Score Std (σ)`** và **`Rank-Flip (%)`** | Chứng minh `Rule-based` và `JobAgent Hybrid` giữ **$\sigma = 0.00$, Rank-Flip $= 0\%$**, không nhảy điểm/đảo hạng ngẫu nhiên như `Raw Prompted LLM`. |
| **2** | **Xếp hạng khách quan (Không phụ thuộc ngưỡng)** | Trên **`60` `test_pairs`**: **`Pairwise Accuracy (%)`** (`Good > Potential > No Fit`), **`ROC-AUC (Good vs No Fit)`**, và bất biến `score(Hybrid) == score(Rule-based)` | Chứng minh khả năng phân biệt ứng viên phù hợp trên dữ liệu thực khách quan ($\text{ROC-AUC} \ge 0.80$) mà không cần hiệu chỉnh ngưỡng hay gán điểm tay. |
| **3** | **Tỷ lệ Bịa đặt (`Hallucination Rate %`)** | `verify_raw_text_grounding` đối chiếu kỹ năng & nguồn kinh nghiệm được nhắc tới trên `60` Match + `10` Skill Gap với **`raw_text` gốc của CV** | Chứng minh Tầng 1 + Guard của `JobAgent Hybrid` giữ tỷ lệ bịa ở mức $< 2\%$. |
| **4** | **Hiệu năng & Chi phí Token** | Đo đồng nhất **`Avg / P95 Latency (ms)`** và **`Avg Tokens / request`** qua `EvalTelemetryCounter` | Minh họa rõ đánh đổi giữa tốc độ/chi phí `0 token` (`Rule-based`), cân bằng (`Hybrid`), và tốn context (`Raw Prompted LLM`). |
| **5** | **Độ sẵn sàng khi LLM lỗi (`Offline Fallback Availability %`)** | Kiểm chứng tự động trong `test_eval_imp33d_offline.py` (`0 token`) bằng `FailingLLMProvider` ném `TimeoutError` | Chứng minh `JobAgent Hybrid` đạt **100% Availability** nhờ fallback tất định về Tầng 1, trong khi `Raw Prompted LLM` sập về `0%`. |

---

## 3. Năm Trục Đối chứng Head-to-Head vs `Raw Prompted LLM` & Blind Pairwise A/B

### 3.1. Năm Trục Định lượng
1. **Độ ổn định & Rank-Flip ($K=3$ trên `5` CV):** `Raw Prompted LLM` $\sigma > 0$, `Rank-Flip > 0%` vs `JobAgent Hybrid` **$\sigma = 0.00$, `Rank-Flip = 0%`**.
2. **Xếp hạng khách quan trên `60` cặp HF Test:** `Pairwise Accuracy (%)`, `ROC-AUC (Good vs No Fit)`.
3. **An toàn ATS (`15` ca `cv_tailoring_cases`):** Đo **`ATS Safety (%)`** (`verify_ats_cv_safety` + `verify_raw_text_grounding` + giữ nguyên `CandidateProfile` gốc — đạt **`100%`** ở JobAgent).
4. **Năng lực Stateful, Live DB & An toàn HITL:** Nạp trực tiếp kết quả đã chạy xong từ `IMP-33C` ([chatbot_eval_summary_full_imp33c_p2_v1.json](file:///d:/JobAgent/backend/tests/evals/reports/chatbot_eval_summary_full_imp33c_p2_v1.json): `52/53 PASSED`, `Routing=0.9867`, `Tool=1.0`, `HITL=1.0`, `Isolation=1.0`, `Guardrail=1.0`) đối chiếu với `Raw Prompted LLM` chạy `6` ca Search (`CB-SRCH-01..06`) khi nhồi tóm tắt **33 HF Jobs** vào context prompt (`Search P@5/R@5`, `Avg Tokens / turn`, và **`0%`** thực thi Live DB / HITL / Isolation).
5. **Chi phí Token, Độ trễ (`Avg / P95`) & Offline Fallback `100%` vs `0%`.**

### 3.2. Blind Pairwise A/B Test (`10` cặp `Potential Fit`, trộn cân bằng 50/50 = `10` lượt Judge)
Để trả lời khách quan câu hỏi *"Văn phong ChatGPT/Gemini thuần có hay hơn JobAgent không?"*:
1. Lấy **`10` cặp `Potential Fit`** từ `test_pairs` — so sánh cặp đầu ra **Skill Gap & Bridge Learning Path** giữa `JobAgent Hybrid` và `Raw Prompted LLM`.
2. Chuẩn hóa về cùng 1 khung Markdown trung lập qua `anonymize_for_blind_ab` (xóa sạch mọi tên hệ thống/badge nội bộ) và **trộn ngẫu nhiên cân bằng 50/50 vị trí A/B** (`5` cặp đặt `A=JobAgent, B=Raw`; `5` cặp đặt `A=Raw, B=JobAgent`, `seed=42`) để giảm thiểu thiên vị vị trí mà chỉ tốn **1 lượt chấm/cặp** (`10` calls).
3. Judge LLM độc lập (`temperature=0.0`) đánh giá dựa trên `Groundedness` (bám CV gốc) và `Actionability` (lộ trình cụ thể gắn nền tảng thật) trong cùng 1 lần chấm $\rightarrow$ xuất trực tiếp tỷ lệ **`Win / Tie / Loss (%)`** tổng thể kèm phân tích các ca thua (nếu có) để tối ưu prompt Tầng 2.

---

## 4. Benchmark Trích xuất CV (`ProfileExtractionService`) trên 20 CV Thực HF

Gom trực tiếp từ lượt làm giàu `--mode llm` (`--suite cv`, không chạy lặp `20` CV hai lần) và chấm bằng [verify_cv_extraction_on_hf](file:///d:/JobAgent/backend/tests/evals/verifiers.py#L979-L1081) (chỉ kiểm tra ngầm `OutputProfile` trong code do đã dùng `with_structured_output`):
- **Skill Coverage:** $\ge 0.90$ so với tập kỹ năng IT thật xuất hiện trong `raw_text`.
- **Hallucination Rate:** $\le 2\%$ (không tự bịa kỹ năng hay tên công ty không có trong `raw_text` gốc).
- **LLM Fallback Count:** `== 0` (xác nhận không lọt nhánh `except` mặc định trong [profile_extraction_service.py](file:///d:/JobAgent/backend/app/services/profile_extraction_service.py#L58-L64)).
