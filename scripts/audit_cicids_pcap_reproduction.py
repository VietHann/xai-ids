#!/usr/bin/env python3
"""Compare pinned CICFlowMeter output with the publisher CICIDS Tuesday CSV.

This is an exploratory audit only. The 38-field signature below was selected
from the first 50,000 packets before applying it to the full capture. It must
not be treated as a ground-truth flow identifier or a confirmatory metric.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ALIASES = {
    "Dst Port": "Destination Port",
    "Total Fwd Packet": "Total Fwd Packets",
    "Total Bwd packets": "Total Backward Packets",
    "Total Length of Fwd Packet": "Total Length of Fwd Packets",
    "Total Length of Bwd Packet": "Total Length of Bwd Packets",
    "Packet Length Min": "Min Packet Length",
    "Packet Length Max": "Max Packet Length",
    "CWR Flag Count": "CWE Flag Count",
    "Fwd Segment Size Avg": "Avg Fwd Segment Size",
    "Bwd Segment Size Avg": "Avg Bwd Segment Size",
    "Fwd Bytes/Bulk Avg": "Fwd Avg Bytes/Bulk",
    "Fwd Packet/Bulk Avg": "Fwd Avg Packets/Bulk",
    "Fwd Bulk Rate Avg": "Fwd Avg Bulk Rate",
    "Bwd Bytes/Bulk Avg": "Bwd Avg Bytes/Bulk",
    "Bwd Packet/Bulk Avg": "Bwd Avg Packets/Bulk",
    "Bwd Bulk Rate Avg": "Bwd Avg Bulk Rate",
    "FWD Init Win Bytes": "Init_Win_bytes_forward",
    "Bwd Init Win Bytes": "Init_Win_bytes_backward",
    "Fwd Act Data Pkts": "act_data_pkt_fwd",
    "Fwd Seg Size Min": "min_seg_size_forward",
}
PILOT_SIGNATURE = (
    "Dst Port", "Flow Duration", "Total Fwd Packet", "Total Bwd packets",
    "Total Length of Fwd Packet", "Total Length of Bwd Packet",
    "Fwd Packet Length Max", "Fwd Packet Length Min",
    "Fwd Packet Length Mean", "Fwd Packet Length Std",
    "Bwd Packet Length Max", "Bwd Packet Length Min",
    "Bwd Packet Length Mean", "Bwd Packet Length Std", "Flow Packets/s",
    "Flow IAT Min", "Fwd PSH Flags", "Bwd PSH Flags", "Fwd URG Flags",
    "Bwd URG Flags", "Fwd Packets/s", "Bwd Packets/s",
    "Packet Length Min", "Packet Length Max", "Packet Length Mean",
    "Packet Length Std", "Packet Length Variance", "CWR Flag Count",
    "ECE Flag Count", "Down/Up Ratio", "Average Packet Size",
    "Fwd Segment Size Avg", "Bwd Segment Size Avg", "Fwd Bytes/Bulk Avg",
    "Fwd Packet/Bulk Avg", "Fwd Bulk Rate Avg", "Fwd Act Data Pkts",
    "Active Std",
)
CORE_KEY = (
    "Dst Port", "Flow Duration", "Total Fwd Packet", "Total Bwd packets",
    "Total Length of Fwd Packet", "Total Length of Bwd Packet",
)
NON_FEATURE_COLUMNS = {"Flow ID", "Src IP", "Src Port", "Dst IP", "Timestamp", "Label"}


def parse_number(value: str | None) -> float:
    try:
        return float(value.strip()) if value is not None else math.nan
    except (AttributeError, ValueError):
        return math.nan


def make_key(row: dict[str, str], names: tuple[str, ...]) -> tuple[int, ...] | None:
    values = [parse_number(row.get(name)) for name in names]
    if not all(math.isfinite(value) for value in values):
        return None
    return tuple(round(value) for value in values)


def same_value(left: float, right: float, rtol: float, atol: float) -> bool:
    return (math.isnan(left) and math.isnan(right)) or math.isclose(
        left, right, rel_tol=rtol, abs_tol=atol
    )


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit(
    publisher_csv: Path,
    extracted_csv: Path,
    *,
    rtol: float = 1e-6,
    atol: float = 1e-5,
    pcap_sha256: str | None = None,
    extractor_commit: str | None = None,
) -> dict[str, Any]:
    raw_by_key: dict[tuple[int, ...], list[tuple[int, str, tuple[float, ...]]]] = defaultdict(list)
    label_counts: Counter[str] = Counter()
    publisher_rows = 0
    total = 0
    key_hits = 0
    unique_key_hits = 0
    key_misses = 0
    signature_hits = 0
    unique_signature_hits = 0
    ambiguous_signature_hits = 0
    signature_misses = 0
    full_feature_exact = 0
    source_row_usage: Counter[int] = Counter()
    mapped_labels: Counter[str] = Counter()
    mismatch_counts: Counter[str] = Counter()
    compared_values = 0
    matching_values = 0

    with publisher_csv.open(newline="", encoding="utf-8-sig") as raw_stream:
        raw_reader = csv.DictReader(raw_stream)
        raw_headers = {name.strip() for name in raw_reader.fieldnames or []}
        with extracted_csv.open(newline="", encoding="utf-8-sig") as flow_stream:
            flow_reader = csv.DictReader(flow_stream)
            common_features = [
                (name, ALIASES.get(name, name))
                for name in (flow_reader.fieldnames or [])
                if name not in NON_FEATURE_COLUMNS
                and ALIASES.get(name, name) in raw_headers
            ]
            common_index = {name: index for index, (name, _) in enumerate(common_features)}
            signature = [name for name in PILOT_SIGNATURE if name in common_index]
            signature_indexes = [common_index[name] for name in signature]
            raw_key_names = tuple(ALIASES.get(name, name) for name in CORE_KEY)

            for row_number, raw in enumerate(raw_reader, start=1):
                row = {name.strip(): value for name, value in raw.items()}
                publisher_rows += 1
                label_counts[row.get("Label", "").strip()] += 1
                key = make_key(row, raw_key_names)
                if key is not None:
                    values = tuple(parse_number(row.get(raw_name)) for _, raw_name in common_features)
                    raw_by_key[key].append((row_number, row.get("Label", "").strip(), values))

            for flow in flow_reader:
                total += 1
                key = make_key(flow, CORE_KEY)
                candidates = raw_by_key.get(key, []) if key is not None else []
                if not candidates:
                    key_misses += 1
                    continue
                key_hits += 1
                if len(candidates) == 1:
                    unique_key_hits += 1

                matching = []
                for row_number, label, values in candidates:
                    if all(
                        same_value(parse_number(flow.get(name)), values[index], rtol, atol)
                        for name, index in zip(signature, signature_indexes)
                    ):
                        matching.append((row_number, label, values))
                if not matching:
                    signature_misses += 1
                    continue
                signature_hits += 1
                if len(matching) != 1:
                    ambiguous_signature_hits += 1
                    continue

                row_number, label, values = matching[0]
                unique_signature_hits += 1
                source_row_usage[row_number] += 1
                mapped_labels[label] += 1
                row_matches = 0
                for index, (name, _) in enumerate(common_features):
                    if same_value(parse_number(flow.get(name)), values[index], rtol, atol):
                        row_matches += 1
                    else:
                        mismatch_counts[name] += 1
                compared_values += len(common_features)
                matching_values += row_matches
                if row_matches == len(common_features):
                    full_feature_exact += 1

    reused = [count for count in source_row_usage.values() if count > 1]
    return {
        "audit": "exploratory_pilot_signature_join",
        "signature_origin": "selected on first 50,000 PCAP packets before full-capture comparison",
        "tolerance": {"relative": rtol, "absolute": atol},
        "extractor": {"commit": extractor_commit},
        "pcap": {"sha256": pcap_sha256},
        "inputs": {
            "publisher_csv": {
                "path": str(publisher_csv),
                "bytes": publisher_csv.stat().st_size,
                "sha256": file_sha256(publisher_csv),
            },
            "extracted_csv": {
                "path": str(extracted_csv),
                "bytes": extracted_csv.stat().st_size,
                "sha256": file_sha256(extracted_csv),
            },
        },
        "counts": {
            "extracted_flow_rows": total,
            "publisher_rows": publisher_rows,
            "publisher_labels": dict(sorted(label_counts.items())),
            "common_numeric_features": len(common_features),
            "pilot_signature_features": len(signature),
            "core_key_candidates": key_hits,
            "unique_core_key_candidates": unique_key_hits,
            "no_core_key_candidate": key_misses,
            "signature_matches_including_ambiguous": signature_hits,
            "unique_signature_matches": unique_signature_hits,
            "ambiguous_signature_matches": ambiguous_signature_hits,
            "core_candidates_without_signature_match": signature_misses,
            "unique_signature_label_counts": dict(sorted(mapped_labels.items())),
            "unique_publisher_rows": sum(count == 1 for count in source_row_usage.values()),
            "reused_publisher_rows": len(reused),
            "flow_mappings_using_reused_rows": sum(reused),
            "full_common_feature_exact_matches": full_feature_exact,
        },
        "common_feature_agreement": (
            matching_values / compared_values if compared_values else None
        ),
        "top_feature_mismatches": [
            {"feature": name, "rows": count}
            for name, count in mismatch_counts.most_common(20)
        ],
        "interpretation": (
            "Exploratory label join only. Ambiguous/unmatched rows are excluded. "
            "The signature is not a packet-level flow identifier, row-level labels "
            "are not independently confirmed, and nonzero differences across the "
            "common feature vectors prohibit claiming exact extractor reproduction."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("publisher_csv", type=Path)
    parser.add_argument("extracted_csv", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="Write aggregate JSON audit")
    parser.add_argument("--pcap-sha256")
    parser.add_argument("--extractor-commit")
    parser.add_argument("--rtol", type=float, default=1e-6)
    parser.add_argument("--atol", type=float, default=1e-5)
    args = parser.parse_args()
    report = audit(
        args.publisher_csv,
        args.extracted_csv,
        rtol=args.rtol,
        atol=args.atol,
        pcap_sha256=args.pcap_sha256,
        extractor_commit=args.extractor_commit,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report["counts"], sort_keys=True))
    print(f"common_feature_agreement={report['common_feature_agreement']:.8f}")
    print(f"out={args.out}")


if __name__ == "__main__":
    main()
