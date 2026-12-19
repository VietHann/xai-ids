#!/usr/bin/env python3
"""Score-blind integrity and semantic preflight for IoMT CICFlowMeter output."""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Framework"))

from genis_cfm_join import E1_15_CFM_COLUMNS, E1_15_TARGET_FEATURES, sha256


PROTOCOL_PATH = Path("docs/iomt-trafficdata-transfer-protocol.md")
DEFAULT_SOURCE_MANIFEST = Path("docs/results/iomt-trafficdata-source-manifest.json")
DEFAULT_INPUT_DIR = Path(".local/data/iomt-trafficdata-v1/captures")
DEFAULT_OUTPUT_DIR = Path(
    ".local/data/iomt-trafficdata-v1/cfm-output-colab-20261219/out"
)
DEFAULT_LOG = Path(
    ".local/data/iomt-trafficdata-v1/cfm-output-colab-20261219/cfm-extraction-full.log"
)
DEFAULT_EXECUTION_RECEIPT = Path(
    ".local/data/iomt-trafficdata-v1/cfm-output-colab-20261219/execution-receipt.json"
)
DEFAULT_CFM_DIR = Path(
    ".local/runs/iot23-v2-capture21-20261218/cfm/CICFlowMeter-4.0"
)
DEFAULT_REJECTED_SCORE = Path(
    ".local/runs/iomt-trafficdata-v1-stage1-transfer-20261219.invalidated.json"
)
DEFAULT_OUT = Path("docs/results/iomt-trafficdata-cfm-extraction-audit-20261219.json")


def pcap_linktypes(path: Path) -> list[int]:
    """Read capture interface LINKTYPE values from PCAP or PCAPNG headers."""
    with Path(path).open("rb") as stream:
        header = stream.read(24)
    if len(header) != 24:
        raise ValueError(f"Truncated classic PCAP header: {path}")
    magic = header[:4]
    byte_order = {
        b"\xd4\xc3\xb2\xa1": "<",  # little-endian, microsecond timestamps
        b"\xa1\xb2\xc3\xd4": ">",  # big-endian, microsecond timestamps
        b"\x4d\x3c\xb2\xa1": "<",  # little-endian, nanosecond timestamps
        b"\xa1\xb2\x3c\x4d": ">",  # big-endian, nanosecond timestamps
    }.get(magic)
    if byte_order is not None:
        major, minor = struct.unpack(f"{byte_order}HH", header[4:8])
        if (major, minor) != (2, 4):
            raise ValueError(f"Unsupported classic PCAP version {major}.{minor}: {path}")
        return [struct.unpack(f"{byte_order}I", header[20:24])[0] & 0xFFFF]

    # PCAPNG Section Header Block. The byte-order magic is independent of the
    # byte order used by the rest of each section.
    if magic != b"\x0a\x0d\x0d\x0a":
        raise ValueError(f"Unsupported PCAP magic/link-layer container: {path}")
    with Path(path).open("rb") as stream:
        shb = stream.read(12)
        bom = shb[8:12]
        byte_order = {b"\x4d\x3c\x2b\x1a": "<",
                      b"\x1a\x2b\x3c\x4d": ">"}.get(bom)
        if byte_order is None:
            raise ValueError(f"Invalid PCAPNG section byte-order magic: {path}")
        shb_length = struct.unpack(f"{byte_order}I", shb[4:8])[0]
        if shb_length < 28 or shb_length % 4:
            raise ValueError(f"Invalid PCAPNG section header length: {path}")
        rest = stream.read(shb_length - 12)
        if len(rest) != shb_length - 12 or struct.unpack(
                f"{byte_order}I", rest[-4:])[0] != shb_length:
            raise ValueError(f"Truncated or malformed PCAPNG section header: {path}")
        linktypes = []
        while True:
            block_header = stream.read(8)
            if not block_header:
                break
            if len(block_header) != 8:
                raise ValueError(f"Truncated PCAPNG block header: {path}")
            block_type = struct.unpack(f"{byte_order}I", block_header[:4])[0]
            block_length = struct.unpack(f"{byte_order}I", block_header[4:])[0]
            if block_length < 12 or block_length % 4:
                raise ValueError(f"Invalid PCAPNG block length: {path}")
            body = stream.read(block_length - 8)
            if len(body) != block_length - 8 or struct.unpack(
                    f"{byte_order}I", body[-4:])[0] != block_length:
                raise ValueError(f"Truncated or malformed PCAPNG block: {path}")
            if block_type == 1:  # Interface Description Block
                if block_length < 20:
                    raise ValueError(f"Truncated PCAPNG interface block: {path}")
                linktypes.append(struct.unpack(f"{byte_order}H", body[:2])[0])
            elif block_type in {2, 3, 6}:  # packet blocks start after all IDBs
                break
        if not linktypes:
            raise ValueError(f"PCAPNG file has no interface description block: {path}")
        return linktypes


