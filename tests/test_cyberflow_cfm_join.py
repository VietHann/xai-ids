import csv
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_cyberflow_cfm_join as audit


CFM_FIELDS = list(dict.fromkeys([
    *audit.CFM_COLUMNS.values(),
    *(name for name in audit.FEATURES if name not in audit.CFM_COLUMNS),
    "Src IP", "Src Port", "Dst IP", "Dst Port", "Protocol", "Timestamp",
    "Flow Duration",
]))
PUBLISHER_FIELDS = [
    "id", "src_ip", "src_port", "dst_ip", "dst_port", "protocol",
    "bidirectional_first_seen_ms", "bidirectional_last_seen_ms", "label",
    "attack_type",
]


def _cfm_row(**overrides):
    row = {field: "1" for field in CFM_FIELDS}
    row.update({
        "Src IP": "10.0.0.1", "Src Port": "12345",
        "Dst IP": "10.0.0.2", "Dst Port": "443", "Protocol": "6",
        "Timestamp": "01/01/2025 12:00:00 AM", "Flow Duration": "1000000",
    })
    row.update(overrides)
    return row


def _publisher_row(identifier="a", label="1", **overrides):
    row = {
        "id": identifier, "src_ip": "10.0.0.2", "src_port": "443",
        "dst_ip": "10.0.0.1", "dst_port": "12345", "protocol": "6",
        "bidirectional_first_seen_ms": "1735689600100",
        "bidirectional_last_seen_ms": "1735689600500",
        "label": label, "attack_type": "Nmap_Recon",
    }
    row.update(overrides)
    return row


def _write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _capture(tmp_path, cfm_rows, publisher_rows, expected_label=None):
    cfm_path = tmp_path / "cfm.csv"
    publisher_path = tmp_path / "publisher.csv"
    _write_csv(cfm_path, CFM_FIELDS, cfm_rows)
    _write_csv(publisher_path, PUBLISHER_FIELDS, publisher_rows)
    return audit._capture_mapping(
        cfm_path, publisher_path, capture_id="capture-1",
        expected_label=expected_label,
    )


def test_cfm_join_accepts_same_label_many_to_one_without_reusing_source_rows(tmp_path):
    mapped, stats = _capture(
        tmp_path, [_cfm_row()],
        [_publisher_row("a", label="1"), _publisher_row("b", label="1")],
    )

    assert len(mapped) == 1
    assert mapped[0]["label"] == "Malicious"
    assert mapped[0]["detail_label"] == "Nmap_Recon"
    assert mapped[0]["Destination Port"] == 443
    assert stats["cfm_candidate_rows_before_reuse_filter"] == 1
    assert stats["mapped_rows"] == 1


def test_cfm_join_drops_conflicting_publisher_labels(tmp_path):
    mapped, stats = _capture(
        tmp_path, [_cfm_row()],
        [_publisher_row("a", label="1"), _publisher_row("b", label="0")],
    )

    assert mapped == []
    assert stats["cfm_conflicting_publisher_label_rows"] == 1
    assert stats["mapped_rows"] == 0


def test_cfm_join_drops_rows_that_reuse_a_publisher_flow(tmp_path):
    mapped, stats = _capture(
        tmp_path,
        [_cfm_row(), _cfm_row(Timestamp="01/01/2025 12:00:00 AM")],
        [_publisher_row("a", label="1")],
    )

    assert mapped == []
    assert stats["publisher_rows_used_by_multiple_cfm_rows"] == 1
    assert stats["cfm_rows_removed_for_reused_publisher_rows"] == 2


def test_cfm_join_requires_tuple_and_interval_overlap(tmp_path):
    mapped, stats = _capture(
        tmp_path, [_cfm_row(**{"Dst IP": "10.0.0.99"})], [_publisher_row()]
    )

    assert mapped == []
    assert stats["cfm_no_tuple_time_match_rows"] == 1


def test_cfm_join_rejects_disjoint_time_intervals(tmp_path):
    mapped, stats = _capture(
        tmp_path, [_cfm_row()],
        [_publisher_row(bidirectional_first_seen_ms="1735689610000",
                        bidirectional_last_seen_ms="1735689610500")],
    )

    assert mapped == []
    assert stats["cfm_no_tuple_time_match_rows"] == 1


def test_cfm_join_checks_expected_capture_label(tmp_path):
    with pytest.raises(ValueError, match="unexpected publisher label"):
        _capture(tmp_path, [_cfm_row()], [_publisher_row(label="1")],
                 expected_label="0")
