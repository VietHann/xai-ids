#!/usr/bin/env python3
"""Score-blind schema, finite-value, and publisher-label audit for CUPID Human CSV."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path


# Names used by the frozen CICIDS-2017 Stage 1 bundle -> CUPID's CICFlowMeter CSV.
FEATURE_MAP = {
    "Packet Length Std": "Packet Length Std",
    "Total Length of Bwd Packets": "Total Length of Bwd Packet",
    "Subflow Bwd Bytes": "Subflow Bwd Bytes",
    "Destination Port": "Dst Port",
    "Packet Length Variance": "Packet Length Variance",
    "Bwd Packet Length Mean": "Bwd Packet Length Mean",
    "Avg Bwd Segment Size": "Bwd Segment Size Avg",
    "Bwd Packet Length Max": "Bwd Packet Length Max",
    "Init_Win_bytes_backward": "Bwd Init Win Bytes",
    "Total Length of Fwd Packets": "Total Length of Fwd Packet",
    "Subflow Fwd Bytes": "Subflow Fwd Bytes",
    "Init_Win_bytes_forward": "FWD Init Win Bytes",
    "Average Packet Size": "Average Packet Size",
    "Packet Length Mean": "Packet Length Mean",
    "Max Packet Length": "Packet Length Max",
}
ATTACK_SOURCE_IPS = {"10.10.10.1", "10.10.10.2"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def audit(path: Path) -> dict:
    columns = None
    errors = []
    rows = 0
    label_counts = {"0": 0, "1": 0, "other": 0}
    attack_source_mismatches = 0
    benign_rows_from_attack_hosts = 0
    bad_numeric = {name: 0 for name in FEATURE_MAP.values()}
    ranges = {name: [math.inf, -math.inf] for name in FEATURE_MAP.values()}
    unique_sources = set()

    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        try:
            columns = next(reader)
        except StopIteration:
            raise ValueError("CUPID CSV is empty")
        if len(columns) != len(set(columns)):
            errors.append("duplicate_header")
        if columns.count("") != 1:
            errors.append("expected_one_export_index_column")
        required = {"Label", "Src IP", *FEATURE_MAP.values()}
        missing = sorted(required - set(columns))
        if missing:
            errors.append("missing_required_columns")
        if missing:
            return {
                "status": "stop", "file_bytes": path.stat().st_size,
                "sha256": sha256(path), "header_columns": len(columns),
                "missing_columns": missing, "errors": errors,
                "model_loaded": False,
            }

        index = {name: columns.index(name) for name in required}
        for line_number, row in enumerate(reader, start=2):
            rows += 1
            if len(row) != len(columns):
                errors.append(f"row_width_mismatch_at_line_{line_number}")
                if len(errors) > 20:
                    break
                continue
            label = row[index["Label"]].strip()
            src_ip = row[index["Src IP"]].strip()
            unique_sources.add(src_ip)
            if label in ("0", "1"):
                label_counts[label] += 1
            else:
                label_counts["other"] += 1
            if label == "1" and src_ip not in ATTACK_SOURCE_IPS:
                attack_source_mismatches += 1
            elif label == "0" and src_ip in ATTACK_SOURCE_IPS:
                # CUPID labels the normal surfing captures separately from
                # the DVWA attack captures; the same tester IP can occur in both.
                benign_rows_from_attack_hosts += 1
            for feature in FEATURE_MAP.values():
                text = row[index[feature]].strip()
                try:
                    value = float(text)
                except ValueError:
                    bad_numeric[feature] += 1
                    continue
                if not math.isfinite(value):
                    bad_numeric[feature] += 1
                    continue
                ranges[feature][0] = min(ranges[feature][0], value)
                ranges[feature][1] = max(ranges[feature][1], value)

    normalized_ranges = {
        name: ([lo, hi] if math.isfinite(lo) and math.isfinite(hi) else None)
        for name, (lo, hi) in ranges.items()
    }
    if label_counts["other"]:
        errors.append("unsupported_label_values")
    if not label_counts["0"] or not label_counts["1"]:
        errors.append("missing_binary_class_support")
    if attack_source_mismatches:
        errors.append("attack_label_from_unlisted_source_ip")
    if any(bad_numeric.values()):
        errors.append("non_numeric_or_nonfinite_model_feature")
    if rows == 0:
        errors.append("no_data_rows")

    return {
        "status": "pass" if not errors else "stop",
        "file_bytes": path.stat().st_size,
        "sha256": sha256(path),
        "header_columns": len(columns),
        "header": columns,
        "rows": rows,
        "label_support": label_counts,
        "attack_label_source_ip_mismatches": attack_source_mismatches,
        "benign_rows_from_attack_hosts": benign_rows_from_attack_hosts,
        "unique_source_ip_count": len(unique_sources),
        "feature_map": FEATURE_MAP,
        "bad_numeric_or_nonfinite_by_feature": bad_numeric,
        "finite_min_max_by_feature": normalized_ranges,
        "errors": errors,
        "model_loaded": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.input)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "status", "file_bytes", "sha256", "rows", "label_support",
        "attack_label_source_ip_mismatches", "benign_rows_from_attack_hosts",
        "bad_numeric_or_nonfinite_by_feature",
        "errors", "model_loaded") if key in result}, ensure_ascii=False))
    return 0 if result["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