def _audit_csv(path: Path, expected_columns: list[str]) -> dict:
    counts = {
        "rows": 0,
        "protocol_zero_rows": 0,
        "protocol_invalid_rows": 0,
        "supported_ip_protocol_rows": 0,
        "nonfinite_feature_rows": 0,
    }
    protocol_counts: Counter[str] = Counter()
    nonzero_counts = {name: 0 for name in E1_15_TARGET_FEATURES}
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames
        if not header or len(header) != len(set(header)):
            raise ValueError(f"Missing or duplicate CSV columns: {path}")
        required = set(expected_columns) | {"Protocol"}
        missing = sorted(required - set(header))
        if missing:
            raise ValueError(f"Missing CFM feature/semantic columns {missing}: {path}")
        for row in reader:
            counts["rows"] += 1
            raw_protocol = (row.get("Protocol") or "").strip()
            try:
                protocol = int(raw_protocol)
            except ValueError:
                counts["protocol_invalid_rows"] += 1
                protocol_counts["invalid"] += 1
            else:
                protocol_counts[str(protocol)] += 1
                if protocol == 0:
                    counts["protocol_zero_rows"] += 1
                elif not 1 <= protocol <= 255:
                    counts["protocol_invalid_rows"] += 1
                else:
                    counts["supported_ip_protocol_rows"] += 1
            row_finite = True
            for target_name in E1_15_TARGET_FEATURES:
                column = E1_15_CFM_COLUMNS.get(target_name, target_name)
                raw = row.get(column)
                try:
                    value = float(raw) if raw is not None and raw.strip() else math.nan
                except (TypeError, ValueError):
                    row_finite = False
                    continue
                if not math.isfinite(value):
                    row_finite = False
                elif value != 0:
                    nonzero_counts[target_name] += 1
            if not row_finite:
                counts["nonfinite_feature_rows"] += 1
    return {
        "csv_sha256": sha256(path),
        "csv_bytes": path.stat().st_size,
        "header_columns": len(header),
        "header_sha256": hashlib.sha256(
            "\n".join(header).encode("utf-8")
        ).hexdigest(),
        "row_counts": counts,
        "protocol_counts": dict(sorted(protocol_counts.items())),
        "nonzero_rows_by_stage1_feature": nonzero_counts,
    }


