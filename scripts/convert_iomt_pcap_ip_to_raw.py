#!/usr/bin/env python3
"""Convert the ten pinned IoMT PCAPs to timestamp-preserving raw-IP PCAPs.

Only the link-layer encapsulation is removed. IPv4/IPv6 bytes are copied
unchanged; non-IP records are counted and omitted before CICFlowMeter runs.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Framework"))
from genis_cfm_join import sha256  # noqa: E402


PCAP_NSEC_MAGIC = b"\x4d\x3c\xb2\xa1"
PCAP_NSEC_GLOBAL = struct.pack("<IHHIIII", 0xA1B23C4D, 2, 4, 0, 0, 262144, 101)
SLL2 = 276
ETHERNET = 1
# LINKTYPE_RAW is 101 in the on-disk PCAP registry. Some libpcap APIs map
# that savefile value to a platform-specific DLT_RAW (commonly 12).
RAW_IP = 101
IPV4 = 0x0800
IPV6 = 0x86DD
VLAN_TYPES = {0x8100, 0x88A8, 0x9100}


class ConversionError(ValueError):
    pass


def _ip_payload(packet: bytes, linktype: int) -> tuple[bytes | None, str, int]:
    """Return IP bytes, disposition, and stripped link-header byte count."""
    if linktype == SLL2:
        if len(packet) < 20:
            return None, "truncated_sll2_header", 0
        protocol = int.from_bytes(packet[0:2], "big")
        reserved = int.from_bytes(packet[2:4], "big")
        address_length = packet[11]
        if reserved != 0 or address_length > 8:
            return None, "malformed_sll2_header", 0
        if protocol not in {IPV4, IPV6}:
            return None, f"non_ip_ethertype_{protocol:04x}", 20
        return packet[20:], "ip", 20
    if linktype == ETHERNET:
        if len(packet) < 14:
            return None, "truncated_ethernet_header", 0
        protocol = int.from_bytes(packet[12:14], "big")
        offset = 14
        while protocol in VLAN_TYPES:
            if len(packet) < offset + 4:
                return None, "truncated_vlan_header", 0
            protocol = int.from_bytes(packet[offset + 2:offset + 4], "big")
            offset += 4
        if protocol not in {IPV4, IPV6}:
            return None, f"non_ip_ethertype_{protocol:04x}", offset
        return packet[offset:], "ip", offset
    if linktype == RAW_IP:
        if not packet:
            return None, "empty_raw_packet", 0
        version = packet[0] >> 4
        if version not in {4, 6}:
            return None, f"non_ip_raw_version_{version}", 0
        return packet, "ip", 0
    raise ConversionError(f"Unsupported PCAP linktype {linktype}; expected Ethernet, SLL2, or raw IP")


def _write_ip_record(out, ts_ns: int, wirelen: int, captured: bytes,
                     stripped: int, counts: Counter) -> None:
    if not captured:
        counts["empty_ip_payload"] += 1
        return
    version = captured[0] >> 4
    if version not in {4, 6}:
        counts["ethertype_payload_version_mismatch"] += 1
        return
    sec, nsec = divmod(ts_ns, 1_000_000_000)
    raw_wirelen = max(0, wirelen - stripped)
    raw_caplen = len(captured)
    out.write(struct.pack("<IIII", sec, nsec, raw_caplen, raw_wirelen))
    out.write(captured)
    counts[f"ipv{version}_records"] += 1
    counts["included_records"] += 1
    counts["included_captured_bytes"] += raw_caplen
    counts["included_wire_bytes"] += raw_wirelen


def _classic_pcap(src: Path, out, counts: Counter) -> dict:
    with src.open("rb") as f:
        gh = f.read(24)
        if len(gh) != 24:
            raise ConversionError(f"Truncated PCAP global header: {src.name}")
        magic = gh[:4]
        magics = {
            b"\xd4\xc3\xb2\xa1": ("<", 1_000),
            b"\xa1\xb2\xc3\xd4": (">", 1_000),
            b"\x4d\x3c\xb2\xa1": ("<", 1),
            b"\xa1\xb2\x3c\x4d": (">", 1),
        }
        if magic not in magics:
            raise ConversionError(f"Unsupported classic PCAP magic: {src.name}")
        order, nanos_per_fraction = magics[magic]
        major, minor, _, _, snaplen, network = struct.unpack(f"{order}HHIIII", gh[4:24])
        if (major, minor) != (2, 4):
            raise ConversionError(f"Unsupported PCAP version {major}.{minor}: {src.name}")
        linktype = network & 0xFFFF
        while True:
            rh = f.read(16)
            if not rh:
                break
            if len(rh) != 16:
                raise ConversionError(f"Truncated PCAP record header: {src.name}")
            sec, fraction, caplen, wirelen = struct.unpack(f"{order}IIII", rh)
            packet = f.read(caplen)
            if len(packet) != caplen:
                raise ConversionError(f"Truncated PCAP packet body: {src.name}")
            counts["input_records"] += 1
            counts[f"input_linktype_{linktype}"] += 1
            payload, disposition, stripped = _ip_payload(packet, linktype)
            if payload is None:
                counts[disposition] += 1
                continue
            counts["input_captured_bytes"] += caplen
            _write_ip_record(out, sec * 1_000_000_000 + fraction * nanos_per_fraction,
                             wirelen, payload, stripped, counts)
        return {"container": "classic_pcap", "byte_order": "little" if order == "<" else "big",
                "timestamp_source_resolution": "nanoseconds" if nanos_per_fraction == 1 else "microseconds",
                "input_linktypes": sorted({int(k.rsplit("_", 1)[1]) for k in counts if k.startswith("input_linktype_")})}


def _options(data: bytes, order: str) -> dict[int, list[bytes]]:
    result: dict[int, list[bytes]] = {}
    offset = 0
    while offset + 4 <= len(data):
        code, length = struct.unpack(f"{order}HH", data[offset:offset + 4])
        offset += 4
        if code == 0:
            if length != 0:
                raise ConversionError("Malformed PCAPNG end-of-options marker")
            break
        if offset + length > len(data):
            raise ConversionError("Truncated PCAPNG option")
        result.setdefault(code, []).append(data[offset:offset + length])
        offset += (length + 3) & ~3
    return result


def _pcapng(src: Path, out, counts: Counter) -> dict:
    interfaces: list[dict] = []
    order = None
    sections = 0
    with src.open("rb") as f:
        while True:
            head = f.read(8)
            if not head:
                break
            if len(head) != 8:
                raise ConversionError(f"Truncated PCAPNG block header: {src.name}")
            raw_type, raw_len = head[:4], head[4:8]
            is_shb = raw_type == b"\x0a\x0d\x0d\x0a"
            if is_shb:
                bom = f.read(4)
                if bom == b"\x4d\x3c\x2b\x1a":
                    order = "<"
                elif bom == b"\x1a\x2b\x3c\x4d":
                    order = ">"
                else:
                    raise ConversionError(f"Invalid PCAPNG byte-order magic: {src.name}")
                block_len = struct.unpack(f"{order}I", raw_len)[0]
                remaining = f.read(block_len - 12)
                if block_len < 28 or len(remaining) != block_len - 12:
                    raise ConversionError(f"Truncated PCAPNG section header: {src.name}")
                if struct.unpack(f"{order}I", remaining[-4:])[0] != block_len:
                    raise ConversionError(f"PCAPNG section length mismatch: {src.name}")
                interfaces = []
                sections += 1
                continue
            if order is None:
                raise ConversionError("PCAPNG file does not start with a section header")
            block_type = struct.unpack(f"{order}I", raw_type)[0]
            block_len = struct.unpack(f"{order}I", raw_len)[0]
            if block_len < 12 or block_len % 4:
                raise ConversionError(f"Invalid PCAPNG block size: {src.name}")
            rest = f.read(block_len - 8)
            if len(rest) != block_len - 8 or struct.unpack(f"{order}I", rest[-4:])[0] != block_len:
                raise ConversionError(f"Truncated or malformed PCAPNG block: {src.name}")
            body = rest[:-4]
            if block_type == 1:  # Interface Description Block
                if len(body) < 8:
                    raise ConversionError("Truncated PCAPNG interface description")
                linktype = struct.unpack(f"{order}H", body[:2])[0]
                opts = _options(body[8:], order)
                resolution = opts.get(9, [b"\x06"])[0]
                if len(resolution) != 1:
                    raise ConversionError("Malformed PCAPNG timestamp-resolution option")
                value = resolution[0]
                ticks_per_second = (2 ** (value & 0x7F) if value & 0x80
                                    else 10 ** value)
                snaplen = struct.unpack(f"{order}I", body[4:8])[0]
                interfaces.append({"linktype": linktype, "snaplen": snaplen,
                                   "ticks_per_second": ticks_per_second})
            elif block_type in {2, 6}:  # obsolete Packet Block / Enhanced Packet Block
                if block_type == 6:
                    if len(body) < 20:
                        raise ConversionError("Truncated PCAPNG enhanced packet block")
                    interface_id, high, low, caplen, wirelen = struct.unpack(f"{order}IIIII", body[:20])
                    data_offset = 20
                else:
                    if len(body) < 20:
                        raise ConversionError("Truncated PCAPNG packet block")
                    interface_id, _, high, low, caplen, wirelen = struct.unpack(f"{order}HHIIII", body[:20])
                    data_offset = 20
                if interface_id >= len(interfaces):
                    raise ConversionError("PCAPNG packet references unknown interface")
                packet = body[data_offset:data_offset + caplen]
                if len(packet) != caplen:
                    raise ConversionError("PCAPNG packet data is shorter than captured length")
                iface = interfaces[interface_id]
                counts["input_records"] += 1
                counts[f"input_linktype_{iface['linktype']}"] += 1
                payload, disposition, stripped = _ip_payload(packet, iface["linktype"])
                if payload is None:
                    counts[disposition] += 1
                    continue
                ticks = (high << 32) | low
                ts_ns = (ticks * 1_000_000_000 + iface["ticks_per_second"] // 2) // iface["ticks_per_second"]
                counts["input_captured_bytes"] += caplen
                _write_ip_record(out, ts_ns, wirelen, payload, stripped, counts)
            elif block_type == 3:  # Simple Packet Block has no timestamp
                if len(body) < 4 or not interfaces:
                    raise ConversionError("Malformed PCAPNG simple packet block")
                raise ConversionError(
                    "PCAPNG Simple Packet Blocks have no timestamps; refusing to invent flow timing"
                )
    if not sections or not counts["input_records"]:
        raise ConversionError(f"PCAPNG contains no packet records: {src.name}")
    return {"container": "pcapng", "sections": sections,
            "interfaces": interfaces,
            "input_linktypes": sorted({x["linktype"] for x in interfaces})}


def convert_one(source: Path, destination: Path) -> dict:
    counts: Counter = Counter()
    with source.open("rb") as f:
        magic = f.read(4)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as out:
        out.write(PCAP_NSEC_GLOBAL)
        if magic == b"\x0a\x0d\x0d\x0a":
            container = _pcapng(source, out, counts)
        else:
            container = _classic_pcap(source, out, counts)
    if not counts["included_records"]:
        destination.unlink(missing_ok=True)
        raise ConversionError(f"No IPv4/IPv6 packets retained: {source.name}")
    return {
        "source": source.name,
        "source_sha256": sha256(source),
        "source_bytes": source.stat().st_size,
        "prepared": destination.name,
        "prepared_sha256": sha256(destination),
        "prepared_bytes": destination.stat().st_size,
        "prepared_linktype": RAW_IP,
        "pcap_timestamp_resolution": "nanoseconds",
        "capture_container": container,
        "counts": dict(sorted(counts.items())),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path,
                        default=Path("docs/results/iomt-trafficdata-source-manifest.json"))
    parser.add_argument("--input-dir", type=Path,
                        default=Path(".local/data/iomt-trafficdata-v1/captures"))
    parser.add_argument("--output-dir", type=Path,
                        default=Path(".local/data/iomt-trafficdata-v2/raw-ip-captures"))
    parser.add_argument("--receipt", type=Path,
                        default=Path(".local/data/iomt-trafficdata-v2/conversion-receipt.json"))
    parser.add_argument("--protocol", type=Path,
                        default=Path("docs/iomt-trafficdata-transfer-protocol-v3.md"))
    args = parser.parse_args()
    manifest = json.loads(args.source_manifest.read_text(encoding="utf-8"))
    members = manifest.get("members", [])
    expected = {Path(x["name"]).name: x for x in members}
    if len(expected) != 10 or len(members) != 10:
        raise ConversionError("Expected the ten frozen IoMT IP captures")
    actual = {x.name for x in args.input_dir.glob("*.pcap")}
    if actual != set(expected):
        raise ConversionError("Local source PCAP inventory does not match the manifest")
    rows = []
    for name in sorted(expected):
        src = args.input_dir / name
        item = expected[name]
        if src.stat().st_size != int(item["uncompressed_bytes"]) or sha256(src) != item["sha256"]:
            raise ConversionError(f"Source capture hash/size mismatch: {name}")
        rows.append(convert_one(src, args.output_dir / name))
    receipt = {
        "schema_version": 1,
        "conversion": "IoMT-TrafficData all-capture raw-IP datalink normalization",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol_version": "v3",
        "protocol_sha256": sha256(args.protocol),
        "source_manifest_sha256": sha256(args.source_manifest),
        "converter_sha256": sha256(Path(__file__)),
        "source_dir": str(args.input_dir),
        "output_dir": str(args.output_dir),
        "destination_linktype": RAW_IP,
        "capture_count": len(rows),
        "captures": rows,
    }
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"capture_count": len(rows), "included_ip_records": sum(x["counts"]["included_records"] for x in rows),
                      "receipt": str(args.receipt)}, sort_keys=True))


if __name__ == "__main__":
    main()
