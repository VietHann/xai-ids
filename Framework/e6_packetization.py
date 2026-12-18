"""Packetization-preserving TCP payload split controls for E6 flow tests.

This module only creates paired packet traces. It does not label generated rows,
choose an alert, or explain a generated variant.
"""
from __future__ import annotations

import ipaddress
import hashlib
import math
from pathlib import Path
import struct
from typing import Iterable

from scapy.layers.inet import IP, TCP
from scapy.packet import Packet, Padding, Raw
from scapy.utils import rdpcap, wrpcap

PCAPNG_SHB = 0x0A0D0D0A
PCAPNG_IDB = 1
PCAPNG_EPB = 6
DLT_EN10MB = 1


def _ethernet_ipv4_tcp_tuple(frame: bytes) -> tuple[str, int, str, int] | None:
    if len(frame) < 14:
        return None
    ethertype = int.from_bytes(frame[12:14], "big")
    offset = 14
    if ethertype in (0x8100, 0x88A8, 0x9100):
        if len(frame) < 18:
            return None
        ethertype = int.from_bytes(frame[16:18], "big")
        offset = 18
    if ethertype != 0x0800 or len(frame) < offset + 20:
        return None
    first = frame[offset]
    if first >> 4 != 4:
        return None
    ip_header_len = (first & 0x0F) * 4
    if ip_header_len < 20 or len(frame) < offset + ip_header_len + 20:
        return None
    flags_fragment = int.from_bytes(frame[offset + 6:offset + 8], "big")
    if flags_fragment & 0x3FFF:
        return None
    if frame[offset + 9] != 6:
        return None
    src_ip = str(ipaddress.IPv4Address(frame[offset + 12:offset + 16]))
    dst_ip = str(ipaddress.IPv4Address(frame[offset + 16:offset + 20]))
    tcp_offset = offset + ip_header_len
    src_port, dst_port = struct.unpack_from("!HH", frame, tcp_offset)
    return src_ip, src_port, dst_ip, dst_port


