import numpy as np

from Framework.simargl_cross_version_transfer import metrics


def test_transfer_metrics_reports_binary_rows_and_operating_rates():
    result = metrics(np.array([0, 0, 1, 1]), np.array([0.1, 0.8, 0.2, 0.9]), 0.5)

    assert result == {
        "rows": 4,
        "normal_support": 2,
        "attack_support": 2,
        "tn": 1,
        "fp": 1,
        "fn": 1,
        "tp": 1,
        "fpr": 0.5,
        "fnr": 0.5,
        "recall": 0.5,
    }


def test_transfer_metrics_leaves_single_class_rate_undefined():
    result = metrics(np.array([1, 1]), np.array([0.1, 0.8]), 0.5)

    assert result["normal_support"] == 0
    assert result["attack_support"] == 2
    assert result["fpr"] is None
    assert result["fnr"] == 0.5
    assert result["recall"] == 0.5
