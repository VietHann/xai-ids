import csv
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
import genis_cfm_join as genis  # noqa: E402


FEATURES = list(genis.TARGET_FEATURES)
CFM_FIELDS = [*FEATURES, "Src IP", "Src Port", "Dst IP", "Dst Port",
              "Protocol", "Timestamp", "Flow Duration"]


def flow_row(*, src="192.168.132.99", dst="192.168.128.40", dport="80",
             timestamp="12/02/2025 04:40:20 PM", duration="500000"):
    row = {name: "1.0" for name in FEATURES}
    row.update({"Src IP": src, "Src Port": "50000", "Dst IP": dst,
                "Dst Port": dport, "Protocol": "6", "Timestamp": timestamp,
                "Flow Duration": duration})
    return row


def write_csv(path: Path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=CFM_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def test_full_interval_tuple_is_required_and_capture_benign_is_separate(tmp_path):
    benign_path = tmp_path / "benign.csv"
    attack_path = tmp_path / "attack.csv"
    write_csv(benign_path, [flow_row(src="10.0.0.1", dst="10.0.0.2")])
    write_csv(attack_path, [
        flow_row(),
        flow_row(timestamp="12/02/2025 04:42:00 PM", duration="3000000"),
        flow_row(src="192.168.132.101"),
    ])
    windows = [{"start": 1739378420.3996346, "end": 1739378521.0211437,
                "protocol": None, "src_ip": "192.168.132.99", "src_port": None,
                "dst_ip": "192.168.128.40", "dst_port": 80, "label": "dos-hulk"}]

    rows, counts = genis.map_capture_rows(benign_path, attack_path, windows)

    assert len(rows) == 2
    assert [r["label"] for r in rows] == ["Benign", "Malicious"]
    assert rows[1]["detail_label"] == "dos-hulk"
    assert counts["benign_mapped_rows"] == 1
    assert counts["attack_mapped_rows"] == 1
    assert counts["attack_tuple_candidate_rows"] == 2
    assert counts["attack_outside_or_crossing_window_rows"] == 1


def test_ambiguous_ground_truth_window_is_not_mapped(tmp_path):
    benign_path = tmp_path / "benign.csv"
    attack_path = tmp_path / "attack.csv"
    write_csv(benign_path, [flow_row(src="10.0.0.1", dst="10.0.0.2")])
    write_csv(attack_path, [flow_row()])
    window = {"start": 1739378420.3996346, "end": 1739378521.0211437,
              "protocol": None, "src_ip": "192.168.132.99", "src_port": None,
              "dst_ip": "192.168.128.40", "dst_port": 80, "label": "dos-hulk"}
    duplicate = {**window, "label": "second-window"}

    with pytest.raises(ValueError, match="both benign and attack"):
        genis.map_capture_rows(benign_path, attack_path, [window, duplicate])


def test_invalid_features_are_excluded(tmp_path):
    benign_path = tmp_path / "benign.csv"
    attack_path = tmp_path / "attack.csv"
    invalid = flow_row(src="10.0.0.1", dst="10.0.0.2")
    invalid[FEATURES[0]] = "nan"
    write_csv(benign_path, [flow_row(src="10.0.0.1", dst="10.0.0.2"), invalid])
    write_csv(attack_path, [flow_row()])
    window = {"start": 1739378420.3996346, "end": 1739378521.0211437,
              "protocol": None, "src_ip": "192.168.132.99", "src_port": None,
              "dst_ip": "192.168.128.40", "dst_port": 80, "label": "dos-hulk"}

    rows, counts = genis.map_capture_rows(benign_path, attack_path, [window])

    assert len(rows) == 2
    assert counts["benign_excluded_invalid_rows"] == 1


def test_capture_join_can_assign_multiple_attack_detail_labels(tmp_path):
    benign_path = tmp_path / "benign.csv"
    attack_path = tmp_path / "attack.csv"
    first = flow_row(src="192.168.132.99", timestamp="12/02/2025 04:40:20 PM")
    second = flow_row(src="192.168.141.99", timestamp="12/02/2025 04:40:36 PM")
    write_csv(benign_path, [flow_row(src="10.0.0.1", dst="10.0.0.2")])
    write_csv(attack_path, [first, second])
    windows = [
        {"start": 1739378420.3996346, "end": 1739378521.0211437,
         "protocol": None, "src_ip": "192.168.132.99", "src_port": None,
         "dst_ip": "192.168.128.40", "dst_port": 80, "label": "dos-hulk"},
        {"start": 1739378435.8311606, "end": 1739378523.8858589,
         "protocol": None, "src_ip": "192.168.141.99", "src_port": None,
         "dst_ip": "192.168.128.40", "dst_port": 80, "label": "dos-slowloris"},
    ]

    rows, counts = genis.map_capture_rows(benign_path, attack_path, windows)

    assert [row["detail_label"] for row in rows] == ["Benign", "dos-hulk", "dos-slowloris"]
    assert counts["attack_mapped_rows"] == 2
