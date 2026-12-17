#!/usr/bin/env python3
"""Freeze a deterministic label-stratified GeNIS TCP flow sample before scoring."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

from genis_cfm_join import (
    E1_15_CFM_COLUMNS,
    E1_15_TARGET_FEATURES,
    _matching_windows,
    _valid_flow_features,
    read_ground_truth,
    sha256,
)


CAPTURE_PLAN = (
    ("bruteforce-smb", "attack-bruteforce-smb.pcap"),
    ("bruteforce-ssh", "attack-bruteforce-ssh.pcap"),
    ("bruteforce-ftp", "attack-bruteforce-ssh-ftp.pcap"),
    ("dos-slowloris", "attack-dos-slowloris.pcap"),
)
SAMPLE_PROTOCOL = "e6-genis-packetization-multiflow-v1"
CFM_TIMESTAMP_FORMAT = "%d/%m/%Y %I:%M:%S %p"


def _candidate_hash(label: str, flow: dict) -> str:
    identity = "|".join((
        SAMPLE_PROTOCOL,
        label,
        flow["_src_ip"],
        str(flow["_src_port"]),
        flow["_dst_ip"],
        str(flow["_dst_port"]),
        str(flow["_protocol"]),
        f"{flow['_start']:.6f}",
    ))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def select_candidates(ground_truth: Path, cfm_dir: Path, capture_dir: Path,
                      *, per_label: int = 5, boundary_margin_seconds: float = 2.0
                      ) -> dict:
    if per_label < 1:
        raise ValueError("per_label must be positive")
    if boundary_margin_seconds < 0:
        raise ValueError("boundary_margin_seconds must be nonnegative")
    selected = []
    source_records = []
    exclusions = {}
    for label, capture_name in CAPTURE_PLAN:
        capture = capture_dir / capture_name
        cfm_csv = cfm_dir / f"{capture_name}_Flow.csv"
        if not capture.is_file() or not cfm_csv.is_file():
            raise FileNotFoundError(f"Missing GeNIS source for {label}: {capture} or {cfm_csv}")
        capture_sha = sha256(capture)
        cfm_sha = sha256(cfm_csv)
        windows = read_ground_truth(ground_truth, label)
        candidates = []
        counts = {"input_rows": 0, "valid_tcp_rows": 0, "payload_rows": 0,
                  "unique_window_rows": 0, "inside_boundary_margin_rows": 0}
        with cfm_csv.open(newline="", encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                counts["input_rows"] += 1
                flow, invalid = _valid_flow_features(
                    row, E1_15_TARGET_FEATURES, E1_15_CFM_COLUMNS
                )
                if invalid or flow["_protocol"] != 6:
                    continue
                counts["valid_tcp_rows"] += 1
                forward_bytes = float(row.get("Total Length of Fwd Packet", 0) or 0)
                backward_bytes = float(row.get("Total Length of Bwd Packet", 0) or 0)
                if forward_bytes + backward_bytes <= 0:
                    continue
                counts["payload_rows"] += 1
                matches = _matching_windows(flow, windows)
                if len(matches) != 1:
                    continue
                counts["unique_window_rows"] += 1
                window = matches[0]
                start_margin = flow["_start"] - window["start"]
                end_margin = window["end"] - flow["_end"]
                if min(start_margin, end_margin) < boundary_margin_seconds:
                    continue
                counts["inside_boundary_margin_rows"] += 1
                features = {name: float(row[E1_15_CFM_COLUMNS.get(name, name)])
                            for name in E1_15_TARGET_FEATURES}
                selection_hash = _candidate_hash(label, flow)
                candidates.append({
                    "label": label,
                    "capture_file": str(capture),
                    "capture_sha256": capture_sha,
                    "cfm_csv": str(cfm_csv),
                    "cfm_csv_sha256": cfm_sha,
                    "tuple": {
                        "src_ip": flow["_src_ip"], "src_port": flow["_src_port"],
                        "dst_ip": flow["_dst_ip"], "dst_port": flow["_dst_port"],
                        "protocol": "TCP",
                    },
                    "cfm_timestamp": row["Timestamp"],
                    "source_flow_id": row["Flow ID"],
                    "flow_start_seconds": flow["_start"],
                    "flow_end_seconds": flow["_end"],
                    "flow_duration_microseconds": float(row["Flow Duration"]),
                    "label_window": {
                        "start_seconds": window["start"], "end_seconds": window["end"],
                        "detail_label": window["label"],
                        "start_margin_seconds": start_margin,
                        "end_margin_seconds": end_margin,
                    },
                    "source_feature_vector": features,
                    "selection_key_sha256": selection_hash,
                })
        candidates.sort(key=lambda candidate: candidate["selection_key_sha256"])
        if len(candidates) < per_label:
            raise ValueError(f"Only {len(candidates)} eligible flows for {label}; need {per_label}")
        for index, candidate in enumerate(candidates[:per_label], start=1):
            candidate["case_id"] = f"{label}-{index:02d}"
            selected.append(candidate)
        exclusions[label] = {**counts, "eligible_rows": len(candidates),
                             "selected_rows": per_label}
        source_records.append({
            "label": label,
            "capture": {"path": str(capture), "sha256": capture_sha},
            "cfm_csv": {"path": str(cfm_csv), "sha256": cfm_sha},
            "label_windows": len(windows),
        })
    return {
        "schema_version": 1,
        "status": "selected_before_model_scoring",
        "dataset": "GeNIS GECAD v1.0.0, CC BY 4.0",
        "sampling_protocol": SAMPLE_PROTOCOL,
        "selection": (
            "For each predefined TCP attack detail label, retain flows with valid 15-feature CFM rows, "
            "positive TCP payload bytes, one strict publisher-window match, and at least the configured "
            "time margin from both window boundaries. Sort by SHA-256 of protocol, label, five-tuple, "
            "and CFM start time; take the first N. No model scores or decisions are read."
        ),
        "per_label": per_label,
        "boundary_margin_seconds": boundary_margin_seconds,
        "ground_truth": {"path": str(ground_truth), "sha256": sha256(ground_truth)},
        "sources": source_records,
        "selection_counts": exclusions,
        "cases": selected,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--capture-dir", type=Path, required=True)
    parser.add_argument("--cfm-dir", type=Path, required=True)
    parser.add_argument("--per-label", type=int, default=5)
    parser.add_argument("--boundary-margin-seconds", type=float, default=2.0)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite sample manifest: {args.output}")
    manifest = select_candidates(
        args.ground_truth, args.cfm_dir, args.capture_dir,
        per_label=args.per_label,
        boundary_margin_seconds=args.boundary_margin_seconds,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(json.dumps({"case_count": len(manifest["cases"]),
                      "selection_counts": manifest["selection_counts"],
                      "manifest": str(args.output)}, indent=2))


if __name__ == "__main__":
    main()
