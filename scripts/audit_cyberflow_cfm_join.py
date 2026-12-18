#!/usr/bin/env python3
"""Strictly map CICFlowMeter rows to publisher-labelled CyberFlowIoT flows.

This is an exploratory cross-extractor join for selected CyberFlowIoT-GICAP
captures.  It does not alter the project's E1 denominator.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import time


FEATURES = (
    "Packet Length Std",
    "Total Length of Bwd Packets",
    "Subflow Bwd Bytes",
    "Destination Port",
    "Packet Length Variance",
    "Bwd Packet Length Mean",
    "Avg Bwd Segment Size",
    "Bwd Packet Length Max",
    "Init_Win_bytes_backward",
    "Total Length of Fwd Packets",
    "Subflow Fwd Bytes",
    "Init_Win_bytes_forward",
    "Average Packet Size",
    "Packet Length Mean",
    "Max Packet Length",
)
CFM_COLUMNS = {
    "Total Length of Bwd Packets": "Total Length of Bwd Packet",
    "Destination Port": "Dst Port",
    "Avg Bwd Segment Size": "Bwd Segment Size Avg",
    "Init_Win_bytes_backward": "Bwd Init Win Bytes",
    "Total Length of Fwd Packets": "Total Length of Fwd Packet",
    "Init_Win_bytes_forward": "FWD Init Win Bytes",
    "Max Packet Length": "Packet Length Max",
}
CFM_TIME_FORMAT = "%d/%m/%Y %I:%M:%S %p"
ROUNDING_TOLERANCE_SECONDS = 0.51


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _tuple_key(src_ip: str, src_port: str, dst_ip: str, dst_port: str,
               protocol: str) -> tuple:
    endpoints = sorted([(src_ip.strip(), int(src_port)),
                        (dst_ip.strip(), int(dst_port))])
    return int(protocol), endpoints[0], endpoints[1]


def _cfm_row(row: dict[str, str]) -> tuple[tuple, float, float, dict[str, float]]:
    values = {}
    for feature in FEATURES:
        value = float(row[CFM_COLUMNS.get(feature, feature)])
        if not math.isfinite(value):
            raise ValueError("nonfinite_feature")
        values[feature] = value
    key = _tuple_key(row["Src IP"], row["Src Port"], row["Dst IP"],
                     row["Dst Port"], row["Protocol"])
    start = datetime.strptime(row["Timestamp"].strip(), CFM_TIME_FORMAT).replace(
        tzinfo=timezone.utc
    ).timestamp()
    duration = float(row["Flow Duration"]) / 1_000_000.0
    if not math.isfinite(duration) or duration < 0:
        raise ValueError("invalid_flow_duration")
    return key, start, start + duration, values


def _publisher_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        required = {
            "id", "src_ip", "src_port", "dst_ip", "dst_port", "protocol",
            "bidirectional_first_seen_ms", "bidirectional_last_seen_ms", "label",
            "attack_type",
        }
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(f"Unexpected publisher-labelled CSV schema: {path}")
        rows = list(reader)
        return list(reader.fieldnames), rows


def _cfm_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        required = {CFM_COLUMNS.get(name, name) for name in FEATURES} | {
            "Src IP", "Src Port", "Dst IP", "Dst Port", "Protocol",
            "Timestamp", "Flow Duration",
        }
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(f"Unexpected CICFlowMeter CSV schema: {path}")
        rows = list(reader)
        return list(reader.fieldnames), rows


def _capture_mapping(cfm_path: Path, publisher_path: Path, *, capture_id: str,
                     expected_label: str | None = None) -> tuple[list[dict], dict]:
    if not capture_id.strip():
        raise ValueError("capture_id must be nonempty")
    cfm_fields, cfm_rows = _cfm_rows(cfm_path)
    publisher_fields, publisher_rows = _publisher_rows(publisher_path)
    if len({row["id"] for row in publisher_rows}) != len(publisher_rows):
        raise ValueError("Publisher flow IDs are not unique within this capture")

    index: dict[tuple, list[tuple[int, float, float, str, str]]] = {}
    publisher_labels: dict[str, int] = {}
    for row_index, row in enumerate(publisher_rows):
        label = row["label"].strip()
        if label not in {"0", "1"}:
            raise ValueError(f"Unexpected publisher binary label: {label!r}")
        publisher_labels[label] = publisher_labels.get(label, 0) + 1
        key = _tuple_key(row["src_ip"], row["src_port"], row["dst_ip"],
                         row["dst_port"], row["protocol"])
        start = float(row["bidirectional_first_seen_ms"]) / 1000.0
        end = float(row["bidirectional_last_seen_ms"]) / 1000.0
        if not (math.isfinite(start) and math.isfinite(end) and end >= start):
            raise ValueError("Invalid publisher flow interval")
        index.setdefault(key, []).append(
            (row_index, start, end, label, row["attack_type"].strip())
        )

    stats = {
        "cfm_input_rows": len(cfm_rows),
        "publisher_input_rows": len(publisher_rows),
        "publisher_label_counts": publisher_labels,
        "cfm_invalid_rows": 0,
        "cfm_no_tuple_time_match_rows": 0,
        "cfm_conflicting_publisher_label_rows": 0,
        "cfm_candidate_rows_before_reuse_filter": 0,
        "publisher_rows_used_by_multiple_cfm_rows": 0,
        "cfm_rows_removed_for_reused_publisher_rows": 0,
        "mapped_rows": 0,
    }
    candidates = []
    usage: dict[int, int] = {}
    tolerance = ROUNDING_TOLERANCE_SECONDS
    for cfm_index, row in enumerate(cfm_rows):
        try:
            key, start, end, features = _cfm_row(row)
        except (KeyError, TypeError, ValueError, OverflowError):
            stats["cfm_invalid_rows"] += 1
            continue
        matches = [item for item in index.get(key, ())
                   if end + tolerance >= item[1] and start - tolerance <= item[2]]
        if not matches:
            stats["cfm_no_tuple_time_match_rows"] += 1
            continue
        labels = {item[3] for item in matches}
        detail_labels = {item[4] for item in matches}
        if len(labels) != 1 or len(detail_labels) != 1:
            stats["cfm_conflicting_publisher_label_rows"] += 1
            continue
        stats["cfm_candidate_rows_before_reuse_filter"] += 1
        for item in matches:
            usage[item[0]] = usage.get(item[0], 0) + 1
        label = labels.pop()
        detail = "Benign" if label == "0" else next(iter(detail_labels))
        candidates.append((cfm_index, features, label, detail, matches))

    reused_ids = {row_index for row_index, count in usage.items() if count > 1}
    stats["publisher_rows_used_by_multiple_cfm_rows"] = len(reused_ids)
    mapped = []
    for cfm_index, features, label, detail, matches in candidates:
        if any(match[0] in reused_ids for match in matches):
            stats["cfm_rows_removed_for_reused_publisher_rows"] += 1
            continue
        if expected_label is not None and label != expected_label:
            raise ValueError(
                f"Capture {capture_id!r} contains an unexpected publisher label {label}"
            )
        mapped.append({**features, "label": "Benign" if label == "0" else "Malicious",
                       "detail_label": detail, "capture_id": capture_id,
                       "cfm_row_index": cfm_index})
    stats["mapped_rows"] = len(mapped)
    stats["mapped_label_counts"] = {
        label: sum(row["label"] == label for row in mapped)
        for label in ("Benign", "Malicious")
    }
    stats["mapped_detail_counts"] = {
        label: sum(row["detail_label"] == label for row in mapped)
        for label in sorted({row["detail_label"] for row in mapped})
    }
    stats["cfm_header_sha256"] = hashlib.sha256(
        ",".join(cfm_fields).encode("utf-8")
    ).hexdigest()
    stats["publisher_header_sha256"] = hashlib.sha256(
        ",".join(publisher_fields).encode("utf-8")
    ).hexdigest()
    return mapped, stats


def build_dataset(benign_cfm: Path, benign_publisher: Path,
                  attack_cfm: Path, attack_publisher: Path,
                  attack_capture_id: str,
                  benign_capture_id: str = "cyberflow-benign-00001") -> tuple[list[dict], dict]:
    benign_rows, benign_stats = _capture_mapping(
        benign_cfm, benign_publisher, capture_id=benign_capture_id,
        expected_label="0",
    )
    attack_rows, attack_stats = _capture_mapping(
        attack_cfm, attack_publisher, capture_id=attack_capture_id,
    )
    rows = benign_rows + attack_rows
    labels = {row["label"] for row in rows}
    if labels != {"Benign", "Malicious"}:
        raise ValueError("Mapped CyberFlow sample must contain both binary classes")
    receipt = {
        "schema_version": 1,
        "status": "completed_exploratory_cyberflow_cfm_publisher_flow_join",
        "dataset": "CyberFlowIoT-GICAP v1 (2026)",
        "scope": (
            "Selected benign and Nmap Recon capture files only. CICFlowMeter v4 rows "
            "are joined to publisher-labelled NFStream rows using canonical "
            "bidirectional endpoint tuples and interval overlap with a 0.51 second "
            "tolerance for CICFlowMeter second-resolution timestamps. Conflicting "
            "labels and any CICFlowMeter row that reuses a publisher row are dropped. "
            "The joined rows are exploratory and are outside the three-dataset E1 denominator."
        ),
        "feature_names": list(FEATURES),
        "extractor": "CICFlowMeter 4.0",
        "join_protocol": {
            "tuple": "IP protocol and canonical bidirectional (IP, port) endpoints",
            "interval": "Inclusive overlap of CICFlowMeter [timestamp, timestamp + duration] and publisher [first_seen, last_seen]",
            "timestamp_format": CFM_TIME_FORMAT,
            "timestamp_timezone": "UTC, as used in the published marker/flow manifests",
            "cfm_flow_duration_unit": "microseconds, converted to seconds",
            "rounding_tolerance_seconds": ROUNDING_TOLERANCE_SECONDS,
            "publisher_source_row_reuse": "Every CICFlowMeter row referencing a publisher row used by multiple CICFlowMeter rows is excluded",
            "multi_publisher_rows_per_cfm": "Allowed only when all overlapping publisher rows have the same binary and detail label",
        },
        "captures": {
            "benign": {
                "capture_id": benign_capture_id,
                "cfm_csv": {"path": str(benign_cfm), "bytes": benign_cfm.stat().st_size,
                            "sha256": sha256(benign_cfm)},
                "publisher_labelled_csv": {"path": str(benign_publisher),
                                            "bytes": benign_publisher.stat().st_size,
                                            "sha256": sha256(benign_publisher)},
                **benign_stats,
            },
            "attack": {
                "capture_id": attack_capture_id,
                "cfm_csv": {"path": str(attack_cfm), "bytes": attack_cfm.stat().st_size,
                            "sha256": sha256(attack_cfm)},
                "publisher_labelled_csv": {"path": str(attack_publisher),
                                            "bytes": attack_publisher.stat().st_size,
                                            "sha256": sha256(attack_publisher)},
                **attack_stats,
            },
        },
        "support": {
            "total": len(rows),
            "Benign": sum(row["label"] == "Benign" for row in rows),
            "Malicious": sum(row["label"] == "Malicious" for row in rows),
            "by_detail_label": {
                name: sum(row["detail_label"] == name for row in rows)
                for name in sorted({row["detail_label"] for row in rows})
            },
        },
        "runtime": {"python": platform.python_version()},
    }
    return rows, receipt


def write_csv_new(path: Path, rows: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite mapped dataset: {path}")
    fields = [*FEATURES, "label", "detail_label", "capture_id", "cfm_row_index"]
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benign-cfm", type=Path, required=True)
    parser.add_argument("--benign-publisher", type=Path, required=True)
    parser.add_argument("--attack-cfm", type=Path, required=True)
    parser.add_argument("--attack-publisher", type=Path, required=True)
    parser.add_argument("--attack-capture-id", required=True)
    parser.add_argument("--benign-capture-id", default="cyberflow-benign-00001")
    parser.add_argument("--out-csv", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    rows, receipt = build_dataset(
        args.benign_cfm, args.benign_publisher,
        args.attack_cfm, args.attack_publisher,
        args.attack_capture_id, args.benign_capture_id,
    )
    write_csv_new(args.out_csv, rows)
    receipt["mapped_csv"] = {"path": str(args.out_csv), "bytes": args.out_csv.stat().st_size,
                             "sha256": sha256(args.out_csv)}
    receipt["elapsed_seconds"] = time.perf_counter() - started
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")
    print(json.dumps({"support": receipt["support"], "out_csv": str(args.out_csv),
                      "out_json": str(args.out_json)}, sort_keys=True))


if __name__ == "__main__":
    main()
