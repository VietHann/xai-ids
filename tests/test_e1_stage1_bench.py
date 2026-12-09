"""E1 deterministic capping, metrics, and train/validation/test contract."""
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e1_stage1_bench import cap_indices, report_metrics  # noqa: E402


def test_cap_is_stable_and_stratified():
    y = np.r_[np.zeros(60), np.ones(40)]
    a = cap_indices(y, 20, 42)
    np.testing.assert_array_equal(a, cap_indices(y, 20, 42))
    assert len(a) == 20 and y[a].sum() == 8
    np.testing.assert_array_equal(cap_indices(y, None, 42), np.arange(100))


def test_report_uses_exact_threshold_and_rank_auc():
    r = report_metrics([0, 0, 1, 1], [0.1, 0.5, 0.7, 0.4], 0.5)
    assert (r["fp"], r["fn"], r["tp"], r["tn"]) == (1, 1, 1, 1)
    assert r["f1"] == pytest.approx(0.5)
    assert r["roc_auc"] == pytest.approx(0.75)


def test_matrix_summary_reports_seed_variability_without_pooling_rows():
    from e1_matrix import FIELDS, summary_rows
    rows = [{
        "seed": i, "validation": dict.fromkeys(FIELDS, v), "test": dict.fromkeys(FIELDS, 1 - v),
        "train_time_s": 1.0, "test_inference_time_s": 0.5,
    } for i, v in [(42, 0.2), (43, 0.4)]]
    r = next(summary_rows({("cicids-2017", "lgbm"): rows}))
    assert r["seed_count"] == 2 and r["seeds"] == "42 43"
    assert r["validation_fnr_mean"] == pytest.approx(0.3)
    assert r["test_fnr_mean"] == pytest.approx(0.7)
    assert r["validation_fnr_sd"] == pytest.approx(2**0.5 / 10)
    r = next(summary_rows({("nsl-kdd", "lgbm"): rows[:1]}))
    assert r["test_fnr_sd"] is None
