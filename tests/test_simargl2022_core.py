from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

import pandas as pd
import pytest

from simargl2022_core import (
    CLASS_NAMES, EXPECTED_SUPPORT, TOP_FEATURES, _read_input, _support, wilson_95,
)


def test_simargl2022_core_uses_the_locked_capture_day_support():
    assert tuple(EXPECTED_SUPPORT) == ("train", "val", "test")
    assert EXPECTED_SUPPORT["train"] == {
        "Normal": 1_822_385, "Denial of Service": 7_677, "Port Scanning": 156,
    }
    assert EXPECTED_SUPPORT["val"] == {
        "Normal": 165_238, "Denial of Service": 0, "Port Scanning": 15,
    }
    assert EXPECTED_SUPPORT["test"] == {
        "Normal": 68_683, "Denial of Service": 0, "Port Scanning": 14,
    }
    assert CLASS_NAMES[0] == "Normal"


def test_simargl2022_core_accepts_unlabeled_raw_feature_csv(tmp_path):
    row = {name: 0 for name in TOP_FEATURES}
    row["PROTOCOL_MAP"] = "tcp"
    source = pd.DataFrame([row, {**row, "FLOW_DURATION_MILLISECONDS": 12}])
    source.insert(0, "FLOW_ID", ["f-1", "f-2"])
    path = tmp_path / "features.csv"
    source.to_csv(path, index=False)

    features, ids = _read_input(path, "FLOW_ID")

    assert ids == ["f-1", "f-2"]
    assert list(features.columns) == TOP_FEATURES
    assert features["PROTOCOL_MAP"].tolist() == ["tcp", "tcp"]
    assert features["FLOW_DURATION_MILLISECONDS"].tolist() == [0.0, 12.0]


def test_simargl2022_core_rejects_labels_in_inference_csv(tmp_path):
    row = {name: 0 for name in TOP_FEATURES}
    row["PROTOCOL_MAP"] = "tcp"
    source = pd.DataFrame([{**row, "ALERT": "None"}])
    path = tmp_path / "labeled.csv"
    source.to_csv(path, index=False)

    with pytest.raises(ValueError, match="exactly match"):
        _read_input(path, None)


def test_simargl2022_core_binary_support_treats_both_attack_classes_as_attack():
    labels = [0, 0, 1, 2, 2]
    assert _support(labels) == {
        "Normal": 2, "Denial of Service": 1, "Port Scanning": 2,
    }
    assert sum(count for name, count in _support(labels).items() if name != "Normal") == 3


def test_simargl2022_core_report_keeps_alert_source_and_sparse_holdout_separate():
    results = Path(__file__).resolve().parents[1] / "docs/results"
    report = json.loads((results / "simargl2022-core-alert-seed42.json").read_text())
    e1 = json.loads((results / "e1-simargl2022-capture-day/simargl2022/lgbm/seed42.json").read_text())

    assert report["dataset"] == "SIMARGL2022 sensor v1"
    assert report["scope"] == "Stage 1 only; sensor ALERT; strict capture-day split"
    assert report["support"]["test"]["multiclass"] == {
        "Normal": 68_683, "Denial of Service": 0, "Port Scanning": 14,
    }
    assert report["test_operating_point"]["fn"] == 0
    assert report["test_operating_point"]["fp"] == 951
    assert report["validation_operating_point"]["fnr_wilson_95_row_level"] == wilson_95(0, 15)
    assert report["test_operating_point"]["fnr_wilson_95_row_level"] == wilson_95(0, 14)
    assert report["attack_class_gate_support"]["Port Scanning"]["fnr_wilson_95_row_level"] == wilson_95(0, 14)
    assert report["attack_class_gate_support"]["Denial of Service"]["fnr_wilson_95_row_level"] is None
    assert any("does not replace SIMARGL2021" in item for item in report["limitations"])
    assert report["validation_threshold"]["threshold"] == e1["threshold"]["threshold"]
    for actual, expected in ((report["validation_operating_point"], e1["validation"]),
                             (report["test_operating_point"], e1["test"])):
        for key in ("n_normal", "n_attack", "tn", "fp", "fn", "tp", "fpr", "fnr", "recall", "precision"):
            assert actual[key] == expected[key]
    assert report["test_auc"] == e1["test"]["roc_auc"]
    assert report["test_average_precision"] == e1["test"]["average_precision"]
    assert report["training"]["best_iteration"] == e1["training_info"]["best_iteration"]


def test_simargl2022_core_portability_receipt_requires_exact_cli_parity():
    receipt = json.loads((Path(__file__).resolve().parents[1] / "docs/results/simargl2022-core-portability-20261218.json").read_text())

    assert receipt["validation"]["bundle_copied_to_new_directory"] is True
    assert receipt["validation"]["relocated_bundle_loaded"] is True
    assert receipt["validation"]["decision_arrays_identical"] is True
    assert receipt["validation"]["score_arrays_identical"] is True
    assert receipt["validation"]["tree_shap_values_identical"] is True
    assert receipt["validation"]["max_tree_shap_additivity_error"] < 1e-10
