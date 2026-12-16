from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts import colab_cic_unsw_transfer_run as runner


def test_threshold_is_selected_only_within_validation_fpr_budget():
    y = np.asarray([0] * 100 + [1] * 10, dtype=np.uint8)
    p = np.asarray([0.01] * 99 + [0.90] + [0.20] * 10, dtype=np.float64)

    result = runner.threshold_for(y, p, max_fpr=0.01)

    assert result["rule"] == "min_threshold_within_max_fpr"
    assert result["val_fpr"] <= 0.01
    assert result["threshold"] == pytest.approx(0.20)


def test_metrics_recompute_binary_and_class_counts():
    # Publisher class order in the runner starts with Benign, then Analysis.
    y = np.asarray([0, 1, 1, 0], dtype=np.uint8)
    labels = np.asarray([0, 1, 1, 0], dtype=np.uint8)
    probabilities = np.asarray([0.1, 0.9, 0.2, 0.8])

    result = runner.metrics(y, probabilities, threshold=0.5, labels=labels)

    assert (result["tn"], result["fp"], result["fn"], result["tp"]) == (1, 1, 1, 1)
    assert result["fpr"] == pytest.approx(0.5)
    assert result["fnr"] == pytest.approx(0.5)
    assert result["precision"] == pytest.approx(0.5)
    assert result["f1"] == pytest.approx(0.5)
    assert result["attack_classes"]["Analysis"] == {
        "support": 2, "fn": 1, "tp": 1, "fnr": 0.5, "recall": 0.5,
    }


def test_inventory_preflight_counts_classes_dates_and_finite_features(tmp_path: Path, monkeypatch):
    features = [target for _, target in runner.FEATURES]
    columns = features + ["Label", "Timestamp"] + [f"unused_{i}" for i in range(75)]
    assert len(columns) == 84
    frame = pd.DataFrame(0.0, index=range(4), columns=columns)
    for feature in features:
        frame[feature] = [1.0, 2.0, 3.0, 4.0]
    frame["Label"] = ["Benign", "Analysis", "Benign", "Analysis"]
    frame["Timestamp"] = [
        "22/01/2015 01:00:00 AM", "22/01/2015 02:00:00 AM",
        "17/02/2015 01:00:00 AM", "17/02/2015 02:00:00 AM",
    ]
    csv_path = tmp_path / "fixture.csv"
    frame.to_csv(csv_path, index=False)
    file_bytes = csv_path.stat().st_size
    digest = hashlib.sha256(csv_path.read_bytes()).hexdigest()

    monkeypatch.setattr(runner, "CSV_PATH", csv_path)
    monkeypatch.setattr(runner, "PREFLIGHT", tmp_path / "preflight.json")
    monkeypatch.setattr(runner, "EXPECTED_BYTES", file_bytes)
    monkeypatch.setattr(runner, "EXPECTED_SHA256", digest)
    monkeypatch.setattr(runner, "EXPECTED_CLASSES", {"Benign": 2, "Analysis": 2})
    monkeypatch.setattr(runner, "EXPECTED_TIMESTAMP_DATE_ROWS", {
        "2015-01-22": 2, "2015-02-17": 2,
    })
    monkeypatch.setattr(runner, "CHUNK", 2)

    report, selected = runner.inventory_and_verify(digest)

    assert selected == features
    assert report["rows"] == 4
    assert report["class_counts"] == {"Benign": 2, "Analysis": 2}
    assert report["timestamp_date_rows"] == {"2015-01-22": 2, "2015-02-17": 2}
    assert all(value == 0 for value in report["nonfinite_selected_features"].values())
    assert report["inventory_only_no_model_scores"] is True
    with pytest.raises(FileExistsError):
        runner.inventory_and_verify(digest)
