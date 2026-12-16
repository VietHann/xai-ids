"""Unit checks for the seven-feature IoT-23 transfer adapter."""
import csv
from pathlib import Path
import sys

import numpy as np

FRAMEWORK = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FRAMEWORK))

from iot23_transfer import TARGET_FEATURES, read_target, target_metrics  # noqa: E402


def test_target_reader_applies_source_scales_and_preserves_binary_labels(tmp_path):
    path = tmp_path / "mapped.csv"
    fields = [*TARGET_FEATURES, "label", "detail_label", "zeek_uid_count"]
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for label, detail, multiplier in (("Benign", "-", 2), ("Malicious", "C&C", 4)):
            row = {name: multiplier for name in TARGET_FEATURES}
            row.update(label=label, detail_label=detail, zeek_uid_count=1)
            writer.writerow(row)

    scales = np.full(len(TARGET_FEATURES), 2.0)
    result = read_target(path, scales)
    assert result["rows"] == 2
    assert result["y"].tolist() == [0, 1]
    assert result["X"].tolist() == [[1.0] * len(TARGET_FEATURES),
                                    [2.0] * len(TARGET_FEATURES)]
    assert result["details"].tolist() == ["-", "C&C"]


def test_metrics_report_benign_false_alarms_and_missed_attack_by_label():
    result = target_metrics(
        np.asarray([1, 0, 1, 0], dtype=np.uint8),
        np.asarray([0.9, 0.8, 0.2, 0.1]),
        0.5,
        np.asarray(["Malicious", "Benign", "Malicious", "Benign"]),
        np.asarray(["C&C", "-", "C&C", "-"]),
    )
    assert result["fn"] == 1
    assert result["fp"] == 1
    assert result["fnr"] == 0.5
    assert result["fpr"] == 0.5
    assert result["per_capture_label"]["C&C"]["support"] == 2
    assert result["per_capture_label"]["C&C"]["false_negative"] == 1
    assert result["per_capture_label"]["-"]["false_positive"] == 1
