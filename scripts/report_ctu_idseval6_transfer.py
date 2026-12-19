#!/usr/bin/env python3
"""Create aggregate-only tables and a capture-level figure for the CTU transfer."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows({key: row.get(key) for key in fieldnames} for row in rows)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def build_report(score_path: Path, preflight_path: Path, output_dir: Path) -> dict:
    score = json.loads(score_path.read_text(encoding="utf-8"))
    preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
    if score.get("status") != "completed_cross_dataset_cross_extractor_stage1_transfer":
        raise ValueError("Score receipt is not a completed CTU transfer")
    if preflight.get("status") != "eligible_for_frozen_scoring":
        raise ValueError("Preflight did not authorize frozen scoring")
    if score.get("preflight_sha256") != _sha256(preflight_path):
        raise ValueError("Score receipt does not bind these exact preflight bytes")
    for score_key, preflight_key in (
        ("protocol_sha256", "protocol_sha256"),
        ("amendment_sha256", "amendment_sha256"),
        ("amendment_2_sha256", "amendment_2_sha256"),
        ("runner_sha256", "runner_sha256"),
    ):
        if score.get(score_key) != preflight.get(preflight_key):
            raise ValueError(f"Score/preflight provenance mismatch: {score_key}")
    if score.get("target_identity") != preflight.get("target_identity"):
        raise ValueError("Score and preflight target identities differ")
    if score.get("target_support") != preflight.get("mapped_binary_support"):
        raise ValueError("Score and preflight label support differ")

    output_dir.mkdir(parents=True, exist_ok=True)
    overall_fields = [
        "seed", "threshold", "normal_support", "attack_support", "tn", "fp", "fn", "tp",
        "fpr", "fnr", "recall", "precision", "f1", "roc_auc", "average_precision",
        "inference_seconds", "inference_rows_per_second",
    ]
    _write_csv(output_dir / "ctu-idseval6-seed-metrics-20261219.csv", overall_fields, score["seeds"])

    per_capture_rows = []
    preflight_captures = preflight["per_capture"]
    captures = list(score["per_capture"])
    if set(captures) != set(preflight_captures):
        raise ValueError("Score/preflight capture sets differ")
    per_capture_fields = [
        "capture_id", "seed", "cfm_input_rows", "mapped_rows", "mapped_cfm_coverage",
        "normal_support", "attack_support", "tn", "fp", "fn", "tp", "fpr", "fnr",
        "recall", "precision", "f1", "roc_auc", "average_precision",
    ]
    summary_rows = []
    for capture in captures:
        audit = preflight_captures[capture]
        mapped = int(audit["mapped_rows"])
        total = int(audit["cfm_input_rows"])
        summary_rows.append({
            "capture_id": capture,
            "cfm_input_rows": total,
            "mapped_rows": mapped,
            "mapped_cfm_coverage": mapped / total if total else None,
            "normal_support": audit["mapped_label_counts"].get("Benign", 0),
            "attack_support": audit["mapped_label_counts"].get("Malicious", 0),
            "background_excluded": audit["mapped_label_counts"].get("Background", 0),
            "no_tuple_time_match_rows": audit["cfm_no_tuple_time_match_rows"],
            "ambiguous_candidate_rows": audit["cfm_ambiguous_match_rows"],
            "label_conflict_rows": audit["cfm_label_conflict_rows"],
            "reused_match_rows_removed": audit["cfm_rows_removed_for_reused_zeek_rows"],
        })
        capture_result = score["per_capture"][capture]
        if mapped != capture_result["support"] + audit["mapped_label_counts"].get("Background", 0):
            raise ValueError(f"Mapped support differs from score support for {capture}")
        for metrics in capture_result["per_seed"]:
            per_capture_rows.append({
                "capture_id": capture,
                "seed": metrics["seed"],
                "cfm_input_rows": total,
                "mapped_rows": mapped,
                "mapped_cfm_coverage": mapped / total if total else None,
                **{key: metrics.get(key) for key in per_capture_fields if key in metrics},
            })
    _write_csv(output_dir / "ctu-idseval6-per-capture-seed-20261219.csv", per_capture_fields, per_capture_rows)
    _write_csv(output_dir / "ctu-idseval6-capture-coverage-20261219.csv", list(summary_rows[0]), summary_rows)

    labels = [capture.replace("ctu-idseval-6-", "").replace("-", "\n") for capture in captures]
    means, deviations, supports = [], [], []
    for capture in captures:
        rows = score["per_capture"][capture]["per_seed"]
        fnrs = [row["fnr"] for row in rows if row.get("fnr") is not None]
        means.append(float(np.mean(fnrs)) if fnrs else np.nan)
        deviations.append(float(np.std(fnrs, ddof=1)) if len(fnrs) > 1 else (0.0 if fnrs else np.nan))
        supports.append(score["per_capture"][capture]["support"])
    fig, ax = plt.subplots(figsize=(11, 5.8), constrained_layout=True)
    x = np.arange(len(captures))
    valid = np.isfinite(means)
    ax.bar(x[valid], np.asarray(means)[valid], yerr=np.asarray(deviations)[valid],
           capsize=4, color="#9b2c2c", edgecolor="#5f1a1a", linewidth=0.8)
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 1.22)
    ax.set_ylabel("False negative rate at frozen E1 thresholds")
    ax.set_title("CTU-IDSEVAL-6 transfer: FNR varies by capture")
    ax.grid(axis="y", alpha=0.25)
    for index, (mean, support) in enumerate(zip(means, supports)):
        text = f"n={support:,}" if np.isfinite(mean) else f"n={support:,}\nFNR unavailable"
        ax.text(index, 0.035, text, ha="center", va="bottom", fontsize=8, color="#222222")
    fig.text(0.5, -0.015,
             "Bars: mean across five frozen model seeds; whiskers: sample SD across seeds, not capture-level CIs.\n"
             "Attack-only port-scan captures have no benign support; tiny supports are descriptive.",
             ha="center", va="top", fontsize=9)
    figure = output_dir / "ctu-idseval6-per-capture-fnr-20261219.png"
    fig.savefig(figure, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return {
        "status": "written",
        "files": [
            "ctu-idseval6-seed-metrics-20261219.csv",
            "ctu-idseval6-per-capture-seed-20261219.csv",
            "ctu-idseval6-capture-coverage-20261219.csv",
            figure.name,
        ],
        "score_runner_sha256": score.get("runner_sha256"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", type=Path, required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build_report(args.score, args.preflight, args.out_dir), sort_keys=True))


if __name__ == "__main__":
    main()