def extract_pcapng_tcp_tuple(
    source: Path,
    destination: Path,
    *,
    src_ip: str,
    src_port: int,
    dst_ip: str,
    dst_port: int,
    start_seconds: float | None = None,
    end_seconds: float | None = None,
    time_tolerance_seconds: float = 0.0,
) -> dict:
    """Extract one IPv4/TCP five-tuple from pcapng into microsecond classic PCAP.

    Enhanced Packet Blocks are decoded with each interface's declared timestamp
    resolution and offset. This avoids relabeling nanosecond ticks as microseconds.
    """
    source, destination = Path(source), Path(destination)
    if (start_seconds is None) != (end_seconds is None):
        raise ValueError("start_seconds and end_seconds must be supplied together")
    if (start_seconds is not None and
            (not math.isfinite(start_seconds) or not math.isfinite(end_seconds)
             or end_seconds < start_seconds)):
        raise ValueError("packet time window must be finite and ordered")
    if not math.isfinite(time_tolerance_seconds) or time_tolerance_seconds < 0:
        raise ValueError("time_tolerance_seconds must be finite and nonnegative")
    wanted = {
        (str(ipaddress.IPv4Address(src_ip)), int(src_port),
         str(ipaddress.IPv4Address(dst_ip)), int(dst_port)),
        (str(ipaddress.IPv4Address(dst_ip)), int(dst_port),
         str(ipaddress.IPv4Address(src_ip)), int(src_port)),
    }
    if any(not 0 <= port <= 65535 for port in (src_port, dst_port)):
        raise ValueError("TCP ports must be in the range 0–65535")
    data = source.read_bytes()
    offset = 0
    endian: str | None = None
    interfaces: list[dict] = []
    selected: list[tuple[int, int, bytes, int]] = []
    linktypes: set[int] = set()
    blocks_seen = 0
    while offset < len(data):
        if data[offset:offset + 4] == bytes.fromhex("0a0d0d0a"):
            bom = data[offset + 8:offset + 12]
            endian = ("<" if bom == bytes.fromhex("4d3c2b1a") else
                      ">" if bom == bytes.fromhex("1a2b3c4d") else None)
            if endian is None:
                raise ValueError(f"unknown pcapng byte order marker: {bom.hex()}")
            interfaces = []
        if endian is None:
            raise ValueError("pcapng section header is missing")
        block_type, block_len = struct.unpack_from(endian + "II", data, offset)
        if block_len < 12 or block_len % 4 or offset + block_len > len(data):
            raise ValueError(f"invalid pcapng block length {block_len} at offset {offset}")
        body = data[offset + 8:offset + block_len - 4]
        blocks_seen += 1
        if block_type == PCAPNG_IDB:
            linktype, _reserved, snaplen = struct.unpack_from(endian + "HHI", body, 0)
            ts_resolution = 10**6
            ts_offset = 0
            pos = 8
            while pos + 4 <= len(body):
                code, length = struct.unpack_from(endian + "HH", body, pos)
                pos += 4
                if code == 0:
                    break
                value = body[pos:pos + length]
                if len(value) != length:
                    raise ValueError("truncated pcapng interface option")
                if code == 9 and length == 1:
                    exponent = value[0]
                    ts_resolution = (2 ** (exponent & 0x7F) if exponent & 0x80
                                     else 10 ** exponent)
                elif code == 14 and length == 8:
                    ts_offset = struct.unpack(endian + "q", value)[0]
                pos += (length + 3) & ~3
            interfaces.append({"linktype": linktype, "snaplen": snaplen,
                               "ts_resolution": ts_resolution, "ts_offset": ts_offset})
            linktypes.add(linktype)
        elif block_type == PCAPNG_EPB:
            interface_id, high, low, caplen, origlen = struct.unpack_from(
                endian + "IIIII", body, 0
            )
            if interface_id >= len(interfaces):
                raise ValueError(f"pcapng packet refers to unknown interface {interface_id}")
            packet = body[20:20 + caplen]
            if len(packet) != caplen:
                raise ValueError("truncated pcapng packet block")
            if _ethernet_ipv4_tcp_tuple(packet) not in wanted:
                offset += block_len
                continue
            iface = interfaces[interface_id]
            if iface["linktype"] != DLT_EN10MB:
                raise ValueError("selected TCP flow is not Ethernet encapsulated")
            ticks = (high << 32) | low
            timestamp = iface["ts_offset"] + ticks / iface["ts_resolution"]
            if (start_seconds is not None and
                    not (start_seconds - time_tolerance_seconds <= timestamp
                         <= end_seconds + time_tolerance_seconds)):
                offset += block_len
                continue
            seconds = math.floor(timestamp)
            microseconds = round((timestamp - seconds) * 1_000_000)
            if microseconds >= 1_000_000:
                seconds += 1
                microseconds -= 1_000_000
            selected.append((seconds, microseconds, packet, origlen))
        offset += block_len
    if not selected:
        raise ValueError("the requested TCP five-tuple was not found")
    if linktypes != {DLT_EN10MB}:
        raise ValueError(f"expected one Ethernet link type, found {sorted(linktypes)}")
    selected.sort(key=lambda item: (item[0], item[1]))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as stream:
        stream.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 262144, DLT_EN10MB))
        for seconds, microseconds, packet, original_len in selected:
            stream.write(struct.pack("<IIII", seconds, microseconds, len(packet), original_len))
            stream.write(packet)
    duration = (selected[-1][0] - selected[0][0]
                + (selected[-1][1] - selected[0][1]) / 1_000_000)
    return {"pcapng_blocks": blocks_seen, "selected_packets": len(selected),
            "linktype": DLT_EN10MB, "timestamp_resolution": "microsecond output",
            "start_seconds": selected[0][0] + selected[0][1] / 1_000_000,
            "end_seconds": selected[-1][0] + selected[-1][1] / 1_000_000,
            "packet_span_seconds": duration, "output_bytes": destination.stat().st_size}


