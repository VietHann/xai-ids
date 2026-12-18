#!/usr/bin/env python3
"""Audit CICFlowMeter-to-IoT-23 label alignment without trusting CFM labels."""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re


CFM_FEATURE_EXCLUSIONS = {"Flow ID", "Src IP", "Src Port", "Dst IP", "Dst Port",
                          "Timestamp", "Label"}
MAX_OVERLAPPING_ZEEK_CONNECTIONS = 3
CFM_TIMESTAMP_FORMAT = "%d/%m/%Y %I:%M:%S %p"
TIMESTAMP_ROUNDING_TOLERANCE_SECONDS = 0.51


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def split_zeek_fields(line: str) -> list[str]:
    """Accept the tabs and legacy aligned spaces in the published v1 logs."""
    return re.split(r"\t+| {2,}", line.strip())


def connection_key(src_ip: str, src_port: str, dst_ip: str, dst_port: str,
                   protocol: str) -> tuple[tuple[tuple[str, str], tuple[str, str]], str]:
    endpoints = tuple(sorted([(src_ip, str(src_port)), (dst_ip, str(dst_port))]))
    return endpoints, str(protocol)


def read_zeek(path: Path) -> tuple[list[str], dict[tuple, list[dict]], Counter, int]:
    fields: list[str] = []
    connections: dict[tuple, list[dict]] = defaultdict(list)
    labels: Counter = Counter()
    malformed = 0
    rows = 0
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.startswith("#fields\t"):
                fields = split_zeek_fields(line.split("\t", 1)[1])
                continue
            if not line.strip() or line.startswith("#"):
                continue
            parts = split_zeek_fields(line)
            if not fields or len(parts) != len(fields):
                malformed += 1
                continue
            row = dict(zip(fields, parts))
            required = {"ts", "uid", "id.orig_h", "id.orig_p", "id.resp_h",
                        "id.resp_p", "proto", "duration", "label"}
            if not required.issubset(row):
                raise ValueError(f"Zeek label log lacks required columns: {sorted(required - row.keys())}")
            detail_col = "det_label" if "det_label" in row else "detailed-label"
            if detail_col not in row:
                raise ValueError("Zeek label log has no detailed label field")
            row["_detail"] = row[detail_col]
            row["_proto"] = {"tcp": "6", "udp": "17", "icmp": "1"}.get(row["proto"], row["proto"])
            row["_start"] = float(row["ts"])
            row["_duration"] = 0.0 if row["duration"] in {"-", "(empty)"} else float(row["duration"])
            row["_end"] = row["_start"] + row["_duration"]
            key = connection_key(row["id.orig_h"], row["id.orig_p"], row["id.resp_h"],
                                 row["id.resp_p"], row["_proto"])
            connections[key].append(row)
            labels[(row["label"], row["_detail"])] += 1
            rows += 1
    for group in connections.values():
        group.sort(key=lambda row: row["_start"])
    return fields, connections, labels, malformed


