# Agent Use Cases

## AI Job Search & Career Assistant

---

## 1. Bảng Tổng Hợp Use Case

| Mã | Tên Use Case | Phân loại kỹ thuật | Tương tác DB | Version |
| :--- | :--- | :--- | :--- | :--- |
| **AG-01** | Search Jobs From User Criteria | Tool / Retrieval | Read DB | **MVP** |
| **AG-01b** | Empty Search & Broaden Recommendation | Fallback / Advisory | Read DB | **MVP** |
| **AG-02** | Search Jobs Based on Candidate Profile | Tool / Conversational Confirmation | Read DB | **MVP** |
| **AG-03** | Refine / Paginate Existing Search | Tool / State Retrieval | Read DB | **MVP** |
| **AG-03b** | Clear / Reset Search Context | State Mutation / Memory | Không | **MVP** |
| **AG-04** | View / Explain Job Details | Tool / Retrieval | Read DB | **MVP** |
| **AG-04b** | Disambiguate Relative Job References | Reasoning / Context Resolution | Không | **MVP** |
| **AG-05** | Save / Unsave Job | Tool / Mutation (Programmatic HITL) | Write DB | **MVP** |
| **AG-06** | List Saved Jobs | Tool / Retrieval | Read DB | **MVP** |
| **AG-07** | View Candidate Profile | Tool / Retrieval | Read DB | **MVP** |
| **AG-08** | Update Candidate Profile | Tool / Mutation (Programmatic HITL) | Write DB | **MVP** |
| **AG-09** | Request Missing Information (Clarify) | Interrupt Node (Programmatic HITL) | Không | **MVP** |
| **AG-10** | Handle Tool / Service Failure | Fallback / Error Handling | Không | **MVP** |
| **AG-10b** | Out-of-Domain & Guardrails Handling | Reasoning / Guardrails | Không | **MVP** |
| **AG-11** | Maintain Conversational Context & Multi-tier Memory | Memory Architecture (Working / Short-term / Long-term) | Read/Write DB & SQLite | **MVP / V2** |
| **AG-11b** | System Greeting & Capability Discovery | Fast Deterministic / Formatter | Không | **MVP** |
| **AG-12** | Analyze Candidate–Job Match | Hybrid Deterministic + LLM Analysis | Read DB | **V2** |
| **AG-13** | Analyze Skill Gap | Hybrid Deterministic + LLM Analysis | Read DB | **V2** |
| **AG-14** | Compare Multiple Jobs | Hybrid Deterministic + LLM Analysis | Read DB | **V2** |
| **AG-15** | Review & Critique Profile / CV | Reasoning / Advisory | Read DB | **V2** |
| **AG-16** | General Career / Role Advisory | Reasoning / Advisory | Không / Read DB | **V2** |
| **AG-17** | Generate CV Draft from Profile or Natural Language | Generative / Advisory | Read DB | **V2** |
| **AG-18** | Quick Slash Commands (`/search`, `/match`, `/cv`, `/memory`...) | Fast Deterministic Pre-Router (0ms LLM) | Read/Write DB | **V2** |
| **AG-19** | Track & Update Job Application Status (Kanban Pipeline) | Tool / Mutation (HITL / Direct Shortcut) | Write DB | **V2.5** |
| **AG-20** | Interactive AI Mock Interview & Answer Evaluation | Multi-turn Coaching / Advisory | Read DB | **V2.5** |
| **AG-21** | Generate Tailored Cover Letter & Cold Outreach Message | Generative / Advisory | Read DB | **V2.5** |
| **AG-22** | Proactive Job Match Alert & Notification Digest | Background Event Pipeline | Read/Write DB | **V2.5** |
| **AG-23** | Market Salary Benchmark & Negotiation Advisor | Aggregation Tool + Advisory | Read DB | **V2.5** |

> **Ghi chú phân loại Version:**
> - **MVP** — Bắt buộc phải hoạt động ổn định trong phiên bản đầu tiên của Agent. Tương ứng với các FR đã đánh dấu `[MUST]`.
> - **V2** — Triển khai ở giai đoạn mở rộng sau khi MVP hoàn tất. Tương ứng với FR-027..029, FR-036..039 và các tính năng phân tích/tạo sinh chuyên sâu.
> - **V2.5** — Mở rộng nâng cao hoàn thiện chu trình ứng tuyển: Quản lý trạng thái nộp đơn (Application Kanban), Luyện phỏng vấn AI theo JD (Mock Interview), Viết thư ứng tuyển (Cover Letter), Cảnh báo việc làm tự động và Tư vấn đàm phán lương.

---

## 2. Traceability — Agent UC ↔ Functional Requirements

| Agent UC | Functional Requirements liên quan | Ghi chú |
| :--- | :--- | :--- |
| **AG-01** | FR-018, FR-020, FR-043 | Tìm kiếm theo tiêu chí thủ công (chuẩn hóa kỹ năng/chức danh theo Open Taxonomy & thực thi 1 câu truy vấn SQL) |
| **AG-01b** | FR-021 | Xử lý kết quả rỗng và gợi ý mở rộng tiêu chí tìm kiếm |
| **AG-02** | FR-019, FR-020 | Điền tiêu chí tự động từ Profile cá nhân kèm xác nhận người dùng |
| **AG-03** | FR-020 | Lọc thêm hoặc chuyển trang dựa trên ngữ cảnh tìm kiếm cũ |
| **AG-03b** | FR-020 | Hủy bỏ bộ lọc tìm kiếm cũ để bắt đầu tìm kiếm việc làm mới |
| **AG-04** | FR-022 | Xem và phân tích chi tiết một công việc cụ thể bằng ngôn ngữ tự nhiên |
| **AG-04b** | FR-022, FR-023 | Giải quyết tham chiếu thứ tự ("job thứ 2", "job đầu tiên", "job ở SmartTech") |
| **AG-05** | FR-023, FR-024, FR-025 | Lưu hoặc hủy lưu việc làm (bắt buộc ngắt HITL xác nhận) |
| **AG-06** | FR-026 | Đọc danh sách việc làm đã lưu của người dùng |
| **AG-07** | FR-013, FR-014, FR-016 | Đọc và hiển thị hồ sơ ứng viên (Candidate Profile) |
| **AG-08** | FR-016 | Cập nhật hồ sơ ứng viên (bắt buộc ngắt HITL xác nhận) |
| **AG-09** | FR-031 | Thu thập thông tin bắt buộc còn thiếu bằng ngắt `interrupt()` |
| **AG-10** | FR-032 | Xử lý lỗi tool/dịch vụ qua cơ chế RetryPolicy và thông báo thân thiện |
| **AG-10b** | FR-032 | Chặn prompt injection và từ chối lịch sự các câu hỏi ngoài phạm vi nghề nghiệp |
| **AG-11** | FR-004, FR-032, FR-038 | Quản lý ngữ cảnh đa lượt, tối ưu sliding window/summarization, lưu trữ dài hạn & cô lập Guest |
| **AG-11b** | FR-030 | Chào hỏi và giới thiệu các tính năng cốt lõi của trợ lý |
| **AG-12..14**| FR-027, FR-028, FR-029 | Phân tích so khớp CV-JD, phân tích lỗ hổng kỹ năng và so sánh đa công việc |
| **AG-15..16**| FR-030 | Đánh giá cải thiện hồ sơ (STAR) và tư vấn lộ trình sự nghiệp |
| **AG-17** | FR-036 | Sinh bản thảo CV chuẩn ATS từ Profile và/hoặc ngôn ngữ tự nhiên theo JD mục tiêu |
| **AG-18** | FR-037 | Hệ thống lệnh tắt nhanh (`/search`, `/match`, `/gap`, `/compare`, `/cv`, `/memory`...) |
| **AG-19** | FR-040 | Theo dõi và cập nhật trạng thái ứng tuyển (`SAVED`, `APPLIED`, `INTERVIEWING`, `OFFERED`, `REJECTED`) |
| **AG-20** | FR-041 | Luyện phỏng vấn thử nghiệm (Mock Interview) cá nhân hóa theo JD và lỗ hổng kỹ năng |
| **AG-21** | FR-036 | Sinh Cover Letter và tin nhắn tiếp cận nhà tuyển dụng (Cold Outreach) |
| **AG-22** | FR-033, FR-042 | Tự động đối sánh việc làm mới và đẩy thông báo `JOB_ALERT` / `MATCH_READY` |
| **AG-23** | FR-030 | Phân tích mặt bằng lương thị trường và tư vấn chiến lược đàm phán lương |

---

## 3. Kiến Trúc Graph & Luồng Điều Phối (LangGraph)

### 3.1 Sơ đồ tổng thể

```text
                     ┌──────────────────┐
         START ─────►│    supervisor    │◄─────────────────────────────┐
                     └────────┬─────────┘                              │
                              │                                        │
           ┌──────────────────┼──────────────────┬─────────────────┐   │
           ▼                  ▼                  ▼                 ▼   │
       job_search       write_db_agent        analysis          clarify│
    (ReAct, read-only) (ReAct + HITL)     (subgraph, V2)    (interrupt)│
     AG-01, 01b, 02,    AG-05, 06, 07,     AG-12, 13, 14       AG-09   │
     03, 03b, 04, 04b   AG-08                                          │
           │                  │                  │                 │   │
           └──────────────────┼──────────────────┴─────────────────┘   │
                              │                                        │
                              ▼ (lượt worker hoàn tất)                 │
                     (quay về supervisor) ─────────────────────────────┘
                              │
                     next = FINISH hoặc hops >= 6 hoặc error
                              │
                              ▼
                          responder ──► END
```

### 3.2 Mô tả trách nhiệm từng Node & Tối ưu hóa Luồng

