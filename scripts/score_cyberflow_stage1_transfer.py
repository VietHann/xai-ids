#!/usr/bin/env python3
"""Score verified CICIDS Stage 1 bundles on the mapped CyberFlowIoT sample."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import statistics
import time

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from score_genis_e1_15_transfer import FEATURES, load_source_models, sha256, summarize


def capture_metrics(y: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    alert = scores >= threshold
    benign, attack = y == 0, y == 1
    n_benign, n_attack = int(benign.sum()), int(attack.sum())
    tn = int(np.count_nonzero(benign & ~alert))
    fp = int(np.count_nonzero(benign & alert))
    fn = int(np.count_nonzero(attack & ~alert))
    tp = int(np.count_nonzero(attack & alert))
    both_classes = n_benign > 0 and n_attack > 0
    return {
        "rows": int(len(y)),
        "n_benign": n_benign,
        "n_attack": n_attack,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "fpr": fp / n_benign if n_benign else None,
        "fnr": fn / n_attack if n_attack else None,
        "recall": tp / n_attack if n_attack else None,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "roc_auc": float(roc_auc_score(y, scores)) if both_classes else None,
        "average_precision": float(average_precision_score(y, scores))
        if both_classes else None,
        "alerts": int(alert.sum()),
    }


def load_mapped(path: Path, join_receipt_path: Path, transform_path: Path,
                transform_bundle_path: Path):
    receipt = json.loads(join_receipt_path.read_text(encoding="utf-8"))
    transform = json.loads(transform_path.read_text(encoding="utf-8"))
    transform_bundle = json.loads(transform_bundle_path.read_text(encoding="utf-8"))
    if (receipt.get("mapped_csv", {}).get("sha256") != sha256(path)
            or receipt.get("mapped_csv", {}).get("bytes") != path.stat().st_size):
        raise ValueError("Mapped CyberFlow file differs from its join receipt")
    if (transform_bundle.get("files", {}).get("cic-transform.json") != sha256(transform_path)
            or transform.get("feature_names") != list(FEATURES)):
        raise ValueError("CICIDS source transform is not bound by its bundle hash/order")
    scales = np.asarray(transform.get("scale"), dtype=np.float32)
    if (scales.shape != (len(FEATURES),) or not np.isfinite(scales).all()
            or (scales <= 0).any()):
        raise ValueError("Invalid CICIDS source max-absolute scales")

    values, labels, details, capture_ids = [], [], [], []
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        expected = [*FEATURES, "label", "detail_label", "capture_id", "cfm_row_index"]
        if reader.fieldnames != expected:
            raise ValueError("Mapped CyberFlow feature schema/order differs from join receipt")
        for row in reader:
            vector = np.asarray([float(row[name]) for name in FEATURES], dtype=np.float32)
            if not np.isfinite(vector).all():
                raise ValueError("Mapped CyberFlow row has a nonfinite feature")
            if row["label"] not in {"Benign", "Malicious"}:
                raise ValueError("Mapped CyberFlow row has an invalid binary label")
            if not row["capture_id"].strip() or not row["detail_label"].strip():
                raise ValueError("Mapped CyberFlow row lacks label/capture provenance")
            values.append(vector)
            labels.append(row["label"] == "Malicious")
            details.append(row["detail_label"].strip())
            capture_ids.append(row["capture_id"].strip())
    X = np.asarray(values, dtype=np.float32) / scales
    y = np.asarray(labels, dtype=np.uint8)
    detail = np.asarray(details, dtype=object)
    capture_ids = np.asarray(capture_ids, dtype=object)
    support = receipt["support"]
    if (X.shape != (len(y), len(FEATURES)) or len(y) != int(support["total"])
            or not np.isfinite(X).all() or set(np.unique(y)) != {0, 1}
            or int(np.count_nonzero(y == 0)) != int(support["Benign"])
            or int(np.count_nonzero(y == 1)) != int(support["Malicious"])):
        raise ValueError("Mapped CyberFlow support or feature matrix differs from join receipt")
    for capture in receipt.get("captures", {}).values():
        if capture["mapped_rows"] <= 0:
            raise ValueError("Join receipt contains an empty capture")
    return X, y, detail, capture_ids, receipt, transform


def score(mapped_path: Path, join_receipt_path: Path, transform_path: Path,
          transform_bundle_path: Path, out_path: Path) -> dict:
    X, y, details, capture_ids, join, transform = load_mapped(
        mapped_path, join_receipt_path, transform_path, transform_bundle_path
    )
    source_models = load_source_models()
    runs = []
    for source in source_models:
        started = time.perf_counter()
        predictions = np.asarray(source["model"].predict_proba(X)[:, 1], dtype=np.float64)
        elapsed = time.perf_counter() - started
        if predictions.shape != (len(y),) or not np.isfinite(predictions).all():
            raise ValueError(f"Seed {source['seed']}: invalid target predictions")
        metrics = summarize(y, predictions, source["threshold"], details)
        per_capture = {}
        for capture_id in sorted(set(capture_ids)):
            mask = capture_ids == capture_id
            per_capture[capture_id] = capture_metrics(
                y[mask], predictions[mask], source["threshold"]
            )
        runs.append({
            "seed": source["seed"],
            "threshold": source["threshold"],
            "best_iteration": source["best_iteration"],
            "model_sha256": source["model_sha256"],
            "source_e1_receipt_sha256": source["source_receipt_sha256"],
            "source_bundle_sha256": source["source_bundle_sha256"],
            "source_score_manifest_sha256": source["source_score_manifest_sha256"],
            "inference_seconds": elapsed,
            **metrics,
            "per_capture_metrics": per_capture,
        })

    metrics = ("fpr", "fnr", "recall", "precision", "roc_auc", "average_precision",
               "inference_seconds")
    aggregate = {}
    for name in metrics:
        values = [float(run[name]) for run in runs]
        aggregate[name] = {"mean": statistics.fmean(values),
                           "sd_sample": statistics.stdev(values)}
    result = {
        "schema_version": 1,
        "status": "completed_exploratory_external_stage1_transfer",
        "source_dataset": "CICIDS-2017",
        "target_dataset": "CyberFlowIoT-GICAP v1 (2026)",
        "scope": (
            "Five hash-verified saved CICIDS Stage 1 LightGBM models scored on a "
            "strictly mapped sample from one benign and one Nmap Recon CyberFlow "
            "capture. Source thresholds and max-absolute transform are frozen; no "
            "target fitting, threshold selection, or E1 denominator change. This "
            "post-preflight selected sample is exploratory, not confirmatory."
        ),
        "feature_names": list(FEATURES),
        "join_receipt_sha256": sha256(join_receipt_path),
        "mapped_csv_sha256": sha256(mapped_path),
        "transform_sha256": sha256(transform_path),
        "transform_bundle_sha256": sha256(transform_bundle_path),
        "support": join["support"],
        "source_models": [
            {key: source[key] for key in (
                "seed", "source_receipt_sha256", "source_bundle_sha256",
                "source_score_manifest_sha256", "model_sha256", "threshold",
                "best_iteration",
            )}
            for source in source_models
        ],
        "per_seed": runs,
        "aggregate": aggregate,
        "limits": [
            "The target uses one benign and one attack capture from a controlled IoT testbed; capture selection followed data preflight.",
            "CyberFlowIoT publisher features use NFStream; target features were re-extracted with CICFlowMeter 4.0. Feature/extractor shift remains confounded with domain shift.",
            "The join is an exploratory cross-extractor interval overlap, not a one-to-one reproduction of publisher flows.",
            "The publisher ground truth is based on documented experimental windows and a fixed attacker IP, not independent human adjudication.",
            "This is Stage 1 binary transfer only; it does not validate Stage 2, E1, XAI faithfulness, a live sensor, or production operation.",
        ],
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if str(out_path) == "-":
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        out_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapped-csv", type=Path, required=True)
    parser.add_argument("--join-receipt", type=Path, required=True)
    parser.add_argument("--transform", type=Path, default=Path(".local/runs/cic-seed42/cic-transform.json"))
    parser.add_argument("--transform-bundle", type=Path, default=Path(".local/runs/cic-seed42/bundle.json"))
    parser.add_argument("--out", type=Path, required=True,
                        help="Output JSON path, or '-' to print the full receipt to stdout")
    args = parser.parse_args()
    result = score(args.mapped_csv, args.join_receipt, args.transform,
                   args.transform_bundle, args.out)
    if str(args.out) != "-":
        print(json.dumps({"support": result["support"],
                          "aggregate": result["aggregate"],
                          "out": str(args.out)}, sort_keys=True))


if __name__ == "__main__":
    main()