def _tuple(packet: Packet) -> tuple[str, int, str, int]:
    if IP not in packet or TCP not in packet:
        raise ValueError("packetization requires IPv4/TCP packets only")
    ip, tcp = packet[IP], packet[TCP]
    if int(ip.frag or 0) != 0 or (int(ip.flags or 0) & 1):
        raise ValueError("fragmented IPv4 packets are not supported")
    return str(ip.src), int(tcp.sport), str(ip.dst), int(tcp.dport)


def _tcp_payload_bytes(packet: Packet) -> bytes:
    """Return bytes covered by the IPv4 and TCP length fields, excluding L2 padding."""
    if IP not in packet or TCP not in packet:
        raise ValueError("TCP payload parsing requires IPv4/TCP packets")
    ip, tcp = packet[IP], packet[TCP]
    ip_header_len = int(ip.ihl or 5) * 4
    tcp_header_len = int(tcp.dataofs or 5) * 4
    if ip.len is None and Padding in packet:
        raise ValueError("IPv4 total length is required to distinguish payload from link padding")
    ip_total_len = int(ip.len) if ip.len is not None else len(bytes(ip))
    payload_len = ip_total_len - ip_header_len - tcp_header_len
    if payload_len < 0:
        raise ValueError("IPv4 total length is shorter than its IP/TCP headers")
    payload = bytes(tcp.payload)
    if len(payload) < payload_len:
        raise ValueError("captured TCP payload is shorter than the IPv4 total length")
    # Scapy may expose Ethernet padding as bytes under TCP.payload even though
    # IPv4 total length excludes it. Never include those bytes in a stream hash
    # or turn them into TCP payload during segmentation.
    return payload[:payload_len]


def _payload_hashes(packets: Iterable[Packet]) -> dict[str, str]:
    streams: dict[tuple[str, int, str, int], list[tuple[int, bytes]]] = {}
    for packet in packets:
        tcp = packet[TCP]
        payload = _tcp_payload_bytes(packet)
        if payload:
            streams.setdefault(_tuple(packet), []).append((int(tcp.seq), payload))
    fingerprints = {}
    for key, segments in sorted(streams.items()):
        origin = segments[0][0]
        relative = []
        for sequence, payload in segments:
            offset = (sequence - origin) & 0xFFFFFFFF
            if offset >= 0x80000000:
                offset -= 0x100000000
            relative.append((offset, payload))
        shift = min(offset for offset, _payload in relative)
        ordered = sorted((offset - shift, payload) for offset, payload in relative)
        chunks: list[tuple[int, bytes]] = []
        chunk_start: int | None = None
        stream = bytearray()
        cursor = 0
        for offset, payload in ordered:
            if chunk_start is None:
                chunk_start = offset
                stream.extend(payload)
                cursor = offset + len(payload)
                continue
            if offset > cursor:
                chunks.append((chunk_start, bytes(stream)))
                chunk_start = offset
                stream = bytearray(payload)
                cursor = offset + len(payload)
                continue
            overlap = cursor - offset
            if overlap > 0:
                overlap_len = min(overlap, len(payload))
                existing_start = offset - chunk_start
                if stream[existing_start:existing_start + overlap_len] != payload[:overlap_len]:
                    raise ValueError("overlapping TCP payload sequence ranges contain different bytes")
            if len(payload) > overlap:
                stream.extend(payload[max(overlap, 0):])
                cursor = offset + len(payload)
        if chunk_start is not None:
            chunks.append((chunk_start, bytes(stream)))
        digest = hashlib.sha256()
        for offset, payload in chunks:
            digest.update(struct.pack("!Q", offset))
            digest.update(struct.pack("!Q", len(payload)))
            digest.update(payload)
        fingerprints["|".join(map(str, key))] = digest.hexdigest()
    return fingerprints


