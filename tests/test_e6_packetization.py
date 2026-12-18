from pathlib import Path
import struct
import sys

import pytest

scapy = pytest.importorskip("scapy")
from scapy.layers.inet import IP, TCP  # noqa: E402
from scapy.layers.l2 import Ether  # noqa: E402
from scapy.packet import Raw  # noqa: E402
from scapy.utils import rdpcap, wrpcap  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e6_packetization import (  # noqa: E402
    _payload_hashes,
    _tcp_payload_bytes,
    extract_pcapng_tcp_tuple,
    segment_tcp_payload_pcap,
)


def _block(block_type: int, body: bytes) -> bytes:
    assert len(body) % 4 == 0
    length = 12 + len(body)
    return struct.pack("<II", block_type, length) + body + struct.pack("<I", length)


def _pcapng_with_two_packets(path: Path) -> None:
    # Little-endian section, Ethernet interface, nanosecond timestamp resolution.
    shb = _block(0x0A0D0D0A, struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1))
    idb_body = struct.pack("<HHI", 1, 0, 65535)
    idb_body += struct.pack("<HHB3xHH", 9, 1, 9, 0, 0)
    idb = _block(1, idb_body)
    start = 1_739_196_620_248_795_000
    packets = [
        Ether() / IP(src="192.0.2.10", dst="192.0.2.53") /
        TCP(sport=42534, dport=445, seq=100, flags="PA") / Raw(b"request-bytes"),
        Ether() / IP(src="192.0.2.53", dst="192.0.2.10") /
        TCP(sport=445, dport=42534, seq=200, flags="PA") / Raw(b"response-bytes"),
    ]
    epbs = []
    for index, packet in enumerate(packets):
        frame = bytes(packet)
        timestamp = start + index * 735_000
        high, low = timestamp >> 32, timestamp & 0xFFFFFFFF
        body = struct.pack("<IIIII", 0, high, low, len(frame), len(frame))
        body += frame + (b"\0" * ((-len(frame)) % 4))
        epbs.append(_block(6, body))
    path.write_bytes(shb + idb + b"".join(epbs))


def _directional_streams(packets):
    streams = {}
    for packet in packets:
        tcp = packet[TCP]
        payload = bytes(tcp.payload)
        if payload:
            key = (packet[IP].src, int(tcp.sport), packet[IP].dst, int(tcp.dport))
            streams.setdefault(key, []).append((int(tcp.seq), payload))
    result = {}
    for key, segments in streams.items():
        segments.sort(key=lambda item: item[0])
        expected = segments[0][0]
        data = bytearray()
        for sequence, payload in segments:
            assert sequence == expected
            data.extend(payload)
            expected += len(payload)
        result[key] = bytes(data)
    return result


def test_extract_pcapng_respects_nanosecond_interface_resolution(tmp_path):
    source = tmp_path / "source.pcapng"
    output = tmp_path / "flow.pcap"
    _pcapng_with_two_packets(source)

    result = extract_pcapng_tcp_tuple(
        source, output,
        src_ip="192.0.2.10", src_port=42534,
        dst_ip="192.0.2.53", dst_port=445,
    )

    packets = rdpcap(str(output))
    assert result["selected_packets"] == 2
    assert result["packet_span_seconds"] == pytest.approx(0.000735, abs=1e-6)
    assert float(packets[0].time) == pytest.approx(1_739_196_620.248795, abs=1e-6)
    assert float(packets[1].time) == pytest.approx(1_739_196_620.249530, abs=1e-6)


def test_extract_pcapng_can_isolate_tuple_inside_cfm_time_window(tmp_path):
    source = tmp_path / "source.pcapng"
    output = tmp_path / "window.pcap"
    _pcapng_with_two_packets(source)

    result = extract_pcapng_tcp_tuple(
        source, output,
        src_ip="192.0.2.10", src_port=42534,
        dst_ip="192.0.2.53", dst_port=445,
        start_seconds=1_739_196_620.2494,
        end_seconds=1_739_196_620.2496,
    )

    packets = rdpcap(str(output))
    assert result["selected_packets"] == 1
    assert float(packets[0].time) == pytest.approx(1_739_196_620.249530, abs=1e-6)