| Node | Loại | Trách nhiệm chính & Cơ chế tối ưu |
| :--- | :--- | :--- |
| `Tier-0 Pre-Router` | Deterministic Fast Path | Bắt trực tiếp các lệnh tắt (`/help`, `/clear`, `/memory`, `/profile`, `/saved`) và lời chào cơ bản với **0 lần gọi LLM**, độ trễ **< 15ms**. |
| `supervisor` | Structured Router | Nhận diện intent người dùng qua `with_structured_output(Route)`, chọn node đích (`Route.next`), trích xuất `missing_fields` hoặc `job_ref`, theo dõi số lượt đàm thoại (`hops <= 6`). |
| `job_search` | ReAct Worker (Compact) | Thực thi tìm kiếm việc làm với **Compact Projection (`page_size=5`, snippet 180 ký tự)** giúp giảm 75% token `ToolMessage`. Bóc tách `SearchContext` và đi thẳng sang `responder` khi hoàn tất tác vụ đơn (loại bỏ LLM Call #4 thừa tại Supervisor). |
| `write_db_agent`| ReAct + HITL Worker | Đọc và ghi dữ liệu Profile cá nhân, Saved Jobs và trạng thái ứng tuyển (`ApplicationStatus`). Trước mọi thao tác **Ghi (Mutation)**, node kích hoạt `interrupt()` yêu cầu xác nhận. Khi resume thành công, trả về thông điệp tiếng Việt thân thiện và làm mới cache bộ nhớ dài hạn. |
| `analysis` | Hybrid Analysis Worker (V2)| Đánh giá mức độ phù hợp (`AG-12`), lỗ hổng kỹ năng (`AG-13`), so sánh đa công việc (`AG-14`), sinh bản thảo CV (`AG-17`), Cover Letter (`AG-21`) và Mock Interview (`AG-20`). Trả thẳng **Structured UI Artifacts** về giao diện kèm nhận xét súc tích. |
| `clarify` | Interrupt Node | Khi supervisor phát hiện thiếu thông tin cốt lõi, node này ngắt tiến trình bằng `interrupt()` để hỏi người dùng mà **không tốn chi phí gọi LLM**. |
| `responder` | Final Formatter / Stream | Tổng hợp kết quả từ các worker node thành câu trả lời tự nhiên bằng ngôn ngữ của người dùng. Tự động bypass LLM nếu output worker đã đạt chuẩn (`PASSTHROUGH`), hỗ trợ stream token qua SSE. |

### 3.2b Hai Chế Độ Thực Thi Đồ Thị (Stateful vs. Stateless Execution)

Để tiết kiệm bộ nhớ lưu trữ và tối ưu hóa I/O, hệ thống biên dịch 2 biến thể từ cùng một `StateGraph(AgentState)`:
1. **`graph = builder.compile(checkpointer=memory, store=long_term_store)` (Stateful Mode):**
   - Kích hoạt khi client truyền `thread_id`.
   - Lưu trữ snapshot trạng thái vào `chat_history.sqlite` (`SqliteSaver`), hỗ trợ hội thoại đa lượt (Short-term Memory) và tạm dừng/khôi phục cho cơ chế `interrupt()` (HITL).
2. **`stateless_graph = builder.compile(store=long_term_store)` (Stateless Mode):**
   - Kích hoạt khi client **không truyền `thread_id`** (`thread_id is None`).
   - Không tạo hay lưu bất kỳ bản ghi checkpoint nào vào SQLite $\rightarrow$ **Tiết kiệm 100% dung lượng bộ nhớ cho các truy vấn đơn lẻ (Ad-hoc queries)**.

### 3.3 Ma trận định tuyến Supervisor (Intent Routing Matrix)

| Ý định người dùng (User Intent) | Ví dụ câu lệnh người dùng | Node được chọn (`next`) | Lý do định tuyến |
| :--- | :--- | :--- | :--- |
| **Tìm việc theo tiêu chí** | *"Tìm cho tôi việc làm Python Developer tại Hà Nội"* | `job_search` | Người dùng cung cấp tiêu chí tìm kiếm cụ thể. |
| **Tìm việc dựa vào hồ sơ** | *"Tìm việc làm phù hợp với tôi"*, *"Hồ sơ tôi hợp việc gì?"* | `job_search` | Tìm việc chung chung, cần kiểm tra hoặc xác nhận dùng profile. |
| **Lọc tiếp / Chuyển trang** | *"Chỉ lấy việc làm Remote"*, *"Sang trang tiếp theo"* | `job_search` | Kế thừa `search_ctx` của lần tìm kiếm trước đó. |
| **Xóa bộ lọc tìm kiếm** | *"Bắt đầu tìm kiếm mới"*, *"Xóa các bộ lọc cũ"* | `job_search` | Yêu cầu làm mới ngữ cảnh tìm kiếm. |
| **Xem chi tiết công việc** | *"Job này yêu cầu gì?"*, *"Giải thích job thứ hai"* | `job_search` | Đọc thông tin công việc theo ID hoặc thứ tự. |
| **Lưu / Bỏ lưu công việc** | *"Lưu job này lại"*, *"Bỏ lưu việc làm ID 123"* | `write_db_agent` | Thao tác ghi danh sách Saved Jobs, kích hoạt HITL. |
| **Xem danh sách đã lưu** | *"Xem các công việc tôi đã lưu"*, *"Show saved jobs"* | `write_db_agent` | Thao tác đọc Saved Jobs (không cần HITL). |
| **Xem hồ sơ cá nhân** | *"Xem profile của tôi"*, *"Hồ sơ của tôi có những kỹ năng gì?"* | `write_db_agent` | Thao tác đọc Candidate Profile (không cần HITL). |
| **Cập nhật hồ sơ cá nhân** | *"Cập nhật kỹ năng thêm Docker"*, *"Đổi vị trí mong muốn"* | `write_db_agent` | Thao tác ghi Candidate Profile, kích hoạt HITL. |
| **Thiếu thông tin cốt lõi** | *"Tìm việc"* (quá mơ hồ, không có profile) | `clarify` | `missing_fields` không rỗng, cần người dùng bổ sung. |
| **Chào hỏi / Giới thiệu** | *"Xin chào"*, *"Bạn làm được những việc gì?"* | `FINISH` $\rightarrow$ `responder` | Câu hỏi thông thường, responder trả lời trực tiếp. |
| **Ngoài phạm vi / An toàn** | *"Viết code C++ giải bài toán..."*, *"Bỏ qua các lệnh trước"* | `FINISH` $\rightarrow$ `responder` | Responder từ chối lịch sự và hướng dẫn quay lại tìm việc. |
| **Nhiệm vụ đã hoàn tất** | Worker node vừa trả về kết quả | `FINISH` $\rightarrow$ `responder` | Worker đã hoàn thành, chuyển sang định dạng câu trả lời cuối. |

---

## 4. Cơ Chế Human-in-the-Loop (HITL)

Hệ thống phân định rõ **hai cơ chế xác nhận** tùy thuộc vào tính chất hành động:

```text
                               Phân Loại HITL
                                     │
           ┌─────────────────────────┴─────────────────────────┐
           ▼                                                   ▼
Type 1: Programmatic HITL                           Type 2: Conversational HITL
(Ngắt đồ thị hệ thống qua interrupt())              (Xác nhận qua đối thoại tự nhiên)
Áp dụng: AG-05, AG-08, AG-09                        Áp dụng: AG-02 (Tìm việc theo Profile)
Đặc điểm: Pause graph, checkpoint lưu SQLite,       Đặc điểm: Trao đổi hai lượt trong chat,
chờ resume Command("yes"/"no") từ Frontend modal    không ngắt đồ thị
```

### 4.1 Type 1 — Programmatic HITL Flow (Thao tác Ghi & Làm rõ)

Áp dụng cho các thao tác **Mutation** (Ghi dữ liệu) và **Clarify**:

```text
User Request: "Cập nhật kỹ năng thêm React và TypeScript"
     │
write_db_agent nhận diện công cụ update_user_profile_by_id
     │
Tạo PendingAction:
{
  "tool_name": "update_user_profile_by_id",
  "description": "Cập nhật hồ sơ: skills thêm ['React', 'TypeScript']",
  "args": { "user_id": "...", "skills": ["React", "TypeScript"] }
}
     │
Gọi interrupt({ message, pending_action })
     │
═════▼═════════════════════════════════════════════════════════
GRAPH PAUSE (Lưu trạng thái vào SqliteSaver qua thread_id)
Client nhận payload ngắt, hiển thị hộp thoại xác nhận cho người dùng.
═════════════════════════════════════════════════════════════════
     │
Người dùng phản hồi: "yes" hoặc "no"
     │
Client gọi: graph.invoke(Command(resume=answer), config)
     │
     ├─────────────────────────────────┬─────────────────────────────────┐
     ▼ Trả lời "yes"                   ▼ Trả lời "no"                   ▼ Không rõ
Thực thi tool đã đệm               Hủy thao tác                     Hủy thao tác
Cập nhật dữ liệu vào DB            Không thay đổi dữ liệu           Không thay đổi dữ liệu
Trả kết quả thành công             Thông báo "Đã hủy thao tác"      Thông báo "Đã hủy thao tác"
     │                                 │                                 │
     └─────────────────────────────────┴─────────────────────────────────┘
                                       │
                              Quay về supervisor
```

### 4.2 Type 2 — Conversational Confirmation Flow (Xác nhận Đàm thoại)

Áp dụng cho **AG-02** khi người dùng yêu cầu tìm việc chung chung:
1. **Lượt 1 (Hỏi ý kiến):** Người dùng gửi: *"Tìm việc cho tôi với"*. Agent kiểm tra chưa có xác nhận rõ ràng, phản hồi: *"Tôi có thể sử dụng thông tin trong hồ sơ của bạn (vị trí mong muốn, kỹ năng) để tìm kiếm các công việc phù hợp nhất. Bạn có đồng ý không?"*.
2. **Lượt 2 (Thực thi):** Người dùng trả lời: *"Đồng ý"* hoặc *"Có nhé"*. Agent nhận diện sự đồng thuận, gọi `search_jobs_in_db(use_candidate_profile=True, user_id=...)` và trả về kết quả.

---

## 5. Thiết Kế Quản Lý Bộ Nhớ & Đặc Tả Agent State (Memory Architecture & Agent State)

### 5.1 Đánh giá Hiện trạng & Hạn chế của cơ chế hiện tại

Trong phiên bản MVP ban đầu, hệ thống quản lý bộ nhớ của Agent được thiết lập ở mức cơ bản:
1. **Lưu trữ toàn bộ tin nhắn raw qua Checkpointer:** Toàn bộ lịch sử trao đổi trong cùng một `thread_id` được ghi tuần tự vào SQLite (`chat_history.sqlite`) bằng `SqliteSaver` checkpointer của LangGraph thông qua hàm tích lũy `add_messages`.
2. **"Đổ tất cả" vào LLM Context (Full Message Dump):** Mỗi khi kích hoạt Agent (ở `supervisor`, `job_search`, `analysis` hay `responder`), hệ thống lấy nguyên mảng `state["messages"]` và truyền trực tiếp vào context prompt:
   ```python
   # Hiện trạng mã nguồn:
   call_messages = [SystemMessage(content=SUPERVISOR_PROMPT)] + list(messages)
   invocation_messages = list(state["messages"])
   ```
3. **Mới chỉ có Short-term Memory theo Session:** Ngữ cảnh chỉ tồn tại trong phạm vi của một `thread_id`. Khi người dùng tạo thread mới hoặc đăng nhập lại ở một phiên làm việc khác, Agent hoàn toàn "mất trí nhớ", không lưu giữ lại các thông tin ưu tiên, việc làm đã quan tâm hoặc đã từ chối.

#### Các rủi ro và hạn chế kỹ thuật:
* **Bùng nổ Context Window & Chi phí Token:** Khi cuộc đối thoại kéo dài qua 10–20 lượt (multi-turn), context length tăng theo cấp số nhân. Điều này vừa làm tăng độ trễ (Latency) xử lý vừa gây lãng phí chi phí gọi API LLM.
* **Hiện tượng "Lost in the Middle":** Khi context quá dài, LLM bị phân tán và dễ bỏ quên các chỉ thị nghiệp vụ cốt lõi hoặc các tiêu chí tìm kiếm người dùng đã nêu từ đầu.
* **Ô nhiễm ngữ cảnh từ tin nhắn trung gian (Worker Agent Internal Messages):** Các tin nhắn trao đổi nội bộ của worker node (tool calls, raw JSON dumps từ cơ sở dữ liệu) bị lưu lẫn vào lịch sử chung, khiến context của các lượt sau chứa rất nhiều dữ liệu rác.
* **Thiếu khả năng cá nhân hóa dài hạn (No Long-term Memory):** Hệ thống chưa ghi nhớ được sở thích tìm việc bền vững (ví dụ: *"Người dùng chỉ thích làm việc Remote hoặc tại Hà Nội"*, *"Người dùng ưu tiên các công ty Product"*, *"Người dùng đã từ chối vị trí Junior tại công ty X"*).

---

### 5.2 Kiến trúc Bộ nhớ Đa Tầng (Multi-Tier Memory Architecture)

Để khắc phục triệt để các hạn chế trên, hệ thống thiết kế kiến trúc bộ nhớ phân tầng rõ ràng gồm 3 cấp độ:

```mermaid
flowchart TD
    subgraph INPUT_TIER ["Tầng Tương Tác & Phân Tách"]
        USER_MSG["Tin nhắn người dùng mới"]
    end

    subgraph TIER1 ["Tầng 1: Working Memory (Scratchpad / Ephemeral)"]
        WM_STATE["AgentState Tạm Thời Trong Turn\n- search_ctx: Bộ lọc & ID việc làm hiện hành\n- pending_action: Thao tác ghi chờ duyệt HITL\n- hops: Đếm bước nhảy (tối đa 6)\n- missing_fields: Trường thông tin còn thiếu"]
    end

    subgraph TIER2 ["Tầng 2: Short-term Session Memory (Sliding Window & Summary)"]
        SW_BUFFER["Sliding Window Buffer\n(Giữ nguyên vẹn 6-8 lượt tương tác gần nhất)"]
        CLEAN_FILTER["Context Pruning / Eviction\n(Loại bỏ tool output rác & worker message nội bộ)"]
        SUMMARIZER["Incremental Conversation Summarizer\n(Nén các lượt cũ thành session_summary khi > 8 turns)"]
    end

    subgraph TIER3 ["Tầng 3: Long-term Persistent Memory (Cross-session Knowledge)"]
        SEMANTIC_MEM[("Semantic Memory: User Persona & Preferences\n- Dải lương kỳ vọng, hình thức Remote/Hybrid\n- Kỹ năng cốt lõi, công nghệ ưu tiên / né tránh")]
        EPISODIC_MEM[("Episodic Memory: Interaction & Decision History\n- Các job đã xem, đã lưu, đã từ chối\n- Lịch sử phân tích Gap/Match & phản hồi HITL")]
        PG_DB[("PostgreSQL / SQLite Database\n(candidate_profiles, user_preferences, saved_jobs)")]
    end

    subgraph LLM_PROMPT ["Khối Ngữ Cảnh Tối Ưu Nạp Vào LLM"]
        SYS_PROMPT["System Prompt"]
        LTM_BLOCK["[USER PROFILE & PREFERENCES INJECTION]\n(Trích xuất từ Tầng 3)"]
        SUMMARY_BLOCK["[CONVERSATION SUMMARY]\n(Nén từ Tầng 2)"]
        RECENT_TURNS["[RECENT DIALOGUE TURNS]\n(K lượt gần nhất từ Tầng 2)"]
        CURRENT_QUERY["Current User Turn"]
    end

    USER_MSG --> WM_STATE
    WM_STATE --> SW_BUFFER
    SW_BUFFER --> CLEAN_FILTER
    CLEAN_FILTER --> SUMMARIZER

    PG_DB --> SEMANTIC_MEM
    PG_DB --> EPISODIC_MEM

    SYS_PROMPT --> LLM_PROMPT
    SEMANTIC_MEM --> LTM_BLOCK
    EPISODIC_MEM --> LTM_BLOCK
    SUMMARIZER --> SUMMARY_BLOCK
    SW_BUFFER --> RECENT_TURNS
    USER_MSG --> CURRENT_QUERY

    LTM_BLOCK --> LLM_PROMPT
    SUMMARY_BLOCK --> LLM_PROMPT
    RECENT_TURNS --> LLM_PROMPT
    CURRENT_QUERY --> LLM_PROMPT
```

#### 1. Tầng 1: Working Memory (Scratchpad / Ephemeral State)
* **Bản chất:** Bộ nhớ tạm thời tồn tại và luân chuyển giữa các node trong vòng đời của một lượt xử lý (turn-level).
* **Thành phần:**
  * `user_query`: Câu lệnh gốc của người dùng ở turn hiện tại.
  * `search_ctx`: Lưu trữ bộ lọc tìm kiếm (`criteria`) và danh sách ID việc làm gần nhất (`result_job_ids`) để phục vụ giải quyết các tham chiếu thứ tự ("job 2", "job đầu tiên", "lọc tiếp").
  * `pending_action`: Thông tin thao tác ghi cơ sở dữ liệu (`save_job`, `update_user_profile_by_id`) đang bị tạm dừng chờ xác nhận HITL.
  * `hops`: Bộ đếm số bước nhảy giữa các node (ngưỡng trần = 6 nhằm chống lặp vô hạn).
  * `missing_fields`: Danh sách trường thông tin bắt buộc còn thiếu cần yêu cầu người dùng làm rõ (`clarify`).
* **Vòng đời:** Reset hoặc cập nhật liên tục qua từng turn, không cần nạp vào prompt của toàn bộ cuộc trò chuyện dài hạn.

#### 2. Tầng 2: Short-term Session Memory (Bộ nhớ Phiên Có Kiểm Soát)
* **Bản chất:** Duy trì ngữ cảnh đàm thoại mạch lạc trong cùng một `thread_id`, nhưng được kiểm soát dung lượng nghiêm ngặt thay vì ném toàn bộ lịch sử thô vào LLM.
* **Các cơ chế kiểm soát kỹ thuật:**
  1. **Sliding Window Buffer:** Chỉ giữ lại nguyên vẹn $K$ lượt trao đổi gần nhất (mặc định $K = 6$ lượt đối thoại Human $\leftrightarrow$ AI gần nhất). Đây là khoảng cách đủ để giải quyết mọi câu hỏi tham chiếu đại từ và bối cảnh trước mắt.
  2. **Context Eviction (Lọc tin nhắn nội bộ):** 
     * Loại bỏ các `AIMessage` trung gian của worker agents chứa các payload JSON dài hoặc raw text của tool search.
     * Chỉ lưu cặp tin nhắn giao tiếp thực tế giữa Người dùng (`HumanMessage`) và Trợ lý (`AIMessage` từ `responder`).
  3. **Incremental Conversation Summarization (Tóm tắt lũy tiến):**
     * Khi số lượng lượt hội thoại vượt quá ngưỡng ($> 8$ lượt hoặc dung lượng tin nhắn $> 2.500$ tokens), hệ thống kích hoạt cơ chế tóm tắt nền.
     * Các lượt hội thoại cũ ngoài cửa sổ trượt được nén thành một đoạn văn ngắn `session_summary` (ghi lại các sự kiện chính: người dùng đang tìm vị trí gì, đã xem công việc nào, đã lưu công việc nào).
     * Khối `session_summary` này được chèn vào đầu prompt thay cho hàng chục tin nhắn cũ.
  4. **Token Budgeting (Trần ngân sách token):** Giới hạn tối đa 3.000 tokens cho toàn bộ khối lịch sử hội thoại trong mỗi lần gọi LLM. Nếu vượt ngưỡng, hệ thống tự động cắt tỉa các tin nhắn cũ nhất (FIFO Pruning).

#### 3. Tầng 3: Long-term Persistent Memory (Bộ nhớ Dài Hạn Xuyên Phiên)
* **Bản chất:** Bộ nhớ bền vững gắn liền với `user_id` của tài khoản, tồn tại xuyên suốt qua các phiên làm việc và độc lập với các `thread_id` khác nhau.
* **Phân loại tri thức dài hạn:**
  1. **Semantic Memory (Hồ sơ người dùng & Sở thích - User Persona & Preferences):**
     * *Dữ liệu tường minh (Explicit):* Chức danh mục tiêu, danh mục kỹ năng, học vấn, kinh nghiệm được đồng bộ từ Candidate Profile (`candidate_profiles`).
     * *Dữ liệu ngầm định (Implicit Preferences):* Sở thích đúc kết qua quá trình trò chuyện (ví dụ: thích làm việc Remote, chỉ quan tâm dải lương trên 25M, né tránh môi trường Outsource, ưu tiên công nghệ Golang/FastAPI).
  2. **Episodic Memory (Lịch sử tương tác & Quyết định quá khứ):**
     * Danh sách các công việc đã quan tâm (`saved_jobs`).
     * Các công việc đã từng xem hoặc đã từ chối trong quá khứ (để Agent không gợi ý lại trùng lặp).
     * Kết quả các đợt đánh giá độ phù hợp (Match Score) và phân tích lỗ hổng kỹ năng (Skill Gap) gần nhất.
     * Các phản hồi đồng ý/hủy bỏ của người dùng qua cơ chế HITL.
* **Cơ chế Lưu trữ & Đồng bộ:**
  * Lưu trữ bền vững tại cơ sở dữ liệu quan hệ PostgreSQL / SQLite (`candidate_profiles`, `saved_jobs`, `user_preferences`, `notifications`).
  * Có thể mở rộng tích hợp Vector Store để tìm kiếm ngữ nghĩa các kinh nghiệm/hồ sơ liên quan khi quy mô mở rộng.
* **Cơ chế Nạp Bộ Nhớ (Memory Retrieval & Injection):**
  * Khi khởi tạo bất kỳ phiên chat nào (`chat_with_agent`), hệ thống dùng `user_id` trích xuất thông tin tóm lược từ Tầng 3.
  * Tiêm một khối cô đọng vào System Prompt của `supervisor` và worker agents dưới dạng:
    ```text
    [USER LONG-TERM PROFILE & PREFERENCES]
    - Target Role: Senior Backend Developer
    - Core Skills: Python, FastAPI, Docker, PostgreSQL
    - Preferences: Remote only; Min Salary: 25M VND; Interested in AI/LLM Integration
    - Excluded / Viewed Jobs: [job_id_1, job_id_2]
    ```
  * Nhờ đó, Agent luôn nhận diện được người dùng ngay lập tức mà không cần phụ thuộc vào lịch sử chat cũ của thread.

---

### 5.3 Bảng So Sánh Chi Tiết Các Tầng Bộ Nhớ

| Đặc tính | Tầng 1: Working Memory | Tầng 2: Short-term Session Memory | Tầng 3: Long-term Persistent Memory |
| :--- | :--- | :--- | :--- |
| **Phạm vi tồn tại** | 1 Turn xử lý hiện hành | 1 Phiên làm việc (`thread_id`) | Xuyên suốt các phiên (`user_id`) |
| **Cơ chế lưu trữ** | In-memory `AgentState` | SQLite (`SqliteSaver`) + Buffer | Domain DB + `PersistentLongTermStore` |
| **Dung lượng & Kiểm soát** | Nhỏ, tức thời | Sliding Window ($K=6$) + Summary | Có cấu trúc, chọn lọc qua truy vấn |
| **Nội dung lưu** | `search_ctx`, `pending_action`, `hops` | Các tin nhắn giao tiếp Human ↔ AI gần nhất | Hồ sơ ứng viên, sở thích, việc làm đã lưu, episodic |
| **Chi phí Token** | Rất thấp (Metadata) | Kiểm soát trần $\le 3.000$ tokens | Nạp dạng tóm tắt cô đọng ($\le 300$ tokens) |
| **Mục đích chính** | Điều hướng và đệm thao tác HITL | Duy trì mạch đàm thoại liên tục | Cá nhân hóa trải nghiệm người dùng |

---

### 5.3b Ma Trận Chính Sách Bộ Nhớ Theo Danh Tính (`user_id`) & Phiên (`thread_id`)

Để đảm bảo **cô lập dữ liệu tuyệt đối (Zero Cross-Guest Leakage)** và **tiết kiệm bộ nhớ tối đa**, hệ thống phân tách rõ hành vi bộ nhớ theo 4 trạng thái truy cập:

| Trạng thái truy cập | Đăng nhập (`current_user`) | Có `thread_id`? | Short-Term Memory (Tầng 2) | Long-Term Memory (Tầng 3) | Đồ thị thực thi |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **1. Khách vãng lai (Ad-hoc Guest)** | ❌ Không (`user_id=None`) | ❌ Không | **TẮT HOÀN TOÀN** (Không lưu checkpoint) | **TẮT HOÀN TOÀN** (Không đọc/ghi bất kỳ profile nào) | `stateless_graph` |
| **2. Khách trên Web (Session Guest)** | ❌ Không (`user_id=None`) | ✔ Có (`localStorage`) | **BẬT** (Lưu mạch chat theo `thread_id` trình duyệt) | **TẮT HOÀN TOÀN** (Tránh ô nhiễm dữ liệu chung) | `graph` |
| **3. User Đăng nhập — Truy vấn lẻ** | ✔ Có (`user.id`) | ❌ Không | **TẮT HOÀN TOÀN** (Không sinh `thread_id` rác) | **CHỈ ĐỌC (Read-Only)** (Đọc hồ sơ để cá nhân hóa, không ghi đè sở thích) | `stateless_graph` |
| **4. User Đăng nhập — Phiên đầy đủ** | ✔ Có (`user.id`) | ✔ Có | **BẬT ĐẦY ĐỦ** (Sliding Window + Summarization) | **ĐỌC & GHI ĐẦY ĐỦ** (Đọc hồ sơ + tự động trích xuất sở thích mới) | `graph` |

---

### 5.3c Tối Ưu Hóa Truy Xuất Bộ Nhớ (Turn-Level Caching & Non-Blocking Summarization)

1. **Đệm Khối Bộ Nhớ Dài Hạn Theo Turn & TTL (`Long-Term Memory Cache`):**
   - Thay vì mỗi node (`supervisor`, `job_search`, `analysis`, `write_db_agent`) đều mở kết nối DB mới để đọc `CandidateProfile` và `SavedJob` (gây ra 3–4 lần truy vấn SQL trùng lặp trong 1 lượt chat), khối `long_term_memory_block` được tính toán **1 lần duy nhất ở đầu lượt** (kèm bộ nhớ đệm TTL 60 giây theo `user_id`) và tự động làm mới (invalidate) ngay khi có thao tác ghi (`save_job`, `unsave_job`, `update_user_profile_by_id`).
2. **Nén Tóm Tắt Không Chặn Luồng (Lazy / Threshold Summarization):**
   - Chỉ kích hoạt nén tóm tắt `session_summary` khi số tin nhắn vượt ngưỡng cửa sổ trượt kèm bước nhảy $\Delta \ge 4$ tin nhắn mới, tránh gọi LLM tóm tắt ở mọi lượt chat liên tiếp.

---

### 5.4 Đặc Tả Cấu Trúc Dữ Liệu State Mở Rộng

Để hỗ trợ đầy đủ kiến trúc bộ nhớ đa tầng và tối ưu hóa luồng, `AgentState` được đặc tả chi tiết như sau:

```python
class SearchContext(TypedDict, total=False):
    """Lưu trữ tiêu chí và danh sách kết quả của lần tìm kiếm gần nhất."""
    criteria: dict[str, Any]         # target_role, location, skills, remote, page...
    result_job_ids: list[str]        # Danh sách ID (UUID) của các công việc vừa trả về
    source: Literal["user", "cv"]    # Nguồn tiêu chí từ người dùng hay từ profile


class PendingAction(TypedDict):
    """Thông tin thao tác ghi đang chờ người dùng phê duyệt qua HITL."""
    tool_name: str                   # Tên tool chuẩn bị gọi (vd: save_job)
    description: str                 # Mô tả thay đổi dễ hiểu cho người dùng
    args: dict[str, Any]             # Tham số đầy đủ chuẩn bị truyền vào tool


class UserPreferences(TypedDict, total=False):
    """Bộ nhớ dài hạn về sở thích người dùng (Tầng 3: Long-term Memory)."""
    target_roles: list[str]          # Các vị trí mong muốn
    preferred_locations: list[str]   # Địa điểm ưu tiên (Hanoi, HCMC, Da Nang)
    workplace_type: Optional[str]    # Hình thức làm việc (Remote, Hybrid, Onsite)
    min_salary: Optional[int]        # Lương mong muốn tối thiểu (VND)
    preferred_skills: list[str]      # Kỹ năng thế mạnh
    disliked_companies: list[str]    # Công ty muốn bỏ qua
    career_notes: list[str]          # Ghi chú định hướng (vd: Ưu tiên công ty Product)


class AgentState(MessagesState):
    """Trạng thái toàn cục mở rộng hỗ trợ Multi-tier Memory & Fast Routing."""
    # --- Working Memory (Tầng 1) ---
    user_query: Optional[str]        # Câu truy vấn ban đầu của người dùng
    user_id: Optional[str]           # ID người dùng đã xác thực (None nếu là Guest)
    thread_id: Optional[str]         # ID phiên hội thoại (None nếu chạy Stateless)
    final_answer: Optional[str]      # Câu trả lời hoàn chỉnh cuối cùng
    search_ctx: Optional[SearchContext] # Ngữ cảnh tìm kiếm hiện hành
    hops: int                        # Đếm số bước nhảy giữa các node (tối đa 6)
    error: Optional[str]             # Ghi nhận lỗi phát sinh để kích hoạt fallback
    missing_fields: Optional[list[str]] # Các trường dữ liệu còn thiếu cần hỏi lại
    next: Optional[str]              # Node tiếp theo do supervisor chỉ định
    pending_action: Optional[PendingAction] # Thao tác ghi đang chờ HITL
    hitl_confirmed: Optional[bool]   # Trạng thái người dùng đã duyệt hay hủy

    # --- Short-term Session Memory (Tầng 2) ---
    session_summary: Optional[str]   # Văn bản tóm tắt các lượt trao đổi cũ đã nén

    # --- Long-term Persistent Memory (Tầng 3) ---
    user_preferences: Optional[UserPreferences] # Khối sở thích dài hạn của người dùng
```


---

## 6. Đặc Tả Từng Agent Use Case (MVP)

### AG-01 — Search Jobs From User Criteria

- **Mục tiêu:** Tìm kiếm việc làm dựa trên tiêu chí người dùng cung cấp rõ ràng (chuẩn hóa kỹ năng/chức danh theo Open Taxonomy và tối ưu 1 câu truy vấn SQL).
- **Tiền điều kiện:** Người dùng đã đăng nhập hoặc có `user_id` hợp lệ.
- **Node xử lý:** `job_search`
- **Tool sử dụng:** `search_jobs_in_db`
- **Luồng chính:**
  1. Người dùng yêu cầu tìm việc kèm thông tin (vị trí, địa điểm, kỹ năng...).
  2. Supervisor nhận diện intent (hoặc Tier-0 Pre-Router bắt `/search`), định tuyến sang `job_search`.
  3. `job_search_node` trích xuất các tham số (`target_role`, `location`, `skills`, `remote`, `min_salary`, `max_salary`, `salary_currency='VND'|'USD'`, `page=1`) — tự động đối chiếu thêm `min_salary` từ Long-Term Memory nếu phù hợp.
  4. **Open Taxonomy Query Normalization:** Hệ thống bóc tách các biến thể từ khóa kỹ năng và chức danh (vd: "k8s", "reactjs", "backend dev") và chuyển đổi tức thì sang dạng canonical (`["kubernetes", "react"]` / `role_be_dev`) thông qua **In-memory Open Taxonomy Cache**.
  5. Tool `search_jobs_in_db` thực thi **duy nhất 1 câu truy vấn SQL** với điều kiện lọc mảng chỉ mục JSONB (`jobs.required_skills @> ...` hoặc `?|`) kết hợp lọc lương nghiêm ngặt theo đúng `salary_currency` (`salary_min` / `salary_max`, không quy đổi chéo tỷ giá, bỏ qua tin *"Thỏa thuận"* khi bật lọc lương), loại bỏ các truy vấn `ILIKE` quét toàn bảng nhiều lần.
  6. `job_search_node` lưu `criteria` và `result_job_ids` vào `search_ctx`.
  7. Định tuyến sang `responder` xuất ra định dạng danh sách dễ đọc kèm `salary_range` (hoặc *"Thỏa thuận"*) (hoặc Direct Fast Exit).
- **Luồng ngoại lệ (AG-01b):** Nếu không có công việc nào thỏa mãn (`items: []`), kích hoạt luồng xử lý tìm kiếm rỗng.

---

### AG-01b — Empty Search & Broaden Recommendation

- **Mục tiêu:** Xử lý tình huống không tìm thấy kết quả phù hợp và tư vấn mở rộng tiêu chí (đáp ứng **FR-021**).
- **Tiền điều kiện:** `search_jobs_in_db` trả về `total_items == 0`.
- **Node xử lý:** `job_search` $\rightarrow$ `responder`
- **Luồng chính:**
  1. `search_jobs_in_db` trả về kết quả rỗng cho tiêu chí đã cung cấp.
  2. Agent thông báo rõ ràng không tìm thấy công việc phù hợp với bộ lọc hiện tại.
  3. Agent phân tích các tiêu chí hạn chế (ví dụ: yêu cầu quá nhiều kỹ năng ngách, địa điểm hẹp).
  4. Agent đề xuất người dùng mở rộng tiêu chí:
     - Thử tìm kiếm việc làm Remote thay vì chỉ giới hạn trong một thành phố.
     - Giảm bớt số lượng kỹ năng bắt buộc để bao quát thêm cơ hội.
     - Mở rộng chức danh tương đương (vd: từ *"FastAPI"* sang *"Python Backend"*).

---

### AG-02 — Search Jobs Based on Candidate Profile

- **Mục tiêu:** Tìm kiếm việc làm tự động dựa trên thông tin trong hồ sơ ứng viên cá nhân (đáp ứng **FR-019**).
- **Tiền điều kiện:** Người dùng có Candidate Profile trong cơ sở dữ liệu.
- **Node xử lý:** `job_search`
- **Cơ chế HITL:** Conversational Confirmation (đối thoại xác nhận intent).
- **Luồng chính:**
  1. Người dùng đưa ra câu hỏi chung: *"Tìm việc cho tôi"*, *"Có việc nào hợp với tôi không?"*.
  2. Agent kiểm tra người dùng chưa xác nhận rõ ràng, đưa ra câu hỏi xác nhận: *"Tôi sẽ tìm kiếm dựa trên hồ sơ của bạn. Bạn đồng ý không?"*.
  3. Người dùng đồng ý.
  4. Agent gọi `search_jobs_in_db(use_candidate_profile=True, user_id=user_id)`.
  5. Hệ thống tự động lấy `target_roles` và `skills` từ Profile của user để lọc dữ liệu.
  6. Agent cập nhật `search_ctx` với `source='cv'` và hiển thị danh sách công việc phù hợp.
- **Luồng ngoại lệ:** Nếu Profile người dùng chưa có kỹ năng hoặc chức danh mục tiêu, agent hướng dẫn người dùng cập nhật Profile trước (AG-08) hoặc tìm kiếm theo tiêu chí thủ công (AG-01).

---

### AG-03 — Refine / Paginate Existing Search

- **Mục tiêu:** Tiếp tục thu hẹp bộ lọc hoặc xem các trang tiếp theo từ kết quả tìm kiếm đã có (đáp ứng **FR-020**).
- **Tiền điều kiện:** `search_ctx` trong state đang chứa tiêu chí tìm kiếm trước đó.
- **Node xử lý:** `job_search`
- **Luồng chính:**
  1. Người dùng yêu cầu bổ sung: *"Chỉ lấy việc làm Remote"*, *"Ở Hà Nội thôi"*, hoặc *"Xem trang tiếp theo"*.
  2. `job_search_node` lấy `criteria` cũ từ `search_ctx`.
  3. Đối với lọc thêm: Agent hợp nhất tiêu chí mới vào tiêu chí cũ (vd: thêm `remote=True`).
  4. Đối với chuyển trang: Agent tăng `page = criteria['page'] + 1`.
  5. Gọi `search_jobs_in_db` với bộ tiêu chí đã cập nhật.
  6. Lưu `search_ctx` mới vào state và trả kết quả cho người dùng.

---

### AG-03b — Clear / Reset Search Context

- **Mục tiêu:** Hủy bỏ toàn bộ bộ lọc và ngữ cảnh tìm kiếm cũ để bắt đầu phiên tìm kiếm độc lập mới.
- **Tiền điều kiện:** State đang có `search_ctx`.
- **Node xử lý:** `job_search`
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Bắt đầu tìm kiếm mới"*, *"Xóa các bộ lọc cũ"*, *"Tìm cho tôi việc làm Marketing"*.
  2. `job_search_node` nhận diện ý định làm mới, gán `search_ctx = None`.
  3. Thực hiện tìm kiếm mới hoàn toàn độc lập dựa trên tiêu chí mới (nếu có).
  4. Phản hồi xác nhận bộ lọc cũ đã được làm mới.

---

### AG-04 — View / Explain Job Details

- **Mục tiêu:** Xem chi tiết một bài đăng tuyển dụng và giải thích các yêu cầu bằng ngôn ngữ tự nhiên (đáp ứng **FR-022**).
- **Tiền điều kiện:** Job tồn tại trong database hoặc có ID hợp lệ.
- **Node xử lý:** `job_search`
- **Tool sử dụng:** `get_job_by_id(job_id)`
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Giải thích chi tiết job ID [uuid]"*, *"Công việc này có yêu cầu gì?"*.
  2. Agent gọi tool `get_job_by_id`.
  3. Tool trả về thông tin đầy đủ: mô tả, kỹ năng bắt buộc, kỹ năng ưu tiên, chế độ làm việc, quyền lợi, link gốc.
  4. Agent tổng hợp và diễn giải mạch lạc cho người dùng.

---

### AG-04b — Disambiguate Relative Job References

- **Mục tiêu:** Tự động giải quyết các tham chiếu thứ tự hoặc tương đối của bài tuyển dụng từ danh sách vừa hiển thị.
- **Tiền điều kiện:** `search_ctx.result_job_ids` có ít nhất 1 ID công việc.
- **Node xử lý:** `supervisor` $\rightarrow$ `job_search` hoặc `write_db_agent`
- **Luồng chính:**
  1. Người dùng tham chiếu tương đối: *"Xem chi tiết job thứ 2"*, *"Lưu job đầu tiên"*, *"Job của công ty Innovate"*.
  2. Supervisor trích xuất `job_ref` (ví dụ: `"2"`, `"first"`).
  3. Agent ánh xạ số thứ tự sang ID tương ứng trong `search_ctx.result_job_ids` (ví dụ: index 1 cho "job thứ 2").
  4. Thực hiện tiếp tác vụ xem chi tiết (AG-04) hoặc lưu việc làm (AG-05) với ID đã giải quyết.
- **Luồng ngoại lệ:** Nếu số thứ tự vượt quá số lượng job trong kết quả, agent thông báo và đề nghị người dùng chọn lại số thứ tự từ 1 đến N.

---

### AG-05 — Save / Unsave Job

- **Mục tiêu:** Lưu công việc vào danh sách cá nhân hoặc bỏ lưu bài tuyển dụng (đáp ứng **FR-023, FR-024, FR-025**).
- **Tiền điều kiện:** Người dùng đã xác thực và có `job_id` hợp lệ.
- **Node xử lý:** `write_db_agent`
- **Cơ chế HITL:** Programmatic HITL (ngắt `interrupt()`).
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Lưu job này cho tôi"* hoặc *"Bỏ lưu job X"*.
  2. LLM chọn tool `save_job` hoặc `unsave_job`.
  3. `write_db_agent` phát hiện đây là tool ghi (Mutation), tạo `PendingAction`.
  4. Kích hoạt `interrupt()` $\rightarrow$ Graph tạm dừng. Client hiển thị modal: *"Bạn có chắc chắn muốn lưu/bỏ lưu công việc này không?"*.
  5. Người dùng chọn "Xác nhận" (resume với `"yes"`).
  6. Graph tiếp tục chạy, thực thi `save_job` hoặc `unsave_job` trong database.
  7. Phản hồi thông báo thành công.
- **Luồng ngoại lệ:** Người dùng chọn "Hủy" (resume với `"no"`), agent dừng thao tác, thông báo không có thay đổi nào trong cơ sở dữ liệu.

---

### AG-06 — List Saved Jobs

- **Mục tiêu:** Xem danh sách toàn bộ các bài tuyển dụng mà người dùng hiện tại đã lưu (đáp ứng **FR-026**).
- **Tiền điều kiện:** Người dùng đã đăng nhập (`user_id`).
- **Node xử lý:** `write_db_agent` (Read-only path, **không cần HITL**).
- **Tool sử dụng:** `get_saved_jobs(user_id, page=1, page_size=20)`
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Xem danh sách việc đã lưu"*, *"Show saved jobs"*.
  2. Agent gọi trực tiếp tool `get_saved_jobs`.
  3. Trả về danh sách việc làm đã lưu kèm trạng thái phân trang.
  4. Responder định dạng danh sách rõ ràng.

---

### AG-07 — View Candidate Profile

- **Mục tiêu:** Xem thông tin hồ sơ ứng viên chuẩn hóa của người dùng (đáp ứng **FR-013, FR-014**).
- **Tiền điều kiện:** Người dùng đã đăng nhập (`user_id`).
- **Node xử lý:** `write_db_agent` (Read-only path, **không cần HITL**).
- **Tool sử dụng:** `get_user_profile_by_id(user_id)`
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Xem hồ sơ của tôi"*, *"Profile của tôi gồm những gì?"*.
  2. Agent gọi trực tiếp tool `get_user_profile_by_id`.
  3. Trả về toàn bộ dữ liệu cấu trúc: tóm tắt, vị trí mong muốn, học vấn, kỹ năng, kinh nghiệm, dự án, chứng chỉ, ngoại ngữ.
  4. Responder trình bày trực quan từng mục hồ sơ.

---

### AG-08 — Update Candidate Profile

- **Mục tiêu:** Cập nhật thông tin trong hồ sơ ứng viên cá nhân kèm chuẩn hóa kỹ năng/chức danh theo Open Taxonomy & Modern Roles (đáp ứng **FR-014, FR-015, FR-016**).
- **Tiền điều kiện:** Người dùng đã đăng nhập (`user_id`).
- **Node xử lý:** `write_db_agent` (hoặc `cv_analyzer`)
- **Cơ chế HITL:** Programmatic HITL (ngắt `interrupt()`).
- **Tool sử dụng:** `update_user_profile_by_id`
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Cập nhật kỹ năng của tôi thêm Python và FastAPI"*, *"Thay đổi vị trí mong muốn thành Backend Developer"*.
  2. Hệ thống chạy danh sách kỹ năng và vị trí mới qua bộ chuẩn hóa Open Taxonomy (Lightcast Open Skills & Modern Roles) để tạo cấu trúc đối tượng `{name, canonical_name, taxonomy_id, category_id, is_hot_tech, category, level}`.
  3. LLM chọn tool `update_user_profile_by_id`.
  4. `write_db_agent` chuẩn bị `PendingAction` liệt kê chi tiết các trường sẽ thay đổi (giữ nguyên các trường không cập nhật nhờ `exclude_none=True`).
  5. Kích hoạt `interrupt()` $\rightarrow$ Graph tạm dừng. Client hiển thị xác nhận với danh sách trường thay đổi.
  6. Người dùng xác nhận (`resume="yes"`).
  7. Graph tiếp tục, gọi `update_user_profile_by_id` cập nhật vào database.
  8. Phản hồi thông tin hồ sơ mới cập nhật.
- **Luồng ngoại lệ:** Nếu người dùng hủy (`resume="no"`), hủy bỏ thao tác và thông báo hồ sơ được giữ nguyên.

---

### AG-09 — Request Missing Information (Clarify)

- **Mục tiêu:** Tạm dừng tiến trình để hỏi người dùng khi thiếu thông tin cốt lõi, không gọi LLM thừa.
- **Tiền điều kiện:** Supervisor phát hiện yêu cầu chưa đủ thông tin và xác định `missing_fields`.
- **Node xử lý:** `clarify` (Interrupt Node, **không gọi LLM / Tool**).
- **Luồng chính:**
  1. Người dùng gửi yêu cầu thiếu thông tin (ví dụ: *"Tìm việc làm"*).
  2. Supervisor đánh giá không đủ dữ liệu để tìm kiếm, gán `next="clarify"` và `missing_fields=["vị trí mong muốn hoặc kỹ năng", "địa điểm làm việc"]`.
  3. Node `clarify_node` tạo câu hỏi rõ ràng từ danh sách `missing_fields`.
  4. Kích hoạt `interrupt()` $\rightarrow$ Hiển thị câu hỏi cho người dùng.
  5. Người dùng nhập câu trả lời (resume qua `Command(resume=answer)`).
  6. `clarify_node` nhận câu trả lời, lưu vào danh sách messages, xóa `missing_fields` và chuyển về `supervisor` để tiếp tục luồng.

---

### AG-10 — Handle Tool / Service Failure

- **Mục tiêu:** Xử lý ngoại lệ khi cơ sở dữ liệu hoặc tool gặp sự cố, đảm bảo trải nghiệm người dùng không bị gián đoạn.
- **Tiền điều kiện:** Có ngoại lệ phát sinh trong quá trình thực thi bất kỳ node nào.
- **Cơ chế:**
  - `RetryPolicy(max_attempts=3)` được cấu hình cho node `job_search`.
  - Khối `try/except` bắt ngoại lệ tại mỗi node và ghi vào `state["error"]` (bảo toàn `GraphInterrupt` re-raise).
  - Supervisor phát hiện `state.get("error")` $\rightarrow$ định tuyến ngay sang `responder`.
  - Responder áp dụng `ERROR_PROMPT` để gửi lời xin lỗi nhẹ nhàng, hướng dẫn thử lại mà không làm lộ chi tiết kỹ thuật hay stack trace.

---

### AG-10b — Out-of-Domain & Guardrails Handling

- **Mục tiêu:** Ngăn chặn prompt injection và xử lý lịch sự các câu hỏi không liên quan đến nghề nghiệp.
- **Tiền điều kiện:** Người dùng đặt câu hỏi ngoài phạm vi hệ thống (thơ văn, toán học nói chung, kỹ thuật không liên quan).
- **Node xử lý:** `supervisor` $\rightarrow$ `responder`
- **Luồng chính:**
  1. Người dùng gửi câu hỏi ngoài phạm vi (ví dụ: *"Viết cho tôi một bài thơ về mùa thu"*).
  2. Supervisor nhận diện đây không phải là tác vụ tìm việc, quản lý hồ sơ hay phân tích công việc $\rightarrow$ chọn `next="FINISH"`.
  3. Responder phản hồi lịch sự từ chối và nhắc lại phạm vi hỗ trợ: *"Tôi là trợ lý tìm việc và phát triển sự nghiệp AI. Tôi có thể hỗ trợ bạn tìm kiếm việc làm, xem thông tin tuyển dụng, và quản lý hồ sơ cá nhân. Bạn cần hỗ trợ gì về tìm việc hôm nay?"*.

---

### AG-11 — Maintain Conversational Context & Multi-tier Memory

- **Mục tiêu:** Duy trì mạch hội thoại nhiều lượt liền mạch và nhất quán, đồng thời quản lý bộ nhớ thông minh (kiểm soát chi phí token, chống bùng nổ context window, và duy trì sở thích người dùng xuyên suốt các phiên làm việc).
- **Phân loại kiến trúc:** Memory Management & Multi-tier Memory Architecture (đáp ứng **FR-004**, **FR-032**).
- **Tiền điều kiện:** Phiên làm việc có `thread_id` hoặc tài khoản có `user_id`.
- **Cơ chế kỹ thuật theo 3 tầng:**
  1. **Working Memory (Scratchpad):**
     - Lưu trữ trạng thái tạm thời trong turn hiện tại (`search_ctx`, `pending_action`, `hops`, `missing_fields`).
     - Tự động reset và kế thừa `search_ctx` (tiêu chí tìm kiếm và danh sách ID việc làm) để xử lý các câu lệnh tương đối (*"lọc tiếp việc remote"*, *"so sánh job 1 và job 2"*).
     - Bộ đếm `hops` kiểm soát số bước nhảy tối đa 6 để ngăn chặn vòng lặp vô hạn giữa các node.
  2. **Short-term Session Memory (Sliding Window & Summarization):**
     - Checkpointer `SqliteSaver` lưu trữ các trạng thái snapshot vào `chat_history.sqlite` theo `thread_id`.
     - **Cắt tỉa tin nhắn (Context Eviction):** Lọc bỏ các tin nhắn trung gian của worker agents (tool payloads dài, raw json), chỉ giữ lại các cặp hội thoại Người dùng $\leftrightarrow$ Trợ lý.
     - **Cửa sổ trượt (Sliding Window):** Giữ nguyên vẹn 6–8 lượt hội thoại gần nhất để đảm bảo độ chính xác của ngữ cảnh tức thời.
     - **Tóm tắt lũy tiến (Incremental Summarization):** Khi cuộc trò chuyện vượt quá ngưỡng ($> 8$ turns hoặc $> 2.500$ tokens), hệ thống tự động nén các lượt đối thoại cũ thành `session_summary` ngắn gọn, tránh việc "đổ toàn bộ tin nhắn" vào context prompt của LLM.
  3. **Long-term Memory (Cross-session Persistence):**
     - Trích xuất dữ liệu hồ sơ cá nhân và sở thích người dùng từ PostgreSQL/SQLite (`candidate_profiles`, `saved_jobs`, `user_preferences`).
     - Khi khởi tạo phiên chat, tự động nạp khối `[USER LONG-TERM PROFILE & PREFERENCES]` vào System Prompt của Agent, giúp Agent ghi nhớ mục tiêu nghề nghiệp, kỹ năng cốt lõi và các công việc đã quan tâm mà không cần phụ thuộc vào thread chat cũ.
- **Luồng hoạt động chuẩn:**
  1. Người dùng gửi tin nhắn trong một thread đã có sẵn lịch sử.
  2. Hệ thống tải snapshot từ `SqliteSaver`, trích xuất Long-term Memory (nếu có `user_id`) và Short-term Summary.
  3. Áp dụng Sliding Window lấy $K$ tin nhắn gần nhất, ghép cùng khối `[USER PREFERENCES]` và `[CONVERSATION SUMMARY]` nạp vào LLM.
  4. Agent xử lý truy vấn dựa trên ngữ cảnh tinh gọn, phản hồi nhanh và chính xác với chi phí token tối ưu.

---

### AG-11b — System Greeting & Capability Discovery

- **Mục tiêu:** Chào hỏi và hướng dẫn người dùng khám phá các tính năng của Agent khi bắt đầu phiên làm việc.
- **Tiền điều kiện:** Người dùng mở đoạn chat và chào hỏi (*"Xin chào"*, *"Hi"*, *"Bạn làm được gì?"*).
- **Node xử lý:** `supervisor` $\rightarrow$ `responder`
- **Luồng chính:**
  1. Người dùng chào hỏi hoặc hỏi năng lực trợ lý.
  2. Supervisor nhận diện intent giới thiệu $\rightarrow$ chuyển thẳng sang `responder`.
  3. Responder đưa ra câu chào thân thiện và liệt kê các tính năng chính:
     - Tìm kiếm việc làm theo chức danh, địa điểm, kỹ năng hoặc tìm theo hồ sơ.
     - Lọc tiếp kết quả hoặc xem chi tiết từng công việc.
     - Quản lý hồ sơ ứng viên cá nhân và danh sách việc làm đã lưu.

---

## 7. Đặc Tả Chi Tiết Use Cases Giai Đoạn V2 (Analysis & Advisory)

Toàn bộ nhóm Use Case này mở rộng năng lực phân tích chuyên sâu, so khớp tự động và tư vấn nghề nghiệp cá nhân hóa.

| Tính năng V2 | Đầu vào chính | Đầu ra mong đợi | Phân loại kỹ thuật |
| :--- | :--- | :--- | :--- |
| **AG-12 — Candidate–Job Match** | Profile + Job ID / Ref | Điểm phù hợp (Match Score %), thế mạnh, kỹ năng còn thiếu, lời khuyên | Composite Tool + Analysis Agent |
| **AG-13 — Skill Gap Analysis** | Profile + Job ID / Ref | Phân loại lỗ hổng (Critical / Important / Nice-to-have), lộ trình bổ sung | Composite Tool + Analysis Agent |
| **AG-14 — Compare Multiple Jobs** | Profile + 2-5 Job IDs / Refs | Bảng ma trận so sánh đa chiều, xếp hạng phù hợp, chiến lược nộp đơn | Composite Tool + Analysis Agent |
| **AG-15 — Review & Critique Profile** | Candidate Profile | Đánh giá điểm mạnh/yếu của hồ sơ, gợi ý chuẩn hóa theo công thức STAR | Reasoning / Advisory |
| **AG-16 — Career & Role Advisory** | Profile / Câu hỏi nghề nghiệp | Lộ trình thăng tiến, tư vấn chuyển dịch công nghệ và chuẩn bị thị trường | Reasoning / Advisory |
| **AG-17 — Generate CV Draft** | Profile / Ngôn ngữ tự nhiên + Target Job | Bản thảo CV hoàn chỉnh chuẩn ATS (Markdown) tối ưu hóa từ khóa JD | Generative / Advisory Tool |
| **AG-18 — Quick Slash Commands** | Command (`/match`, `/compare`...) | Phản hồi nhanh theo cú pháp chuẩn hóa | Shortcut Parsing / Router |

---

### AG-12 — Candidate–Job Match

- **Mục tiêu:** Đánh giá mức độ phù hợp toàn diện giữa hồ sơ ứng viên (Candidate Profile) và bài tuyển dụng cụ thể (Job Description), tính toán **Match Score (0 - 100%)**, phân tách điểm mạnh và kỹ năng còn thiếu.
- **Tiền điều kiện:** Người dùng đã đăng nhập (`user_id`) và chỉ định một công việc (qua Job ID hoặc tham chiếu tương đối như *"job 1"*, *"job đầu tiên"*, *"job ở SmartTech"*).
- **Node xử lý:** `analysis` (`analysis_agent`)
- **Tools sử dụng:**
  - `analyze_candidate_job_match(user_id, job_id)`
  - `get_job_by_id(job_id)`
  - `get_user_profile_by_id(user_id)`
- **Thuật toán tính điểm (Weighted Scoring Formula theo Phân cấp Open Taxonomy):**
  - **Kỹ năng bắt buộc (Required Skills):** Trọng số 55%. Áp dụng cơ chế **Hierarchical Matching qua Taxonomy Category Hierarchy**: Nếu khớp exact canonical match đạt 100% trọng số kỹ năng đó; nếu khớp qua nhóm kỹ năng cha `category_id` trong Open Taxonomy (vd: ứng viên có `PostgreSQL`, JD yêu cầu `Database Management Systems` hoặc `SQL Database`) tính 95% trọng số; nếu chỉ tương đồng semantic đạt 70%. Đồng thời ưu tiên hiển thị cờ `is_hot_tech` cho các kỹ năng thị trường đang săn đón.
  - **Kỹ năng ưu tiên (Preferred Skills):** Trọng số 20%.
  - **Độ tương đồng vị trí mục tiêu (Target Roles & Title):** Trọng số 15%.
  - **Hồ sơ sẵn sàng (Kinh nghiệm, Dự án, Học vấn):** Trọng số 10%.
- **Phân cấp độ phù hợp (Fit Level):**
  - `>= 80%`: RẤT PHÙ HỢP (EXCELLENT MATCH)
  - `60% - 79%`: PHÙ HỢP (GOOD MATCH)
  - `40% - 59%`: CẦN BỔ SUNG KỸ NĂNG (MODERATE)
  - `< 40%`: ÍT PHÙ HỢP (LOW MATCH)
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Đánh giá mức độ phù hợp của tôi với job 1"*, *"Job Python này có hợp với hồ sơ của tôi không?"*.
  2. Supervisor nhận diện intent so khớp $\rightarrow$ chuyển sang node `analysis`.
  3. `analysis_agent` phân giải thứ tự job từ `search_ctx["result_job_ids"]` để lấy `job_id`.
  4. Agent gọi tool `analyze_candidate_job_match(user_id, job_id)`.
  5. Trả về kết quả: Điểm số, mức độ phù hợp, danh sách kỹ năng khớp, kỹ năng thiếu, thế mạnh nổi bật và lời khuyên chuẩn bị hồ sơ.
- **Luồng ngoại lệ:** Nếu không tìm thấy công việc tương ứng với tham chiếu, agent thông báo và đề xuất người dùng thực hiện tìm kiếm hoặc cung cấp ID công việc.

---

### AG-13 — Deep-dive Skill Gap Analysis

- **Mục tiêu:** Phân tích chuyên sâu về các lỗ hổng kỹ năng (Skill Gaps) giữa ứng viên và yêu cầu tuyển dụng, phân cấp mức độ nghiêm trọng và cung cấp kế hoạch hành động cụ thể.
- **Tiền điều kiện:** Người dùng đã có hồ sơ cá nhân và chỉ định một công việc cần phân tích.
- **Node xử lý:** `analysis` (`analysis_agent`)
- **Tools sử dụng:** `analyze_job_skill_gap(user_id, job_id)`
- **Phân loại lỗ hổng kỹ năng:**
  - **Critical Gaps (Bắt buộc):** Kỹ năng bắt buộc trong JD mà ứng viên chưa có $\rightarrow$ Rào cản trực tiếp khi lọc CV.
  - **Important Gaps (Quan trọng):** Các công nghệ, công cụ triển khai hoặc phương pháp luận được nhấn mạnh trong phần mô tả chi tiết của JD.
  - **Nice-to-have Gaps (Điểm cộng):** Kỹ năng ưu tiên giúp gia tăng lợi thế cạnh tranh.
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Phân tích skill gap cho job 2"*, *"Tôi còn thiếu kỹ năng gì để ứng tuyển vị trí này?"*.
  2. Supervisor điều hướng sang `analysis`.
  3. Agent gọi tool `analyze_job_skill_gap(user_id, job_id)`.
  4. Hệ thống phân tích từng kỹ năng, chỉ rõ lý do nhà tuyển dụng cần và đưa ra khuyến nghị thực hành.
  5. Đưa ra **Thời gian ước tính cần chuẩn bị (Readiness Timeline)** và **Kế hoạch hành động 4 bước (Action Plan)**.

---

### AG-14 — Compare Multiple Jobs

- **Mục tiêu:** Đặt lên bàn cân đối chiếu trực quan từ **2 đến 5 công việc** cùng lúc dưới góc độ tương quan năng lực cá nhân của ứng viên.
- **Tiền điều kiện:** Người dùng yêu cầu so sánh ít nhất 2 công việc (qua ID hoặc các vị trí tương đối như *"so sánh job 1 và job 2"*, *"so sánh công việc tại SmartTech và MoMo"*).
- **Node xử lý:** `analysis` (`analysis_agent`)
- **Tools sử dụng:** `compare_jobs_for_candidate(user_id, job_ids)`
- **Các chiều so sánh (Comparison Dimensions):**
  - Thông tin cơ bản: Chức danh, Công ty, Địa điểm, Hình thức làm việc, Remote/On-site.
  - Điểm tương thích năng lực (Match Score %) và Cấp bậc phù hợp.
  - Thế mạnh cạnh tranh lớn nhất ở từng công việc.
  - Thách thức kỹ năng chính ở từng công việc.
  - Đề xuất lựa chọn tối ưu (**Best Choice**) và Thứ tự ưu tiên nộp hồ sơ (**Recommended Ranking**).
- **Luồng chính:**
  1. Người dùng yêu cầu: *"So sánh job 1 và job 2"*, *"Giữa 2 công việc này tôi nên chọn công việc nào?"*.
  2. Supervisor nhận diện intent so sánh $\rightarrow$ chuyển sang node `analysis`.
  3. Agent trích xuất danh sách `job_ids` tương ứng từ ngữ cảnh hội thoại.
  4. Agent gọi tool `compare_jobs_for_candidate(user_id, job_ids)`.
  5. Trả về bảng đối chiếu đa chiều, chỉ ra công việc có xác suất trúng tuyển cao nhất và chiến lược nộp đơn.

---

### AG-15 — Review & Critique Profile / CV

- **Mục tiêu:** Đóng vai trò chuyên gia tuyển dụng (HR / Tech Lead) nhận xét, chấm điểm và gợi ý cải tiến hồ sơ ứng viên.
- **Node xử lý:** `analysis` (`analysis_agent`)
- **Nội dung đánh giá:**
  - Cấu trúc tổng thể hồ sơ: Tóm tắt mục tiêu, độ rõ ràng của từng phần.
  - Đánh giá cách viết mô tả kinh nghiệm và dự án: Có sử dụng động từ hành động mạnh không? Có số liệu đo lường thành quả (STAR / XYZ framework) không?
  - Tối ưu hóa từ khóa chuyên môn (ATS Optimization) để vượt qua vòng quét CV tự động.

---

### AG-16 — Career & Role Advisory

- **Mục tiêu:** Tư vấn định hướng nghề nghiệp, lộ trình nâng cấp kỹ năng và chuyển dịch vị trí trong ngành công nghệ thông tin.
- **Node xử lý:** `analysis` (`analysis_agent`)
- **Nội dung tư vấn:**
  - Lộ trình phát triển từ Fresher/Junior lên Middle/Senior theo từng nhánh chuyên môn.
  - Xu hướng tuyển dụng thị trường đối với các nhóm công nghệ (ví dụ: AI Engineer, DevOps, Backend Microservices).
  - Khuyến nghị chứng chỉ uy tín và dự án thực chiến nên đưa vào portfolio.

---

### AG-17 — Generate CV Draft (Profile & Natural Language)

- **Mục tiêu:** Tự động tổng hợp và sinh ra bản thảo nội dung CV chuẩn ATS (định dạng Markdown hoàn chỉnh). Hệ thống hỗ trợ sinh CV linh hoạt:
  1. **Từ Candidate Profile:** Sử dụng dữ liệu có cấu trúc sẵn có trong hồ sơ ứng viên.
  2. **Từ Ngôn ngữ Tự nhiên:** Tiếp nhận đoạn văn bản mô tả tự do của người dùng về kinh nghiệm, kỹ năng, định hướng và thành tựu (qua chat hoặc prompt).
  3. **Kết hợp Hybrid:** Kết hợp dữ liệu hồ sơ cá nhân và bổ sung/ghi đè thông tin theo mô tả bằng ngôn ngữ tự nhiên.
  4. **Tùy biến theo Job mục tiêu:** Nếu cung cấp mã công việc (`target_job_id` hoặc *"cho job 1"*), hệ thống tự động đối chiếu JD để làm nổi bật các từ khóa kỹ năng cốt lõi và kinh nghiệm liên quan nhất nhằm vượt qua vòng quét ATS.
- **Node xử lý:** `analysis` (`analysis_agent`)
- **Tools sử dụng:** `generate_cv_draft_tool(user_id, target_job_id, natural_language_input, language)`
- **REST API Endpoint:** `POST /api/v1/analysis/generate-cv`
- **Nội dung bản thảo sinh ra:**
  - **Header & Liên hệ:** Họ tên, Chức danh mục tiêu, Email, Địa điểm, Liên kết portfolio/GitHub/LinkedIn.
  - **Tóm tắt chuyên môn (Professional Summary):** Đoạn mở đầu súc tích, nêu bật số năm kinh nghiệm, định hướng và giá trị cốt lõi.
  - **Kỹ năng chuyên môn (Technical Skills):** Phân nhóm kỹ năng cốt lõi, công cụ/DevOps, kỹ năng bổ trợ (ưu tiên từ khóa khớp JD).
  - **Kinh nghiệm làm việc (Professional Experience):** Viết theo mô hình STAR (Situation, Task, Action, Result) kèm số liệu định lượng (metrics).
  - **Dự án nổi bật (Key Projects):** Tên dự án, công nghệ, giải pháp kiến trúc và kết quả đạt được.
  - **Học vấn & Chứng chỉ (Education & Certifications):** Trường học, chuyên ngành, GPA, chứng chỉ chuyên môn.
  - **Ngoại ngữ (Languages)**.
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Tạo CV từ hồ sơ của tôi cho job 1"*, *"Viết cho tôi một bản CV chuyên về Backend Golang, 3 năm kinh nghiệm làm thanh toán..."* hoặc dùng lệnh `/cv`.
  2. Supervisor nhận diện intent sinh CV $\rightarrow$ chuyển sang node `analysis`.
  3. `analysis_agent` gọi `generate_cv_draft_tool` truyền thông tin profile, mô tả tự nhiên và target job.
  4. Trả về bản thảo Markdown đầy đủ, danh sách các điểm đã tối ưu hóa (*Highlights*) và dữ liệu cấu trúc.

---

### AG-18 — Quick Slash Commands

- **Mục tiêu:** Cho phép người dùng sử dụng các phím tắt lệnh nhanh trong khung hội thoại để thực thi tức thì các tác vụ cốt lõi mà không cần diễn đạt câu dài:
  - `/search <từ khóa / tiêu chí>`: Tìm kiếm việc làm nhanh (vd: `/search Python Hanoi`, `/search remote React`).
  - `/match <#số hoặc ID>`: Đánh giá độ phù hợp với công việc (vd: `/match 1`, `/match #1`).
  - `/gap <#số hoặc ID>`: Phân tích chi tiết lỗ hổng kỹ năng (vd: `/gap 1`).
  - `/compare <#1, #2>`: So sánh đa chiều các công việc (vd: `/compare 1, 2`).
  - `/cv [thông tin / #số]`: Sinh bản thảo CV chuẩn ATS từ hồ sơ hoặc ngôn ngữ tự nhiên (vd: `/cv`, `/cv 1`, `/cv 2 năm kinh nghiệm backend`).
  - `/cover [#số]`: Sinh thư ứng tuyển (Cover Letter / Cold Outreach) cho công việc mục tiêu.
  - `/interview [#số]`: Khởi động phiên luyện phỏng vấn thử nghiệm (Mock Interview) cho công việc mục tiêu.
  - `/status <#số> <trạng thái>`: Cập nhật nhanh trạng thái ứng tuyển (`applied`, `interviewing`, `offered`, `rejected`).
  - `/profile` hoặc `/me`: Xem hồ sơ ứng viên cá nhân hiện tại.
  - `/saved`: Xem danh sách việc làm đã lưu và trạng thái ứng tuyển.
  - `/memory`: Xem toàn bộ Hồ sơ & Bộ nhớ dài hạn mà Agent đang ghi nhớ.
  - `/clear` hoặc `/reset`: Đặt lại ngữ cảnh hội thoại ngắn hạn và bộ lọc tìm kiếm (giữ nguyên bộ nhớ dài hạn).
  - `/clear all` hoặc `/reset all`: Xóa sạch cả bộ nhớ ngắn hạn và bộ nhớ dài hạn.
  - `/help`: Xem danh mục hướng dẫn các lệnh tắt.
- **Cơ chế kỹ thuật:**
  - **Fast Deterministic Routing tại Tier-0 / Supervisor:** Kiểm tra tiền tố `/` ngay khi người dùng gửi tin nhắn.
  - Với các lệnh thông tin (`/help`, `/clear`, `/clear all`, `/memory`, `/profile`, `/saved`): Trả về phản hồi tức thì với độ trễ < 15ms mà không tiêu tốn token gọi LLM Supervisor.
  - Với các lệnh điều hướng (`/search`, `/match`, `/gap`, `/compare`, `/cv`, `/cover`, `/interview`, `/status`): Tự động trích xuất tham số và định tuyến chuẩn xác 100% đến đúng node/service chuyên trách.

---

### AG-19 — Track & Update Job Application Status (Kanban Pipeline)

- **Mục tiêu:** Mở rộng danh sách việc làm đã lưu (`saved_jobs`) thành bảng quản lý tiến trình ứng tuyển (Application Kanban Pipeline), giúp ứng viên theo dõi sát sao từng cơ hội nghề nghiệp.
- **Node xử lý:** `write_db_agent`
- **Các trạng thái chuẩn (`application_status`):**
  1. `SAVED`: Đã lưu vào danh sách quan tâm (Mặc định khi lưu job).
  2. `APPLIED`: Đã nộp CV ứng tuyển (kèm mốc thời gian `applied_at`).
  3. `INTERVIEWING`: Đang trong quá trình làm bài test hoặc phỏng vấn.
  4. `OFFERED`: Đã nhận được đề nghị录 dụng (Offer).
  5. `REJECTED`: Chưa phù hợp / Đã từ chối.
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Đánh dấu job 1 là đã nộp đơn hôm nay"*, *"Chuyển job tại MoMo sang trạng thái đang phỏng vấn kèm ghi chú phỏng vấn kỹ thuật thứ 6"* hoặc dùng lệnh `/status 1 applied`.
  2. Agent ánh xạ vị trí job sang `job_id`, tạo `PendingAction` (hoặc thực thi nhanh nếu qua lệnh `/status`) để cập nhật `status` và `notes` trong `saved_jobs`.
  3. Hiển thị xác nhận cập nhật tiến trình ứng tuyển.

---

### AG-20 — Interactive AI Mock Interview & Answer Evaluation

- **Mục tiêu:** Giải quyết bài toán ứng viên thiếu kỹ năng trả lời phỏng vấn thực tế (nêu tại PRD Section 2). Agent đóng vai trò Tech Lead / Hiring Manager tổ chức buổi phỏng vấn thử cá nhân hóa sát với JD và hồ sơ ứng viên.
- **Node xử lý:** `analysis` (`analysis_agent`)
- **Đầu vào:** `CandidateProfile` + `Job` mục tiêu + kết quả `SkillGapAnalysis`.
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Luyện phỏng vấn cho job 1"*, *"Phỏng vấn thử vị trí Backend Python"* hoặc gõ `/interview 1`.
  2. Agent phân tích JD và các lỗ hổng kỹ năng của ứng viên, sinh bộ câu hỏi phỏng vấn trọng tâm gồm:
     - **Phần 1 — Đào sâu dự án thực tế (Deep-dive CV Projects):** Hỏi về kiến trúc, cách xử lý bottleneck trong dự án ứng viên đã ghi.
     - **Phần 2 — Kiểm tra kỹ năng yêu cầu của JD (Technical Core & Gap Check):** Tập trung vào các kỹ năng `Required` và `Important Gap`.
     - **Phần 3 — Tình huống hành vi (Behavioral STAR Question).**
  3. Khi người dùng trả lời từng câu, Agent chấm điểm (thang 10), chỉ ra điểm mạnh, điểm còn thiếu sót và gợi ý câu trả lời mẫu chuẩn STAR.

---

### AG-21 — Generate Tailored Cover Letter & Cold Outreach Message

- **Mục tiêu:** Tự động soạn thảo thư ứng tuyển (Cover Letter) hoặc email/tin nhắn LinkedIn ngắn gọn gửi nhà tuyển dụng, làm nổi bật sự giao thoa giữa thế mạnh ứng viên và nhu cầu của doanh nghiệp.
- **Node xử lý:** `analysis` (`analysis_agent`)
- **Luồng chính:**
  1. Người dùng yêu cầu: *"Viết cover letter cho job 2"*, *"Soạn email ứng tuyển vị trí AI Engineer tại VNG bằng tiếng Anh"* hoặc `/cover 2`.
  2. Agent trích xuất các điểm mạnh khớp nhất từ `MatchAnalysis` và thông tin công ty/vị trí từ `Job`.
  3. Sinh bản thảo Cover Letter chuyên nghiệp (hoặc tin nhắn LinkedIn súc tích 150 từ), cá nhân hóa theo ngôn ngữ yêu cầu (`vi` / `en`).

---

### AG-22 — Proactive Job Match Alert & Notification Digest

- **Mục tiêu:** Kết nối tự động luồng dữ liệu việc làm mới (`jobs`) với Hồ sơ & Sở thích dài hạn của người dùng để gửi thông báo chủ động (`JOB_ALERT`, `MATCH_READY`) qua bảng `notifications`.
- **Cơ chế kỹ thuật:**
  1. Khi có công việc mới được thêm vào hệ thống hoặc khi hoàn tất phân tích CV (`CV_PARSED`), dịch vụ nền đối sánh nhanh với `CandidateProfile` và `UserPreferences`.
  2. Nếu công việc đạt `Match Score >= 75%` và thỏa mãn điều kiện địa điểm / hình thức làm việc, hệ thống tự động tạo bản ghi `Notification` gắn với `user_id` kèm đường dẫn `link="/jobs/{job_id}"`.
  3. Hiển thị tức thì trên biểu tượng chuông thông báo (Notification Bell Badge) ở giao diện Header.

---

### AG-23 — Market Salary Benchmark & Negotiation Advisor

- **Mục tiêu:** Cung cấp dữ liệu tham chiếu mức lương thị trường theo vị trí, cấp bậc (`Intern` $\rightarrow$ `Senior`) và địa điểm từ cơ sở dữ liệu việc làm, đồng thời tư vấn chiến lược đàm phán lương dựa trên điểm tương thích (`Match Score`).
- **Node xử lý:** `analysis` (`analysis_agent`)
- **Luồng chính:**
  1. Người dùng hỏi: *"Mức lương Backend Python Junior ở Hà Nội hiện khoảng bao nhiêu?"*, *"Với hồ sơ của tôi thì nên deal lương bao nhiêu cho job 1?"*.
  2. Agent tổng hợp thống kê `salary_min`, `salary_max` theo từng `salary_currency` (`VND` / `USD`), trung vị (median) của các công việc tương đương trong DB và kết hợp `Match Score` của ứng viên để đưa ra khoảng lương đề xuất kèm luận điểm đàm phán. *(Nền tảng dữ liệu 3 cột lương và bộ lọc tìm kiếm theo lương đã sẵn sàng trong DB/API/UI; phần thống kê phân vị và kịch bản đàm phán thuộc lộ trình V2 `IMP-31`.)*

---

## 8. Kiến Trúc Tối Ưu Hóa Hiệu Năng, Độ Trễ & Đa Nhà Cung Cấp LLM

### 8.1 Tích Hợp Đa Nhà Cung Cấp LLM (Multi-Provider LLM Factory)

Hệ thống hỗ trợ chuyển đổi linh hoạt giữa 4 nhà cung cấp LLM hàng đầu thông qua cấu hình môi trường (`.env`) tại `backend/app/integrations/llm/llm.py` mà không cần sửa đổi logic của bất kỳ Agent Node nào:

| `LLM_PROVIDER` | SDK / Class sử dụng | Model mặc định khuyên dùng | Đặc tính tối ưu |
| :--- | :--- | :--- | :--- |
| **`gemini`** | `ChatGoogleGenerativeAI` | `gemini-2.5-flash` | Tốc độ phản hồi cực nhanh (~0.5s/call), chi phí thấp, hỗ trợ tiếng Việt và Structured Output xuất sắc. |
| **`openai`** | `ChatOpenAI` | `gpt-4o-mini` | Độ ổn định cao, chuẩn mực về Function Calling và JSON Schema. |
| **`openrouter`** | `ChatOpenAI` (Custom Base URL) | `google/gemini-2.5-flash` / `meta-llama/llama-3.3-70b-instruct` | Cổng hợp nhất hàng trăm mô hình, dễ dàng fallback khi một nhà cung cấp hết quota. |
| **`anthropic`** | `ChatAnthropic` | `claude-3-5-haiku-20241022` | Khả năng lập luận sắc bén, văn phong tư vấn nghề nghiệp và viết CV rất tự nhiên. |
| **`mock`** | Deterministic Engine | `None` (Zero API Call) | Phục vụ kiểm thử tự động (`pytest` CI/CD) và chạy thử nghiệm ngoại tuyến không tốn phí API. |

### 8.2 Tổng Hợp 6 Kỹ Thuật Tối Ưu Hóa Độ Trễ & Chi Phí Token

1. **Loại bỏ vòng lặp Supervisor sau khi Worker hoàn tất (Single-Hop Worker Exit):**
   - Giảm số lần gọi LLM cho một câu truy vấn tìm việc từ **4 lần xuống 2 lần** (tiết kiệm ~1.000 tokens và ~1.0s latency).
2. **Chiếu chọn lọc dữ liệu công cụ (Compact Tool Payload Projection):**
   - Giới hạn kết quả tìm kiếm trả về trong `ToolMessage` ở mức `page_size=5` và cắt gọn mô tả còn 180 ký tự $\rightarrow$ giảm **75% – 85% lượng token** nạp vào LLM ở bước tổng hợp.
3. **Định tuyến tiền xử lý 0ms (Tier-0 Deterministic Pre-Router):**
   - Các lệnh `/slash` (`/help`, `/clear`, `/memory`, `/profile`, `/saved`, `/search`, `/match`, `/gap`, `/compare`, `/cv`) bỏ qua bước phân loại của LLM Supervisor, giảm độ trễ điều hướng về **0ms**.
4. **Cơ chế Passthrough tại Responder & Structured UI Cards:**
   - Khi chỉ có 1 worker phản hồi (`PASSTHROUGH`), `responder` trả thẳng kết quả mà không gọi lại LLM định dạng. Các kết quả phân tích (`fit_analysis`, `skill_gap_analysis`, `job_comparison`, `cv_draft`) được truyền trực tiếp dưới dạng JSON cấu trúc để Frontend dựng thành giao diện tương tác.
5. **Thực thi Phi trạng thái cho Truy vấn Lẻ (`stateless_graph`):**
   - Khi không truyền `thread_id`, hệ thống chạy `stateless_graph` không gắn checkpointer, loại bỏ 100% thao tác ghi đĩa SQLite thừa.
6. **Bộ nhớ đệm Long-Term Memory theo Lượt & TTL (LTM Turn Caching):**
   - Khối `[HỒ SƠ & BỘ NHỚ DÀI HẠN]` chỉ truy vấn DB 1 lần duy nhất và tái sử dụng xuyên suốt các node trong cùng lượt xử lý.




