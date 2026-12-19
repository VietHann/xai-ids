import hashlib
import json
from pathlib import Path

import pytest

from scripts.report_ctu_idseval6_transfer import build_report


def test_report_exports_per_seed_confusions_capture_coverage_and_figure(tmp_path: Path):
    target = {"capture_ids": ["c1"]}
    score = {
        "status": "completed_cross_dataset_cross_extractor_stage1_transfer",
        "preflight_sha256": "a" * 64,
        "target_identity": target,
        "target_support": {"Normal": 2, "Attack": 2, "Background": 1},
        "protocol_sha256": "c" * 64,
        "amendment_sha256": "d" * 64,
        "amendment_2_sha256": "e" * 64,
        "runner_sha256": "b" * 64,
        "seeds": [{
            "seed": 42, "threshold": 0.2, "normal_support": 2, "attack_support": 2,
            "tn": 2, "fp": 0, "fn": 1, "tp": 1,
            "fpr": 0.0, "fnr": 0.5, "recall": 0.5, "precision": 1.0,
            "f1": 2 / 3, "roc_auc": 1.0, "average_precision": 1.0,
            "inference_seconds": 0.1, "inference_rows_per_second": 40.0,
        }],
        "per_capture": {"c1": {"support": 4, "per_seed": [{
            "seed": 42, "normal_support": 2, "attack_support": 2,
            "tn": 2, "fp": 0, "fn": 1, "tp": 1,
            "fpr": 0.0, "fnr": 0.5, "recall": 0.5, "precision": 1.0,
            "f1": 2 / 3, "roc_auc": 1.0, "average_precision": 1.0,
        }]}},
    }
    preflight = {
        "status": "eligible_for_frozen_scoring", "target_identity": target,
        "mapped_binary_support": {"Normal": 2, "Attack": 2, "Background": 1},
        "protocol_sha256": "c" * 64,
        "amendment_sha256": "d" * 64,
        "amendment_2_sha256": "e" * 64,
        "runner_sha256": "b" * 64,
        "per_capture": {"c1": {
            "cfm_input_rows": 10, "mapped_rows": 5,
            "mapped_label_counts": {"Benign": 2, "Malicious": 2, "Background": 1},
            "cfm_no_tuple_time_match_rows": 1, "cfm_ambiguous_match_rows": 0,
            "cfm_label_conflict_rows": 0, "cfm_rows_removed_for_reused_zeek_rows": 0,
        }},
    }
    score_path, preflight_path = tmp_path / "score.json", tmp_path / "preflight.json"
    preflight_path.write_text(json.dumps(preflight), encoding="utf-8")
    score["preflight_sha256"] = hashlib.sha256(preflight_path.read_bytes()).hexdigest()
    score_path.write_text(json.dumps(score), encoding="utf-8")
    out = tmp_path / "report"
    result = build_report(score_path, preflight_path, out)
    assert result["status"] == "written"
    assert len(result["files"]) == 4
    assert all((out / name).is_file() for name in result["files"])
    rows = (out / "ctu-idseval6-seed-metrics-20261219.csv").read_text(encoding="utf-8")
    assert "tn,fp,fn,tp" in rows and "2,0,1,1" in rows
    coverage = (out / "ctu-idseval6-capture-coverage-20261219.csv").read_text(encoding="utf-8")
    assert "0.5" in coverage


def test_report_rejects_unapproved_preflight(tmp_path: Path):
    score_path, preflight_path = tmp_path / "score.json", tmp_path / "preflight.json"
    score_path.write_text(json.dumps({"status": "completed_cross_dataset_cross_extractor_stage1_transfer"}))
    preflight_path.write_text(json.dumps({"status": "stop_before_scoring"}))
    with pytest.raises(ValueError, match="Preflight did not authorize"):
        build_report(score_path, preflight_path, tmp_path / "report")
