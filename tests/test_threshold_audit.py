"""Regression tests for the validation-only Stage 1 audit."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

FRAMEWORK = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FRAMEWORK))

from threshold_audit import audit_thresholds, file_sha256, score_manifest, select_threshold  # noqa: E402

Y = [0, 0, 1, 1]
P = [0.4, 0.1, 0.9, 0.4]


@pytest.mark.parametrize("budget", [-0.01, 1.01, float("inf"), float("nan")])
def test_rejects_invalid_budget(budget):
    with pytest.raises(ValueError, match="max_fpr"):
        select_threshold(Y, P, budget)


@pytest.mark.parametrize("labels,scores", [
    ([0, 2, 1, 1], P), (Y, [float("nan"), 0, 0, 1]),
    (Y, [1.1, 0, 0, 1]), (Y, [-0.1, 0, 0, 1]), (Y, P[:3]),
    (Y, np.array(P).reshape(-1, 1)),
])
def test_rejects_malformed_scores(labels, scores):
    with pytest.raises(ValueError):
        select_threshold(labels, scores, 0.01)


def test_threshold_does_not_split_tied_scores():
    assert select_threshold(Y, P, 0.0)["threshold"] == 0.9
    assert select_threshold(Y, P, 0.5)["threshold"] == 0.4


def test_test_data_cannot_change_selected_threshold_and_budget_can_fail_out_of_sample():
    a, b = (
        audit_thresholds(Y, P, Y, p, [0.0, 0.5])["rows"]
        for p in (P, [1.0, 0.1, 0.8, 0.8])
    )
    assert [r["threshold"] for r in a] == [r["threshold"] for r in b]
    assert a[0]["test_within_budget_observed"] is True
    assert b[0]["test_within_budget_observed"] is False
    assert b[0]["test"]["fp"] == 1
    assert a[-1]["kind"] == "fixed_reference"


def test_zero_alerts_have_null_precision_and_finite_threshold():
    r = audit_thresholds([0, 1], [1, 1], [0, 1], [1, 1], [0])["rows"][0]
    assert r["rule"] == "no_alert_within_budget"
    assert r["test"]["alerts"] == 0 and r["test"]["precision"] is None
    assert r["test"]["fn"] == 1
    json.dumps(r, allow_nan=False)


def test_cli_verifies_scores_and_split_hashes(tmp_path):
    data, scores = tmp_path / "data", tmp_path / "stage1"
    data.mkdir()
    scores.mkdir()
    (data / "meta.json").write_text(json.dumps({"class_names": ["Attack", "Normal"], "normal_class": "Normal"}))
    for split in ("train", "val", "test"):
        pd.DataFrame({"f": [0.1, 0.2, 0.3, 0.4]}).to_pickle(data / f"X_{split}.pkl")
        pd.to_pickle(np.array([1, 1, 0, 0]), data / f"Y_{split}.pkl")
    for split in ("val", "test"):
        np.save(scores / f"p_attack_{split}.npy", P)
    (scores / "score_manifest.json").write_text(json.dumps(score_manifest(data, scores)))
    out = tmp_path / "audit.json"
    command = [sys.executable, str(FRAMEWORK / "two_stage.py"), "audit-thresholds", "--data-dir", str(data),
               "--stage1-dir", str(scores), "--out", str(out), "--budgets", "0.0"]
    subprocess.run(command, capture_output=True, text=True, check=True)
    report = json.loads(out.read_text())
    assert report["rows"][0]["threshold"] == 0.9
    assert report["rows"][0]["validation"]["fnr"] == 0.5
    assert report["manifest"]["scores_sha256"]["p_attack_val.npy"] == file_sha256(scores / "p_attack_val.npy")
    out.unlink()
    # Length stays the same. A reordered label file must not produce a report.
    pd.to_pickle(np.array([0, 1, 1, 0]), data / "Y_test.pkl")
    res = subprocess.run(command, capture_output=True, text=True)
    assert res.returncode != 0 and "recorded hashes" in res.stderr and not out.exists()
