#!/usr/bin/env python3
"""Score the frozen CICIDS Stage 1 LightGBM models on CUPID human CSV."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import statistics
import time

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from audit_cupid_human_preflight import FEATURE_MAP, sha256
from score_genis_e1_15_transfer import load_source_models


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    # Re-run the fixed preflight before any source model is deserialized.
    from audit_cupid_human_preflight import audit
    preflight = audit(args.input)
    if preflight["status"] != "pass":
        raise SystemExit(f"CUPID preflight did not pass: {preflight['errors']}")
    features = list(FEATURE_MAP)
    target_columns = [FEATURE_MAP[name] for name in features]
    values, labels = [], []
    with args.input.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            values.append([float(row[name]) for name in target_columns])
            labels.append(int(row["Label"]))
    raw = np.asarray(values, dtype=np.float32)
    y = np.asarray(labels, dtype=np.uint8)
    if raw.shape != (preflight["rows"], len(features)) or not np.isfinite(raw).all():
        raise ValueError("CUPID target matrix changed or has invalid shape/values")

    source_models = load_source_models()
    transform_path = Path(".local/runs/cic-seed42/cic-transform.json")
    transform = json.loads(transform_path.read_text(encoding="utf-8"))
    if transform.get("feature_names") != features:
        raise ValueError("CICIDS source transform order differs from frozen feature map")
    source_scale = np.asarray(transform["scale"], dtype=np.float32)
    if source_scale.shape != (len(features),) or not np.isfinite(source_scale).all() or (source_scale <= 0).any():
        raise ValueError("Invalid CICIDS source transform")
    X = raw / source_scale

    runs = []
    for source in source_models:
        started = time.perf_counter()
        scores = np.asarray(source["model"].predict_proba(X)[:, 1], dtype=np.float64)
        elapsed = time.perf_counter() - started
        if scores.shape != y.shape or not np.isfinite(scores).all():
            raise ValueError(f"Seed {source['seed']}: invalid prediction vector")
        threshold = float(source["threshold"])
        predicted = scores >= threshold
        benign, attack = y == 0, y == 1
        tn = int(np.count_nonzero(benign & ~predicted))
        fp = int(np.count_nonzero(benign & predicted))
        fn = int(np.count_nonzero(attack & ~predicted))
        tp = int(np.count_nonzero(attack & predicted))
        n_benign, n_attack = int(benign.sum()), int(attack.sum())
        runs.append({
            "seed": source["seed"], "threshold": threshold,
            "best_iteration": source["best_iteration"],
            "model_sha256": source["model_sha256"],
            "source_e1_receipt_sha256": source["source_receipt_sha256"],
            "source_bundle_sha256": source["source_bundle_sha256"],
            "source_score_manifest_sha256": source["source_score_manifest_sha256"],
            "support": {"Normal": n_benign, "Attack": n_attack},
            "tn": tn, "fp": fp, "fn": fn, "tp": tp,
            "fpr": fp / n_benign, "fnr": fn / n_attack,
            "recall": tp / n_attack,
            "precision": tp / (tp + fp) if tp + fp else 0.0,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
            "roc_auc": float(roc_auc_score(y, scores)),
            "average_precision": float(average_precision_score(y, scores)),
            "inference_seconds": elapsed,
        })

    aggregate = {}
    for key in ("fpr", "fnr", "recall", "precision", "f1", "roc_auc", "average_precision"):
        vals = [run[key] for run in runs]
        aggregate[key] = {"mean": statistics.fmean(vals), "sd_sample": statistics.stdev(vals)}
    result = {
        "schema_version": 1,
        "status": "completed_exploratory_external_stage1_transfer",
        "source_dataset": "CICIDS-2017",
        "target_dataset": "CUPID Human-Labeled.csv (publisher release; exact CICFlowMeter version unverified)",
        "scope": "Exploratory Stage 1 external transfer only. Frozen CICIDS LightGBM seeds 42-46, source-only max-absolute transform and source validation thresholds; no target fitting, tuning or threshold selection. Not a confirmatory holdout and does not change E1 denominator.",
        "input_sha256": sha256(args.input), "input_bytes": args.input.stat().st_size,
        "preflight_rows": preflight["rows"],
        "support": preflight["label_support"],
        "feature_names": features,
        "source_transform_sha256": sha256(transform_path),
        "source_models": runs,
        "aggregate": aggregate,
        "limits": [
            "The released CSV concatenates benign surfing and human DVWA attack flows; the same tester IP occurs in both labels.",
            "The target CSV has no capture/session identifier suitable for capture-level metrics or independent holdout claims.",
            "CUPID documentation identifies CICFlowMeter but does not pin the exact extractor version for this CSV.",
            "Publisher labels are retained as released and have not been independently adjudicated.",
            "This is binary Stage 1 only; it does not validate Stage 2, XAI faithfulness, live operation or production readiness.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "support": result["support"],
                      "aggregate": aggregate, "out": str(args.out)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
