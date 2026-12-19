#!/usr/bin/env python3
"""Score-blind gate for v2 raw-IP IoMT extraction outputs."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Framework"))
sys.path.insert(1, str(REPO_ROOT / "scripts"))

from genis_cfm_join import E1_15_CFM_COLUMNS, E1_15_TARGET_FEATURES, sha256
from audit_iomt_cfm_output import _audit_csv, pcap_linktypes

PROTOCOL_PATH = Path("docs/iomt-trafficdata-transfer-protocol-v3.md")
RUNNER_PATH = Path("scripts/IoMTDirectCfmRunner.java")


def _cfm_log_count_matches_csv(csv_data_rows: int, logged_line_count: int) -> bool:
    """CFM 4.0's completion count includes the CSV header line."""
    return csv_data_rows + 1 == logged_line_count


def _load_receipt(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read JSON receipt {path}: {exc}") from exc


def audit(*, source_manifest_path: Path, source_dir: Path,
          conversion_receipt_path: Path, prepared_dir: Path,
          output_dir: Path, extraction_log_path: Path,
          execution_receipt_path: Path, cfm_dir: Path,
          protocol_path: Path = PROTOCOL_PATH) -> dict:
    source = _load_receipt(source_manifest_path)
    conversion = _load_receipt(conversion_receipt_path)
    execution = _load_receipt(execution_receipt_path)
    if conversion.get("capture_count") != 10 or len(conversion.get("captures", [])) != 10:
        raise ValueError("Conversion receipt must cover all ten predeclared captures")
    if conversion.get("source_manifest_sha256") != sha256(source_manifest_path):
        raise ValueError("Conversion receipt is not bound to the current source manifest")
    if (conversion.get("protocol_version") != "v3"
            or conversion.get("protocol_sha256") != sha256(protocol_path)):
        raise ValueError("Conversion receipt is not bound to the selected v3 protocol")
    if conversion.get("destination_linktype") != 101:
        raise ValueError("Conversion did not target standard LINKTYPE_RAW 101")
    if execution.get("return_code") != 0:
        raise ValueError("CICFlowMeter v2 process did not exit successfully")
    bound_conversion_sha = execution.get("conversion_receipt_sha256") or execution.get("converter_receipt_sha256")
    if bound_conversion_sha != sha256(conversion_receipt_path):
        raise ValueError("Remote extraction receipt is not bound to this conversion receipt")
    if execution.get("cfm_archive_sha256") is None or execution.get("java_home_archive_sha256") is None:
        raise ValueError("Remote execution receipt lacks extractor/runtime archive hashes")
    if execution.get("runner_source_sha256") != sha256(RUNNER_PATH):
        raise ValueError("Remote execution receipt is not bound to the committed direct runner source")

    members = source.get("members", [])
    expected = {Path(item["name"]).name: item for item in members}
    converted = {item["source"]: item for item in conversion["captures"]}
    actual_source = {p.name for p in source_dir.glob("*.pcap")}
    actual_prepared = {p.name for p in prepared_dir.glob("*.pcap")}
    actual_csv = {p.name for p in output_dir.glob("*_Flow.csv")}
    if len(expected) != 10 or set(expected) != actual_source:
        raise ValueError("Original source inventory differs from the manifest")
    if set(converted) != set(expected) or actual_prepared != set(expected):
        raise ValueError("Converted raw-IP PCAP inventory is incomplete or unexpected")
    if actual_csv != {f"{name}_Flow.csv" for name in expected}:
        raise ValueError("CICFlowMeter output inventory is incomplete or unexpected")

    log = extraction_log_path.read_text(encoding="utf-8", errors="replace")
    if "Completed!" not in log or "OutOfMemoryError" in log:
        raise ValueError("CICFlowMeter log does not show clean completion")
    markers = log.replace("\r", "\n").splitlines()
    expected_columns = [E1_15_CFM_COLUMNS.get(name, name) for name in E1_15_TARGET_FEATURES]
    captures = []
    common_header_hash = None
    failures = []
    for name in sorted(expected):
        member = expected[name]
        conversion_item = converted[name]
        source_pcap = source_dir / name
        prepared_pcap = prepared_dir / name
        csv_path = output_dir / f"{name}_Flow.csv"
        if source_pcap.stat().st_size != int(member["uncompressed_bytes"]) or sha256(source_pcap) != member["sha256"]:
            raise ValueError(f"Pinned source PCAP hash/size mismatch: {name}")
        if conversion_item["source_sha256"] != member["sha256"] or conversion_item["prepared_linktype"] != 101:
            raise ValueError(f"Conversion receipt source/linktype mismatch: {name}")
        prepared_digest = sha256(prepared_pcap)
        linktypes = pcap_linktypes(prepared_pcap)
        if (prepared_pcap.stat().st_size != conversion_item["prepared_bytes"]
                or prepared_digest != conversion_item["prepared_sha256"]
                or linktypes != [101]):
            raise ValueError(f"Prepared raw-IP capture hash/size/linktype mismatch: {name}")
        output_item = next((x for x in execution.get("output_csvs", [])
                            if x.get("name") == f"{name}_Flow.csv"), None)
        if (output_item is None or output_item.get("bytes") != csv_path.stat().st_size
                or output_item.get("sha256") != sha256(csv_path)):
            raise ValueError(f"Remote output receipt hash/size mismatch: {name}")

        marker_index = next((i for i, line in enumerate(markers)
                             if f"{name} is done. total " in line), None)
        if marker_index is None:
            raise ValueError(f"No completion marker for {name}")
        marker = markers[marker_index].strip()
        match = re.search(r"total (\d+) flows$", marker)
        logged_flows = int(match.group(1)) if match else None
        if logged_flows is None:
            raise ValueError(f"Malformed flow completion marker: {name}")
        csv_audit = _audit_csv(csv_path, expected_columns)
        if not _cfm_log_count_matches_csv(csv_audit["row_counts"]["rows"], logged_flows):
            failures.append(f"{name}: CSV/log flow-count mismatch")
        if csv_audit["row_counts"]["protocol_zero_rows"] or csv_audit["row_counts"]["protocol_invalid_rows"]:
            failures.append(f"{name}: invalid or zero decoded IP protocol")
        if csv_audit["row_counts"]["nonfinite_feature_rows"]:
            failures.append(f"{name}: non-finite Stage 1 feature row")
        if not any(csv_audit["nonzero_rows_by_stage1_feature"].values()):
            failures.append(f"{name}: all selected Stage 1 features are zero")
        if common_header_hash is None:
            common_header_hash = csv_audit["header_sha256"]
        elif csv_audit["header_sha256"] != common_header_hash:
            failures.append(f"{name}: CICFlowMeter output header differs")
        captures.append({
            "capture_id": name.removesuffix(".pcap"),
            "publisher_scenario": name.removesuffix(".pcap"),
            "source_pcap_sha256": member["sha256"],
            "source_pcap_bytes": int(member["uncompressed_bytes"]),
            "source_crc32": member["verified_zip_crc32"],
            "source_linktypes": conversion_item["capture_container"]["input_linktypes"],
            "prepared_pcap_sha256": prepared_digest,
            "prepared_pcap_bytes": prepared_pcap.stat().st_size,
            "prepared_linktypes": linktypes,
            "conversion_counts": conversion_item["counts"],
            "cfm_flow_count_log": logged_flows,
            "cfm_csv_header_included_in_log_count": True,
            **csv_audit,
        })

    jar = cfm_dir / "lib/CICFlowMeter-4.0.jar"
    native = cfm_dir / "lib/native/libjnetpcap.so"
    permitted = not failures
    return {
        "schema_version": 2,
        "protocol_version": "v3-posthoc-direct-runner",
        "status": "preflight_passed" if permitted else "preflight_failed_semantic_mismatch",
        "scoring_permitted": permitted,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol_sha256": sha256(protocol_path),
        "source_manifest_sha256": sha256(source_manifest_path),
        "conversion_receipt_sha256": sha256(conversion_receipt_path),
        "runner_source_sha256": sha256(RUNNER_PATH),
        "conversion_code_sha256": conversion.get("converter_sha256"),
        "extraction_execution_receipt_sha256": sha256(execution_receipt_path),
        "extraction_log_sha256": sha256(extraction_log_path),
        "dataset": source["dataset"],
        "source_archive": {key: source.get(key) for key in (
            "archive_bytes", "archive_published_md5", "archive_license", "retrieval"
        )},
        "conversion": {
            "output_linktype": 101,
            "ip_payload_bytes_preserved": True,
            "timestamps_written_as": "classic PCAP nanoseconds",
            "removed_non_ip_packet_count": sum(
                n for row in captures for key, n in row["conversion_counts"].items()
                if key.startswith("non_ip_ethertype_")
            ),
            "method": "strip recognized Ethernet/SLL2 encapsulation; retain IPv4/IPv6 bytes only",
        },
        "extractor": {
            "name": "CICFlowMeter 4.0",
            "jar_sha256": sha256(jar),
            "native_library_sha256": sha256(native),
            "runner_source_sha256": execution.get("runner_source_sha256"),
            "java_runtime": execution.get("java_runtime"),
            "flow_timeout_seconds": 120,
            "activity_timeout_seconds": 5,
            "environment": execution.get("environment"),
            "return_code": execution["return_code"],
            "output_csv_count": len(execution.get("output_csvs", [])),
            "completion_markers": len(captures),
        },
        "schema_gate": {
            "feature_order": list(E1_15_TARGET_FEATURES),
            "cfm_feature_columns": expected_columns,
            "header_sha256": common_header_hash,
            "decision": "score only if every input/output hash, raw-IP linktype, CFM row and protocol gate passes",
            "failures": failures,
        },
        "label_join": {
            "status": "not_performed_no_unique_publisher_flow_capture_timestamp_key",
            "per_flow_ground_truth_used": False,
        },
        "score_disposition": {
            "status": "eligible_capture_level_only" if permitted else "blocked_preflight_failure",
            "classification_metrics_emitted": False,
        },
        "captures": captures,
        "limits": [
            "This protocol follows a post-hoc extractor change after v1 failed; all v2 transfer findings remain exploratory.",
            "Capture scenario names do not establish per-flow ground truth; no unique publisher capture/timestamp join key exists.",
            "One benign capture and multiple attack captures limit population-level operating-point inference.",
            "No FPR, FNR, recall, precision, AUC, or pooled flow-level metrics are permissible.",
            "This does not establish independent capture/session confirmation, E6 structural faithfulness, SOC review, live IDS, or SLA acceptance.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path,
                        default=Path("docs/results/iomt-trafficdata-source-manifest.json"))
    parser.add_argument("--source-dir", type=Path,
                        default=Path(".local/data/iomt-trafficdata-v1/captures"))
    parser.add_argument("--conversion-receipt", type=Path,
                        default=Path(".local/data/iomt-trafficdata-v2/conversion-receipt.json"))
    parser.add_argument("--prepared-dir", type=Path,
                        default=Path(".local/data/iomt-trafficdata-v2/raw-ip-captures"))
    parser.add_argument("--output-dir", type=Path,
                        default=Path(".local/data/iomt-trafficdata-v2/cfm-output"))
    parser.add_argument("--extraction-log", type=Path,
                        default=Path(".local/data/iomt-trafficdata-v2/cfm-extraction-v2.log"))
    parser.add_argument("--execution-receipt", type=Path,
                        default=Path(".local/data/iomt-trafficdata-v2/execution-receipt-v2.json"))
    parser.add_argument("--cfm-dir", type=Path,
                        default=Path(".local/runs/iot23-v2-capture21-20261218/cfm/CICFlowMeter-4.0"))
    parser.add_argument("--protocol", type=Path, default=PROTOCOL_PATH)
    parser.add_argument("--out", type=Path,
                        default=Path("docs/results/iomt-trafficdata-cfm-extraction-audit-v2-20261219.json"))
    args = parser.parse_args()
    result = audit(source_manifest_path=args.source_manifest, source_dir=args.source_dir,
                   conversion_receipt_path=args.conversion_receipt, prepared_dir=args.prepared_dir,
                   output_dir=args.output_dir, extraction_log_path=args.extraction_log,
                   execution_receipt_path=args.execution_receipt, cfm_dir=args.cfm_dir,
                   protocol_path=args.protocol)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "scoring_permitted": result["scoring_permitted"],
                      "capture_count": len(result["captures"]), "out": str(args.out)}, sort_keys=True))


if __name__ == "__main__":
    main()
