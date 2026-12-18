"""One-pass, tuple-and-time extraction from a classic Ethernet PCAP."""
from __future__ import annotations

import ipaddress
import math
from pathlib import Path
import struct


_MAGICS = {
    b"\xd4\xc3\xb2\xa1": ("<", 1_000_000),
    b"\xa1\xb2\xc3\xd4": (">", 1_000_000),
    b"\x4d\x3c\xb2\xa1": ("<", 1_000_000_000),
    b"\xa1\xb2\x3c\x4d": (">", 1_000_000_000),
}


def _packet_ipv4_tcp(frame: bytes) -> tuple[tuple[str, int, str, int], int] | None:
    if len(frame) < 14:
        return None
    ether_type, offset = int.from_bytes(frame[12:14], "big"), 14
    while ether_type in (0x8100, 0x88A8, 0x9100):
        if len(frame) < offset + 4:
            return None
        ether_type = int.from_bytes(frame[offset + 2:offset + 4], "big")
        offset += 4
    if ether_type != 0x0800 or len(frame) < offset + 20:
        return None
    ip = frame[offset:]
    if ip[0] >> 4 != 4:
        return None
    ip_header_len = (ip[0] & 0x0F) * 4
    if ip_header_len < 20 or len(ip) < ip_header_len or ip[9] != 6:
        return None
    frag = int.from_bytes(ip[6:8], "big")
    if frag & 0x3FFF:
        return None
    if len(ip) < ip_header_len + 20:
        return None
    tcp_offset = ip_header_len
    tcp_header_len = (ip[tcp_offset + 12] >> 4) * 4
    if tcp_header_len < 20 or len(ip) < tcp_offset + tcp_header_len:
        return None
    total_len = int.from_bytes(ip[2:4], "big")
    if total_len < ip_header_len + tcp_header_len:
        return None
    src = str(ipaddress.IPv4Address(ip[12:16]))
    dst = str(ipaddress.IPv4Address(ip[16:20]))
    sport, dport = struct.unpack_from("!HH", ip, tcp_offset)
    return (src, sport, dst, dport), total_len - ip_header_len - tcp_header_len


def extract_candidate_pcaps(source: Path, output_dir: Path, candidates: list[dict], *,
                            guard_before_seconds: float = 1.01,
                            guard_after_seconds: float = 1.51) -> dict:
    """Extract every candidate in one pass, preserving source packet records.

    A candidate is a selector-manifest row with a unique ``selection_key_sha256``,
    ``tuple`` and ``flow_start_seconds``/``flow_duration_seconds``. Its window
    is widened by the frozen guards to accommodate flow-start timestamp rounding.
    Overlapping same-tuple windows must already have been rejected by the selector.
    """
    if not (math.isfinite(guard_before_seconds) and guard_before_seconds >= 0
            and math.isfinite(guard_after_seconds) and guard_after_seconds >= 0):
        raise ValueError("time guards must be finite and nonnegative")
    source, output_dir = Path(source), Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    by_tuple: dict[tuple[str, int, str, int], list[dict]] = {}
    stats: dict[str, dict] = {}
    paths: dict[str, Path] = {}
    for row in candidates:
        cid = row["selection_key_sha256"]
        item = row["tuple"]
        left = (item["src_ip"], int(item["src_port"]))
        right = (item["dst_ip"], int(item["dst_port"]))
        key = (*left, *right)
        reverse = (*right, *left)
        start = float(row["flow_start_seconds"])
        end = start + float(row["flow_duration_seconds"])
        path = output_dir / f"{cid}.pcap"
        if path.exists():
            raise FileExistsError(f"refusing to overwrite extracted candidate: {path}")
        paths[cid] = path
        stats[cid] = {"selected_packets": 0, "tcp_payload_packets": 0,
                      "payload_bytes": 0, "path": str(path)}
        spec = {"id": cid, "start": start - guard_before_seconds,
                "end": end + guard_after_seconds}
        by_tuple.setdefault(key, []).append(spec)
        if reverse != key:
            by_tuple.setdefault(reverse, []).append(spec)

    with source.open("rb") as stream:
        global_header = stream.read(24)
        if len(global_header) != 24 or global_header[:4] not in _MAGICS:
            raise ValueError("input is not a supported classic PCAP")
        endian, resolution = _MAGICS[global_header[:4]]
        major, minor, _zone, _sigfigs, snaplen, network = struct.unpack(
            endian + "HHIIII", global_header[4:]
        )
        if (major, minor) != (2, 4):
            raise ValueError(f"unsupported PCAP version {major}.{minor}")
        if network != 1:
            raise ValueError(f"expected Ethernet link type 1, found {network}")
        handles = {}
        try:
            for cid, path in paths.items():
                handles[cid] = path.open("wb")
                handles[cid].write(global_header)
            while True:
                record = stream.read(16)
                if not record:
                    break
                if len(record) != 16:
                    raise ValueError("truncated PCAP packet header")
                sec, fraction, caplen, origlen = struct.unpack(endian + "IIII", record)
                if caplen > snaplen or caplen > 16 * 1024 * 1024:
                    raise ValueError(f"invalid PCAP captured length {caplen}")
                packet = stream.read(caplen)
                if len(packet) != caplen:
                    raise ValueError("truncated PCAP packet")
                parsed = _packet_ipv4_tcp(packet)
                if parsed is None:
                    continue
                tuple_key, payload_bytes = parsed
                matches = by_tuple.get(tuple_key, ())
                if not matches:
                    continue
                timestamp = sec + fraction / resolution
                for spec in matches:
                    if spec["start"] <= timestamp <= spec["end"]:
                        cid = spec["id"]
                        handles[cid].write(record)
                        handles[cid].write(packet)
                        counts = stats[cid]
                        counts["selected_packets"] += 1
                        if payload_bytes > 0:
                            counts["tcp_payload_packets"] += 1
                            counts["payload_bytes"] += payload_bytes
        finally:
            for handle in handles.values():
                handle.close()

    return {
        "source": str(source), "source_bytes": source.stat().st_size,
        "pcap_version": f"{major}.{minor}", "linktype": network,
        "timestamp_resolution_per_second": resolution,
        "guard_before_seconds": guard_before_seconds,
        "guard_after_seconds": guard_after_seconds,
        "candidates": stats,
    }
