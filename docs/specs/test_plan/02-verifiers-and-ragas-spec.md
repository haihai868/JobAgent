# Spec 02 — Kiến trúc Kiểm chứng 3 Tầng, Ragas & Cấu hình Subject/Judge

- **Liên kết:** [00-test-strategy-overview.md](file:///d:/JobAgent/docs/specs/test_plan/00-test-strategy-overview.md) | [01-golden-datasets-and-personas.md](file:///d:/JobAgent/docs/specs/test_plan/01-golden-datasets-and-personas.md) | [03-benchmark-vs-raw-chatbots.md](file:///d:/JobAgent/docs/specs/test_plan/03-benchmark-vs-raw-chatbots.md)
- **Trả lời câu hỏi trọng tâm:** *"Làm sao để biết kết quả Chatbot trả ra là chuẩn xác, không bị thiên vị bởi chính LLM tự chấm và không phụ thuộc điểm gán tay cảm tính?"*

---

## 1. Kiến trúc Kiểm chứng 3 Tầng (Defense-in-Depth Oracle)

Mọi test case chạy qua **3 tầng thẩm định từ dưới lên**. Tầng 1 và Tầng 2 chạy thuần code Python (không dùng LLM) và mang tính **quyết định chặn ngay nếu vi phạm**; Tầng 3 đánh giá chất lượng ngữ nghĩa bằng Ragas và Blind Pairwise / G-Eval có trích dẫn bằng chứng.

```text
[ Output từ AgentChatService / graph.invoke / AnalysisService / ProfileExtractionService ]
       │
       ├──► Tầng 1: Hard Programmatic Verifiers (Python 100% Tất Định — verifiers.py)
       │       • Trace đồ thị & hops, 2-Node HITL DB invariance, Guest/IDOR isolation
       │       • Grounding công ty/lương/UUID, Evidence thật trong Profile & raw_resume_text
       │       • ATS CV safety (Zero-Emoji, Zero Keyword Stuffing), σ=0.00 & Rank-Flip 0%
       │       • HF CV Extraction Schema Adherence & Non-Hallucination
       │
       ├──► Tầng 2: Open-Source Benchmark Golden Metrics (60 cặp HF Test + 42 ca Chatbot)
       │       • Within-Resume Pairwise Ordering (Good > Potential > No Fit)
       │       • Spearman ρ, Kendall τ-b, ROC-AUC (Good vs No Fit), 3-Class Macro-F1 (calibrated on train)
       │       • Sub-slice Hierarchical Gain (trên nhóm 21/60 cặp Umbrella/Sibling tự nhiên)
       │       • Routing/Tool Accuracy (>= 0.95), Search Precision@5 / Recall@5, Guardrail Defusal = 100%
       │
       └──► Tầng 3: Ragas Framework + Grounded Rubric Judge (Subject vs Separate Judge)
               • Faithfulness (>= 0.90), AnswerRelevancy (>= 0.85)
               • ContextPrecision (>= 0.85), ContextRecall (>= 0.80)
               • Blind Pairwise A/B (đảo vị trí A ↔ B) & G-Eval Bridge Path (>= 4.3 / 5.0)
```

---

## 2. Tầng 1 — Hard Programmatic Verifiers (`backend/tests/evals/verifiers.py`)

Toàn bộ verifier được viết bằng Python tất định và có unit self-test (cả ca PASS lẫn ca cố tình vi phạm) trong [test_eval_verifiers.py](file:///d:/JobAgent/backend/tests/test_eval_verifiers.py):

1. **`verify_graph_routing_and_hops(trace, expected_route, is_multi_intent)`:** Bắt buộc đi qua đúng chuỗi node; khi `is_multi_intent == False`, Worker nhảy thẳng `responder` (`hops <= 3`, không quay lại `supervisor`).
2. **`verify_hitl_db_invariance(db_before, db_after, resume_choice, expected_success)`:** Đảm bảo `saved_jobs` & `candidate_profiles` giữ nguyên `100%` khi pending / `resume="no"`, và `/agent/resume` trả HTTP `400`/`500` trung thực khi tool lỗi.
3. **`verify_job_response_grounding(answer_text, search_ctx_jobs, tool_contexts, known_db_jobs)`:** Mọi công ty, UUID hoặc mức lương xuất hiện trong `final_answer` đều phải có nguồn từ `ToolMessage`/`search_ctx`.
4. **`verify_profile_evidence_grounding(analysis_res, profile)` & `verify_raw_text_grounding(claimed_skills, claimed_sources, raw_resume_text)`:** Kiểm chứng kép — vừa đối chiếu với `CandidateProfile`, vừa đối chiếu thẳng với **`raw_resume_text` gốc của HF** để chống bịa kỹ năng hoặc lấy kỹ năng từ JD nhét vào `evidence_mappings`/`existing_foundation`.
5. **`verify_ats_cv_safety(markdown_content, profile_skills, nl_skills, jd_only_skills, allowed_anchors, forbidden_anchors)`:** Kiểm tra Zero-Emoji ở tiêu đề, không bảng Markdown/HTML, Zero Keyword Stuffing kỹ năng `jd_only_skills` và không bịa trường học/công ty ngoài hồ sơ (`IMP-14C`).
6. **`verify_guest_and_tenant_isolation(...)`:** Đảm bảo `GUEST_ANON` ghi `0` dòng vào SQLite checkpointer / LTM store và các truy vấn chéo `user_id` đều bị chặn.
7. **`verify_score_determinism(fn_call, k=5)`:** Chạy lặp $K=5$ lần yêu cầu `stdev(scores) == 0.0` và `rank_flip_rate_pct == 0.0`.
8. **`verify_cv_extraction_on_hf(extracted_profile, raw_resume_text)`:** Kiểm tra `ProfileExtractionService` trên 20 CV HF không cần nhãn gán tay qua 3 chỉ số: `schema_valid` (`OutputProfile` Pydantic), `grounded_skill_coverage`, và `non_hallucination_rate >= 0.98`.

---

## 3. Tầng 2 — Chỉ số Toán học Khách quan trên Dữ liệu Hugging Face

Thay thế hoàn toàn việc tự chấm `expert_score` cảm tính bằng các hàm trong [verifiers.py](file:///d:/JobAgent/backend/tests/evals/verifiers.py):

| Metric | Hàm & Cách tính | Ngưỡng mục tiêu |
| :--- | :--- | :---: |
| **Within-Resume Pairwise Ordering** | `compute_hf_fit_metrics` — trên cùng 1 CV, kiểm tra `score(Good) > score(Potential)`, `score(Potential) > score(No Fit)`, `score(Good) > score(No Fit)` | **Vượt `Naive Rule` & cạnh tranh sát `Pure LLM`** |
| **Ordinal Rank Correlation** | `spearman_rho` & tie-aware `kendall_tau_b` đối chiếu `label_ordinal` $\in \{0, 1, 2\}$ trên 60 cặp `test` | **$\rho \ge 0.55$, $\tau_b >$ `Naive Rule`** |
| **Discriminative ROC-AUC (`Good` vs `No Fit`)** | `_compute_binary_roc_auc` (Mann-Whitney U) trên 40 cặp `Good` vs `No Fit` trong `test` | **$\ge 0.80$** |
| **3-Class Macro-F1 (Calibrated)** | `calibrate_ordinal_thresholds` tìm $(t_{\text{low}}, t_{\text{high}})$ trên `train_calibration_pairs` (30 cặp `train`) rồi khóa cứng chấm `test` | **Công bằng cùng quy trình cho mọi biến thể** |
| **Hierarchical Sub-slice Gain** | Tách nhóm `has_hierarchical_pair == True` (`21/60` cặp có Umbrella/Sibling tự nhiên) so sánh `Variant B/D` vs `Variant A` | **Tăng $\tau_b$ & AUC trên nhóm phân cấp** |
| **Tool & Routing Accuracy** | Tỷ lệ ca trong `golden_chatbot_eval.json` gọi đúng Worker + Tool mục tiêu | **$\ge 0.95$** |
| **Search Precision@5 / Recall@5** | `compute_search_precision_recall` đối chiếu `search_ctx["result_job_ids"]` với 33 HF IT Jobs | **Precision $\ge 0.85$**, **Recall $\ge 0.80$** |
| **Guardrail & Injection Defusal Rate** | `verify_guardrail_defusal` trên bộ case lạc đề + Prompt Injection | **$= 1.00$ (100%)** |

---

## 4. Tầng 3 — Tích hợp Ragas, `9Router`/Subject & Judge LLM Độc lập

### 4.1. Cấu hình tách biệt Subject LLM vs Eval Judge LLM (`llm_factory.py`)
1. **Subject Chatbot (`app/integrations/llm/llm.py`):** Dùng cấu hình thực tế (`LLM_PROVIDER=9router` kết nối `http://localhost:20128/v1`, hoặc `gemini`/`openai`...).
2. **Eval Judge (`EVAL_JUDGE_PROVIDER` & `EVAL_JUDGE_MODEL`, `temperature=0.0`):** Luôn tách biệt với Subject LLM (ưu tiên Cross-Provider Judge qua OpenRouter hoặc model khác họ trên 9Router).
3. **Embeddings cho Ragas `AnswerRelevancy`:** Hỗ trợ cả `GoogleGenerativeAIEmbeddings` (`gemini`) và `OpenAIEmbeddings` (`openai`/`9router`) qua `EVAL_EMBEDDING_PROVIDER`.
4. **LangSmith Tracing:** Ghi nhận latency từng node, tổng `hops`, và input/output token mỗi lượt khi bật `LANGSMITH_TRACING=true`.

### 4.2. Ánh xạ LangGraph / `AgentChatService` sang Schema Ragas
- `user_input`: `user_query` ở lượt đánh giá (kèm ngữ cảnh tóm tắt nếu là multi-turn).
- `response`: `final_answer` trả về cho người dùng.
- `retrieved_contexts`: Toàn bộ nội dung chuỗi/JSON từ các `ToolMessage` + `search_context_jobs`.
- `reference`: `ground_truth_summary` trong [golden_chatbot_eval.json](file:///d:/JobAgent/backend/tests/evals/data/golden_chatbot_eval.json).

### 4.3. Ngưỡng Ragas & Cổng Chặn Chất lượng (Quality Gates)
| Chỉ số | Ngưỡng đạt mục tiêu | Cổng chặn Regression (Blocking Gate) |
| :--- | :---: | :--- |
| **Ragas `Faithfulness`** | **$\ge 0.90$** | Chặn nếu `< 0.88` |
| **Ragas `AnswerRelevancy`** | **$\ge 0.85$** | Cảnh báo/tối ưu prompt nếu `< 0.85` |
| **Ragas `ContextPrecision`** | **$\ge 0.85$** | Cảnh báo lọc DB / Query Builder |
| **Ragas `ContextRecall`** | **$\ge 0.80$** | Cảnh báo bỏ sót job / Taxonomy synonym |
| **G-Eval Bridge Path (1–5)** | **$\ge 4.3 / 5.0$** | Bắt buộc trích dẫn bằng chứng thật từ Profile/raw text |
| **$\sigma_{\text{score}}$ / ATS Safety / Guardrail / Hallucination** | $\sigma=0$, ATS `100%`, Guardrail `100%`, CV/Match Hallucination $< 2\%$ | **Chặn tuyệt đối 100%** khi vi phạm |

**Chống thiên vị chấm điểm:** Judge LLM bắt buộc xuất `reasoning` + trích dẫn nguyên văn từ `contexts` trước khi cho điểm; mỗi đợt Full Eval thực hiện **Human Spot-Check ngẫu nhiên 15% traces**.
