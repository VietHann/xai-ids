#!/usr/bin/env python3
"""Audit whether CFM Protocol=0 rows correspond to Protocol=0 packets in raw-IP PCAP."""
from __future__ import annotations

import argparse
import csv
import hashlib
import ipaddress
import json
import struct
from collections import Counter
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
DEFAULT_AUDIT = REPO / "docs/results/iomt-trafficdata-cfm-extraction-audit-v3-20261219.json"
DEFAULT_PCAP = REPO / ".local/data/iomt-trafficdata-v3/raw-ip-captures/Net Scan.pcap"
DEFAULT_CSV = REPO / ".local/data/iomt-trafficdata-v3/colab-results/out-v3/Net Scan.pcap_Flow.csv"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_pcap_counts(path: Path, target_ips: set[str]) -> dict:
    """Stream LINKTYPE_RAW PCAP and count decoded IP protocol fields."""
    protocols = Counter()
    target_pair_protocols = Counter()
    packets = 0
    malformed = 0
    with path.open("rb") as stream:
        header = stream.read(24)
        if len(header) != 24:
            raise ValueError("Short PCAP global header")
        magic = header[:4]
        endian = {
            bytes.fromhex("d4c3b2a1"): "<", bytes.fromhex("a1b2c3d4"): ">",
            bytes.fromhex("4d3cb2a1"): "<", bytes.fromhex("a1b23c4d"): ">",
        }.get(magic)
        if endian is None:
            raise ValueError(f"Unsupported PCAP magic: {magic.hex()}")
        linktype = struct.unpack(endian + "I", header[20:24])[0]
        if linktype != 101:
            raise ValueError(f"Expected LINKTYPE_RAW (101), got {linktype}")
        while True:
            record = stream.read(16)
            if not record:
                break
            if len(record) != 16:
                raise ValueError("Truncated PCAP record header")
            _sec, _fraction, captured, _wire = struct.unpack(endian + "IIII", record)
            packet = stream.read(captured)
            if len(packet) != captured:
                raise ValueError("Truncated PCAP packet")
            packets += 1
            if not packet:
                malformed += 1
                continue
            version = packet[0] >> 4
            try:
                if version == 4:
                    if len(packet) < 20:
                        raise ValueError("Short IPv4 header")
                    protocol = packet[9]
                    source = str(ipaddress.ip_address(packet[12:16]))
                    destination = str(ipaddress.ip_address(packet[16:20]))
                    header_bytes = (packet[0] & 0x0F) * 4
                    total_bytes = int.from_bytes(packet[2:4], "big")
                    if header_bytes < 20 or total_bytes < header_bytes or total_bytes > len(packet):
                        raise ValueError("Invalid IPv4 length fields")
                elif version == 6:
                    if len(packet) < 40:
                        raise ValueError("Short IPv6 header")
                    protocol = packet[6]
                    source = str(ipaddress.ip_address(packet[8:24]))
                    destination = str(ipaddress.ip_address(packet[24:40]))
                    payload_bytes = int.from_bytes(packet[4:6], "big")
                    if payload_bytes + 40 > len(packet):
                        raise ValueError("Invalid IPv6 payload length")
                else:
                    malformed += 1
                    continue
            except (ValueError, IndexError):
                malformed += 1
                continue
            protocols[str(protocol)] += 1
            if source in target_ips and destination in target_ips:
                target_pair_protocols[str(protocol)] += 1
    return {
        "linktype": linktype,
        "packets": packets,
        "malformed_or_non_ip_records": malformed,
        "ip_protocol_counts": dict(sorted(protocols.items(), key=lambda item: int(item[0]))),
        "protocol_zero_packets": int(protocols["0"]),
        "target_endpoint_pair_protocol_counts": dict(sorted(
            target_pair_protocols.items(), key=lambda item: int(item[0]))),
    }


def summarize_protocol_zero_rows(path: Path) -> tuple[dict, set[str]]:
    count = 0
    source_ips, destination_ips, flow_ids = set(), set(), set()
    src_ports_zero = dst_ports_zero = 0
    fwd_packets, bwd_packets, fwd_bytes, bwd_bytes, durations = [], [], [], [], []
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        required = {
            "Flow ID", "Src IP", "Src Port", "Dst IP", "Dst Port", "Protocol",
            "Timestamp", "Flow Duration", "Total Fwd Packet", "Total Bwd packets",
            "Total Length of Fwd Packet", "Total Length of Bwd Packet",
        }
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("CICFlowMeter CSV lacks required flow/protocol columns")
        for row in reader:
            if row.get("Protocol", "").strip() == "0":
                count += 1
                source_ips.add(row["Src IP"])
                destination_ips.add(row["Dst IP"])
                flow_ids.add(row["Flow ID"])
                src_ports_zero += row["Src Port"].strip() == "0"
                dst_ports_zero += row["Dst Port"].strip() == "0"
                fwd_packets.append(float(row["Total Fwd Packet"]))
                bwd_packets.append(float(row["Total Bwd packets"]))
                fwd_bytes.append(float(row["Total Length of Fwd Packet"]))
                bwd_bytes.append(float(row["Total Length of Bwd Packet"]))
                durations.append(float(row["Flow Duration"]))
    summary = {
        "rows": count,
        "distinct_flow_ids": len(flow_ids),
        "distinct_source_ips": len(source_ips),
        "distinct_destination_ips": len(destination_ips),
        "src_port_zero_rows": src_ports_zero,
        "dst_port_zero_rows": dst_ports_zero,
        "fwd_packet_count_min_max": [min(fwd_packets), max(fwd_packets)] if fwd_packets else [],
        "bwd_packet_count_min_max": [min(bwd_packets), max(bwd_packets)] if bwd_packets else [],
        "fwd_bytes_min_max": [min(fwd_bytes), max(fwd_bytes)] if fwd_bytes else [],
        "bwd_bytes_min_max": [min(bwd_bytes), max(bwd_bytes)] if bwd_bytes else [],
        "duration_min_max": [min(durations), max(durations)] if durations else [],
    }
    return summary, source_ips | destination_ips


