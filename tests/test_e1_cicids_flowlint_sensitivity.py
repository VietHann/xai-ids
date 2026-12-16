import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

import e1_cicids_flowlint_sensitivity as audit


def prepared(root):
    root.mkdir()
    columns = ["Destination Port", "Init_Win_bytes_forward", "Max Packet Length"]
    meta = {"dataset": "CICIDS-2017", "class_names": ["BENIGN", "DoS/DDoS", "PortScan",
            "Brute Force", "Web Attack", "Bot", "Infiltration"], "normal_class": "BENIGN",
            "feature_names": columns, "oversample": "none", "scaler": "maxabs"}
    (root / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    for split in audit.SPLITS:
        pd.DataFrame(np.arange(12, dtype=float).reshape(4, 3), columns=columns).to_pickle(root / f"X_{split}.pkl")
        pd.Series([0, 1, 0, 1]).to_pickle(root / f"Y_{split}.pkl")
    return root


def test_variant_drops_only_declared_columns_and_preserves_labels(tmp_path):
    source = prepared(tmp_path / "source")
    output = tmp_path / "derived"
    audit.create_variant(source, output, ("Max Packet Length",))
    train = pd.read_pickle(output / "X_train.pkl")
    assert list(train.columns) == ["Destination Port", "Init_Win_bytes_forward"]
    pd.testing.assert_series_equal(pd.read_pickle(source / "Y_train.pkl"), pd.read_pickle(output / "Y_train.pkl"))

    audit.create_variant(source, output, ("Max Packet Length",))
    (output / "X_test.pkl").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="artifact hash mismatch"):
        audit.create_variant(source, output, ("Max Packet Length",))


def test_variant_rejects_missing_or_mismatched_source_features(tmp_path):
    source = prepared(tmp_path / "source")
    with pytest.raises(ValueError, match="does not match"):
        audit.source_manifest(source, ("Flow IAT Mean",))


def test_packet_size_family_retains_only_port_and_initial_windows():
    features = ["Destination Port", "Init_Win_bytes_forward", "Init_Win_bytes_backward",
                *audit.PACKET_SIZE_FAMILY]
    remaining = [name for name in features if name not in audit.PACKET_SIZE_FAMILY]
    assert remaining == ["Destination Port", "Init_Win_bytes_forward", "Init_Win_bytes_backward"]