def audit(*, source_manifest_path: Path, input_dir: Path, output_dir: Path,
          extraction_log_path: Path, execution_receipt_path: Path,
          cfm_dir: Path) -> dict:
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    execution = json.loads(execution_receipt_path.read_text(encoding="utf-8"))
    if execution.get("return_code") != 0:
        raise ValueError("CICFlowMeter process did not exit successfully")
    log = extraction_log_path.read_text(encoding="utf-8", errors="replace")
    if "Completed!" not in log or "OutOfMemoryError" in log:
        raise ValueError("CICFlowMeter log lacks a clean full completion marker")

    members = source_manifest.get("members", [])
    expected_by_name = {Path(item["name"]).name: item for item in members}
    if len(expected_by_name) != 10 or len(members) != 10:
        raise ValueError("Expected exactly ten predeclared IP PCAP members")
    actual_pcaps = {p.name for p in input_dir.glob("*.pcap")}
    actual_csvs = {p.name for p in output_dir.glob("*_Flow.csv")}
    expected_csvs = {f"{name}_Flow.csv" for name in expected_by_name}
    if actual_pcaps != set(expected_by_name):
        raise ValueError("Local PCAP inventory differs from the frozen source manifest")
    if actual_csvs != expected_csvs:
        raise ValueError("CICFlowMeter output is incomplete or contains unexpected CSVs")

    columns = [E1_15_CFM_COLUMNS.get(name, name) for name in E1_15_TARGET_FEATURES]
    captures = []
    common_header_hash = None
    markers = log.replace("\r", "\n").splitlines()
    for name in sorted(expected_by_name):
        member = expected_by_name[name]
        pcap = input_dir / name
        csv_path = output_dir / f"{name}_Flow.csv"
        if (pcap.stat().st_size != int(member["uncompressed_bytes"])
                or sha256(pcap) != member["sha256"]):
            raise ValueError(f"PCAP source size/hash mismatch: {name}")
        marker = f"{name} is done. total "
        completion_index = next((i for i, line in enumerate(markers)
                                 if marker in line), None)
        if completion_index is None:
            raise ValueError(f"Extraction log lacks completion marker: {name}")
        completed_line = markers[completion_index].strip()
        packet_line = next((line.strip() for line in markers[completion_index + 1:]
                            if "Packet stats:" in line), None)
        csv_audit = _audit_csv(csv_path, columns)
        if common_header_hash is None:
            common_header_hash = csv_audit["header_sha256"]
        elif csv_audit["header_sha256"] != common_header_hash:
            raise ValueError(f"CFM header differs across captures: {name}")
        match = re.search(r"total (\d+) flows$", completed_line)
        flow_count = int(match.group(1)) if match else None
        stats_match = re.search(r"Total=(\d+),Valid=(\d+),Discarded=(\d+)", packet_line or "")
        packet_stats = ({"total": int(stats_match.group(1)),
                         "valid": int(stats_match.group(2)),
                         "discarded": int(stats_match.group(3))}
                        if stats_match else None)
        captures.append({
            "capture_id": name.removesuffix(".pcap"),
            "publisher_scenario": name.removesuffix(".pcap"),
            "pcap_sha256": member["sha256"],
            "pcap_bytes": int(member["uncompressed_bytes"]),
            "publisher_crc32": member["verified_zip_crc32"],
            "linktypes": pcap_linktypes(pcap),
            "linktype_names": [
                {1: "Ethernet", 276: "Linux cooked capture v2 (SLL2)"}.get(value, "other")
                for value in pcap_linktypes(pcap)
            ],
            "cfm_flow_count_log": flow_count,
            "packet_stats": packet_stats,
            **csv_audit,
        })

    unsupported_linktypes = [c["capture_id"] for c in captures
                             if not c["linktypes"] or any(value != 1 for value in c["linktypes"])]
    zero_protocol_captures = [c["capture_id"] for c in captures
                              if c["row_counts"]["protocol_zero_rows"]]
    no_supported_protocol_captures = [c["capture_id"] for c in captures
                                      if not c["row_counts"]["supported_ip_protocol_rows"]]
    all_feature_zero_captures = [c["capture_id"] for c in captures
                                 if not any(c["nonzero_rows_by_stage1_feature"].values())]
    passed = not unsupported_linktypes and not no_supported_protocol_captures \
        and not all_feature_zero_captures
    jar = cfm_dir / "lib/CICFlowMeter-4.0.jar"
    native = cfm_dir / "lib/native/libjnetpcap.so"
    return {
        "schema_version": 1,
        "status": "preflight_passed" if passed else "preflight_failed_semantic_mismatch",
        "scoring_permitted": passed,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": source_manifest["dataset"],
        "protocol_sha256": sha256(PROTOCOL_PATH),
        "source_manifest_sha256": sha256(source_manifest_path),
        "source_archive": {
            "bytes": int(source_manifest["archive_bytes"]),
            "publisher_md5": source_manifest["archive_published_md5"],
            "retrieval": source_manifest["retrieval"],
            "archive_fully_downloaded": False,
        },
        "extraction": {
            "extractor": "CICFlowMeter 4.0",
            "jar_sha256": sha256(jar),
            "native_library_sha256": sha256(native),
            "java_runtime": execution.get("java_runtime"),
            "command": execution.get("command"),
            "flow_timeout_seconds": 120,
            "activity_timeout_seconds": 5,
            "ipv4": True,
            "ipv6": False,
            "environment": execution.get("environment"),
            "return_code": execution["return_code"],
            "execution_receipt_sha256": sha256(execution_receipt_path),
            "log_sha256": sha256(extraction_log_path),
            "completion_markers": len(captures),
        },
        "schema_gate": {
            "stage1_feature_order": list(E1_15_TARGET_FEATURES),
            "cfm_columns": columns,
            "header_columns": captures[0]["header_columns"],
            "header_sha256": common_header_hash,
            "unsupported_linktype_captures": unsupported_linktypes,
            "protocol_zero_captures": zero_protocol_captures,
            "no_supported_ip_protocol_captures": no_supported_protocol_captures,
            "all_selected_features_zero_captures": all_feature_zero_captures,
            "decision": "score only if every capture is Ethernet linktype 1 and CFM decodes supported IP protocol/features",
        },
        "captures": captures,
        "label_join": {
            "status": "not_performed_no_unique_publisher_flow_capture_timestamp_key",
            "per_flow_ground_truth_used": False,
        },
        "score_disposition": {
            "status": "blocked_no_model_scores_retained" if not passed else "eligible_capture_level_only",
            "rejected_initial_scoring_sha256": (
                sha256(DEFAULT_REJECTED_SCORE)
                if DEFAULT_REJECTED_SCORE.is_file() else None
            ),
            "rejection_reason": (
                "An initial capture-level scoring output was invalidated after the "
                "score-blind linktype/feature-semantics audit found unsupported "
                "Linux SLL2 PCAP inputs and zero-decoded Stage 1 features. Its hash "
                "is retained only for audit traceability; none of its scores are "
                "reported or included in delivery results."
                if DEFAULT_REJECTED_SCORE.is_file() else None
            ),
            "classification_metrics_emitted": False,
        },
        "limits": [
            "Capture scenario names do not establish per-flow ground truth.",
            "The publisher IP-flow table has no unique capture/timestamp join key.",
            "No FPR, FNR, recall, precision, AUC, or pooled flow-level metrics are permissible without a valid row-level join.",
            "Captures are the independent target units; flow rows are not target-population replicates.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path, default=DEFAULT_SOURCE_MANIFEST)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--extraction-log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--execution-receipt", type=Path, default=DEFAULT_EXECUTION_RECEIPT)
    parser.add_argument("--cfm-dir", type=Path, default=DEFAULT_CFM_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    result = audit(
        source_manifest_path=args.source_manifest,
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        extraction_log_path=args.extraction_log,
        execution_receipt_path=args.execution_receipt,
        cfm_dir=args.cfm_dir,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")
    print(json.dumps({"status": result["status"],
                      "scoring_permitted": result["scoring_permitted"],
                      "capture_count": len(result["captures"]),
                      "out": str(args.out)}, sort_keys=True))


if __name__ == "__main__":
    main()
