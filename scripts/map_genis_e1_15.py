#!/usr/bin/env python3
"""Build hash-bound GeNIS strict-join CSVs with the fifteen CICIDS E1 features."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from genis_cfm_join import (
    E1_15_CFM_COLUMNS,
    E1_15_TARGET_FEATURES,
    build_receipt,
    map_capture_rows,
    read_ground_truth,
    sha256,
    write_csv_new,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior-join-dir", type=Path, required=True,
                        help="directory with the five existing strict-join receipts")
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--benign-pcap", type=Path, required=True)
    parser.add_argument("--benign-csv", type=Path, required=True)
    parser.add_argument("--cfm-output-dir", type=Path, required=True)
    parser.add_argument("--extractor-jar", type=Path, required=True)
    parser.add_argument("--native-library", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for prior_path in sorted(args.prior_join_dir.glob("*.json")):
        prior = json.loads(prior_path.read_text(encoding="utf-8"))
        attack_id = prior["label_alignment"]["attack_capture_id"]
        details = prior["label_alignment"]["attack_detail_labels"]
        attack_pcap = Path(prior["source_files"]["attack_pcapng"]["path"])
        attack_csv = args.cfm_output_dir / f"{attack_pcap.name}_Flow.csv"
        if not attack_csv.is_file():
            attack_csv = args.cfm_output_dir / f"{attack_pcap.stem}.pcap_Flow.csv"
        windows = [window for label in details
                   for window in read_ground_truth(args.ground_truth, label)]
        started = time.perf_counter()
        rows, counts = map_capture_rows(
            args.benign_csv, attack_csv, windows,
            benign_capture_id=prior["label_alignment"]["benign_capture_id"],
            attack_capture_id=attack_id,
            feature_names=E1_15_TARGET_FEATURES,
            input_columns=E1_15_CFM_COLUMNS,
        )
        for key in ("benign_input_rows", "benign_mapped_rows", "attack_input_rows",
                    "attack_mapped_rows", "attack_tuple_candidate_rows",
                    "attack_outside_or_crossing_window_rows",
                    "attack_ambiguous_window_rows"):
            if counts[key] != prior["label_alignment"]["counts"][key]:
                raise ValueError(f"{attack_id}: strict row selection changed for {key}")
        csv_path = args.out_dir / f"{prior_path.stem}-e1-15.csv"
        receipt_path = args.out_dir / f"{prior_path.stem}-e1-15.json"
        write_csv_new(csv_path, rows, E1_15_TARGET_FEATURES)
        receipt = build_receipt(
            ground_truth=args.ground_truth,
            benign_pcap=args.benign_pcap,
            attack_pcap=attack_pcap,
            benign_csv=args.benign_csv,
            attack_csv=attack_csv,
            mapped_csv=csv_path,
            extractor_jar=args.extractor_jar,
            native_library=args.native_library,
            counts=counts,
            elapsed_seconds=time.perf_counter() - started,
            attack_detail_labels=details,
            benign_capture_id=prior["label_alignment"]["benign_capture_id"],
            attack_capture_id=attack_id,
            feature_names=E1_15_TARGET_FEATURES,
        )
        receipt["status"] = "completed_supplementary_genis_cfm_join_for_e1_15_feature_transfer"
        receipt["derived_from_existing_strict_join_receipt_sha256"] = sha256(prior_path)
        receipt["feature_aliases_cfm_to_cicids"] = {
            source: target for target, source in E1_15_CFM_COLUMNS.items()
        }
        receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                                encoding="utf-8")
        print(f"{attack_id}: benign={counts['benign_mapped_rows']} "
              f"attack={counts['attack_mapped_rows']} csv_sha256={sha256(csv_path)}")


if __name__ == "__main__":
    main()