def test_tcp_payload_segmentation_preserves_byte_stream_and_tuple(tmp_path):
    source = tmp_path / "source.pcap"
    output = tmp_path / "segmented.pcap"
    packets = [
        Ether() / IP(src="192.0.2.10", dst="192.0.2.53") /
        TCP(sport=42534, dport=445, seq=100, flags="PA") / Raw(b"request-payload"),
        Ether() / IP(src="192.0.2.53", dst="192.0.2.10") /
        TCP(sport=445, dport=42534, seq=200, flags="PA") / Raw(b"response-payload"),
    ]
    packets[0].time = 1_739_196_620.100000
    packets[1].time = 1_739_196_620.200000
    wrpcap(str(source), packets)

    result = segment_tcp_payload_pcap(
        source, output,
        src_ip="192.0.2.10", src_port=42534,
        dst_ip="192.0.2.53", dst_port=445,
    )

    segmented = rdpcap(str(output))
    assert result["source_packets"] == 2
    assert result["output_packets"] == 4
    assert result["payload_packets_segmented"] == 2
    assert _directional_streams(segmented) == _directional_streams(packets)
    assert all(packet[IP].len is not None and packet[TCP].chksum is not None
               for packet in segmented)
    assert [float(packet.time) for packet in segmented] == sorted(
        float(packet.time) for packet in segmented
    )


def test_tcp_segmentation_rejects_time_reordering(tmp_path):
    source = tmp_path / "source.pcap"
    output = tmp_path / "segmented.pcap"
    packets = [
        Ether() / IP(src="192.0.2.10", dst="192.0.2.53") /
        TCP(sport=42534, dport=445, seq=100, flags="PA") / Raw(b"first-payload"),
        Ether() / IP(src="192.0.2.53", dst="192.0.2.10") /
        TCP(sport=445, dport=42534, seq=200, flags="A"),
    ]
    packets[0].time = 1_739_196_620.100000
    packets[1].time = 1_739_196_620.100001
    wrpcap(str(source), packets)

    with pytest.raises(ValueError, match="reorder packets"):
        segment_tcp_payload_pcap(
            source, output,
            src_ip="192.0.2.10", src_port=42534,
            dst_ip="192.0.2.53", dst_port=445,
            intersegment_microseconds=2,
        )


def test_tcp_payload_logic_ignores_ethernet_padding(tmp_path):
    source = tmp_path / "source-padding.pcap"
    output = tmp_path / "segmented-padding.pcap"
    ack = (Ether() / IP(src="192.0.2.10", dst="192.0.2.53") /
           TCP(sport=42534, dport=445, seq=100, flags="RA") /
           Raw(load=b"\x00" * 6))
    ack[IP].len = 40
    ack.time = 1_739_196_620.100000
    reverse_ack = ack.copy()
    reverse_ack[IP].src, reverse_ack[IP].dst = reverse_ack[IP].dst, reverse_ack[IP].src
    reverse_ack[TCP].sport, reverse_ack[TCP].dport = 445, 42534
    reverse_ack[IP].len = 40
    reverse_ack.time = 1_739_196_620.300000
    request = ack.copy()
    request[TCP].flags = "PA"
    request[TCP].seq = 100
    request[TCP].remove_payload()
    request.add_payload(Raw(b"request-data"))
    del request[IP].len
    request.time = 1_739_196_620.200000
    response = reverse_ack.copy()
    response[TCP].flags = "PA"
    response[TCP].seq = 200
    response[TCP].remove_payload()
    response.add_payload(Raw(b"response-data"))
    del response[IP].len
    response.time = 1_739_196_620.400000
    wrpcap(str(source), [ack, request, reverse_ack, response])
    captured = rdpcap(str(source))[0]

    assert len(bytes(captured[TCP].payload)) == 6
    assert _tcp_payload_bytes(captured) == b""
    assert _payload_hashes([captured]) == {}

    result = segment_tcp_payload_pcap(
        source, output,
        src_ip="192.0.2.10", src_port=42534,
        dst_ip="192.0.2.53", dst_port=445,
    )

    assert result["payload_packets_segmented"] == 2
    assert result["source_packets"] == 4
    assert result["output_packets"] == 6


def test_payload_stream_fingerprint_reassembles_retransmission_and_checks_overlap():
    first = Ether() / IP(src="192.0.2.10", dst="192.0.2.53") / TCP(sport=1, dport=2, seq=100) / Raw(b"abc")
    duplicate = first.copy()
    second = first.copy()
    second[TCP].seq = 103
    second[TCP].remove_payload()
    second.add_payload(Raw(b"def"))

    canonical = _payload_hashes([first, second])
    with_retransmission = _payload_hashes([first, duplicate, second])
    assert with_retransmission == canonical

    conflicting = first.copy()
    conflicting[TCP].remove_payload()
    conflicting.add_payload(Raw(b"xyz"))
    with pytest.raises(ValueError, match="overlapping TCP payload"):
        _payload_hashes([first, conflicting])
