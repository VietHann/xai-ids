"""Verified source loading and capture split regression tests."""
import hashlib
from pathlib import Path
import sys

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "RoEduNet-SIMARGL2021"))

from simargl_preprocessing import CAPTURE_DAY, load_simargl, strict_capture_split


FEATURES = ["FLOW_DURATION_MILLISECONDS", "PROTOCOL_MAP"]
CLASSES = ["Normal", "Denial of Service", "Port Scanning"]


def test_capture_split_keeps_days_intact_and_excludes_earlier_vectors():
    rows = [
        ("15", 1, "Normal"), ("16", 2, "Denial of Service"),
        ("17", 3, "Normal"), ("18", 4, "Port Scanning"),
        ("19", 1, "Denial of Service"), ("19", 5, "Normal"),
        ("19", 6, "Denial of Service"), ("19", 6, "Denial of Service"),
        ("20", 5, "Denial of Service"), ("20", 7, "Normal"),
        ("20", 8, "Port Scanning"),
    ]
    frame = pd.DataFrame([(f"2022-03-{day}", value, "tcp", label) for day, value, label in rows],
                         columns=[CAPTURE_DAY, *FEATURES, "Label"])
    splits, audit = strict_capture_split(frame, FEATURES, CLASSES)
    assert splits["train"][0][FEATURES[0]].tolist() == [1, 2, 3, 4]
    assert splits["val"][0][FEATURES[0]].tolist() == [5, 6]
    assert splits["test"][0][FEATURES[0]].tolist() == [7, 8]
    assert splits["test"][1].tolist() == [0, 2]
    assert audit["val"]["distinct_pairs"] == 3
    assert audit["test"]["support_strict"]["Denial of Service"] == 0


def test_verified_loader_recognizes_literal_normal_label_and_rejects_changes(tmp_path):
    source = tmp_path / "normal-03-15-2022-15-43-44.csv"
    payload = b"FLOW_DURATION_MILLISECONDS,PROTOCOL_MAP,ALERT\n1,tcp,None\n2,udp,None\n"
    source.write_bytes(payload)
    entry = {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
             "alert": "None", "rows": 2, "capture_day": "2022-03-15"}
    inventory = {source.name: entry}
    loaded = load_simargl(tmp_path, FEATURES, False, inventory, keep_capture_day=True)
    assert loaded["Label"].tolist() == ["Normal", "Normal"]
    assert loaded[CAPTURE_DAY].tolist() == ["2022-03-15"] * 2
    source.write_bytes(payload.replace(b"None", b"Bad!"))
    with pytest.raises(ValueError, match="differs from audited v1"):
        load_simargl(tmp_path, FEATURES, False, inventory)
