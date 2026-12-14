# Spec 00 — Chiến lược Kiểm thử & Đánh giá Tổng thể Chatbot JobAgent

- **Thư mục đặc tả chuẩn (Single Source of Truth):** `docs/specs/test_plan/`
- **Cập nhật lần cuối:** 2026-11-27
- **Tài liệu liên kết:** [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md) | [Architecture Review & Optimization.md](file:///d:/JobAgent/docs/Architecture%20Review%20&%20Optimization.md) | [PRD.md](file:///d:/JobAgent/docs/PRD.md)
---

## 1. Mục tiêu & Mô hình Kim tự tháp Kiểm thử (Testing Pyramid)

### 1.1. Mục tiêu cốt lõi
1. **Độ chính xác nghiệp vụ (Functional Correctness):** Đảm bảo chu trình của ứng viên hoạt động chuẩn xác trên mọi đường dẫn đã triển khai: *Auth & Data Isolation $\rightarrow$ Upload CV (`.pdf`/`.docx`) $\rightarrow$ Trích xuất Profile độc lập CV $\rightarrow$ Tìm kiếm DB/Web $\rightarrow$ Đánh giá Match/Skill Gap/Compare $\rightarrow$ Tạo bản thảo CV $\rightarrow$ Quản lý Saved Jobs*.
2. **Độ tin cậy của AI Multi-Agent (Agent Reliability & Determinism):** Kiểm soát định tuyến LangGraph, Direct Fast Edge (`hops < 6`), chốt chặn 2-node HITL (`interrupt()` + `/agent/resume`), và chống trôi/bịa ngữ cảnh.
3. **Hiệu năng & Tối ưu chi phí (Performance & Cost Efficiency):** Giữ nguyên các cam kết tối ưu đã triển khai (`ToolMessage <= 3.500 bytes`, `page_size <= 5`, Single-SQL search `< 50ms`, Taxonomy RAM cache `<= 2ms`, Async background summarization).
4. **Bảo mật & Cô lập tuyệt đối (Security & Privacy Isolation):** Ngăn rò rỉ dữ liệu giữa các tài khoản (`assert_thread_access`, `user_id` scope lock), cô lập Guest trên `stateless_graph`, và phòng chống Prompt Injection (`Guardrail Defusal = 100%`).

### 1.2. Kim tự tháp Kiểm thử 4 Tầng & Ma trận Công cụ

```text
                       / \
                      /   \
                     / E2E \       Tầng 4: End-to-End UI & Hành trình người dùng (Playwright / Browser)
                    /-------\
                   /  Live   \     Tầng 3: Live LLM Agent Evals, Ragas & Competitive Benchmark
                  /   Evals   \    (backend/tests/evals/, 9Router/Gemini + Judge + LangSmith)
                 /-------------\
                /  Integration  \  Tầng 2: Backend API, Agent State, Security & DB Integration
               /-----------------\ (pytest + TestClient + Isolated Temp Sandbox, TESTING=1)
              /     Unit Tests    \Tầng 1: Pure Logic, Schemas, Scoring, Parsers, Providers
             /---------------------\ (pytest, vitest / TypeScript build)
```

| Tầng kiểm thử | Công cụ chính | Vị trí thực thi | Trạng thái hiện tại trong codebase |
| :--- | :--- | :--- | :--- |
| **Tầng 1 & 2 (Deterministic CI)** | `pytest`, `TestClient`, Temp SQLite/Storage Sandbox | `backend/tests/` (`conftest.py`, `pytest.ini`) | **`159/159` test cases PASSED (21 files)** |
| **Tầng 3 (AI & Chatbot Evals)** | `ragas`, `datasets`, `langsmith`, Hard Python Verifiers (`hf_it_benchmark_snapshot.json`) | `backend/tests/evals/` + `.agents/skills/jobagent-world/` | **`75%` (`IMP-33A`, `IMP-33B`, `IMP-33C` DONE; `IMP-33D` TODO)** |
| **Frontend Static & UI Build** | `npm run build` (`tsc` + Vite), `vitest` (dự kiến) | `frontend/` | **`npm run build` PASS** |
| **Tầng 4 (E2E UI Scenarios)** | `Playwright` / Browser Verification | E2E Staging (`IMP-34`) | Chạy kiểm tra thủ công/browser agent cho Phase 1B |

> [!NOTE]
> Trong `backend/venv` hiện đã có sẵn `pytest`, `langsmith`, `langchain`, `langgraph`, `httpx`; thư viện `ragas`, `datasets` và các tool lint/coverage (`pytest-cov`, `ruff`, `mypy`) sẽ được cài và chốt phiên bản tương thích ở `IMP-33A`. Bộ Evals Live LLM phải gắn marker `@pytest.mark.eval` (hoặc đặt runner riêng trong `backend/tests/evals/`) để lệnh CI mặc định `pytest backend/tests/ -m "not eval"` luôn chạy offline `0 token`.

---

## 2. Kiến trúc & Tính năng Chatbot Đang Có (Current Evaluation Surface)

Hệ thống Chatbot (`AgentChatService` trong [agent_chat_service.py](file:///d:/JobAgent/backend/app/services/agent_chat_service.py), router mỏng [agent.py](file:///d:/JobAgent/backend/app/api/v1/agent.py) và đồ thị [graph.py](file:///d:/JobAgent/backend/agent/graph.py)) vận hành qua **2 đường thực thi song song**:

1. **Fast-Path & Deterministic Slash Dispatcher (`_dispatch_chat_turn` khi `query.startswith("/")` hoặc `use_mock_llm=True`):**
   - **Hệ thống & Bộ nhớ:** `/help`, `/clear`, `/reset`, `/clear all`, `/memory`, `/profile` (`/me`), `/saved`.
   - **Tìm kiếm:** `/search` (Single-SQL DB), `/websearch` (`/web` qua `TavilyJobProvider` + `WebJobExtractionService`).
   - **Phân tích thông minh (`IMP-15B`):** `/match`, `/gap`, `/compare` qua [SmartJobResolver](file:///d:/JobAgent/backend/app/services/smart_job_resolver.py) (`search_ctx` $\rightarrow$ `SavedJob.created_at DESC` $\rightarrow$ Random fallback kèm `JobPickerPayload`).
   - **Tạo bản thảo CV độc lập Profile:** `/cv` (không phụ thuộc job trừ khi truyền ngữ cảnh tường minh; hiện giữ nguyên dữ liệu thật theo `IMP-46`, phần validator/XYZ đầy đủ thuộc `IMP-14C`).

2. **Live LangGraph Multi-Agent Orchestrator (`graph.invoke` / `stateless_graph.invoke`):**
   - **Nodes:** `supervisor` ([supervisor.py](file:///d:/JobAgent/backend/agent/agents/supervisor.py)), `job_search` ([job_search_agent.py](file:///d:/JobAgent/backend/agent/agents/job_search_agent.py)), `analysis` (`FastPassthroughAnalysisAgent` trong [analysis_agent.py](file:///d:/JobAgent/backend/agent/agents/analysis_agent.py)), `write_db_agent` tách 2 node `write_plan_node` $\rightarrow$ `write_confirm_node` ([write_db_agent.py](file:///d:/JobAgent/backend/agent/agents/write_db_agent.py)), `clarify` ([clarify_agent.py](file:///d:/JobAgent/backend/agent/agents/clarify_agent.py)), `responder` ([responder.py](file:///d:/JobAgent/backend/agent/agents/responder.py)).
   - **Luồng tối ưu:** Direct Worker-to-Responder Fast Edge khi `is_multi_intent=False`; quay lại `supervisor` khi `is_multi_intent=True`; giới hạn `hops < 6`; `PASSTHROUGH` vẫn ghi `AIMessage(..., name="responder")` vào STM.
   - **Bộ nhớ 3 tầng & Đồng bộ:** Sliding Window (`DEFAULT_WINDOW_SIZE=6`), Async Incremental Summary (`BackgroundTasks` khóa theo `thread_id`), `PersistentLongTermStore` (RLock + TTL 60s cache + invalidation từ `ProfileService`/`JobService`/`CVService`), `CheckpointAdapter` không SQL thô.
   - **Bảo mật & Cô lập (`IMP-42`, `IMP-43`):** Guest (`current_user=None`) luôn ép `thread_id=None` + `stateless_graph`; `assert_thread_access` chặn IDOR trên chat/resume/memory/threads; `agent_user_scope` ghi đè `tool_args["user_id"]` chống prompt injection; Rate limit + strict CORS.
   - **Multi-Provider LLM (`IMP-22`, `IMP-50`):** 7 provider thật (`gemini`, `openai`, `openrouter`, `anthropic`, `groq`, `mistral`, **`9router`** tại `http://localhost:20128/v1`) và `mock`, có tách `_canonical_provider()`/`_resolve_model_name()` để không xung đột `LLM_MODEL`.

### Tình trạng Baseline Mã nguồn (Cần ghi nhận trước khi chạy Eval)
1. **Đã hoàn thiện & sẵn sàng Eval toàn diện (`DONE`):**
   - `IMP-14C` (True ATS CV Engine & `ATSComplianceValidator`: Zero-Emoji, Zero Keyword Stuffing, XYZ/STAR rewrite, Post-Validation Guard),
   - `IMP-23` (Natural Language Artifact Passthrough cho `fit_analysis`, `skill_gap_analysis`, `job_comparison`, `cv_draft`),
   - `IMP-43` (Guest Stateless, IDOR guard, `user_id` prompt-injection lock),
   - `IMP-44` (`_parse_confirmation`, báo lỗi trung thực 400/500 ở `/agent/resume`, `write_db_agent` 2 node),
   - `IMP-45` (`PASSTHROUGH` STM, `mock` startup safety, multi-intent `supervisor`, `clarify` tiếng Việt, `extract_search_ctx`),
   - `IMP-46` (Zero-fabrication guard bước đầu ở `AnalysisService`, kiểm chứng Tier-2 evidence, concurrency locks),
   - `IMP-47..50` (`AgentChatService`, `CheckpointAdapter`, Alembic 12 bảng, Test Sandbox cô lập, `9Router`).
2. **Hạng mục còn `TODO` (Chưa nằm trong phạm vi Eval hiện tại):**
   - **`IMP-26` (SSE Streaming `/agent/chat/stream`)** & **V2 Features (`IMP-28..32`, `IMP-51`: Kanban, Cover Letter, Mock Interview, Salary Advisor, Job Alert, Active Filter Chips):** Chỉ kích hoạt checklist sau khi implement từng task.

---

## 3. Chiến lược 2 Lớp Thực thi & Kiến trúc Eval Sandbox

Toàn bộ suite hiện tại trong `backend/tests/conftest.py` đặt `TESTING=1`, khiến `is_llm_configured()` trả về `False` — do đó **chưa đo được năng lực suy luận, routing và Ragas của Live LLM LangGraph**. Bộ Eval tách làm **2 lớp độc lập**:

```mermaid
flowchart LR
    subgraph L1 ["Lớp 1: Deterministic CI Gate (TESTING=1, 0 token, 118 tests + Verifiers)"]
        A1["Slash Commands (/search, /match, /gap, /compare, /cv)"]
        A2["Smart Job Resolver (IMP-15B)"]
        A3["Tier-1 Scoring σ=0.00 & Security/IDOR/HITL"]
        A4["Unit Self-Check cho Hard Verifiers (IMP-33B)"]
    end

    subgraph L2 ["Lớp 2: Live LLM & Ragas Eval Sandbox (TESTING=0, Subject 9Router/Provider + Judge)"]
        B1["Golden Chatbot 42 ca (7 nhóm A-G trên HF Jobs)"]
        B2["3-Tier Verifiers + Ragas Metrics + LangSmith"]
        B3["60 cặp HF Test + 15 ca CV + Ablation (3 cấu hình)"]
        B4["Head-to-Head + Blind A/B (10 cặp) vs Raw Prompted LLM"]
    end

    L1 -->|"Pass 100% trước mỗi PR"| L2
```

### Quy tắc Harness & Cô lập (`eval-engineering`)
- **Chạy trực tiếp trên Python/pytest sandbox** (`backend/tests/evals/`) cho Windows/venv (nhẹ, không cần container Docker/Harbor), sử dụng cơ chế cô lập y hệt `conftest.py` (`DATABASE_URL`, `STORAGE_DIR`, `AGENT_MEMORY_DB_PATH` trỏ tới thư mục tạm `eval_sandbox_*`) để không bao giờ chạm DB/memory production hay local.
- **Tách Subject LLM và Judge LLM:**
  - **Subject Chatbot:** Chạy qua `LLM_PROVIDER=9router` (hoặc provider đang cấu hình trong `.env`), giả lập đúng trải nghiệm thực tế của người dùng.
  - **Judge LLM (Ragas & G-Eval):** Cấu hình qua `EVAL_JUDGE_PROVIDER` & `EVAL_JUDGE_MODEL` (mặc định `temperature=0.0`; ưu tiên **Cross-Provider Judge** hoặc model mạnh hơn qua `9Router` để chống thiên vị tự chấm).
- **Tavily Snapshot Fixture:** Mọi kịch bản web search (`/websearch`, `search_jobs_on_web`) trong Eval đều đọc từ JSON fixture cố định thay vì gọi Tavily live để `Context Precision / Recall` có tính lặp lại 100%.
- **World Knowledge Skill:** Duy trì `.agents/skills/jobagent-world/SKILL.md` làm kho tri thức dự án phục vụ mở rộng các task Eval về sau (tách biệt tri thức chung với đáp án/ground-truth cụ thể trong dataset).

---

## 4. Hạng mục Kiểm thử Toàn Hệ thống & Định mức SLA (QA Reference Matrix)

### 4.1. Phạm vi chức năng hiện có (`[Implemented]`) & Kế hoạch (`[Planned]`)
| Phân hệ | Hạng mục kiểm thử trọng tâm | Trạng thái tính năng | Lớp kiểm thử áp dụng |
| :--- | :--- | :---: | :--- |
| **Chatbot Intent & Routing** | Tier-0 Slash commands (`/search`, `/websearch`, `/match`, `/gap`, `/compare`, `/cv`, `/profile`, `/saved`, `/memory`, `/clear`, `/help`), Supervisor NL classification, `is_multi_intent`, Direct Fast Edge, `hops < 6` | `[Implemented]` | Lớp 1 (Unit) + Lớp 2 (Golden Groups A–C) |
| **Smart Job Resolver (`IMP-15B`)** | Phân giải `active_job_id`, `#1..#5` từ `search_ctx`, fuzzy title/company, fallback `SavedJob DESC` $\rightarrow$ `Random`, `JobPickerCard`, `/cv` độc lập Profile | `[Implemented]` | Lớp 1 (`test_smart_slash_resolver.py`) + Lớp 2 (Group B) |
| **2-Node HITL & Clarify** | `write_plan_node` $\rightarrow$ `write_confirm_node` (`interrupt()`), `_parse_confirmation`, báo lỗi trung thực 400/500, `resume="yes"/"no"`, `clarify_node` tiếng Việt | `[Implemented]` | Lớp 1 (`test_hitl_imp44.py`) + Lớp 2 (Group D) |
| **Memory & Security Isolation** | Window 6 msgs, `PASSTHROUGH` STM, Async Summary, `PersistentLongTermStore` + TTL 60s, Guest `stateless_graph`, `assert_thread_access`, `user_id` injection lock, Guardrails | `[Implemented]` | Lớp 1 (`test_memory.py`, `test_security_imp43.py`) + Lớp 2 (Groups E–G) |
| **Backend API, CV & Taxonomy** | Auth/JWT rotation/rate-limit, CV upload/magic-bytes/path-traversal/DOCX tables/Profile independence, Single-SQL JSONB search, Lightcast Taxonomy `O(1)` & `AI_EXTRACTED` | `[Implemented]` | Lớp 1 (`test_api.py`, `test_imp45_imp46.py`, `test_taxonomy_and_search.py`, `test_imp48_imp49.py`) |
| **Hybrid Match/Gap/Compare** | 3-Tier Hierarchical (`1.0`/`0.95`/`0.70`), `Evidence Map` thật từ Profile, `Bridge Learning Path`, Score Invariance $\sigma=0.00$, Zero-Fabrication Tier-2 verification | `[Implemented]` | Lớp 1 (`test_analysis.py`) + Lớp 2 (Ablation + 60 cặp `hf_it_benchmark_snapshot.json`) |
| **ATS CV Engine & Validator** | Zero-Emoji headers, Zero Keyword Stuffing, XYZ/STAR rewrite, `ats_compliance_report` | `[Implemented - IMP-14C]` | Lớp 1 (`test_analysis.py`) + Lớp 2 (15 ca `cv_tailoring_cases` từ HF) |
| **SSE Streaming & V2/Admin** | `POST /agent/chat/stream` (TTFT/disconnect), Kanban `AG-19`, Mock Interview `AG-20`, Cover Letter `AG-21`, Job Alert `AG-22`, Salary `AG-23`, RBAC Admin | `[TODO - IMP-26, 28..41]` | Kích hoạt kiểm thử sau khi từng task hoàn tất |

### 4.2. Định mức Hiệu năng & Payload SLA (Benchmarks)
| Chỉ số (Metric) | Ngưỡng mục tiêu | Cách đo kiểm |
| :--- | :---: | :--- |
| **Single-SQL Job Search Query** | `<= 50 ms` | Thời gian truy vấn SQL tìm kiếm trên DB test |
| **Taxonomy Cache Lookup** | `<= 2 ms` | Tra cứu RAM cache `TaxonomyService` |
| **ToolMessage Payload Size** | `<= 3.500 bytes` (`page_size <= 5`, `snippet <= 150 chars`) | Kiểm chứng trong `test_payload_compact.py` |
| **Input Tokens per Search Turn** | `<= 1.200 tokens` | Đo qua LangSmith Tracing ở Lớp 2 |
| **Total Response Time (Slash / Fast Edge)** | `< 15 ms` (Slash) / `<= 1.8 s` (Search LLM Turn) | Eval Runner timing + LangSmith |
| **SSE TTFT (sau `IMP-26`)** | `<= 400 ms` | Streaming benchmark trên `/agent/chat/stream` |

---

## 5. Bộ Tài liệu Con & Lộ trình Triển khai (`IMP-33A`..`IMP-33D`)

| Tài liệu trong `docs/specs/test_plan/` | Nội dung trọng tâm |
| :--- | :--- |
| **[00-test-strategy-overview.md](file:///d:/JobAgent/docs/specs/test_plan/00-test-strategy-overview.md)** | Chiến lược tổng thể 2 lớp, Kim tự tháp kiểm thử, bề mặt Chatbot thực tế, SLA & lộ trình |
| **[01-golden-datasets-and-personas.md](file:///d:/JobAgent/docs/specs/test_plan/01-golden-datasets-and-personas.md)** | Eval Sandbox DB, Tavily Fixture, `20+2` HF Personas và đặc tả Snapshot `cnamuangtoun/resume-job-description-fit` + Chatbot |
| **[02-verifiers-and-ragas-spec.md](file:///d:/JobAgent/docs/specs/test_plan/02-verifiers-and-ragas-spec.md)** | Kiến trúc kiểm chứng 3 tầng, Hard Verifiers, Ragas + `9Router`/Cross-Judge & Quality Gates |
| **[03-benchmark-vs-raw-chatbots.md](file:///d:/JobAgent/docs/specs/test_plan/03-benchmark-vs-raw-chatbots.md)** | Đối chứng Head-to-Head vs Raw Prompted LLM, Ablation 3 cấu hình, HF CV Extraction & Blind Pairwise A/B |

### Lộ trình triển khai trong [IMPLEMENTATION_PLAN.md](file:///d:/JobAgent/docs/IMPLEMENTATION_PLAN.md)
1. **`IMP-33A` — Eval World Skill, Sandbox Harness & HF Open-Source Snapshot:** Cài `ragas` + `datasets`, tạo `.agents/skills/jobagent-world/SKILL.md`, viết `build_hf_snapshot.py` trích xuất `cnamuangtoun/resume-job-description-fit` (33 IT Jobs + 20 Resumes + `COLDSTART_EMPTY` + `GUEST_ANON`), dựng `sandbox.py`, `personas.py` và Tavily JSON fixture.
2. **`IMP-33B` — Hard Programmatic Verifiers, HF Benchmark Metrics & Chatbot Dataset (42 ca):** Viết `verifiers.py` (kèm `calibrate_ordinal_thresholds`, `compute_hf_fit_metrics`, `verify_raw_text_grounding`, `verify_cv_extraction_on_hf`) + `golden_chatbot_eval.json` (7 nhóm A–G gắn 100% ID từ HF snapshot) + unit self-test.
3. **`IMP-33C` — Live LangGraph Chatbot Eval Suite (Ragas + LangSmith):** Chạy `AgentChatService` / `graph.invoke` (`TESTING=0`, `9Router`/configured provider + `EVAL_JUDGE_*`), đo Ragas + Routing/Tool/Latency/Tokens và xuất báo cáo + 15% trace spot-check.
4. **`IMP-33D` — Ablation 3 Cấu hình, CV Extraction & Đối chứng Raw Prompted LLM (`run_imp33d_benchmark.py`):** Sinh `hf_it_benchmark_snapshot_llm.json` riêng (`18` test Jobs + `20` Resumes + gom luôn CV Extraction), chạy Ablation 3 cấu hình (`Rule-based`, `Raw Prompted LLM`, `JobAgent Hybrid`) trên `60` `test_pairs` (`Pairwise Accuracy (%)`, `ROC-AUC`, `K=3` trên `5` CV, `Hallucination < 2%`), đo `15` ca `ATS Safety (%)`, `Blind Pairwise A/B` (`10` cặp `Potential Fit`, trộn cân bằng 50/50 A/B báo cáo `Win/Tie/Loss (%)`), nạp số liệu Stateful/HITL `IMP-33C` đối chiếu Raw Search 33 Jobs, và kiểm chứng Fault Injection `Availability 100% vs 0%` trong unit test offline.
