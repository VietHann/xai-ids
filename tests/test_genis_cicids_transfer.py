from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
import genis_cicids_transfer as transfer  # noqa: E402


def test_transfer_metrics_report_binary_and_scenario_support():
    labels = np.asarray([0, 0, 1, 1], dtype=np.uint8)
    scores = np.asarray([0.1, 0.8, 0.9, 0.2])
    details = np.asarray(["Benign", "Benign", "dos-hulk", "dos-hulk"])

    result = transfer._metrics(labels, scores, threshold=0.5, details=details)

    assert (result["tn"], result["fp"], result["fn"], result["tp"]) == (1, 1, 1, 1)
    assert result["fpr"] == 0.5
    assert result["fnr"] == 0.5
    assert result["per_detail_label"]["dos-hulk"] == {
        "label": "Malicious", "support": 2, "false_negative": 1, "fnr": 0.5,
    }


def test_transfer_metrics_reject_detail_label_crossing_binary_classes():
    labels = np.asarray([0, 1], dtype=np.uint8)
    scores = np.asarray([0.1, 0.9])
    details = np.asarray(["mixed", "mixed"])

    try:
        transfer._metrics(labels, scores, threshold=0.5, details=details)
    except ValueError as exc:
        assert "crosses binary classes" in str(exc)
    else:
        raise AssertionError("expected a mixed detailed label to be rejected")
