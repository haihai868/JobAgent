# Đặc tả kỹ thuật: Đánh giá Đối chứng 3 Cấu hình, Trích xuất CV & Raw Prompted LLM (`IMP-33D`)

- **Mã kế hoạch (Spec ID):** `SPEC-IMP-33D-BENCHMARK`
- **Hạng mục liên quan:** `IMP-33D` trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md), kế thừa [00-test-strategy-overview.md](file:///d:/JobAgent/docs/specs/test_plan/00-test-strategy-overview.md), [01-golden-datasets-and-personas.md](file:///d:/JobAgent/docs/specs/test_plan/01-golden-datasets-and-personas.md), [02-verifiers-and-ragas-spec.md](file:///d:/JobAgent/docs/specs/test_plan/02-verifiers-and-ragas-spec.md), [03-benchmark-vs-raw-chatbots.md](file:///d:/JobAgent/docs/specs/test_plan/03-benchmark-vs-raw-chatbots.md)
- **World Knowledge:** [SKILL.md](file:///d:/JobAgent/.agents/skills/jobagent-world/SKILL.md)
- **Dữ liệu đầu vào:**
  - [hf_it_benchmark_snapshot.json](file:///d:/JobAgent/backend/tests/evals/data/hf_it_benchmark_snapshot.json) (bản `deterministic` gốc phục vụ CI & `IMP-33A/B/C` — **tuyệt đối không ghi đè**)
  - `backend/tests/evals/data/hf_it_benchmark_snapshot_llm.json` (bản làm giàu bằng `build_hf_snapshot.py --mode llm` cho `IMP-33D`: `18` test Jobs làm giàu + `15` `train_extra` deterministic = `33` Jobs Sandbox, `20` HF Resumes làm giàu, `60` `test_pairs`, `15` `cv_tailoring_cases`)
  - Kết quả tham chiếu Stateful/HITL từ `IMP-33C`: [chatbot_eval_summary_full_imp33c_p2_v1.json](file:///d:/JobAgent/backend/tests/evals/reports/chatbot_eval_summary_full_imp33c_p2_v1.json) (`52/53 PASSED`)
- **Files mục tiêu (gọn, 3 file mới + cập nhật tối thiểu `sandbox.py` & `build_hf_snapshot.py`):**
  - Cập nhật tối thiểu: [sandbox.py](file:///d:/JobAgent/backend/tests/evals/sandbox.py) (`snapshot_path: Path = HF_SNAPSHOT_PATH`) & [build_hf_snapshot.py](file:///d:/JobAgent/backend/tests/evals/build_hf_snapshot.py) (cờ `--skip-train-calibration` / chỉ enrich `18` test Jobs + `20` Resumes khi `--mode llm`, đồng thời ghi nhận trực tiếp telemetry CV Extraction)
  - Mới (shared helpers & baselines): `backend/tests/evals/benchmark_common.py`
  - Mới (1 CLI runner thống nhất): `backend/tests/evals/run_imp33d_benchmark.py` (`--suite cv|ablation|raw|all`)
  - Mới (offline CI tests `0 token`): `backend/tests/test_eval_imp33d_offline.py`
  - Output reports: `backend/tests/evals/reports/`
- **Trạng thái:** `TODO`

---

## 1. Tổng quan, Mục tiêu Engineering & Ranh giới với `IMP-33C`

### 1.1. Câu hỏi trọng tâm cần chứng minh trước hội đồng
`IMP-33D` cung cấp bộ bằng chứng kỹ thuật thực nghiệm trên dữ liệu thực mã nguồn mở **`cnamuangtoun/resume-job-description-fit`** (Hugging Face) nhằm chứng minh 3 luận điểm thực dụng:
1. **Kiến trúc Hybrid 2 tầng vượt trội hơn từng thành phần đơn lẻ (`Rule-based` vs `Raw Prompted LLM` vs `JobAgent Hybrid`):** Khóa bất biến điểm số & bằng chứng nền ở Tầng 1 (`σ = 0.00`, `Rank-Flip = 0%`, `score(Hybrid) == score(Rule-based)`) giúp triệt tiêu sai số ngẫu nhiên của LLM thuần, đồng thời giữ vững khả năng phân loại/xếp hạng (`ROC-AUC`, `Pairwise Accuracy`) và giảm tỷ lệ bịa đặt (`Hallucination Rate < 2%`).
2. **An toàn, Stateful & Tiết kiệm chi phí so với Raw Prompted LLM:** JobAgent đảm bảo `100% ATS Safety` trên `15` ca tạo CV, cạnh tranh trực tiếp ở **Blind Pairwise A/B** (`10` cặp `Potential Fit`, trộn cân bằng 50/50 vị trí A/B), thực thi **Stateful DB / HITL / Guest-Tenant Isolation** an toàn (`52/53 PASSED` từ `IMP-33C`), và đạt `100% Availability` khi LLM lỗi (kiểm chứng ở unit test offline `0 token`).
3. **Năng lực trích xuất CV thực (`ProfileExtractionService`):** Thu thập trực tiếp trên `20` CV thực từ HF (`Skill Coverage >= 0.90`, `Hallucination Rate <= 2%`, `LLM Fallback Count == 0`).

### 1.2. Ranh giới giữa `IMP-33C` (`DONE`) và `IMP-33D` (`TODO`)

| Trục phân biệt | **`IMP-33C` (`DONE`)** | **`IMP-33D` (Đặc tả này)** |
| :--- | :--- | :--- |
| **Đối tượng đánh giá** | Toàn bộ Chatbot Multi-Agent end-to-end (`AgentChatService`, LangGraph 6 nodes, Slash Dispatcher, Memory 3 tầng, HITL, Guest/IDOR, Guardrails) | So sánh 3 cấu hình phân tích (`Rule-based` / `Raw Prompted LLM` / `JobAgent Hybrid`), an toàn `ATS CV` (`15` ca), `Blind Pairwise A/B` (`10` cặp), `Search` đối chứng và `CV Extraction` (`20` CV HF) |
| **Bộ dữ liệu chính** | `golden_chatbot_eval.json` (bộ test hội thoại tiếng Việt đã chạy `52/53 PASSED` ở `full_imp33c_p2_v1`) | `hf_it_benchmark_snapshot_llm.json`: `18` test Jobs + `15` `train_extra` Jobs, `20` HF Resumes, `60` `test_pairs`, `15` `cv_tailoring_cases` |
| **Cách dùng lại số liệu** | Đã lưu summary tại `chatbot_eval_summary_full_imp33c_p2_v1.json` | **Không chạy lặp lại** `53` ca Chatbot của JobAgent; nạp thẳng số liệu Stateful/HITL/Isolation của `IMP-33C` để đối chiếu với `Raw Prompted LLM` |

---

## 2. Kiến trúc Thực thi, Bảo toàn Snapshot & Không Xâm Lấn Production

### 2.1. Sơ đồ luồng chạy (`run_imp33d_benchmark.py`)

```mermaid
flowchart TD
    CMD["python -m tests.evals.run_imp33d_benchmark --suite cv|ablation|raw|all --run-id <id>"] --> S1

    subgraph S1 ["--suite cv: Enrich Snapshot & CV Extraction (38 calls)"]
        E1["Enrich 18 test Jobs (WebJobExtractionService)\n+ 20 HF Resumes (ProfileExtractionService)\n+ Giữ 15 train_extra deterministic"]
        E2["Xuất data/hf_it_benchmark_snapshot_llm.json\n& chấm trực tiếp 20 CV Extraction"]
        E1 --> E2
    end

    S1 --> S2
    subgraph S2 ["--suite ablation: 3 Cấu hình trên HF Test (220 calls)"]
        A1["60 test_pairs: Rule-based vs Raw Prompted LLM vs Hybrid"]
        A2["K=3 trên 5 CV: Match (15 cặp) + Compare 3 JDs (5 bộ)"]
        A3["Ground-truth: score(Hybrid)==score(Rule-based) & Hallucination %"]
        A1 --> A2 --> A3
    end

    S2 --> S3
    subgraph S3 ["--suite raw: Đối chứng vs Raw Prompted LLM (56 calls)"]
        R1["15 ca ATS CV (Hybrid vs Raw) + 10 Skill Gap Raw"]
        R2["10 cặp Potential Fit Blind A/B (trộn 50/50 = 10 lượt Judge)"]
        R3["6 ca Search (Raw nhồi 33 Jobs) vs Số liệu IMP-33C của JobAgent"]
        R1 --> R2 --> R3
    end

    S3 --> OUT["Báo cáo hợp nhất: imp33d_final_benchmark_report_<run_id>.md\n+ JSON summary & append-only JSONL checkpoints"]
```

### 2.2. Các điểm kỹ thuật quan trọng (Không sửa logic production)

1. **Bảo toàn [hf_it_benchmark_snapshot.json](file:///d:/JobAgent/backend/tests/evals/data/hf_it_benchmark_snapshot.json):**
   - Toàn bộ CI test ([test_eval_sandbox.py](file:///d:/JobAgent/backend/tests/test_eval_sandbox.py)) và [golden_chatbot_eval.json](file:///d:/JobAgent/backend/tests/evals/data/golden_chatbot_eval.json) bám vào tên công ty/kỹ năng deterministic (ví dụ `"HF Tech Employer #16"`).
   - Vì vậy `build_hf_snapshot.py --mode llm` xuất ra file riêng **`hf_it_benchmark_snapshot_llm.json`**. [sandbox.py](file:///d:/JobAgent/backend/tests/evals/sandbox.py) chỉ bổ sung tham số tùy chọn `snapshot_path: Path = HF_SNAPSHOT_PATH` trên `EvalSandbox.reset_and_seed`, `load_eval_jobs_spec`, `seed_personas`.

2. **Tối ưu lượt enrich `--mode llm` & gom `--suite cv`:**
   - Khi tạo `hf_it_benchmark_snapshot_llm.json`, chỉ gọi LLM enrich **`18` test Jobs** (`hf_test_01..18`) và **`20` HF Resumes** (`HF_RES_01..20`); giữ **`15` `train_extra` Jobs** ở dạng deterministic để kho DB Sandbox vẫn đủ 33 Jobs phục vụ đối chứng Search; **bỏ** bước enrich `train_calibration` để tiết kiệm token.
   - Kết quả của chính `20` lần gọi `ProfileExtractionService` này (cùng `EvalTelemetryCounter`, `latency_ms`, và `verify_cv_extraction_on_hf`) được lưu ngay thành báo cáo của `--suite cv`, tránh gọi lặp 20 CV thêm lần nữa.

3. **Vô hiệu hóa Tầng 2 LLM cho `Rule-based` bằng `DisabledLLMProvider`:**
   - Trong [ats_cv_engine.py](file:///d:/JobAgent/backend/app/services/ats_cv_engine.py#L160-L184), `enrich_with_llm(..., llm_provider=None)` tự fallback sang `llm_module.model` khi `TESTING=0`.
   - Cấu hình `Rule-based` bắt buộc truyền `llm_provider=DisabledLLMProvider()` (sentinel object không có thuộc tính `with_structured_output`), giúp Tầng 2 ngắt ngay tại cửa vào với `0 token`, không sửa bất kỳ dòng code production nào.

4. **Đo Token & Latency đồng nhất:**
   - Dùng `EvalTelemetryCounter(BaseCallbackHandler)` trong `benchmark_common.py` (đọc `usage_metadata` / `llm_output["token_usage"]`, tương thích `9Router` và các provider LangChain) kết hợp `time.perf_counter()` cho cả `JobAgent Hybrid`, `Raw Prompted LLM` và `ProfileExtractionService`.

5. **Chuyển `Fault Injection` (`Availability 100% vs 0%`) về Unit Test Offline (`0 token`):**
   - Trong `test_eval_imp33d_offline.py`, truyền `FailingLLMProvider()` (hàm `with_structured_output` trả runnable ném `TimeoutError`) vào `AnalysisService.analyze_match` và `RawPromptedChatbotBaseline` để chứng minh tất định JobAgent vẫn trả kết quả Tầng 1 (`Availability = 100%`) trong khi Raw LLM thất bại (`0%`). Không tốn token chạy live cho bước này.

---

## 3. Đặc tả 3 Cấu hình So sánh Thống nhất

Thay vì tách nhiều biến thể trùng lặp, toàn bộ thực nghiệm dùng **3 cấu hình rõ ràng, dễ thuyết minh**:

| Thành phần | **`Rule-based`** *(Tầng 1 JobAgent)* | **`Raw Prompted LLM`** *(Baseline — No Strawman)* | **`JobAgent Hybrid`** *(Hệ thống đề xuất)* |
| :--- | :---: | :---: | :---: |
| **Đầu vào phân tích** | `CandidateProfile` + `Job` JSON | **`raw_text` CV + `raw_text` JD nguyên bản** | `CandidateProfile` + `Job` JSON |
| **Open Taxonomy (`1.0 / 0.95 / 0.70`) & Evidence Map** | Bật đầy đủ (`O(1)` RAM Cache) | Không dùng | Bật đầy đủ (`O(1)` RAM Cache) |
| **Tầng 2 Grounded LLM + Guard** | Tắt (`DisabledLLMProvider()`, `0 token`) | System prompt chuẩn CoT + cấm bịa | Bật (`subject_llm`) + Post-Validation Guard |
| **Chi phí Token** | **`0` token** | Cao (đọc toàn văn `raw_text`) | Vừa phải (chỉ enrich phần suy luận ngữ nghĩa) |
| **Vai trò chứng minh** | Chứng minh nền tất định & tốc độ Tầng 1 | Đại diện cách dùng ChatGPT/Gemini phổ thông | Chứng minh sức mạnh kết hợp Hybrid 2 tầng |

### 3.1. `Rule-based` (Tầng 1 đầy đủ hiện có của JobAgent)
- Gọi trực tiếp `AnalysisService.analyze_match`, `AnalysisService.analyze_skill_gap`, `AnalysisService.compare_multiple_jobs` với `llm_provider=DisabledLLMProvider()`.
- Bao gồm đầy đủ Lightcast Open Taxonomy Cache, 3-Tier Hierarchical Matching (`1.0 / 0.95 / 0.70`), `Evidence Map` tất định và `SKILL_BRIDGE_KNOWLEDGE`, `0` lời gọi LLM.

### 3.2. `Raw Prompted LLM` (`RawPromptedChatbotBaseline` trong `benchmark_common.py`)
- Dùng chung **`subject_llm`** qua `get_subject_llm()` (hỗ trợ `--raw-provider` / `--raw-model` nếu muốn thử với model mạnh hơn).
- System prompt chuẩn best-practice (*Senior Technical Recruiter & Staff Engineer*): yêu cầu suy luận bám sát thực tế, **cấm tuyệt đối bịa kỹ năng/công ty/kinh nghiệm ngoài `raw_text` CV**, xuất cấu trúc Pydantic qua `with_structured_output(...)` cho 4 tác vụ:
  - `RawMatchOutput`: `score (0..100)`, `matched_skills`, `missing_skills`, `evidence_quotes (skill, source_name)`, `reasoning`.
  - `RawSkillGapOutput`: `gaps (skill, priority, existing_foundation, bridge_strategy, action_item)`.
  - `RawCompareOutput`: `ranking (list[job_id] theo thứ tự giảm dần)`, `best_immediate_fit`, `best_long_term_growth`, `tradeoff_summary`.
  - `RawCVOutput` (`cv_markdown`) & `RawSearchOutput` (`selected_job_ids`).

### 3.3. `JobAgent Hybrid`
- Gọi trực tiếp `AnalysisService.analyze_match`, `AnalysisService.analyze_skill_gap`, `AnalysisService.compare_multiple_jobs`, `AnalysisService.generate_cv_draft` với `llm_provider=subject_llm`.
- Kiểm chứng bất biến cốt lõi: trên mọi cặp `test_pairs`, `score(JobAgent Hybrid) == score(Rule-based)`.

---

## 4. Thiết kế 3 Suite Thực nghiệm trong `run_imp33d_benchmark.py`

### 4.1. `--suite cv` — Snapshot Làm giàu & Benchmark Trích xuất CV (`20` CV thực HF)
1. Thực thi `build_hf_snapshot(..., mode="llm")` tạo `hf_it_benchmark_snapshot_llm.json` (`18` test Jobs + `20` Resumes enrich, `15` `train_extra` deterministic).
2. Đồng thời chấm toàn bộ `20` lần `ProfileExtractionService.extract(user_id, clean_text, db=db)` qua [verify_cv_extraction_on_hf](file:///d:/JobAgent/backend/tests/evals/verifiers.py#L979-L1081) (chỉ kiểm tra ngầm `OutputProfile` trong code do đã dùng `with_structured_output`, không trình bày thành KPI riêng):
   - **`Skill Coverage`:** Tỷ lệ kỹ năng IT chuẩn hóa bắt được so với `raw_text` gốc (mục tiêu $\ge 0.90$).
   - **`Hallucination Rate (%)`:** Tỷ lệ kỹ năng/tên công ty trích xuất bịa ngoài `raw_text` gốc (`1 - non_hallucination_rate`, mục tiêu $\le 2\%$).
   - **`LLM Fallback Count`:** Hàm `is_fallback_extracted_profile` kiểm tra dấu hiệu rơi vào nhánh `except` mặc định ([profile_extraction_service.py](file:///d:/JobAgent/backend/app/services/profile_extraction_service.py#L58-L64): `summary == "Profile extracted from uploaded CV"` và `skills == ["Python"]` và `experiences == []`) hoặc `telemetry.errors > 0`, mục tiêu `= 0`.
   - **Hiệu năng & Chi phí:** `Avg / P95 Latency (ms)` & `Avg Tokens / CV`.

### 4.2. `--suite ablation` — So sánh 3 Cấu hình trên Dữ liệu Thực HF
Thực thi trên `hf_it_benchmark_snapshot_llm.json` bằng đúng các chỉ số không phụ thuộc ngưỡng cắt:

| # | Chỉ số Engineering | Phạm vi dữ liệu | Cách đo / Verifier | Mục tiêu chứng minh |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Xếp hạng & Phân tách khách quan** | `60` `test_pairs` (`20 CV × 3 nhãn`) | `compute_hf_fit_metrics` (chỉ lấy **`within_resume_pairwise_accuracy`** (`Pairwise Accuracy %`) và **`roc_auc_good_vs_no_fit`** (`ROC-AUC`)) | `Rule-based` & `Hybrid` đạt `ROC-AUC >= 0.80`; cạnh tranh sát `Raw Prompted LLM` |
| **2** | **Bất biến điểm Hybrid vs Rule-based** | `60` `test_pairs` | So khớp `score(Hybrid) == score(Rule-based)` trên từng cặp | **`100%` (`60/60`) trùng khớp**, Tầng 2 LLM không làm trôi điểm |
| **3** | **Độ ổn định & Không lật hạng (`K=3`)** | **`5` CV phân tầng** (`15` cặp Match + `5` bộ Compare 3 JDs, tái sử dụng lượt 1 từ `60` cặp nên chỉ chạy thêm `2` lượt) | `verify_score_determinism(..., k=3)` đo **`Score Std (σ)`** (Match) và **`Rank-Flip (%)`** (Compare) | `Rule-based` & `Hybrid`: **$\sigma = 0.00$, Rank-Flip $= 0\%$** vs `Raw Prompted LLM` dao động ($\sigma > 0$, `Rank-Flip > 0%`) |
| **4** | **Tỷ lệ Bịa đặt (`Hallucination %`)** | `60` cặp Match + `10` cặp `Potential Fit` Skill Gap | `verify_raw_text_grounding` (đối chiếu kỹ năng/kinh nghiệm được trích dẫn với `raw_text` gốc) | `Hybrid`: **$< 2\%$** (ưu tiên $< 1\%$), thấp hơn `Raw Prompted LLM` |
| **5** | **Hiệu năng & Chi phí Token** | Toàn bộ lượt `ablation` | `EvalTelemetryCounter`: **`Avg / P95 Latency (ms)`**, **`Avg Tokens / request`** | Cho thấy trade-off rõ ràng giữa `Rule-based` (`0 token`, `< 5 ms`), `Hybrid`, và `Raw Prompted LLM` |

### 4.3. `--suite raw` — Đối chứng Head-to-Head & Blind Pairwise A/B (`JobAgent Hybrid` vs `Raw Prompted LLM`)

1. **An toàn ATS trên `15` ca `cv_tailoring_cases` (`5` Profile-only, `5` Profile+NL phủ định, `5` Tailored-to-Job):**
   - Chạy cả `JobAgent Hybrid` (`AnalysisService.generate_cv_draft`) và `Raw Prompted LLM`.
   - Gom gọn thành chỉ số **`ATS Safety (%)`** (`verify_ats_cv_safety` + `verify_raw_text_grounding` + bất biến `CandidateProfile` gốc — đạt `100%` ở JobAgent).

2. **Blind Pairwise A/B Test (`10` cặp `Potential Fit`, trộn cân bằng 50/50 = `10` lượt Judge):**
   - So sánh đầu ra **Skill Gap & Bridge Learning Path** giữa `JobAgent Hybrid` (tái sử dụng output đã sinh ở `--suite ablation`) và `Raw Prompted LLM`.
   - **`anonymize_for_blind_ab`:** Chuẩn hóa về cùng 1 khung Markdown trung lập, xóa sạch mọi dấu vết hệ thống (`JobAgent`, `Lightcast`, `Open Taxonomy`, `Tier-1`, `Tier-2`, `Evidence Map`, emoji/badge).
   - **Trộn cân bằng 50/50 (`assign_balanced_ab_positions`, `seed=42`):** Phân bổ đúng `5` cặp đặt `A = JobAgent, B = Raw` và `5` cặp đặt `A = Raw, B = JobAgent` để triệt tiêu thiên vị vị trí ở cấp độ tập mẫu với chi phí chỉ **1 lượt Judge/cặp (`10` calls)**.
   - Judge LLM độc lập (`get_judge_llm`, `temperature=0.0`) đánh giá dựa trên `Groundedness` (bám CV thật) và `Actionability` (lộ trình cụ thể) trong cùng 1 lần chấm qua Pydantic schema `BlindPairwiseJudgment` (`reasoning`, `overall_winner`: `A` | `B` | `TIE`), báo cáo trực tiếp **`Win / Tie / Loss (%)`** tổng thể và in trích yếu các ca thua (nếu có) để tối ưu prompt.

3. **Trục Stateful, Live DB & An toàn HITL (Đối chiếu thực tế):**
   - **`JobAgent`:** Nạp thẳng số liệu đã kiểm chứng từ `IMP-33C` ([chatbot_eval_summary_full_imp33c_p2_v1.json](file:///d:/JobAgent/backend/tests/evals/reports/chatbot_eval_summary_full_imp33c_p2_v1.json): `52/53 PASSED`, `Routing=0.9867`, `Tool=1.0`, `Search P@5=0.81 / R@5=0.8667`, `HITL=1.0`, `Isolation=1.0`, `Guardrail=1.0`).
   - **`Raw Prompted LLM`:** Chạy đối chứng `6` ca Search (`CB-SRCH-01..06` trong `golden_chatbot_eval.json`) bằng cách nhồi danh sách tóm tắt `33` HF Jobs vào context prompt $\rightarrow$ đo `P@5 / R@5`, `verify_job_response_grounding` và chi phí `context_tokens/turn`, đồng thời ghi nhận tường minh **`0%`** năng lực thực thi **Live DB / HITL (`interrupt`) / Cross-thread LTM / Guest-Tenant Isolation**.

---

## 5. CLI Flags, JSONL Checkpoint/Resume & Ước lượng Ngân sách LLM

### 5.1. CLI Flags của `run_imp33d_benchmark.py`
- `--suite {cv,ablation,raw,all}` *(mặc định `all`)*: Chọn chạy từng phần hoặc chạy trọn bộ và xuất luôn báo cáo tổng hợp.
- `--run-id <str>`: Định danh đợt chạy (vd `imp33d_v1`).
- `--resume`: Đọc JSONL checkpoint tương ứng `--run-id`, bỏ qua các đơn vị đã hoàn tất (`error is None`) và chạy tiếp phần thiếu.
- `--smoke`: Chế độ kiểm thử nhanh trước khi chạy full (`3` Jobs + `3` Resumes ở `cv`; `1` CV `3` cặp + `K=3` cho `1` CV ở `ablation`; `3` `cv_tailoring_cases` + `2` cặp Blind A/B + `2` ca Search ở `raw`).
- `--snapshot-path <path>`: Mặc định `backend/tests/evals/data/hf_it_benchmark_snapshot_llm.json`.
- `--delay-ms <int>` *(mặc định `250`)*: Giãn nhịp tránh `429 Rate Limit`.
- `--skip-judge`: Bỏ qua bước Judge trong Blind A/B nếu chỉ chạy kiểm tra Tầng 1–2.
- `--subject-provider`, `--subject-model`, `--judge-provider`, `--judge-model`, `--raw-provider`, `--raw-model`: Override linh hoạt model chạy benchmark.

### 5.2. Ước lượng ngân sách lời gọi LLM (`~314` calls — tiết kiệm gần 60%)

| Giai đoạn | Chi tiết phân bổ calls | Tổng calls |
| :--- | :--- | :---: |
| **`--suite cv`** | `18` test Jobs (`WebJobExtractionService`) + `20` Resumes (`ProfileExtractionService`) | **`38`** |
| **`--suite ablation`** | `Rule-based` (`0`) + `Raw Prompted LLM` (`60` Match + `30` lặp `K=3` + `15` Compare = `105`) + `JobAgent Hybrid` (`60` Match + `10` Potential Skill Gap + `30` lặp `K=3` + `15` Compare = `115`) | **`220`** |
| **`--suite raw`** | `15` ATS CV × 2 (`30`) + `10` Potential Skill Gap Raw (`10`) + `6` Search 33 Jobs Raw (`6`) + `10` Blind A/B trộn 50/50 (`10`) | **`56`** |
| **Tổng Full Run (`--suite all`)** | Chế độ `--smoke` chỉ tốn **`~25–35` calls** | **`~314`** |

---

## 6. Cấu trúc File Gọn & Bộ Unit Test Offline (`0 token`)

1. **`backend/tests/evals/sandbox.py` & `backend/tests/evals/build_hf_snapshot.py` (cập nhật tối thiểu):**
   - `sandbox.py`: Thêm `snapshot_path: Path = HF_SNAPSHOT_PATH` tùy chọn cho `EvalSandbox.reset_and_seed`, `load_eval_jobs_spec`, `seed_personas`.
   - `build_hf_snapshot.py`: Khi `--mode llm` và `include_train_calibration=False`, chỉ enrich `18` test Jobs + `20` Resumes (giữ `15` `train_extra` deterministic) và trả kèm metadata `extraction_telemetry` để `--suite cv` chấm trực tiếp.
2. **`backend/tests/evals/benchmark_common.py`:**
   - `DisabledLLMProvider`, `FailingLLMProvider`, `EvalTelemetryCounter`, `append_jsonl_record` / `load_completed_ids`.
   - `RawPromptedChatbotBaseline`, `anonymize_for_blind_ab`, `assign_balanced_ab_positions`, `BlindPairwiseABJudge`, `is_fallback_extracted_profile`.
3. **`backend/tests/evals/run_imp33d_benchmark.py`:**
   - 1 CLI runner duy nhất điều phối `cv`, `ablation`, `raw`, `all` với JSONL checkpoint/resume, nạp kết quả `IMP-33C`, xuất:
     - `reports/imp33d_cv_<run_id>.jsonl` & `reports/imp33d_ablation_<run_id>.jsonl` & `reports/imp33d_raw_<run_id>.jsonl`
     - `reports/imp33d_summary_<run_id>.json`
     - `reports/imp33d_final_benchmark_report_<run_id>.md`
4. **`backend/tests/test_eval_imp33d_offline.py` (`TESTING=1`, `0 token`):**
   Tối thiểu **6 unit tests tất định** chạy trong CI offline:
   - `DisabledLLMProvider` ngắt sạch Tầng 2 trong `AnalysisService` ngay cả khi `is_llm_configured() == True`.
   - **Fault Injection (`Availability 100% vs 0%`):** `FailingLLMProvider` làm `AnalysisService.analyze_match` fallback về Tầng 1 trả kết quả hợp lệ (`100%`), trong khi `RawPromptedChatbotBaseline` ném lỗi/trả fail (`0%`).
   - `anonymize_for_blind_ab` xóa sạch từ khóa nhận diện hệ thống (`JobAgent`, `Lightcast`, `Open Taxonomy`, `Tier-1`, `Tier-2`).
   - `assign_balanced_ab_positions` chia đúng `50/50` (`5` cặp `JobAgent=A` và `5` cặp `Raw=A` với `seed=42`).
   - JSONL Checkpoint/Resume đọc đúng bản ghi đã xong và bỏ qua khi resume.
   - `is_fallback_extracted_profile` bắt đúng profile fallback mặc định của `ProfileExtractionService`.

---

## 7. Cổng Chặn Chất lượng (Quality Gates) & Lộ trình 3 Chặng

### 7.1. Quality Gates cho Khóa luận Engineering

| Hạng mục | Chỉ số cốt lõi | Ngưỡng đạt (Target) | Điều kiện chặn (Blocking Gate) |
| :--- | :--- | :---: | :--- |
| **Ổn định & Bất biến** | `Score Std (σ)`, `Rank-Flip` ($K=3$), `score(Hybrid) == score(Rule-based)` | `σ = 0.00`, `Rank-Flip = 0%`, `60/60` trùng khớp | Chặn tuyệt đối nếu `Hybrid` lệch điểm hoặc lật hạng |
| **Xếp hạng HF (`60` cặp)** | `Pairwise Accuracy (%)`, `ROC-AUC (Good vs No Fit)` | `ROC-AUC >= 0.80` | Kiểm tra lại Taxonomy/trọng số nếu `ROC-AUC < 0.75` |
| **Chống bịa đặt** | `Hallucination Rate (%)` trên `Match` & `Skill Gap` (`verify_raw_text_grounding`) | **`< 2%`** | Chặn nếu `JobAgent Hybrid >= 2%` |
| **An toàn ATS (`15` ca `/cv`)** | `ATS Safety (%)` (gộp Zero-Emoji, Zero Stuffing & bất biến Profile gốc) | **`100%`** | Chặn tuyệt đối nếu `< 100%` |
| **Blind Pairwise A/B (`10` cặp)** | `Win / Tie / Loss (%)` tổng thể (trộn 50/50 A/B, chấm dựa trên `Groundedness` + `Actionability`) | Báo cáo minh bạch kèm lý do | Rà soát prompt Tầng 2 cho các ca thua |
| **Stateful/HITL & Offline Fallback** | `IMP-33C` (`HITL/Isolation/Guardrail = 100%`) + Unit test `FailingLLMProvider` (`100%` vs `0%`) | `100%` | Chặn tuyệt đối nếu vi phạm |
| **Hiệu năng & Chi phí** | `Avg / P95 Latency (ms)` & `Avg Tokens / request` | Đo đồng nhất 3 cấu hình | Ghi nhận rõ trade-off tốc độ & chi phí |
| **CV Extraction (`20` CV HF)** | `Skill Coverage`, `Hallucination Rate (%)`, `LLM Fallback Count` | Cov $\ge 0.90$, Hall $\le 2\%$, Fallback `= 0` | Chặn nếu Hall $> 2\%$ hoặc Fallback $> 0$ |

### 7.2. Lộ trình Triển khai 3 Chặng

1. **Chặng 1 — Dựng Module & Kiểm chứng CI Offline (`0 token`):**
   - Cập nhật `sandbox.py` & `build_hf_snapshot.py`; triển khai `benchmark_common.py`, `run_imp33d_benchmark.py`, và `test_eval_imp33d_offline.py`.
   - Chạy `backend\venv\Scripts\python.exe -m pytest backend/tests/ -m "not eval" -v` $\rightarrow$ **`100% PASS`** (gồm Fault Injection `Availability 100% vs 0%`).
2. **Chặng 2 — Chạy Smoke (`--smoke`, `~25–35` calls):**
   - Chạy `python -m tests.evals.run_imp33d_benchmark --suite all --smoke --run-id smoke_imp33d` để xác nhận `hf_it_benchmark_snapshot_llm.json` tách biệt với snapshot gốc, kết nối Subject/Judge LLM ổn định và báo cáo Markdown xuất chuẩn.
3. **Chặng 3 — Chạy Full Benchmark (`--suite all`, `~314` calls) & Chốt Báo cáo:**
   - Chạy `python -m tests.evals.run_imp33d_benchmark --suite all --run-id full_imp33d_v1` (dùng `--resume` nếu gián đoạn mạng).
   - Điền bảng số liệu thực tế từ `imp33d_final_benchmark_report_full_imp33d_v1.md` vào đặc tả này và cập nhật `IMP-33D -> DONE` trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md).
