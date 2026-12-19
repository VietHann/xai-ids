import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_iomt_protocol_zero_mismatch as audit


def ipv4_packet(protocol, source="10.10.10.252", destination="10.10.10.249"):
    src = bytes(map(int, source.split(".")))
    dst = bytes(map(int, destination.split(".")))
    return bytes([0x45, 0, 0, 20, 0, 0, 0, 0, 64, protocol, 0, 0]) + src + dst


def write_pcap(path, packets, linktype=101):
    with path.open("wb") as stream:
        stream.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, linktype))
        for index, packet in enumerate(packets):
            stream.write(struct.pack("<IIII", index, 0, len(packet), len(packet)))
            stream.write(packet)


def test_raw_pcap_protocol_fields_are_counted_and_zero_is_visible(tmp_path):
    path = tmp_path / "raw.pcap"
    write_pcap(path, [ipv4_packet(6), ipv4_packet(1), ipv4_packet(17)])

    result = audit.read_pcap_counts(path, {"10.10.10.252", "10.10.10.249"})

    assert result["linktype"] == 101
    assert result["packets"] == 3
    assert result["ip_protocol_counts"] == {"1": 1, "6": 1, "17": 1}
    assert result["protocol_zero_packets"] == 0
    assert sum(map(int, result["target_endpoint_pair_protocol_counts"].values())) == 3


def test_raw_pcap_audit_rejects_non_raw_linktype(tmp_path):
    path = tmp_path / "ethernet.pcap"
    write_pcap(path, [ipv4_packet(6)], linktype=1)

    try:
        audit.read_pcap_counts(path, set())
    except ValueError as exc:
        assert "LINKTYPE_RAW" in str(exc)
    else:
        raise AssertionError("expected non-raw linktype rejection")


def test_protocol_zero_csv_summary_omits_flow_addresses(tmp_path):
    path = tmp_path / "flows.csv"
    path.write_text(
        "Flow ID,Src IP,Src Port,Dst IP,Dst Port,Protocol,Timestamp,Flow Duration,"
        "Total Fwd Packet,Total Bwd packets,Total Length of Fwd Packet,Total Length of Bwd Packet\n"
        "one,10.10.10.252,0,10.10.10.249,0,0,t0,10,4,5,0,0\n",
        encoding="utf-8",
    )

    summary, endpoints = audit.summarize_protocol_zero_rows(path)

    assert summary["rows"] == 1
    assert summary["src_port_zero_rows"] == summary["dst_port_zero_rows"] == 1
    assert summary["fwd_packet_count_min_max"] == [4.0, 4.0]
    assert summary["bwd_packet_count_min_max"] == [5.0, 5.0]
    assert summary["fwd_bytes_min_max"] == summary["bwd_bytes_min_max"] == [0.0, 0.0]
    assert endpoints == {"10.10.10.252", "10.10.10.249"}
    assert "10.10.10.252" not in str(summary)