def segment_tcp_payload_pcap(
    source: Path,
    destination: Path,
    *,
    src_ip: str,
    src_port: int,
    dst_ip: str,
    dst_port: int,
    segments_per_payload: int = 2,
    intersegment_microseconds: int = 1,
) -> dict:
    """Split each nonempty payload while preserving the directional TCP byte streams."""
    if segments_per_payload < 2:
        raise ValueError("segments_per_payload must be at least 2")
    if intersegment_microseconds < 1:
        raise ValueError("intersegment_microseconds must be positive")
    source, destination = Path(source), Path(destination)
    packets = list(rdpcap(str(source)))
    if len(packets) < 2:
        raise ValueError("flow capture must contain at least two packets")
    wanted = {
        (str(ipaddress.IPv4Address(src_ip)), int(src_port),
         str(ipaddress.IPv4Address(dst_ip)), int(dst_port)),
        (str(ipaddress.IPv4Address(dst_ip)), int(dst_port),
         str(ipaddress.IPv4Address(src_ip)), int(src_port)),
    }
    for packet in packets:
        if _tuple(packet) not in wanted:
            raise ValueError("flow PCAP contains a packet outside the requested tuple")
        if int(packet[TCP].urgptr or 0) != 0 or (int(packet[TCP].flags) & 0x20):
            raise ValueError("urgent TCP data is not supported")
    original_hashes = _payload_hashes(packets)
    if not original_hashes:
        raise ValueError("flow has no TCP payload to segment")
    output: list[Packet] = []
    payload_packet_count = 0
    for index, packet in enumerate(packets):
        tcp = packet[TCP]
        payload = _tcp_payload_bytes(packet)
        if not payload:
            output.append(packet.copy())
            continue
        payload_packet_count += 1
        chunks = [payload[len(payload) * i // segments_per_payload:
                          len(payload) * (i + 1) // segments_per_payload]
                  for i in range(segments_per_payload)]
        if any(not chunk for chunk in chunks):
            raise ValueError("payload is too short for the requested segment count")
        gap = intersegment_microseconds / 1_000_000
        if index + 1 < len(packets) and float(packet.time) + (len(chunks) - 1) * gap >= float(packets[index + 1].time):
            raise ValueError("intersegment delay would reorder packets in the captured flow")
        sequence_offset = 0
        for part_index, chunk in enumerate(chunks):
            candidate = packet.copy()
            candidate[TCP].seq = (int(tcp.seq) + sequence_offset) & 0xFFFFFFFF
            if part_index < len(chunks) - 1:
                candidate[TCP].flags = int(candidate[TCP].flags) & ~0x08  # PSH only on final segment
            del candidate[IP].len
            del candidate[IP].chksum
            del candidate[TCP].chksum
            candidate[TCP].remove_payload()
            candidate.add_payload(Raw(load=chunk))
            candidate.time = float(packet.time) + part_index * gap
            reparsed = type(packet)(bytes(candidate))
            reparsed.time = candidate.time
            output.append(reparsed)
            sequence_offset += len(chunk)
    if _payload_hashes(output) != original_hashes:
        raise ValueError("TCP payload byte streams changed during segmentation")
    if any(float(a.time) > float(b.time) for a, b in zip(output, output[1:])):
        raise ValueError("segmentation produced a non-monotonic packet timeline")
    destination.parent.mkdir(parents=True, exist_ok=True)
    wrpcap(str(destination), output)
    return {"source_packets": len(packets), "output_packets": len(output),
            "payload_packets_segmented": payload_packet_count,
            "segments_per_payload": segments_per_payload,
            "intersegment_microseconds": intersegment_microseconds,
            "payload_sha256_by_direction": original_hashes,
            "output_bytes": destination.stat().st_size}
