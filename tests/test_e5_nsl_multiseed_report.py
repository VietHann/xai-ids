"""Unit tests for receipt aggregation; fixtures here are not research results."""
import hashlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e5_nsl_multiseed_report import build_report, distribution, sha256


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def fixture_runs(tmp_path):
    run_root = tmp_path / "runs"
    e1_root = tmp_path / "e1"
    code_dir = tmp_path / "code"
    code_dir.mkdir()
    for name in ("e5_full_nsl.py", "e5_explain_alerts.py", "e3_matched_fpr.py", "tabnet_model.py"):
        (code_dir / name).write_text("# software-test fixture\n", encoding="utf-8")
    code_hashes = {name: sha256(code_dir / name) for name in
                   ("e5_full_nsl.py", "e5_explain_alerts.py", "e3_matched_fpr.py", "tabnet_model.py")}
    prepared = {"meta.json": "prepared-hash"}
    source = {"train": "train-hash", "test": "test-hash"}
    test_classes = {
        "Normal": {"support": 2, "recall": .5, "f1": .5},
        "DoS": {"support": 2, "recall": .5, "f1": .5, "missed_at_gate": 1},
        "Probe": {"support": 0, "recall": 0., "f1": 0.},
        "R2L": {"support": 0, "recall": 0., "f1": 0.},
        "U2R": {"support": 0, "recall": 0., "f1": 0.},
    }
    evaluation_test = {
        "gate": {"n_normal": 2, "n_attack": 2, "tn": 1, "fp": 1, "fn": 1, "tp": 1,
                 "alerts": 2, "fpr": .5, "fnr": .5, "recall": .5, "precision": .5,
                 "roc_auc": .5, "average_precision": .5},
        "multiclass_macro_f1": .5, "multiclass_mcc": 0., "wrong_attack_type": 0,
        "confusion": [[1, 1, 0, 0, 0], [1, 1, 0, 0, 0], [0, 0, 0, 0, 0],
                      [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]],
        "classes": test_classes,
    }
    for seed in range(42, 47):
        bundle_path = run_root / f"nsl-seed{seed}" / "bundle.json"
        dump(bundle_path, {"seed": seed, "source_sha256": source,
                           "files": {"prepared/meta.json": prepared["meta.json"]}})
        dump(run_root / f"nsl-seed{seed}" / "evaluation.json", {
            "seed": seed, "classes": ["Normal", "DoS", "Probe", "R2L", "U2R"],
            "results": {"two_tabnet": {"threshold": {"threshold": .2, "val_fpr": .01, "val_fnr": .02},
                                         "test": evaluation_test}}})
        dump(e1_root / "nsl-kdd" / "lgbm" / f"seed{seed}.json", {
            "seed": seed, "data_sha256": prepared,
            "threshold": {"threshold": .2, "val_fpr": .01, "val_fnr": .02},
            "test": {"n_normal": 2, "n_attack": 2, "tn": 1, "fp": 1, "fn": 1, "tp": 1,
                     "alerts": 2, "fpr": .5, "fnr": .5, "recall": .5, "precision": .5,
                     "roc_auc": .5, "average_precision": .5,
                     "attack_classes": {"DoS": {"support": 2, "fn": 1, "tp": 1}}}})
        work = run_root / f"e5-full-nsl-seed{seed}"
        manifest = {"seed": seed, "bundle_sha256": sha256(bundle_path), "rows": 4,
                    "routed": 2, "threshold": .2, "source_sha256": source,
                    "shard_rows": 2, "threads": 2, "versions": {"numpy": "fixture"},
                    "code_sha256": code_hashes}
        dump(work / "manifest.json", manifest)
        for start, stop in ((0, 2), (2, 4)):
            dump(work / f"shard-{start:05d}.json", {
                "start": start, "stop": stop, "routed": 1, "explained": 1,
                "predicted_class_counts": {"DoS": 1}, "lime_r2_na": 0,
                "lime_r2_sorted": [.5], "lime_ms_sorted": [10.],
                "max_shap_error": 1e-14, "measured_seconds": .1})
        dump(work / "full-summary.json", {
            "model_seed": seed, "threshold": .2, "input_rows": 4, "not_alerted": 2,
            "routed": 2, "explained": 2, "predicted_attack_class_counts": {"DoS": 2},
            "shards": 2, "shard_rows": 2, "lime_r2": {"n": 2, "mean": .5, "p50": .5, "p95": .5},
            "lime_r2_na": 0,
            "lime_per_alert_ms": {"n": 2, "mean": 10., "p50": 10., "p95": 10.},
            "measured_shard_seconds": .2, "max_treeshap_additivity_error": 1e-14,
            "versions": {"numpy": "fixture"}})
    return run_root, e1_root, code_dir


def test_distribution_uses_sample_sd():
    row = distribution([1, 3])
    assert row["mean"] == 2
    assert row["sample_sd"] == pytest.approx(2 ** .5)


def test_build_report_validates_all_receipts_and_per_class_support(tmp_path):
    run_root, e1_root, code_dir = fixture_runs(tmp_path)
    result = build_report(run_root, e1_root, expected_rows=4, expected_alerts=2,
                          shard_rows=2, code_dir=code_dir)
    assert result["coverage"]["aggregate_rows"] == 20
    assert result["coverage"]["aggregate_alerts"] == 10
    assert result["seeds_detail"][0]["provenance_status"] == "verified-current-manifest"
    assert result["across_seed_summary"]["per_class_test"]["DoS"]["support"] == 2
    assert result["across_seed_summary"]["per_class_test"]["DoS"]["precision"]["mean"] == .5
    assert result["across_seed_summary"]["per_class_test"]["DoS"]["missed_at_gate"]["mean"] == 1


def test_build_report_rejects_mismatched_bundle_receipt(tmp_path):
    run_root, e1_root, code_dir = fixture_runs(tmp_path)
    manifest_path = run_root / "e5-full-nsl-seed44" / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["bundle_sha256"] = "wrong"
    dump(manifest_path, manifest)
    with pytest.raises(ValueError, match="does not identify the Core bundle"):
        build_report(run_root, e1_root, expected_rows=4, expected_alerts=2,
                     shard_rows=2, code_dir=code_dir)
