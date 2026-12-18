"""Unit coverage for the IoT-23 PCAP label-alignment contract."""
from pathlib import Path
import sys

import csv

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from audit_iot23_cfm_join import audit_capture  # noqa: E402


def test_audit_keeps_only_bounded_label_homogeneous_interval_matches(tmp_path):
    root = tmp_path / "capture"
    (root / "cfm-output").mkdir(parents=True)
    (root / "capture.pcap").write_bytes(b"pcap-fixture")
    fields = ["ts", "uid", "id.orig_h", "id.orig_p", "id.resp_h", "id.resp_p",
              "proto", "duration", "label", "det_label"]
    rows = [
        ["1.1", "a", "10.0.0.1", "1001", "10.0.0.2", "80", "tcp", "0.1", "Benign", "-"],
        ["1.5", "b", "10.0.0.1", "1001", "10.0.0.2", "80", "tcp", "0.1", "Benign", "-"],
        ["10.1", "c", "10.0.0.1", "2001", "10.0.0.3", "80", "tcp", "0.1", "Benign", "-"],
        ["10.2", "d", "10.0.0.1", "2001", "10.0.0.3", "80", "tcp", "0.1", "Malicious", "C&C"],
    ]
    rows.extend([
        [str(20.1 + index / 10), f"x{index}", "10.0.0.1", "3001", "10.0.0.4", "80",
         "tcp", "0.1", "Malicious", "C&C"]
        for index in range(4)
    ])
    with (root / "conn.log.labeled").open("w", encoding="utf-8") as stream:
        stream.write("#separator \\x09\n")
        stream.write("#fields\t" + "\t".join(fields) + "\n")
        for row in rows:
            stream.write("\t".join(row) + "\n")

    cfm_fields = ["Flow ID", "Src IP", "Src Port", "Dst IP", "Dst Port", "Protocol",
                  "Timestamp", "Flow Duration", "Total Fwd Packet", "Total Bwd packets",
                  "Total Length of Fwd Packet", "Total Length of Bwd Packet",
                  "Packet Length Std", "Packet Length Max", "Packet Length Mean",
                  "Average Packet Size", "Down/Up Ratio", "Fwd Packet Length Mean", "Label"]
    cfm_rows = [
        ["one", "10.0.0.1", "1001", "10.0.0.2", "80", "6",
         "01/01/1970 12:00:01 AM", "1000000", "1", "1", "10", "10", "1", "10", "5", "5", "1", "5", "NeedManualLabel"],
        ["mixed", "10.0.0.1", "2001", "10.0.0.3", "80", "6",
         "01/01/1970 12:00:10 AM", "1000000", "1", "1", "10", "10", "1", "10", "5", "5", "1", "5", "NeedManualLabel"],
        ["too-many", "10.0.0.1", "3001", "10.0.0.4", "80", "6",
         "01/01/1970 12:00:20 AM", "2000000", "1", "1", "10", "10", "1", "10", "5", "5", "1", "5", "NeedManualLabel"],
    ]
    cfm_path = root / "cfm-output" / "capture.pcap_Flow.csv"
    with cfm_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(cfm_fields)
        writer.writerows(cfm_rows)

    output_json = tmp_path / "audit.json"
    output_csv = tmp_path / "mapped.csv"
    result = audit_capture(root, "fixture", output_json, output_csv,
                           include_destination_port=True)

    extraction = result["extraction"]
    assert extraction["cfm_rows"] == 3
    assert extraction["zeek_rows"] == 8
    assert extraction["mapped_rows"] == 1
    assert extraction["mapped_binary_label_counts"] == {"Benign": 1}
    assert extraction["mixed_label_or_detail_overlap"] == 1
    assert extraction["over_maximum_zeek_connection_count"] == 1
    assert extraction["cfm_label_column_values_ignored"] == {"NeedManualLabel": 3}
    with output_csv.open(newline="", encoding="utf-8") as stream:
        mapped = list(csv.DictReader(stream))
    assert len(mapped) == 1
    assert mapped[0]["label"] == "Benign"
    assert mapped[0]["zeek_uid_count"] == "2"
    assert mapped[0]["Dst Port"] == "80"
    assert extraction["e1_destination_port_included"] is True
    assert result["dataset"] == "IoT-23 v1"

    v2_result = audit_capture(root, "CTU-IoT-Malware-Capture-21-1",
                              tmp_path / "audit-v2.json", tmp_path / "mapped-v2.csv",
                              include_destination_port=True, dataset_version="v2")
    assert v2_result["dataset"] == "IoT-23 v2"
