import csv
import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import score_cyberflow_stage1_transfer as score_transfer  # noqa: E402
from score_genis_e1_15_transfer import FEATURES, sha256  # noqa: E402


def _artifacts(tmp_path):
    mapped = tmp_path / "mapped.csv"
    fields = [*FEATURES, "label", "detail_label", "capture_id", "cfm_row_index"]
    with mapped.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for index, (label, capture, detail) in enumerate((
            ("Benign", "cyberflow-benign-00001", "Benign"),
            ("Malicious", "NMAP_28_20251217_232227_31178", "Nmap_Recon"),
        )):
            writer.writerow({**{name: index + 1 for name in FEATURES},
                             "label": label, "detail_label": detail,
                             "capture_id": capture, "cfm_row_index": index})
    join = tmp_path / "join.json"
    join.write_text(json.dumps({
        "mapped_csv": {"sha256": sha256(mapped), "bytes": mapped.stat().st_size},
        "support": {"total": 2, "Benign": 1, "Malicious": 1},
        "captures": {"benign": {"mapped_rows": 1}, "attack": {"mapped_rows": 1}},
    }), encoding="utf-8")
    transform = tmp_path / "transform.json"
    transform.write_text(json.dumps({"feature_names": list(FEATURES),
                                     "scale": [10.0] * len(FEATURES)}),
                         encoding="utf-8")
    bundle = tmp_path / "bundle.json"
    bundle.write_text(json.dumps({"files": {"cic-transform.json": sha256(transform)}}),
                      encoding="utf-8")
    return mapped, join, transform, bundle


def test_load_mapped_cyberflow_rows_checks_hashes_order_and_source_transform(tmp_path):
    mapped, join, transform, bundle = _artifacts(tmp_path)

    X, y, details, captures, receipt, transform_obj = score_transfer.load_mapped(
        mapped, join, transform, bundle
    )

    assert X.shape == (2, 15)
    assert np.array_equal(y, np.asarray([0, 1], dtype=np.uint8))
    assert np.allclose(X[0], np.full(15, 0.1, dtype=np.float32))
    assert list(details) == ["Benign", "Nmap_Recon"]
    assert set(captures) == {"cyberflow-benign-00001", "NMAP_28_20251217_232227_31178"}
    assert receipt["support"]["total"] == 2
    assert transform_obj["feature_names"] == list(FEATURES)


def test_load_mapped_rejects_changed_csv_after_receipt(tmp_path):
    mapped, join, transform, bundle = _artifacts(tmp_path)
    with mapped.open("a", encoding="utf-8") as stream:
        stream.write("\n")

    with pytest.raises(ValueError, match="differs from its join receipt"):
        score_transfer.load_mapped(mapped, join, transform, bundle)


def test_load_mapped_rejects_transform_not_bound_by_bundle(tmp_path):
    mapped, join, transform, bundle = _artifacts(tmp_path)
    transform.write_text(json.dumps({"feature_names": list(FEATURES),
                                     "scale": [11.0] * len(FEATURES)}),
                         encoding="utf-8")

    with pytest.raises(ValueError, match="not bound by its bundle"):
        score_transfer.load_mapped(mapped, join, transform, bundle)


def test_capture_metrics_reports_confusion_and_marks_single_class_auc_undefined():
    benign = score_transfer.capture_metrics(
        np.asarray([0, 0], dtype=np.uint8), np.asarray([0.1, 0.9]), 0.5
    )
    assert benign["tn"] == 1
    assert benign["fp"] == 1
    assert benign["fn"] == benign["tp"] == 0
    assert benign["fpr"] == 0.5
    assert benign["fnr"] is None
    assert benign["roc_auc"] is benign["average_precision"] is None

    mixed = score_transfer.capture_metrics(
        np.asarray([0, 0, 1, 1], dtype=np.uint8),
        np.asarray([0.1, 0.8, 0.2, 0.9]), 0.5,
    )
    assert (mixed["tn"], mixed["fp"], mixed["fn"], mixed["tp"]) == (1, 1, 1, 1)
    assert mixed["fpr"] == mixed["fnr"] == 0.5
    assert mixed["roc_auc"] == 0.75
