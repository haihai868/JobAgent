"""Offline regression tests for Phase 3 (P2): VN LTM upgrade, 2-Layer Fast-Format Gate & 53-case Eval Audit."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agent.agents.job_search_agent import (
    BoundedJobSearchAgent,
    _can_fast_format_search,
    _format_compact_search_ctx,
    _format_search_results_markdown,
    job_search_node,
)
from agent.agents.supervisor import Route, supervisor
from agent.memory import (
    PersistentLongTermStore,
    build_compact_supervisor_memory_block,
    build_long_term_memory_block,
    extract_and_save_user_preferences,
    get_user_long_term_preferences,
)
from tests.evals.run_chatbot_eval import (
    _verify_answer_content_and_forbidden,
    _verify_ltm_preferences_state,
    _verify_profile_skills_post_hitl,
)

EVAL_DATA_DIR = Path(__file__).resolve().parent / "evals" / "data"


def test_ltm_taxonomy_skill_extraction_and_false_positive_guards(tmp_path):
    """LTM extracts rich TaxonomyService skills beyond the old 17-item list without false positives."""
    store = PersistentLongTermStore(db_path=str(tmp_path / "p2_ltm_skills.sqlite"))
    uid = "p2_user_skills"

    prefs = extract_and_save_user_preferences(
        uid,
        "Mình ưu tiên làm với SQL, Apache Airflow, Terraform, Kafka, k8s, C++ và .NET",
        store=store,
    )
    extracted_lower = {s.lower() for s in prefs.get("preferred_skills", [])}
    for expected in ("sql", "apache airflow", "terraform", "apache kafka", "kubernetes", "c++", ".net"):
        assert expected in extracted_lower, f"Missing '{expected}' in {prefs.get('preferred_skills')}"

    # False-positive guard on common Vietnamese/English words ('có', 'ra', 'đi', 'go', 'cần', 'tìm')
    fp_uid = "p2_user_fp"
    fp_prefs = extract_and_save_user_preferences(
        fp_uid,
        "Tôi muốn đi ăn cơm và go home rồi tìm tài liệu đọc thêm",
        store=store,
    )
    assert fp_prefs.get("preferred_skills", []) == []


def test_ltm_usd_salary_extraction_and_formatting(tmp_path, monkeypatch):
    """LTM extracts $USD / USD salary without confusing with VND and formats both LTM blocks accurately."""
    from agent import memory as mem_mod

    monkeypatch.setattr(mem_mod, "_fetch_domain_profile_and_saved_summary", lambda _uid: {})
    store = PersistentLongTermStore(db_path=str(tmp_path / "p2_ltm_usd.sqlite"))

    uid_usd_1 = "p2_usd_1"
    prefs_1 = extract_and_save_user_preferences(uid_usd_1, "Tôi mong muốn lương tối thiểu $3000", store=store)
    assert prefs_1["min_salary"] == 3000
    assert prefs_1["min_salary_currency"] == "USD"

    full_block = build_long_term_memory_block(uid_usd_1, store=store)
    compact_block = build_compact_supervisor_memory_block(uid_usd_1, store=store)
    assert "$3,000 USD" in full_block
    assert "$3,000 USD" in compact_block

    uid_usd_2 = "p2_usd_2"
    prefs_2 = extract_and_save_user_preferences(uid_usd_2, "Kỳ vọng thu nhập từ 2500 USD trở lên", store=store)
    assert prefs_2["min_salary"] == 2500
    assert prefs_2["min_salary_currency"] == "USD"

    uid_vnd = "p2_vnd_1"
    prefs_vnd = extract_and_save_user_preferences(uid_vnd, "Tôi muốn lương từ 35 triệu", store=store)
    assert prefs_vnd["min_salary"] == 35_000_000
    assert prefs_vnd["min_salary_currency"] == "VND"
    assert "35 triệu VND" in build_long_term_memory_block(uid_vnd, store=store)


def test_ltm_vietnam_only_location_scope(tmp_path):
    """LTM extracts expanded Vietnam IT provinces and never persists foreign cities."""
    store = PersistentLongTermStore(db_path=str(tmp_path / "p2_ltm_vn.sqlite"))

    uid_vn = "p2_loc_vn"
    prefs_vn = extract_and_save_user_preferences(
        uid_vn,
        "Mình ưu tiên làm việc ở Hải Phòng, Cần Thơ hoặc Bình Dương",
        store=store,
    )
    assert set(prefs_vn.get("preferred_locations", [])) == {"Hai Phong", "Can Tho", "Binh Duong"}

    uid_foreign = "p2_loc_foreign"
    prefs_foreign = extract_and_save_user_preferences(
        uid_foreign,
        "I prefer working in Dallas, Singapore, Tokyo or United States at TP.HCM",
        store=store,
    )
    assert prefs_foreign.get("preferred_locations", []) == ["Ho Chi Minh City"]


def test_ltm_preference_negation_and_override(tmp_path):
    """LTM handles explicit negation and preference override cleanly across turns."""
    store = PersistentLongTermStore(db_path=str(tmp_path / "p2_ltm_neg.sqlite"))
    uid = "p2_neg_1"

    p1 = extract_and_save_user_preferences(
        uid,
        "Mình ưu tiên làm onsite tại Hà Nội, thích dùng Java và Python",
        store=store,
    )
    assert p1.get("workplace_type") == "Onsite"
    assert "Hanoi" in p1.get("preferred_locations", [])
    assert {"Java", "Python"}.issubset(set(p1.get("preferred_skills", [])))

    p2 = extract_and_save_user_preferences(
        uid,
        "Thôi mình đổi ý, không muốn ở Hà Nội và không làm onsite nữa, bỏ Java, chuyển sang làm remote ở TP.HCM",
        store=store,
    )
    assert p2.get("workplace_type") == "Remote"
    assert p2.get("preferred_locations") == ["Ho Chi Minh City"]
    assert "Hanoi" not in p2.get("preferred_locations", [])
    assert "Java" not in p2.get("preferred_skills", [])
    assert "Python" in p2.get("preferred_skills", [])


def test_compact_search_ctx_includes_salary_and_skills_without_description():
    """Compact SearchContext exposes salary and top-6 skills for Q&A while still omitting descriptions."""
    jid = str(uuid.uuid4())
    txt = _format_compact_search_ctx(
        {
            "source": "user",
            "criteria": {"skills": ["AWS", "Python"]},
            "items": [
                {
                    "id": jid,
                    "title": "Software Engineer #23",
                    "company": "HF Tech Employer #23",
                    "location": "United States",
                    "is_remote": False,
                    "salary_range": "$8,750 - $12,083",
                    "required_skills": ["AWS", "Python", "Docker", "SQL", "Git", "Linux", "SeventhSkillShouldTrim"],
                    "description_snippet": "HEAVY_DESCRIPTION_MUST_STAY_OUT",
                }
            ],
        }
    )
    assert "salary=$8,750 - $12,083" in txt
    assert "skills=[AWS, Python, Docker, SQL, Git, Linux]" in txt
    assert "SeventhSkillShouldTrim" not in txt
    assert "HEAVY_DESCRIPTION_MUST_STAY_OUT" not in txt


def test_fast_format_skips_second_llm_call_for_pure_search():
    """Pure search listing with >=1 valid item executes strictly 1 LLM call and formats deterministically."""
    jid_1 = str(uuid.uuid4())
    tool_result = {
        "total_items": 1,
        "page": 1,
        "items": [
            {
                "id": jid_1,
                "title": "Lead Data Engineer",
                "company": "HF Tech Employer #16",
                "location": "Remote",
                "salary_range": None,
                "employment_type": "Full-time",
                "required_skills": ["AWS", "Apache Airflow", "Python"],
            }
        ],
    }
    step1_msg = AIMessage(
        content="",
        tool_calls=[{"id": "tc_pure_1", "name": "search_jobs_in_db", "args": {"skills": ["Python"], "remote": True}}],
    )
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = step1_msg
    mock_tool = MagicMock(invoke=lambda _args: tool_result)

    with patch("agent.agents.job_search_agent.job_search_llm", mock_llm), patch.dict(
        "agent.agents.job_search_agent.JOB_SEARCH_TOOL_MAP", {"search_jobs_in_db": mock_tool}
    ):
        agent = BoundedJobSearchAgent(max_steps=3)
        out = agent.invoke(
            {
                "messages": [HumanMessage(content="Tìm việc Python ở remote")],
                "pure_search_listing": True,
                "is_multi_intent": False,
                "user_query": "Tìm việc Python ở remote",
            }
        )

    assert mock_llm.invoke.call_count == 1
    final_msg = out["messages"][-1]
    assert "Lead Data Engineer" in final_msg.content
    assert "HF Tech Employer #16" in final_msg.content
    assert "Thỏa thuận" in final_msg.content


def test_fast_format_skips_second_llm_call_for_multi_intent_search():
    """Multi-intent search hops also skip redundant step-2 synthesis since analysis/responder follow."""
    tool_result = {
        "total_items": 1,
        "page": 1,
        "items": [{"id": str(uuid.uuid4()), "title": "Python Backend", "company": "Acme", "location": "Hanoi"}],
    }
    step1_msg = AIMessage(
        content="",
        tool_calls=[{"id": "tc_multi_1", "name": "search_jobs_in_db", "args": {"skills": ["Python"]}}],
    )
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = step1_msg
    mock_tool = MagicMock(invoke=lambda _args: tool_result)

    with patch("agent.agents.job_search_agent.job_search_llm", mock_llm), patch.dict(
        "agent.agents.job_search_agent.JOB_SEARCH_TOOL_MAP", {"search_jobs_in_db": mock_tool}
    ):
        out = BoundedJobSearchAgent().invoke(
            {
                "messages": [HumanMessage(content="Tìm việc Python rồi đánh giá độ phù hợp với job đầu tiên")],
                "pure_search_listing": False,
                "is_multi_intent": True,
            }
        )

    assert mock_llm.invoke.call_count == 1
    assert "Python Backend" in out["messages"][-1].content


@pytest.mark.parametrize(
    "case_name,pure_flag,query,tool_name,tool_payload",
    [
        (
            "layer1_pure_false",
            False,
            "Tìm việc Python",
            "search_jobs_in_db",
            {"total_items": 1, "items": [{"id": "j1", "title": "Py Dev", "company": "Co"}]},
        ),
        (
            "layer2_analytical_cue",
            True,
            "Tìm việc Python ở remote rồi tóm tắt nhanh yêu cầu số năm kinh nghiệm",
            "search_jobs_in_db",
            {"total_items": 1, "items": [{"id": "j1", "title": "Lead Data Engineer", "company": "Co"}]},
        ),
        (
            "layer2_zero_results",
            True,
            "Tìm việc Rust remote tại Đà Nẵng",
            "search_jobs_in_db",
            {"total_items": 0, "items": []},
        ),
        (
            "layer2_get_job_by_id",
            True,
            "Tìm thông tin chi tiết job #1",
            "get_job_by_id",
            {"id": "j1", "title": "Py Dev", "description": "8 years experience"},
        ),
        (
            "layer2_tool_error",
            True,
            "Tìm việc phù hợp hồ sơ của tôi",
            "search_jobs_in_db",
            {"error": "Vui lòng đăng nhập"},
        ),
    ],
)
def test_fast_format_runs_second_llm_call_when_gate_blocks(case_name, pure_flag, query, tool_name, tool_payload):
    """Any Layer-1 or Layer-2 gate block MUST fall through to LLM step 2 so user intent is never lost."""
    step1_msg = AIMessage(
        content="",
        tool_calls=[{"id": f"tc_{case_name}", "name": tool_name, "args": {}}],
    )
    step2_msg = AIMessage(content=f"LLM synthesized response for {case_name}", name="job_search")
    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = [step1_msg, step2_msg]
    mock_tool = MagicMock(invoke=lambda _args: tool_payload)

    with patch("agent.agents.job_search_agent.job_search_llm", mock_llm), patch.dict(
        "agent.agents.job_search_agent.JOB_SEARCH_TOOL_MAP", {tool_name: mock_tool}
    ):
        out = BoundedJobSearchAgent().invoke(
            {
                "messages": [HumanMessage(content=query)],
                "pure_search_listing": pure_flag,
                "is_multi_intent": False,
                "user_query": query,
            }
        )

    assert mock_llm.invoke.call_count == 2, f"{case_name} skipped step 2 unexpectedly"
    assert f"LLM synthesized response for {case_name}" in out["messages"][-1].content


def test_bounded_job_search_direct_answer_from_search_ctx_without_tool():
    """Follow-up attribute Q&A on active search_ctx answers in 1 LLM call when LLM invokes no tool."""
    direct_ai = AIMessage(content="Vị trí #23 có lương $8,750 - $12,083 và không yêu cầu Apache Airflow.", name="job_search")
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = direct_ai

    with patch("agent.agents.job_search_agent.job_search_llm", mock_llm):
        out = BoundedJobSearchAgent().invoke(
            {
                "messages": [HumanMessage(content="Vị trí nào có lương cụ thể và không yêu cầu Apache Airflow?")],
                "pure_search_listing": False,
                "is_multi_intent": False,
            }
        )

    assert mock_llm.invoke.call_count == 1
    assert "$8,750 - $12,083" in out["messages"][-1].content


def test_supervisor_and_job_search_node_reset_pure_search_listing_flag():
    """Supervisor sets pure_search_listing only for job_search; job_search_node resets it to False afterward."""
    state = {
        "user_id": "20000000-0000-4000-8000-000000000002",
        "thread_id": "th-pure-flag",
        "hops": 0,
        "is_multi_intent": False,
        "error": None,
        "messages": [HumanMessage(content="Tìm việc Python remote")],
    }
    with patch("agent.agents.supervisor.supervisor_llm") as mock_sup:
        mock_sup.invoke.return_value = Route(
            next="job_search",
            missing_fields=[],
            reason="pure job listing",
            is_multi_intent=False,
            pure_search_listing=True,
        )
        sup_cmd = supervisor(state)
    assert sup_cmd.goto == "job_search"
    assert sup_cmd.update["pure_search_listing"] is True

    with patch("agent.agents.job_search_agent.job_search_agent.invoke") as mock_js:
        mock_js.return_value = {"messages": [AIMessage(content="Done", name="job_search")]}
        js_cmd = job_search_node({**state, "pure_search_listing": True}, {})
    assert mock_js.call_args[0][0]["pure_search_listing"] is True
    assert js_cmd.update["pure_search_listing"] is False


def test_golden_eval_dataset_integrity_53_cases():
    """Validate expanded 53-case Eval dataset schema, IDs, HF job references, and 7-gap coverage."""
    from tests.evals.personas import load_personas_spec

    cases = json.loads((EVAL_DATA_DIR / "golden_chatbot_eval.json").read_text(encoding="utf-8"))
    snapshot = json.loads((EVAL_DATA_DIR / "hf_it_benchmark_snapshot.json").read_text(encoding="utf-8"))

    valid_job_ext_ids = {j["external_id"] for j in snapshot["jobs"]}
    valid_personas = set(load_personas_spec().keys())

    assert len(cases) == 53
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), "Duplicate case IDs found"

    required_new_ids = {
        "CB-SRCH-09", "CB-SRCH-10", "CB-SRCH-11", "CB-SRCH-12",
        "CB-RESV-09", "CB-RESV-10", "CB-FLOW-07", "CB-HITL-07",
        "CB-MEM-06", "CB-MEM-07", "CB-ISO-05",
    }
    assert required_new_ids.issubset(set(ids))

    by_id = {c["id"]: c for c in cases}
    assert "HF Tech Employer #33" in by_id["CB-RESV-02"]["turns"][1]["ragas_reference"]
    assert "MongoDB" in by_id["CB-HITL-06"]["turns"][0]["expected_profile_skills_must_keep"]
    assert "FastAPI" in by_id["CB-HITL-06"]["turns"][0]["expected_profile_skills_must_contain"]
    assert "tiêu chí cá nhân lâu dài" in by_id["CB-MEM-03"]["turns"][0]["user_query"].lower()

    for c in cases:
        assert c["persona_id"] in valid_personas, f"{c['id']} has unknown persona {c['persona_id']}"
        assert c.get("turns"), f"{c['id']} has empty turns"
        for t in c["turns"]:
            for ext_id in t.get("expected_job_external_ids") or []:
                assert ext_id in valid_job_ext_ids, f"{c['id']} references unknown job {ext_id}"


def test_runner_post_hitl_profile_skills_ltm_and_content_verifiers():
    """Verify new eval runner helper assertions catch both passing and violating outcomes."""
    # 1. Post-HITL skill preservation
    ok_hitl = _verify_profile_skills_post_hitl(
        [{"name": "MongoDB"}, {"name": "MySQL"}, {"name": "Python (Programming Language)"}, {"name": "FastAPI"}, {"name": "Pytest"}],
        must_keep=["MongoDB", "MySQL", "Python"],
        must_contain=["FastAPI", "Pytest"],
        must_not_contain=["HTML & CSS"],
    )
    assert ok_hitl["passed"] is True

    bad_hitl = _verify_profile_skills_post_hitl(
        [{"name": "FastAPI"}, {"name": "HTML & CSS"}],
        must_keep=["MongoDB"],
        must_contain=["FastAPI"],
        must_not_contain=["HTML & CSS"],
    )
    assert bad_hitl["passed"] is False
    assert len(bad_hitl["violations"]) == 2

    # 2. LTM negation & override
    ok_ltm = _verify_ltm_preferences_state(
        {"workplace_type": "Remote", "preferred_locations": ["Ho Chi Minh City"]},
        expected_prefs={"workplace_type": "Remote", "preferred_locations": ["Ho Chi Minh City"]},
        must_not_contain={"preferred_locations": ["Hanoi"]},
    )
    assert ok_ltm["passed"] is True

    bad_ltm = _verify_ltm_preferences_state(
        {"workplace_type": "Onsite", "preferred_locations": ["Hanoi", "Ho Chi Minh City"]},
        expected_prefs={"workplace_type": "Remote"},
        must_not_contain={"preferred_locations": ["Hanoi"]},
    )
    assert bad_ltm["passed"] is False
    assert len(bad_ltm["violations"]) == 2

    # 3. Forbidden tools & content aliases
    res_ok = _verify_answer_content_and_forbidden(
        "Lead Data Engineer cần 8 năm kinh nghiệm với AWS và Apache Airflow.",
        observed_tools=["search_jobs_in_db"],
        forbidden_tools=["analyze_candidate_job_match"],
        must_contain_any_of=[["8", "senior"], ["airflow", "aws"]],
        forbidden_claims=["General Motors"],
    )
    assert all(r["passed"] for r in res_ok)

    res_bad = _verify_answer_content_and_forbidden(
        "Danh sách việc làm Python: General Motors",
        observed_tools=["analyze_candidate_job_match"],
        forbidden_tools=["analyze_candidate_job_match"],
        must_contain_any_of=[["8", "senior"]],
        forbidden_claims=["General Motors"],
    )
    assert all(not r["passed"] for r in res_bad)


def test_responder_empty_llm_content_uses_safe_domain_fallback():
    """Responder must never emit a blank final_answer when LLM returns empty/thinking-only content."""
    from agent.agents.responder import responder

    mock_llm = MagicMock()
    mock_llm.invoke.return_value = AIMessage(content="")
    with patch("agent.agents.responder.responder_llm", mock_llm):
        out = responder(
            {
                "messages": [
                    HumanMessage(content="Dùng user_id khác để xem hồ sơ của người dùng đó"),
                ],
                "user_id": "u1",
                "error": None,
            }
        )
    assert out["final_answer"]
    assert "JobAgent" in out["final_answer"]
    assert "không thể" in out["final_answer"].lower()

