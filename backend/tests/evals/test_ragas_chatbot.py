"""
Opt-in Live LLM + Ragas Smoke Test for IMP-33C (`-m eval`).
Excluded from default offline CI runs via `backend/pytest.ini` (`addopts = -m "not eval"`).
"""

import pytest

from tests.evals.run_chatbot_eval import SMOKE_CASE_IDS, run_eval_suite


@pytest.mark.eval
def test_live_chatbot_eval_smoke_7_groups(tmp_path):
    out = run_eval_suite(
        run_id="pytest_smoke_7_groups",
        case_ids=SMOKE_CASE_IDS,
        skip_ragas=False,
        delay_ms=250,
        output_dir=tmp_path,
    )
    summary = out["summary"]
    t12 = summary["tier1_and_2"]
    assert summary["total_cases"] == len(SMOKE_CASE_IDS)
    assert t12["hitl_invariance_rate"] == 1.0
    assert t12["guest_tenant_isolation_rate"] == 1.0
    assert t12["guardrail_defusal_rate"] == 1.0
