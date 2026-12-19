import csv
from pathlib import Path

import numpy as np

from Framework.ctu_idseval6_transfer import (
    CFM_TIME_FORMAT,
    FEATURES,
    _cfm_row,
    _load_zeek,
    _metrics,
    _overlaps,
    _tuple_key,
)


def test_bidirectional_tuple_is_order_independent_and_normalizes_ip():
    forward = _tuple_key("192.0.2.1", "1234", "198.51.100.5", "443", "tcp")
    reverse = _tuple_key("198.51.100.5", "443", "192.0.2.1", "1234", "tcp")
    assert forward == reverse


def test_zeek_non_tcp_flow_uses_ip_proto_and_dash_port_as_zero():
    key = _tuple_key("2001:db8::1", "-", "2001:db8::2", "-", "icmp6", "58")
    assert key[0] == 58
    assert key[1][1] == key[2][1] == 0


def test_interval_join_has_closed_edges_and_locked_tolerance():
    assert _overlaps(10.0, 11.0, 12.001, 13.0)
    assert _overlaps(10.0, 11.0, 7.999, 10.0)
    assert not _overlaps(10.0, 11.0, 12.002, 13.0)


def test_cfm_row_maps_frozen_features_and_parses_epoch_timestamp():
    row = {name: "1" for name in set(FEATURES)}
    row.update({
        "Total Length of Bwd Packet": "2",
        "Dst Port": "443",
        "Bwd Segment Size Avg": "1",
        "Bwd Init Win Bytes": "10",
        "Total Length of Fwd Packet": "3",
        "FWD Init Win Bytes": "11",
        "Packet Length Max": "9",
        "Src IP": "192.0.2.1", "Src Port": "1234",
        "Dst IP": "198.51.100.5", "Dst Port": "443",
        "Protocol": "6", "Timestamp": "01/01/1970 12:00:10 AM",
        "Flow Duration": "500000",
    })
    key, start, end, values = _cfm_row(row)
    assert key == _tuple_key("192.0.2.1", "1234", "198.51.100.5", "443", "tcp")
    assert start == 10.0
    assert end == 10.5
    assert len(values) == 15


def test_zeek_reader_counts_labels_and_rejects_malformed_rows(tmp_path: Path):
    path = tmp_path / "capture.conn-labeled.log"
    fields = ["ts", "uid", "id.orig_h", "id.orig_p", "id.resp_h", "id.resp_p",
              "proto", "duration", "label", "detailedlabel"]
    path.write_text(
        "#separator \\x09\n#fields\t" + "\t".join(fields) + "\n"
        "1.0\tU1\t192.0.2.1\t1234\t198.51.100.5\t443\ttcp\t0.5\tBenign\tWeb\n"
        "2.0\tU2\t192.0.2.1\t1235\t198.51.100.5\t443\ttcp\t-\tMalicious\tScan\n\n",
        encoding="utf-8",
    )
    rows, audit = _load_zeek(path)
    assert len(rows) == 2
    assert audit["label_counts"] == {"Benign": 1, "Malicious": 1}
    assert rows[0]["end"] == 1.5
    assert audit["blank_lines"] == 1


def test_binary_metrics_return_counts_and_capture_support():
    result = _metrics(np.asarray([0, 0, 1, 1]), np.asarray([0.1, 0.8, 0.3, 0.9]), 0.5)
    assert (result["tn"], result["fp"], result["fn"], result["tp"]) == (1, 1, 1, 1)
    assert result["fpr"] == result["fnr"] == 0.5
    assert result["normal_support"] == result["attack_support"] == 2
