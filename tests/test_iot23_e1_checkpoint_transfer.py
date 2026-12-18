import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from Framework.iot23_e1_checkpoint_transfer import (
    E1_15_CFM_COLUMNS,
    TOP_FEATURES,
    _mapped_target,
    feature_shift,
    map_target_features,
    target_metrics,
)


def test_maps_and_scales_all_fifteen_frozen_e1_features_in_source_order():
    target_columns = [E1_15_CFM_COLUMNS.get(name, name) for name in TOP_FEATURES]
    frame = pd.DataFrame({name: [float(index + 1)] for index, name in enumerate(target_columns)})
    scales = np.arange(1, len(TOP_FEATURES) + 1, dtype=np.float64)

    transformed = map_target_features(frame, scales)

    assert transformed.shape == (1, 15)
    np.testing.assert_array_equal(transformed, np.ones((1, 15), dtype=np.float32))


def test_feature_mapping_rejects_missing_or_nonfinite_target_features():
    frame = pd.DataFrame({name: [1.0] for name in TOP_FEATURES[:-1]})
    with pytest.raises(ValueError, match="lacks E1 feature columns"):
        map_target_features(frame, np.ones(15))

    target_columns = [E1_15_CFM_COLUMNS.get(name, name) for name in TOP_FEATURES]
    frame = pd.DataFrame({name: [1.0] for name in target_columns})
    frame.loc[0, target_columns[0]] = np.inf
    with pytest.raises(ValueError, match="Invalid target matrix"):
        map_target_features(frame, np.ones(15))


def test_target_metrics_report_binary_and_detail_support_without_tuning():
    result = target_metrics(
        np.array([0, 0, 1, 1], dtype=np.uint8),
        np.array([0.1, 0.8, 0.9, 0.2]),
        0.5,
        np.array(["-", "-", "C&C", "C&C"]),
    )

    assert (result["tn"], result["fp"], result["fn"], result["tp"]) == (1, 1, 1, 1)
    assert result["per_detail_label"]["-"]["support"] == 2
    assert result["per_detail_label"]["-"]["fpr"] == 0.5
    assert result["per_detail_label"]["C&C"]["support"] == 2
    assert result["per_detail_label"]["C&C"]["fnr"] == 0.5


def test_target_metrics_reject_detail_labels_that_mix_binary_classes():
    with pytest.raises(ValueError, match="crosses binary classes"):
        target_metrics(
            np.array([0, 1], dtype=np.uint8), np.array([0.1, 0.9]), 0.5,
            np.array(["same", "same"]),
        )


def test_feature_shift_is_descriptive_by_source_bins_and_label():
    source = np.zeros((20, 15), dtype=np.float32)
    source[:, 0] = np.arange(20, dtype=np.float32)
    source_y = np.array([0] * 10 + [1] * 10, dtype=np.uint8)
    target = np.zeros((4, 15), dtype=np.float32)
    target[:, 0] = [100.0, 101.0, 102.0, 103.0]
    target_y = np.array([0, 0, 1, 1], dtype=np.uint8)

    result = feature_shift(source, source_y, target, target_y)

    assert result["method"].startswith("Source-training decile bins")
    assert result["features"][TOP_FEATURES[0]]["target_outside_source_q01_q99_share"] == 1.0
    assert set(result["features"][TOP_FEATURES[0]]["label_conditional_psi_source_deciles"]) == {
        "Benign", "Malicious"
    }
    assert result["ranking_by_all_target_psi"][0] == TOP_FEATURES[0]


def test_mapped_target_accepts_hash_bound_iot23_v2_capture(tmp_path):
    target_columns = [E1_15_CFM_COLUMNS.get(name, name) for name in TOP_FEATURES]
    frame = pd.DataFrame({name: [1.0, 2.0] for name in target_columns})
    frame["label"] = ["Benign", "Malicious"]
    frame["detail_label"] = ["-", "C&C-Torii"]
    mapped_csv = tmp_path / "mapped.csv"
    frame.to_csv(mapped_csv, index=False)
    join_receipt = {
        "dataset": "IoT-23 v2",
        "capture_id": "CTU-IoT-Malware-Capture-21-1",
        "extraction": {
            "mapped_rows": 2,
            "mapped_detail_label_counts": {"-": 1, "C&C-Torii": 1},
            "mapped_csv": {
                "bytes": mapped_csv.stat().st_size,
                "sha256": hashlib.sha256(mapped_csv.read_bytes()).hexdigest(),
            },
        },
    }
    receipt_path = tmp_path / "join.json"
    receipt_path.write_text(json.dumps(join_receipt), encoding="utf-8")

    mapped, receipt = _mapped_target(mapped_csv, receipt_path)

    assert len(mapped) == 2
    assert receipt["dataset"] == "IoT-23 v2"
