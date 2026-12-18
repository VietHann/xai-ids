import ipaddress
import struct

from Framework.e6_iot23_classic_pcap import extract_candidate_pcaps


def _tcp_frame(src_port, dst_port, payload=b"data", src="192.0.2.1", dst="198.51.100.2"):
    tcp = struct.pack("!HHIIHHHH", src_port, dst_port, 1, 0, 5 << 12, 65535, 0, 0) + payload
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(tcp), 7, 0, 64, 6, 0,
                     ipaddress.IPv4Address(src).packed,
                     ipaddress.IPv4Address(dst).packed)
    ethernet = bytes.fromhex("00112233445566778899aabb0800")
    return ethernet + ip + tcp


def _write_pcap(path, packets):
    with path.open("wb") as stream:
        stream.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
        for seconds, frame in packets:
            stream.write(struct.pack("<IIII", seconds, 123456, len(frame), len(frame)))
            stream.write(frame)


def test_classic_pcap_extractor_preserves_matching_records_and_payload_stats(tmp_path):
    capture = tmp_path / "capture.pcap"
    matching = _tcp_frame(41000, 80, b"hello")
    reverse = _tcp_frame(80, 41000, b"world", src="198.51.100.2", dst="192.0.2.1")
    other = _tcp_frame(42000, 80, b"ignore")
    _write_pcap(capture, [(100, matching), (101, reverse), (100, other), (110, matching)])
    candidate = {
        "selection_key_sha256": "abc123",
        "tuple": {"src_ip": "192.0.2.1", "src_port": 41000,
                  "dst_ip": "198.51.100.2", "dst_port": 80},
        "flow_start_seconds": 100.0,
        "flow_duration_seconds": 1.0,
    }

    receipt = extract_candidate_pcaps(capture, tmp_path / "out", [candidate])

    result = receipt["candidates"]["abc123"]
    assert result["selected_packets"] == 2
    assert result["tcp_payload_packets"] == 2
    assert result["payload_bytes"] == 10
    extracted = (tmp_path / "out" / "abc123.pcap").read_bytes()
    assert extracted[24 + 16:24 + 16 + len(matching)] == matching
    assert extracted.count(matching) == 1
    assert extracted.count(reverse) == 1


def test_classic_pcap_extractor_rejects_non_ethernet_capture(tmp_path):
    capture = tmp_path / "capture.pcap"
    candidate = {
        "selection_key_sha256": "abc123",
        "tuple": {"src_ip": "192.0.2.1", "src_port": 41000,
                  "dst_ip": "198.51.100.2", "dst_port": 80},
        "flow_start_seconds": 100.0,
        "flow_duration_seconds": 1.0,
    }
    capture.write_bytes(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 101))

    try:
        extract_candidate_pcaps(capture, tmp_path / "out", [candidate])
    except ValueError as exc:
        assert "Ethernet" in str(exc)
    else:
        raise AssertionError("non-Ethernet PCAP must be rejected")
