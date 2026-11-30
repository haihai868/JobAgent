"""
Marker verification stub for Live Eval suite (IMP-33A).

Tests decorated with `@pytest.mark.eval` are automatically deselected during
default 0-token CI (`pytest backend/tests/`) thanks to `addopts = -m "not eval"` in `pytest.ini`.
"""

import pytest


@pytest.mark.eval
def test_eval_marker_opt_in_only():
    """Verify opt-in Live Eval marker works cleanly when invoked via `pytest -m eval`."""
    from tests.evals.llm_factory import resolve_eval_models_config

    cfg = resolve_eval_models_config()
    assert cfg.judge_temperature == 0.0

