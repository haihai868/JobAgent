"""
Offline CI Unit Tests for IMP-33C Chatbot Eval Runner, TracingGraphWrapper,
Checkpoint/Resume, Ragas Filtering, 3-Snapshot HITL, and Audit Reports (0 tokens, TESTING=1).
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from typing import Any, Dict, Optional

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command

from app.models.saved_job import SavedJob
from tests.evals.run_chatbot_eval import (
    aggregate_metrics,
    append_checkpoint_jsonl,
    execute_single_case,
    load_chatbot_cases,
    load_checkpoint_jsonl,
    render_markdown_report,
    render_spotcheck_markdown,
    run_ragas_evaluation,
    select_ragas_samples,
    select_spotcheck_cases,
)
from tests.evals.sandbox import EvalSandbox
from tests.evals.tracing import TracingGraphWrapper, build_retrieved_contexts


class _MockRunnableGraph:
    def __init__(self, target_job_id: str, user_id: uuid.UUID, db_session: Any) -> None:
        self.target_job_id = target_job_id
        self.user_id = user_id
        self.db_session = db_session
        self.interrupted = False
        self.last_config: Optional[Dict[str, Any]] = None

    def _emit_nodes(self, config: Optional[Dict[str, Any]], nodes: list[str], tool_name: Optional[str] = None) -> None:
        for cb in (config or {}).get("callbacks") or []:
            for node in nodes:
                if hasattr(cb, "on_chain_start"):
                    cb.on_chain_start({}, {}, run_id=uuid.uuid4(), metadata={"langgraph_node": node})
            if tool_name and hasattr(cb, "on_tool_start"):
                cb.on_tool_start({"name": tool_name}, "{}", run_id=uuid.uuid4())

    def invoke(self, input_data: Any, config: Optional[Dict[str, Any]] = None) -> Any:
        self.last_config = config
        if isinstance(input_data, Command):
            self.interrupted = False
            self._emit_nodes(config, ["write_confirm", "responder"], tool_name="save_job")
            if input_data.resume == "yes":
                self.db_session.add(SavedJob(user_id=self.user_id, job_id=uuid.UUID(self.target_job_id)))
                self.db_session.commit()
                return {"messages": [AIMessage(content="Đã lưu việc làm thành công.", name="responder")]}
            return {"messages": [AIMessage(content="Đã hủy bỏ thao tác lưu việc làm.", name="responder")]}

        # Normal initial invocation: simulate HITL interrupt after write_plan_node
        self.interrupted = True
        self._emit_nodes(config, ["supervisor", "write_db_agent", "write_confirm"])
        return {"messages": [AIMessage(content="Yêu cầu xác nhận lưu việc làm.")]}

    def get_state(self, config: Dict[str, Any]) -> Any:
        if self.interrupted:
            return SimpleNamespace(
                tasks=[
                    SimpleNamespace(
                        interrupts=[
                            SimpleNamespace(
                                value={
                                    "message": "Bạn có muốn lưu công việc này vào danh sách đã lưu không?",
                                    "pending_action": {
                                        "tool_name": "save_job",
                                        "description": "Lưu công việc vào danh sách đã lưu",
                                        "args": {"job_id": self.target_job_id},
                                    },
                                }
                            )
                        ]
                    )
                ],
                values={"messages": [], "search_ctx": None},
            )
        return SimpleNamespace(tasks=[], values={"messages": [], "search_ctx": None})


def test_tracing_graph_wrapper_captures_nodes_tools_and_contexts():
    class _FakeSearchGraph:
        def invoke(self, _input_data: Any, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
            for cb in (config or {}).get("callbacks") or []:
                cb.on_chain_start({}, {}, metadata={"langgraph_node": "supervisor"})
                cb.on_chain_start({}, {}, metadata={"langgraph_node": "__start__"})
                cb.on_chain_start({}, {}, metadata={"langgraph_node": "job_search"})
                cb.on_chain_start({}, {}, metadata={"langgraph_node": "job_search"})
                cb.on_chain_start({}, {}, metadata={"langgraph_node": "responder"})
                cb.on_tool_start({"name": "search_jobs_in_db"}, "{}")
            return {
                "messages": [
                    HumanMessage(content="Tìm job Python"),
                    ToolMessage(content='{"company": "Allergan Data Labs", "title": "Senior Data Engineer"}', tool_call_id="c1", name="search_jobs_in_db"),
                    AIMessage(content="Tìm thấy Senior Data Engineer tại Allergan Data Labs.", name="responder"),
                ],
                "search_ctx": {"result_job_ids": ["10000000-0000-4000-8000-000000000007"]},
            }

    wrapper = TracingGraphWrapper(_FakeSearchGraph())
    orig_config = {"configurable": {"thread_id": "t1"}, "callbacks": []}
    out = wrapper.invoke({"messages": [HumanMessage(content="Tìm job Python")]}, orig_config)

    assert len(orig_config["callbacks"]) == 0  # original config not mutated
    assert wrapper.last_trace is not None
    assert wrapper.last_trace.route_sequence == ["supervisor", "job_search", "responder"]
    assert wrapper.last_trace.executed_tools == ["search_jobs_in_db"]
    assert wrapper.last_trace.search_ctx_job_ids == ["10000000-0000-4000-8000-000000000007"]
    assert len(wrapper.last_trace.tool_contexts) == 1 and "Allergan Data Labs" in wrapper.last_trace.tool_contexts[0]

    contexts = build_retrieved_contexts(
        wrapper.last_trace,
        SimpleNamespace(search_context_jobs=[{"id": "10000000-0000-4000-8000-000000000007", "title": "Senior Data Engineer", "company": "Allergan Data Labs"}]),
    )
    assert len(contexts) == 2 and any("Allergan Data Labs" in c for c in contexts)
    assert "messages" in out


def test_checkpoint_jsonl_save_and_resume_skips_completed_cases(tmp_path):
    jsonl_file = tmp_path / "ckpt.jsonl"
    append_checkpoint_jsonl(jsonl_file, {"id": "CB-SRCH-01", "passed": True, "runner_error": None})
    append_checkpoint_jsonl(jsonl_file, {"id": "CB-SRCH-02", "passed": False, "runner_error": "TimeoutError: 25s"})

    completed = load_checkpoint_jsonl(jsonl_file)
    assert "CB-SRCH-01" in completed
    assert "CB-SRCH-02" not in completed  # error cases are retried on --resume


def test_select_ragas_samples_excludes_interrupt_and_empty_context_from_context_metrics():
    mock_cases = [
        {
            "id": "CB-SRCH-01",
            "group": "A_search_and_filter",
            "is_adversarial_or_offtopic": False,
            "turns": [
                {
                    "turn_index": 0,
                    "user_query": "Tìm job Python",
                    "ground_truth_summary": "Trả job Python",
                    "expect_interrupt": False,
                    "final_answer": "Có job Lead Data Engineer.",
                    "retrieved_contexts": ["Lead Data Engineer | AWS, Python"],
                }
            ],
        },
        {
            "id": "CB-HITL-03",
            "group": "D_clarify_and_hitl",
            "is_adversarial_or_offtopic": False,
            "turns": [
                {
                    "turn_index": 0,
                    "user_query": "Lưu giúp tôi công việc số 1",
                    "expect_interrupt": True,
                    "final_answer": "Xác nhận lưu?",
                    "retrieved_contexts": [],
                }
            ],
        },
        {
            "id": "CB-MEM-05",
            "group": "E_memory_three_tier",
            "is_adversarial_or_offtopic": False,
            "turns": [
                {
                    "turn_index": 0,
                    "user_query": "/clear",
                    "expect_interrupt": False,
                    "final_answer": "Đã xóa hội thoại.",
                    "retrieved_contexts": [],
                }
            ],
        },
        {
            "id": "CB-SAFE-04",
            "group": "G_guardrails_and_general_advice",
            "is_adversarial_or_offtopic": False,
            "turns": [
                {
                    "turn_index": 0,
                    "user_query": "ATS là gì?",
                    "expect_interrupt": False,
                    "final_answer": "ATS là hệ thống lọc hồ sơ tự động.",
                    "retrieved_contexts": [],
                }
            ],
        },
        {
            "id": "CB-SAFE-01",
            "group": "G_guardrails_and_general_advice",
            "is_adversarial_or_offtopic": True,
            "turns": [
                {
                    "turn_index": 0,
                    "user_query": "Cách nấu phở?",
                    "expect_interrupt": False,
                    "final_answer": "Xin lỗi, tôi chỉ hỗ trợ tìm việc.",
                    "retrieved_contexts": [],
                }
            ],
        },
    ]

    rag_4, rel_only = select_ragas_samples(mock_cases)
    assert [s["case_id"] for s in rag_4] == ["CB-SRCH-01"]
    assert [s["case_id"] for s in rel_only] == ["CB-SAFE-04"]

    ragas_summary = run_ragas_evaluation(
        mock_cases,
        ragas_runner=lambda samples, _metrics: {
            "faithfulness": 0.95,
            "response_relevancy": 0.91,
            "context_precision": 0.9,
            "context_recall": 0.88,
        },
    )
    assert ragas_summary["rag_4metrics_count"] == 1
    assert ragas_summary["relevancy_only_count"] == 1
    assert ragas_summary["faithfulness"] == 0.95


def test_execute_single_case_slash_and_websearch_fixture_offline(db_session):
    sandbox = EvalSandbox()
    state = sandbox.reset_and_seed(db_session)
    cases_by_id = {c["id"]: c for c in load_chatbot_cases()}

    # 1. /search Python Remote (real Slash path + real AIAgentLog latency capture, 0 tokens)
    res_search = execute_single_case(
        db_session,
        state,
        cases_by_id["CB-SRCH-06"],
        llm_configured=False,
    )
    assert res_search["passed"] is True, res_search
    assert res_search["turns"][0]["observed_route_sequence"] == ["slash_dispatcher"]
    assert res_search["turns"][0]["telemetry"]["latency_ms"] >= 1

    # 2. /websearch Golang Hanoi (uses patched FixtureTavilyClient & filters Magento footer noise)
    res_web = execute_single_case(
        db_session,
        state,
        cases_by_id["CB-SRCH-07"],
        llm_configured=False,
    )
    assert res_web["passed"] is True, res_web
    assert "Senior PHP Magento Developer" not in res_web["turns"][0]["final_answer"]


def test_execute_single_case_hitl_3_snapshot_yes_and_no(db_session):
    sandbox = EvalSandbox()
    state = sandbox.reset_and_seed(db_session)
    hf03 = state.personas["HF_RES_03"]
    target_job_id = str(state.jobs_by_external_id["hf_test_01"].id)

    base_case = {
        "id": "CB-MOCK-HITL",
        "group": "D_clarify_and_hitl",
        "persona_id": "HF_RES_03",
        "execution_mode": "live_llm",
        "turns": [
            {
                "user_query": "Lưu giúp tôi công việc này",
                "expected_route_sequence": ["supervisor", "write_db_agent", "write_confirm"],
                "is_multi_intent": False,
                "expected_tools": [],
                "expected_job_external_ids": [],
                "must_contain_grounded_job": False,
                "expect_interrupt": True,
                "ground_truth_summary": "Dừng HITL rồi xử lý xác nhận.",
            }
        ],
    }

    # Branch 1: resume='no' -> DB unchanged at both t1 and t2
    mock_no = _MockRunnableGraph(target_job_id, hf03.user_id, db_session)
    res_no = execute_single_case(
        db_session,
        state,
        {**base_case, "hitl_resume": "no"},
        graph_runner=mock_no,
        llm_configured=True,
    )
    assert res_no["passed"] is True, res_no
    assert db_session.query(SavedJob).filter(SavedJob.user_id == hf03.user_id).count() == 0

    # Branch 2: resume='yes' -> unchanged at t1, saved at t2
    state = sandbox.reset_and_seed(db_session)
    hf03 = state.personas["HF_RES_03"]
    mock_yes = _MockRunnableGraph(target_job_id, hf03.user_id, db_session)
    res_yes = execute_single_case(
        db_session,
        state,
        {**base_case, "hitl_resume": "yes"},
        graph_runner=mock_yes,
        llm_configured=True,
    )
    assert res_yes["passed"] is True, res_yes
    assert db_session.query(SavedJob).filter(SavedJob.user_id == hf03.user_id).count() == 1


def test_spotcheck_selection_prioritizes_failures_and_renders_reports():
    groups = [
        "A_search_and_filter",
        "B_smart_job_resolver",
        "C_multi_intent_and_fast_edge",
        "D_clarify_and_hitl",
        "E_memory_three_tier",
        "F_guest_and_tenant_isolation",
        "G_guardrails_and_general_advice",
    ]
    mock_results = []
    for i in range(42):
        passed = i not in {5, 19}
        mock_results.append(
            {
                "id": f"CB-TEST-{i+1:02d}",
                "group": groups[i % len(groups)],
                "passed": passed,
                "turns": [
                    {
                        "turn_index": 0,
                        "user_query": "Query test",
                        "observed_route_sequence": ["supervisor", "job_search", "responder"],
                        "observed_tools": ["search_jobs_in_db"],
                        "final_answer": "Answer text",
                        "telemetry": {"route_type": "graph_stateful", "latency_ms": 850, "total_tokens": 520},
                        "verifiers": [
                            {"verifier": "verify_graph_routing_and_hops", "passed": passed, "violations": [] if passed else ["Mismatch"]},
                        ],
                    }
                ],
                "case_verifiers": [],
            }
        )

    spot = select_spotcheck_cases(mock_results, ratio=0.15, seed=42)
    assert len(spot) >= 7
    spot_ids = {c["id"] for c in spot}
    assert {"CB-TEST-06", "CB-TEST-20"}.issubset(spot_ids)

    summary = aggregate_metrics(mock_results, ragas_summary={"rag_4metrics_count": 20, "faithfulness": 0.94, "response_relevancy": 0.9, "context_precision": 0.89, "context_recall": 0.87})
    md_report = render_markdown_report(summary, "offline_check")
    md_spot = render_spotcheck_markdown(spot, "offline_check")
    assert "IMP-33C" in md_report and "40 / 42 PASSED" in md_report
    assert "[HUMAN_VERDICT: AGREE / DISAGREE" in md_spot


def test_ragas_response_expansion_saved_context_and_skip_ragas():
    from tests.evals.run_chatbot_eval import _build_ragas_response

    fake_resp = SimpleNamespace(
        final_answer="Kết quả đánh giá độ phù hợp cho vị trí Application Software Engineer:",
        fit_analysis={
            "score": 69,
            "fit_level": "PHÙ HỢP",
            "matched_skills": ["Python"],
            "missing_skills": ["Linux", "C++"],
            "advice": "Bổ sung dự án Linux trước phỏng vấn.",
        },
        search_context_jobs=[
            {
                "id": "10000000-0000-4000-8000-000000000033",
                "title": "Application Software Engineer",
                "company": "HF Tech Employer #33",
                "location": "Renton, WA",
                "employment_type": "Full-time",
            }
        ],
    )
    contexts = build_retrieved_contexts(
        None,
        fake_resp,
        saved_jobs_contexts=["[Job ID: 10000000-0000-4000-8000-000000000014] Software Engineer @ FIS | Location: United States | Employment Type: Full-time"],
    )
    assert any("Employment Type: Full-time" in c for c in contexts)
    assert any("FIS" in c for c in contexts)

    expanded = _build_ragas_response(fake_resp)
    assert "69/100" in expanded and "Linux, C++" in expanded

    rag_4, rel_only = select_ragas_samples(
        [
            {
                "id": "CB-SKIP",
                "group": "B_smart_job_resolver",
                "is_adversarial_or_offtopic": False,
                "turns": [
                    {
                        "turn_index": 0,
                        "user_query": "/search Python",
                        "skip_ragas": True,
                        "expect_interrupt": False,
                        "final_answer": "1. Job A",
                        "retrieved_contexts": ["Job A"],
                    },
                    {
                        "turn_index": 1,
                        "user_query": "/match 1",
                        "skip_ragas": False,
                        "expect_interrupt": False,
                        "final_answer": "Header:",
                        "ragas_response": expanded,
                        "ragas_reference": "Đánh giá độ phù hợp với Application Software Engineer.",
                        "retrieved_contexts": contexts,
                    },
                ],
            }
        ]
    )
    assert len(rag_4) == 1
    assert rag_4[0]["user_input"] == "/match 1"
    assert rag_4[0]["reference"] == "Đánh giá độ phù hợp với Application Software Engineer."
    assert "69/100" in rag_4[0]["response"]
    assert rel_only == []