def parse_cfm_start(value: str) -> float:
    parsed = datetime.strptime(value, CFM_TIMESTAMP_FORMAT).replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def audit_capture(root: Path, source_id: str, out_json: Path, out_csv: Path,
                  extractor_jar: Path | None = None, native_library: Path | None = None,
                  extractor_runtime: str | None = None,
                  include_destination_port: bool = False,
                  dataset_version: str = "v1") -> dict:
    if dataset_version not in {"v1", "v2"}:
        raise ValueError("dataset_version must be v1 or v2")
    pcap = root / "capture.pcap"
    zeek_path = root / "conn.log.labeled"
    cfm_path = root / "cfm-output" / "capture.pcap_Flow.csv"
    for required_file in (pcap, zeek_path, cfm_path):
        if not required_file.is_file():
            raise FileNotFoundError(required_file)

    zeek_fields, zeek, zeek_labels, malformed = read_zeek(zeek_path)
    if malformed:
        raise ValueError(f"Malformed Zeek rows: {malformed}")

    candidates: list[tuple[dict, list[dict]]] = []
    cfm_labels = Counter()
    cfm_features: list[str] = []
    cfm_rows = 0
    no_tuple_overlap = 0
    mixed_label_interval = 0
    overlarge_interval = 0
    with cfm_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError("CICFlowMeter output has no header")
        required = {"Src IP", "Src Port", "Dst IP", "Dst Port", "Protocol",
                    "Timestamp", "Flow Duration", "Label"}
        if not required.issubset(reader.fieldnames):
            raise ValueError(f"Unexpected CICFlowMeter schema: {reader.fieldnames}")
        excluded = (CFM_FEATURE_EXCLUSIONS - {"Dst Port"}
                    if include_destination_port else CFM_FEATURE_EXCLUSIONS)
        cfm_features = [name for name in reader.fieldnames if name not in excluded]
        for row in reader:
            cfm_rows += 1
            cfm_labels[row["Label"]] += 1
            start = parse_cfm_start(row["Timestamp"])
            end = start + float(row["Flow Duration"]) / 1_000_000.0
            key = connection_key(row["Src IP"], row["Src Port"], row["Dst IP"],
                                 row["Dst Port"], row["Protocol"])
            same_tuple = zeek.get(key, [])
            overlaps = [zrow for zrow in same_tuple
                        if start - TIMESTAMP_ROUNDING_TOLERANCE_SECONDS <= zrow["_end"]
                        and zrow["_start"] <= end + TIMESTAMP_ROUNDING_TOLERANCE_SECONDS]
            if not overlaps:
                no_tuple_overlap += 1
                continue
            label_pairs = {(zrow["label"], zrow["_detail"]) for zrow in overlaps}
            if len(label_pairs) != 1:
                mixed_label_interval += 1
                continue
            if len(overlaps) > MAX_OVERLAPPING_ZEEK_CONNECTIONS:
                overlarge_interval += 1
                continue
            candidates.append((row, overlaps))

    uid_uses = Counter(zrow["uid"] for _, overlaps in candidates for zrow in overlaps)
    accepted: list[tuple[dict, list[dict]]] = [
        (row, overlaps) for row, overlaps in candidates
        if all(uid_uses[zrow["uid"]] == 1 for zrow in overlaps)
    ]
    reused_uid_rows = len(candidates) - len(accepted)

    mapped_rows: list[dict] = []
    binary_counts = Counter()
    detail_counts = Counter()
    overlap_counts = Counter()
    for cfm_row, overlaps in accepted:
        label, detail = overlaps[0]["label"], overlaps[0]["_detail"]
        mapped = {name: cfm_row[name] for name in cfm_features}
        mapped["label"] = label
        mapped["detail_label"] = detail
        mapped["zeek_uid_count"] = len(overlaps)
        mapped_rows.append(mapped)
        binary_counts[label] += 1
        detail_counts[detail] += 1
        overlap_counts[len(overlaps)] += 1

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=[*cfm_features, "label", "detail_label",
                                                    "zeek_uid_count"])
        writer.writeheader()
        writer.writerows(mapped_rows)

    report = {
        "schema_version": 1,
        "dataset": f"IoT-23 {dataset_version}",
        "capture_id": source_id,
        "source_files": {
            "pcap": {"path": str(pcap), "bytes": pcap.stat().st_size, "sha256": sha256(pcap)},
            "zeek_conn_log_labeled": {"path": str(zeek_path), "bytes": zeek_path.stat().st_size,
                                       "sha256": sha256(zeek_path)},
            "cicflowmeter_csv": {"path": str(cfm_path), "bytes": cfm_path.stat().st_size,
                                 "sha256": sha256(cfm_path)},
        },
        "extraction": {
            "extractor": "CICFlowMeter 4.0",
            "extractor_runtime": extractor_runtime,
            "extractor_jar": ({"path": str(extractor_jar), "sha256": sha256(extractor_jar)}
                              if extractor_jar else None),
            "native_jnetpcap_library": ({"path": str(native_library),
                                         "sha256": sha256(native_library)}
                                        if native_library else None),
            "protocol": "canonical bidirectional IP/port tuple + IP protocol and inclusive time interval overlap",
            "timestamp_assumption": "CICFlowMeter second-resolution timestamp parsed as UTC; observed alignment with Zeek epoch time",
            "timestamp_rounding_tolerance_seconds": TIMESTAMP_ROUNDING_TOLERANCE_SECONDS,
            "maximum_zeek_connections_per_cfm_row": MAX_OVERLAPPING_ZEEK_CONNECTIONS,
            "cfm_label_column_ignored": True,
            "cfm_rows": cfm_rows,
            "cfm_label_column_values_ignored": dict(cfm_labels),
            "zeek_rows": sum(map(len, zeek.values())),
            "zeek_malformed_rows": malformed,
            "zeek_unique_uid": len({row["uid"] for group in zeek.values() for row in group}),
            "zeek_publisher_label_counts": {f"{label}|{detail}": count
                                            for (label, detail), count in sorted(zeek_labels.items())},
            "no_interval_overlap": no_tuple_overlap,
            "mixed_label_or_detail_overlap": mixed_label_interval,
            "over_maximum_zeek_connection_count": overlarge_interval,
            "candidate_rows_before_uid_reuse_filter": len(candidates),
            "candidate_rows_removed_due_to_reused_zeek_uid": reused_uid_rows,
            "mapped_rows": len(accepted),
            "mapped_binary_label_counts": dict(binary_counts),
            "mapped_detail_label_counts": dict(detail_counts),
            "overlapping_zeek_uid_count_histogram": dict(sorted(overlap_counts.items())),
            "cfm_feature_count": len(cfm_features),
            "e1_destination_port_included": include_destination_port,
            "mapped_csv": {"path": str(out_csv), "bytes": out_csv.stat().st_size,
                           "sha256": sha256(out_csv)},
        },
        "interpretation": (
            "This is an exploratory label-homogeneous interval alignment, not a one-to-one reproduction "
            "of Zeek connections. A CICFlowMeter record may aggregate up to three publisher Zeek rows; "
            "only rows whose overlapping source labels agree and whose Zeek UIDs are not reused are kept. "
            + ("The retained Destination Port enables a supplementary frozen 15-feature CICIDS checkpoint "
               "transfer, but this remains exploratory and does not change the primary E1 denominator."
               if include_destination_port else
               "This auxiliary capture result cannot validate the project's existing CICIDS checkpoint or E1.")
        ),
        "code_sha256": {"audit_iot23_cfm_join.py": sha256(Path(__file__))},
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True,
                        help="Local directory with capture.pcap, conn.log.labeled, and cfm-output/")
    parser.add_argument("--capture-id", required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-csv", type=Path, required=True)
    parser.add_argument("--extractor-jar", type=Path)
    parser.add_argument("--native-library", type=Path)
    parser.add_argument("--extractor-runtime")
    parser.add_argument("--include-destination-port", action="store_true",
                        help="retain Dst Port for frozen CICIDS-2017 E1 feature mapping")
    parser.add_argument("--dataset-version", choices=("v1", "v2"), default="v1",
                        help="IoT-23 publisher version for provenance; default v1")
    args = parser.parse_args()
    report = audit_capture(args.root, args.capture_id, args.out_json, args.out_csv,
                           args.extractor_jar, args.native_library, args.extractor_runtime,
                           args.include_destination_port, args.dataset_version)
    extraction = report["extraction"]
    print(json.dumps({
        "capture_id": args.capture_id,
        "cfm_rows": extraction["cfm_rows"],
        "zeek_rows": extraction["zeek_rows"],
        "mapped_rows": extraction["mapped_rows"],
        "mapped_binary_label_counts": extraction["mapped_binary_label_counts"],
        "mapped_detail_label_counts": extraction["mapped_detail_label_counts"],
        "out_json": str(args.out_json),
        "out_csv": str(args.out_csv),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
