import csv
import json
from pathlib import Path

import numpy as np

from Framework.ctu_idseval6_transfer import FEATURES, sha256
from scripts.explain_ctu_idseval6_posthoc import load_rows


def test_load_rows_verifies_receipts_and_excludes_background(tmp_path: Path):
    mapped = tmp_path / "mapped.csv"
    with mapped.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=[*FEATURES, "label", "detailed_label", "capture_id"])
        writer.writeheader()
        for label in ("Benign", "Malicious", "Background"):
            writer.writerow({**{name: 1 for name in FEATURES}, "label": label,
                             "detailed_label": label, "capture_id": "capture-1"})
    transform_path = tmp_path / "transform.json"
    transform_path.write_text(json.dumps({"feature_names": list(FEATURES),
                                          "scale": [1] * len(FEATURES)}))
    protocol_path = tmp_path / "protocol.md"
    protocol_path.write_text("locked protocol")
    preflight_path = tmp_path / "preflight.json"
    preflight_path.write_text(json.dumps({
        "status": "eligible_for_frozen_scoring",
        "protocol_sha256": sha256(protocol_path),
        "amendment_sha256": "amendment-1",
        "amendment_2_sha256": "amendment-2",
    }))
    score = {
        "status": "completed_cross_dataset_cross_extractor_stage1_transfer",
        "primary_e1_denominator_changed": False,
        "mapped_csv_sha256": sha256(mapped),
        "preflight_sha256": sha256(preflight_path),
        "protocol_sha256": sha256(protocol_path),
        "amendment_sha256": "amendment-1",
        "amendment_2_sha256": "amendment-2",
        "source_identity": {"transform_sha256": sha256(transform_path)},
        "target_support": {"Normal": 1, "Attack": 1},
    }
    X, y, details, captures, scales = load_rows(mapped, score, preflight_path, transform_path)
    assert X.shape == (2, len(FEATURES))
    assert y.tolist() == ["Normal", "Attack"]
    assert details.tolist() == ["Benign", "Malicious"]
    assert captures.tolist() == ["capture-1", "capture-1"]
    assert np.array_equal(scales, np.ones(len(FEATURES), dtype=np.float32))
