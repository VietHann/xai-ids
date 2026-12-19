#!/usr/bin/env python3
"""Score-blind v4 gate: verify and exclude only CFM's unsupported ICMP rows."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(1, str(REPO_ROOT / "Framework"))

from audit_iomt_cfm_output_v3 import audit as audit_v3
from audit_iomt_cfm_output_v3 import _load_receipt
from genis_cfm_join import E1_15_CFM_COLUMNS, E1_15_TARGET_FEATURES, sha256

PROTOCOL_V3 = Path("docs/iomt-trafficdata-transfer-protocol-v3.md")
PROTOCOL_V4 = Path("docs/iomt-trafficdata-transfer-protocol-v4.md")
DEFAULT_CFM_SOURCE = Path(".local/tools/CICFlowMeter")
EXPECTED_SOURCE_REVISION = "98a5ebad0df579cc8b43eedd3421b3ae87699901"
EXPECTED_JAR_SHA256 = "dcdf25f5ad920fceecde780b7a241eef746add2abe5483ebf1b45e0219e4e1e2"


def _source_identity(source: Path, jar: Path) -> dict:
    revision = subprocess.run(
        ["git", "-C", str(source), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if revision != EXPECTED_SOURCE_REVISION:
        raise ValueError(f"CICFlowMeter source revision mismatch: {revision}")
    if sha256(jar) != EXPECTED_JAR_SHA256:
        raise ValueError("CICFlowMeter JAR differs from the v3 extraction")
    packet_reader = source / "src/main/java/cic/cs/unb/ca/jnetpcap/PacketReader.java"
    basic_packet = source / "src/main/java/cic/cs/unb/ca/jnetpcap/BasicPacketInfo.java"
    reader_text = packet_reader.read_text(encoding="utf-8")
    basic_text = basic_packet.read_text(encoding="utf-8")
    ipv4_start = reader_text.index("private BasicPacketInfo getIpv4Info(PcapPacket packet)")
    ipv4_end = reader_text.index("private BasicPacketInfo getIpv6Info(PcapPacket packet)", ipv4_start)
    ipv4 = reader_text[ipv4_start:ipv4_end]
    default_field = re.search(r"\bprivate\s+int\s+protocol\s*;", basic_text)
    protocol_assignments = sorted(set(re.findall(r"setProtocol\((\d+)\)", ipv4)))
    if not default_field or protocol_assignments != ["17", "6"]:
        raise ValueError("Pinned IPv4 parser no longer matches the audited TCP/UDP-only behavior")
    if "else if(packet.hasHeader(this.udp))" not in ipv4:
        raise ValueError("Pinned IPv4 UDP parser branch is missing")
    else_start = ipv4.index("else if(packet.hasHeader(this.udp))")
    else_end = ipv4.index("}else {", else_start)
    fallback = ipv4[else_end:]
    if "setProtocol(" in fallback:
        raise ValueError("Pinned IPv4 fallback now assigns a protocol; revisit this exclusion")
    return {
        "source_revision": revision,
        "source_url": "https://github.com/ahlashkari/CICFlowMeter/tree/98a5ebad0df579cc8b43eedd3421b3ae87699901",
        "packet_reader_sha256": sha256(packet_reader),
        "basic_packet_info_sha256": sha256(basic_packet),
        "jar_sha256": sha256(jar),
        "default_protocol_field_is_uninitialized_int": True,
        "ipv4_parser_explicit_protocol_assignments": {"TCP": 6, "UDP": 17},
        "ipv4_non_tcp_udp_fallback_assigns_protocol": False,
    }


def _audit_zero_rows(csv_path: Path) -> tuple[dict, set[frozenset[bytes]]]:
    import csv
    aliases = {name: E1_15_CFM_COLUMNS.get(name, name) for name in E1_15_TARGET_FEATURES}
    required = set(aliases.values()) | {
        "Protocol", "Src Port", "Dst Port", "Total Fwd Packet", "Total Bwd packets",
        "Total Length of Fwd Packet", "Total Length of Bwd Packet",
    }
    zero_rows = 0
    all_finite_zero = True
    packet_counts = []
    endpoint_pairs: set[frozenset[bytes]] = set()
    with csv_path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("Net Scan CSV is missing required audit columns")
        for row in reader:
            if (row.get("Protocol") or "").strip() != "0":
                continue
            zero_rows += 1
            endpoint_pairs.add(frozenset((
                ipaddress.ip_address(row["Src IP"].strip()).packed,
                ipaddress.ip_address(row["Dst IP"].strip()).packed,
            )))
            if row["Src Port"].strip() != "0" or row["Dst Port"].strip() != "0":
                raise ValueError("Protocol-zero row has nonzero ports; exclusion no longer matches v4")
            values = [float(row[name]) for name in aliases.values()]
            if any(not __import__("math").isfinite(value) for value in values):
                raise ValueError("Protocol-zero row has nonfinite selected features")
            all_finite_zero &= all(value == 0.0 for value in values)
            packet_counts.append((int(float(row["Total Fwd Packet"])),
                                  int(float(row["Total Bwd packets"]))))
            if float(row["Total Length of Fwd Packet"]) != 0.0 or float(row["Total Length of Bwd Packet"]) != 0.0:
                raise ValueError("Protocol-zero row has nonzero packet-byte total")
    return ({
        "row_count": zero_rows,
        "selected_feature_order": list(E1_15_TARGET_FEATURES),
        "all_selected_features_finite_and_zero": all_finite_zero,
        "fwd_bwd_packet_counts": [list(x) for x in packet_counts],
        "distinct_endpoint_pairs": len(endpoint_pairs),
    }, endpoint_pairs)


def _count_exact_endpoint_pair_protocols(pcap_path: Path,
                                         endpoint_pairs: set[frozenset[bytes]]) -> Counter:
    counts: Counter = Counter()
    with pcap_path.open("rb") as stream:
        header = stream.read(24)
        if len(header) != 24:
            raise ValueError("Short Net Scan raw-IP PCAP header")
        endian = {
            bytes.fromhex("d4c3b2a1"): "<", bytes.fromhex("a1b2c3d4"): ">",
            bytes.fromhex("4d3cb2a1"): "<", bytes.fromhex("a1b23c4d"): ">",
        }.get(header[:4])
        if endian is None or struct.unpack(endian + "I", header[20:24])[0] != 101:
            raise ValueError("Expected supported classic raw-IP PCAP with linktype 101")
        while True:
            record = stream.read(16)
            if not record:
                break
            if len(record) != 16:
                raise ValueError("Truncated PCAP record header")
            _sec, _fraction, caplen, _wirelen = struct.unpack(endian + "IIII", record)
            packet = stream.read(caplen)
            if len(packet) != caplen:
                raise ValueError("Truncated PCAP packet")
            if len(packet) < 20 or packet[0] >> 4 != 4:
                continue
            pair = frozenset((packet[12:16], packet[16:20]))
            if pair in endpoint_pairs:
                counts[packet[9]] += 1
    return counts


def audit(*, source_manifest: Path, source_dir: Path, conversion_receipt: Path,
          prepared_dir: Path, output_dir: Path, extraction_log: Path,
          execution_receipt: Path, cfm_dir: Path, cfm_source: Path,
          extraction_audit_v3: Path, protocol_v4: Path = PROTOCOL_V4) -> dict:
    protocol_digest = sha256(protocol_v4)
    legacy = _load_receipt(extraction_audit_v3)
    if legacy.get("protocol_version") != "v3-posthoc-direct-runner":
        raise ValueError("Expected the frozen v3 extraction receipt")
    source_identity = _source_identity(
        cfm_source, cfm_dir / "lib/CICFlowMeter-4.0.jar"
    )
    if legacy.get("extractor", {}).get("jar_sha256") != source_identity["jar_sha256"]:
        raise ValueError("v3 extraction receipt and audited source JAR do not match")
    # Re-run the full v3 hash/schema/completion audit without loading any model.
    base = audit_v3(
        source_manifest_path=source_manifest, source_dir=source_dir,
        conversion_receipt_path=conversion_receipt, prepared_dir=prepared_dir,
        output_dir=output_dir, extraction_log_path=extraction_log,
        execution_receipt_path=execution_receipt, cfm_dir=cfm_dir,
        protocol_path=PROTOCOL_V3,
    )
    if base["schema_gate"]["failures"] != ["Net Scan.pcap: invalid or zero decoded IP protocol"]:
        raise ValueError(f"Unexpected v3 failures; v4 cannot whitelist them: {base['schema_gate']['failures']}")
    captures = {row["capture_id"]: row for row in base["captures"]}
    counts = {name: row["row_counts"]["protocol_zero_rows"] for name, row in captures.items()}
    if counts != {"Net Scan": 5, **{name: 0 for name in captures if name != "Net Scan"}}:
        raise ValueError(f"Unsupported protocol rows differ from the frozen v4 exception: {counts}")
    net_scan, endpoint_pairs = _audit_zero_rows(output_dir / "Net Scan.pcap_Flow.csv")
    if net_scan["row_count"] != 5 or not net_scan["all_selected_features_finite_and_zero"]:
        raise ValueError("The five declared rows are not all finite zero-feature rows")
    if net_scan["distinct_endpoint_pairs"] != 1 or len(endpoint_pairs) != 1:
        raise ValueError("Protocol-zero rows no longer share one endpoint pair")
    raw_protocols = base["captures"]
    net_receipt = next(row for row in raw_protocols if row["capture_id"] == "Net Scan")
    exact_pair_counts = _count_exact_endpoint_pair_protocols(
        prepared_dir / "Net Scan.pcap", endpoint_pairs
    )
    if exact_pair_counts != Counter({6: 3_283_858, 1: 600, 17: 120}):
        raise ValueError(f"Net Scan endpoint-pair protocol inventory changed: {dict(exact_pair_counts)}")
    # The independent source audit receipt is tied to this exact PCAP/CSV pair.
    source_audit = _load_receipt(Path("docs/results/iomt-trafficdata-protocol-zero-mismatch-20261219.json"))
    packet_audit = source_audit.get("prepared_pcap_packet_audit", {})
    if (source_audit.get("cfm_csv_sha256") != net_receipt["csv_sha256"]
            or source_audit.get("prepared_pcap_sha256") != net_receipt["prepared_pcap_sha256"]
            or packet_audit.get("target_endpoint_pair_protocol_counts", {}).get("1") != 600
            or packet_audit.get("protocol_zero_packets") != 0
            or packet_audit.get("malformed_or_non_ip_records") != 0):
        raise ValueError("Raw-IP protocol audit no longer supports the v4 ICMP parser finding")
    base.update({
        "protocol_version": "v4-posthoc-declared-unsupported-icmp-exclusion",
        "protocol_sha256": protocol_digest,
        "status": "preflight_passed",
        "scoring_permitted": True,
        "extractor_source_audit": source_identity,
        "unsupported_rows_excluded_before_scoring": {
            "capture_id": "Net Scan",
            **net_scan,
            "reason": "CICFlowMeter 4.0 IPv4 parser leaves non-TCP/UDP protocol at default 0; selected features are all zero",
            "raw_endpoint_pair_icmp_packets": 600,
            "raw_endpoint_pair_protocol_counts": {
                "1": exact_pair_counts[1], "6": exact_pair_counts[6], "17": exact_pair_counts[17]
            },
            "exact_packet_to_flow_row_join_established": False,
            "excluded_by_score": False,
        },
        "schema_gate": {
            **base["schema_gate"],
            "decision": "score every finite supported-protocol row; exclude only the five predeclared CFM Protocol=0 zero-feature rows",
            "failures": [],
            "declared_unsupported_rows": 5,
        },
        "score_disposition": {
            "status": "eligible_capture_level_only_with_declared_exclusions",
            "classification_metrics_emitted": False,
        },
    })
    return base


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path, default=Path("docs/results/iomt-trafficdata-source-manifest.json"))
    parser.add_argument("--source-dir", type=Path, default=Path(".local/data/iomt-trafficdata-v1/captures"))
    parser.add_argument("--conversion-receipt", type=Path, default=Path(".local/data/iomt-trafficdata-v3/conversion-receipt.json"))
    parser.add_argument("--prepared-dir", type=Path, default=Path(".local/data/iomt-trafficdata-v3/raw-ip-captures"))
    parser.add_argument("--output-dir", type=Path, default=Path(".local/data/iomt-trafficdata-v3/colab-results/out-v3"))
    parser.add_argument("--extraction-log", type=Path, default=Path(".local/data/iomt-trafficdata-v3/colab-results/cfm-extraction-v3.log"))
    parser.add_argument("--execution-receipt", type=Path, default=Path(".local/data/iomt-trafficdata-v3/colab-results/execution-receipt-v3.json"))
    parser.add_argument("--cfm-dir", type=Path, default=Path(".local/runs/iot23-v2-capture21-20261218/cfm/CICFlowMeter-4.0"))
    parser.add_argument("--cfm-source", type=Path, default=DEFAULT_CFM_SOURCE)
    parser.add_argument("--extraction-audit-v3", type=Path, default=Path("docs/results/iomt-trafficdata-cfm-extraction-audit-v3-20261219.json"))
    parser.add_argument("--protocol-v4", type=Path, default=PROTOCOL_V4)
    parser.add_argument("--out", type=Path, default=Path("docs/results/iomt-trafficdata-cfm-extraction-audit-v4-20261219.json"))
    args = parser.parse_args()
    result = audit(
        source_manifest=args.source_manifest, source_dir=args.source_dir,
        conversion_receipt=args.conversion_receipt, prepared_dir=args.prepared_dir,
        output_dir=args.output_dir, extraction_log=args.extraction_log,
        execution_receipt=args.execution_receipt, cfm_dir=args.cfm_dir,
        cfm_source=args.cfm_source, extraction_audit_v3=args.extraction_audit_v3,
        protocol_v4=args.protocol_v4,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "scoring_permitted": result["scoring_permitted"],
                      "excluded_unsupported_rows": result["unsupported_rows_excluded_before_scoring"]["row_count"],
                      "out": str(args.out)}, sort_keys=True))


if __name__ == "__main__":
    main()