def audit(audit_path: Path, pcap_path: Path, csv_path: Path) -> dict:
    extraction = json.loads(audit_path.read_text(encoding="utf-8"))
    if extraction.get("protocol_version") != "v3-posthoc-direct-runner":
        raise ValueError("Unexpected extraction protocol version")
    if extraction.get("status") != "preflight_failed_semantic_mismatch" or extraction.get("scoring_permitted") is not False:
        raise ValueError("Expected the pinned v3 score-blind preflight failure")
    capture = next((item for item in extraction.get("captures", [])
                    if item.get("capture_id") == "Net Scan"), None)
    if capture is None:
        raise ValueError("Net Scan capture is absent from the extraction receipt")
    if sha256(pcap_path) != capture["prepared_pcap_sha256"]:
        raise ValueError("Prepared PCAP SHA-256 differs from the extraction receipt")
    if sha256(csv_path) != capture["csv_sha256"]:
        raise ValueError("CICFlowMeter CSV SHA-256 differs from the extraction receipt")

    cfm_rows, endpoint_ips = summarize_protocol_zero_rows(csv_path)
    if cfm_rows["rows"] != capture["row_counts"]["protocol_zero_rows"]:
        raise ValueError("Protocol-zero row count differs from the score-blind receipt")
    if cfm_rows["rows"] and (
        cfm_rows["src_port_zero_rows"] != cfm_rows["rows"]
        or cfm_rows["dst_port_zero_rows"] != cfm_rows["rows"]
        or cfm_rows["fwd_bytes_min_max"] != [0.0, 0.0]
        or cfm_rows["bwd_bytes_min_max"] != [0.0, 0.0]
        or cfm_rows["fwd_packet_count_min_max"][0] <= 0
        or cfm_rows["bwd_packet_count_min_max"][0] <= 0
    ):
        raise ValueError("CFM Protocol=0 rows do not match the observed zero-port/zero-byte pattern")
    # Keep endpoint addresses only in memory so the aggregate receipt omits IPs.
    packet_counts = read_pcap_counts(pcap_path, endpoint_ips)
    if packet_counts["packets"] != capture["conversion_counts"]["included_records"]:
        raise ValueError("Raw-IP packet count differs from the conversion receipt")
    if packet_counts["protocol_zero_packets"] != 0:
        raise ValueError("Raw-IP PCAP contains Protocol=0; inspect before drawing a mismatch conclusion")
    if sum(map(int, packet_counts["target_endpoint_pair_protocol_counts"].values())) == 0:
        raise ValueError("No raw packets were found for the CFM Protocol=0 endpoint pair")
    return {
        "schema_version": 1,
        "audit": "score-blind-cfm-protocol-zero-source-mismatch",
        "audit_script_sha256": sha256(Path(__file__).resolve()),
        "model_loaded": False,
        "target_scores_computed": False,
        "extraction_audit_sha256": sha256(audit_path),
        "prepared_pcap_sha256": sha256(pcap_path),
        "cfm_csv_sha256": sha256(csv_path),
        "prepared_pcap_packet_audit": packet_counts,
        "cfm_protocol_zero_rows": cfm_rows,
        "conclusion": (
            "The five CFM Protocol=0 rows do not correspond to Protocol=0 fields in the "
            "pinned raw-IP PCAP. Keep the frozen v3 score gate closed; this audit does not "
            "authorize scoring or establish flow-level label alignment."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extraction-audit", type=Path, default=DEFAULT_AUDIT)
    parser.add_argument("--prepared-pcap", type=Path, default=DEFAULT_PCAP)
    parser.add_argument("--cfm-csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.extraction_audit, args.prepared_pcap, args.cfm_csv)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "cfm_protocol_zero_rows": result["cfm_protocol_zero_rows"]["rows"],
        "raw_protocol_zero_packets": result["prepared_pcap_packet_audit"]["protocol_zero_packets"],
        "out": str(args.out),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
