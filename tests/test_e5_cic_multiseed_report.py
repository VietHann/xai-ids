"""Unit tests for the CICIDS report validator; fixtures are not research results."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e5_cic_multiseed_report import class_summaries, explanation_stats, validate_shards


def test_explanation_stats_are_finite_and_complete():
    result = explanation_stats([0.1, 0.5, 0.9])
    assert result == {"n": 3, "mean": pytest.approx(0.5), "p50": pytest.approx(0.5),
                      "p95": pytest.approx(0.86)}
    with pytest.raises(ValueError, match="finite"):
        explanation_stats([float("nan")])


def test_class_summaries_check_support_and_preserve_gate_misses():
    confusion = [[1, 1, 0, 0, 0, 0, 0], [0, 1, 1, 0, 0, 0, 0]] + [[0] * 7 for _ in range(5)]
    classes = {name: {"support": sum(confusion[i]), "recall": 1.0 if i < 2 else 0.0,
                      "f1": 1.0 if i < 2 else 0.0,
                      "missed_at_gate": None if i == 0 else 0}
                for i, name in enumerate(("BENIGN", "DoS/DDoS", "PortScan", "Brute Force", "Web Attack", "Bot", "Infiltration"))}
    result = class_summaries([{"class_names": list(classes), "confusion": confusion, "classes": classes}])
    assert result["DoS/DDoS"]["precision"]["mean"] == 0.5
    assert result["DoS/DDoS"]["missed_at_gate"]["mean"] == 0
    classes["DoS/DDoS"]["support"] = 99
    with pytest.raises(ValueError, match="support"):
        class_summaries([{"class_names": list(classes), "confusion": confusion, "classes": classes}])


def test_shard_validator_reconciles_summary_and_gate(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    shard = {"start": 0, "stop": 2, "routed": 1, "explained": 1,
             "lime_r2_sorted": [0.25], "lime_ms_sorted": [10.0], "lime_r2_na": 0,
             "predicted_class_counts": {"DoS/DDoS": 1}, "max_shap_error": 1e-14}
    (work / "shard-00000.json").write_text(json.dumps(shard), encoding="utf-8")
    summary = {"shards": 1, "routed": 1, "explained": 1, "input_rows": 2, "lime_r2_na": 0,
               "predicted_attack_class_counts": {"DoS/DDoS": 1},
               "max_treeshap_additivity_error": 1e-14,
               "lime_r2": {"n": 1, "mean": 0.25, "p50": 0.25, "p95": 0.25},
               "lime_per_alert_ms": {"n": 1, "mean": 10.0, "p50": 10.0, "p95": 10.0}}
    assert validate_shards(work, {"rows": 2, "routed": 1}, summary, 2, 2, 1) == 1
    with pytest.raises(ValueError, match="route/explanation"):
        validate_shards(work, {"rows": 2, "routed": 1}, summary, 2, 2, 2)
