import struct

import pytest

from scripts.audit_e6_genis_packetization_noop import audit, read_pcap_records


def write_pcap(path, *, seconds=10, frame=b"\x00\x01\x02\x03"):
    header = struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    packet = struct.pack("<IIII", seconds, 250_000, len(frame), len(frame)) + frame
    path.write_bytes(header + packet)


def test_read_pcap_records_preserves_timestamp_and_frame(tmp_path):
    path = tmp_path / "one.pcap"
    write_pcap(path)

    metadata, records = read_pcap_records(path)

    assert metadata == {
        "version": "2.4",
        "timestamp_precision": "microsecond",
        "snaplen": 65535,
        "linktype": 1,
    }
    assert records == [(10, 250_000, 4, b"\x00\x01\x02\x03")]


def test_noop_audit_accepts_identical_pcap_records_and_cfm_outputs(tmp_path):
    originals = tmp_path / "original"
    roundtrips = tmp_path / "roundtrip"
    original_cfm = tmp_path / "original-cfm"
    roundtrip_cfm = tmp_path / "roundtrip-cfm"
    for directory in (originals, roundtrips, original_cfm, roundtrip_cfm):
        directory.mkdir()
    write_pcap(originals / "flow.pcap")
    write_pcap(roundtrips / "flow.pcap")
    for directory in (original_cfm, roundtrip_cfm):
        (directory / "flow.pcap_Flow.csv").write_text("Flow ID,Label\n1,Benign\n")

    result = audit(originals, roundtrips, original_cfm, roundtrip_cfm)

    assert result["status"] == "passed_noop_pcap_and_cfm_identity"
    assert result["counts"] == {
        "pcap_pairs": 1,
        "packet_records": 1,
        "identical_packet_record_pairs": 1,
        "byte_identical_cfm_output_pairs": 1,
    }


def test_noop_audit_rejects_changed_packet_timestamp(tmp_path):
    originals = tmp_path / "original"
    roundtrips = tmp_path / "roundtrip"
    original_cfm = tmp_path / "original-cfm"
    roundtrip_cfm = tmp_path / "roundtrip-cfm"
    for directory in (originals, roundtrips, original_cfm, roundtrip_cfm):
        directory.mkdir()
    write_pcap(originals / "flow.pcap", seconds=10)
    write_pcap(roundtrips / "flow.pcap", seconds=11)

    with pytest.raises(ValueError, match="changed packet bytes/timestamps"):
        audit(originals, roundtrips, original_cfm, roundtrip_cfm)
