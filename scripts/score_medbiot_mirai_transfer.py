#!/usr/bin/env python3
"""Score the frozen CICIDS E1 models on score-blind-gated MedBIoT captures."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time

import lightgbm
import numpy as np
import sklearn

from genis_cfm_join import E1_15_CFM_COLUMNS, E1_15_TARGET_FEATURES, sha256
from score_genis_e1_15_transfer import load_source_models


ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / ".local/runs/medbiot-mirai-lock-20261220"
PREFLIGHT = ROOT / "docs/results/e6-medbiot-mirai-lock-preflight-20261220.json"
PROTOCOL = ROOT / "docs/medbiot-mirai-lock-transfer-protocol-20261220.md"
AMENDMENT = ROOT / "docs/medbiot-mirai-lock-transfer-protocol-amendment-20261220.md"
TRANSFORM = ROOT / ".local/runs/cic-seed42/cic-transform.json"
TRANSFORM_BUNDLE = ROOT / ".local/runs/cic-seed42/bundle.json"
CAPTURES = {
    "mirai_leg_lock": {"label": 0, "label_name": "Benign"},
    "mirai_mal_CC_lock": {"label": 1, "label_name": "Attack"},
}


def load_features(path: Path, expected_hash: str) -> np.ndarray:
    if sha256(path) != expected_hash:
        raise ValueError(f"Target CSV changed since preflight: {path}")
    columns = [E1_15_CFM_COLUMNS.get(name, name) for name in E1_15_TARGET_FEATURES]
    vectors = []
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or any(name not in reader.fieldnames for name in columns):
            raise ValueError("Target CFM schema changed since score-blind preflight")
        for row in reader:
            values = np.asarray([float(row[name]) for name in columns], dtype=np.float32)
            if not np.isfinite(values).all():
                continue
            vectors.append(values)
    return np.asarray(vectors, dtype=np.float32)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/results/e6-medbiot-mirai-lock-transfer-20261220.json")
    parser.add_argument("--score-dir", type=Path, default=RUN / "target-scores-local-only")
    parser.add_argument("--runtime-image-id", required=True)
    args = parser.parse_args()

    gate = json.loads(PREFLIGHT.read_text(encoding="utf-8"))
    if (gate.get("status") != "preflight_passed_score_blind"
            or not gate.get("scoring_permitted")
            or gate.get("score_disposition") != "not_scored_preflight_only"):
        raise ValueError("Score-blind preflight did not authorize target scoring")
    if (gate.get("protocol", {}).get("sha256") != sha256(PROTOCOL)
            or gate.get("protocol_amendment", {}).get("sha256") != sha256(AMENDMENT)):
        raise ValueError("Protocol or pre-score amendment changed after preflight")
    transform = json.loads(TRANSFORM.read_text(encoding="utf-8"))
    bundle = json.loads(TRANSFORM_BUNDLE.read_text(encoding="utf-8"))
    if (bundle.get("files", {}).get("cic-transform.json") != sha256(TRANSFORM)
            or transform.get("feature_names") != list(E1_15_TARGET_FEATURES)):
        raise ValueError("CICIDS source transform is not hash-bound or feature ordered")
    scales = np.asarray(transform.get("scale"), dtype=np.float32)
    if scales.shape != (len(E1_15_TARGET_FEATURES),) or not np.isfinite(scales).all() or (scales <= 0).any():
        raise ValueError("Invalid source-only CICIDS scaling parameters")

    models = load_source_models()
    if [model["seed"] for model in models] != [42, 43, 44, 45, 46]:
        raise ValueError("Source model set differs from frozen CICIDS E1 seed set")

    per_capture = {}
    model_receipts = []
    score_dir = args.score_dir
    score_dir.mkdir(parents=True, exist_ok=True)
    for source in models:
        model_receipts.append({key: source[key] for key in (
            "seed", "threshold", "best_iteration", "model_sha256",
            "source_receipt_sha256", "source_bundle_sha256",
            "source_score_manifest_sha256",
        )})

    for capture_id, spec in CAPTURES.items():
        gate_item = gate["captures"][capture_id]
        csv_path = ROOT / gate_item["path"]
        X_raw = load_features(csv_path, gate_item["sha256"])
        if len(X_raw) != gate_item["eligible_finite_15_feature_rows"]:
            raise ValueError(f"Eligible row count changed after preflight: {capture_id}")
        X = X_raw / scales
        if not np.isfinite(X).all():
            raise ValueError(f"Source-only scaling produced non-finite values: {capture_id}")
        y = np.full(len(X), spec["label"], dtype=np.uint8)
        seed_metrics = []
        for source in models:
            started = time.perf_counter()
            scores = np.asarray(source["model"].predict_proba(X)[:, 1], dtype=np.float64)
            inference_seconds = time.perf_counter() - started
            if scores.shape != (len(y),) or not np.isfinite(scores).all():
                raise ValueError(f"Seed {source['seed']}: non-finite/invalid target scores")
            alerts = scores >= source["threshold"]
            if spec["label"] == 0:
                fp = int(alerts.sum())
                metric = {"fp": fp, "tn": int(len(y) - fp), "fpr": fp / len(y),
                          "fn": None, "tp": None, "fnr": None, "recall": None}
            else:
                fn = int((~alerts).sum())
                metric = {"fp": None, "tn": None, "fpr": None,
                          "fn": fn, "tp": int(len(y) - fn), "fnr": fn / len(y),
                          "recall": 1.0 - fn / len(y)}
            score_bytes = np.asarray(scores, dtype="<f8").tobytes()
            score_path = score_dir / f"{capture_id}-seed{source['seed']}-scores.f64le"
            score_path.write_bytes(score_bytes)
            seed_metrics.append({
                "seed": source["seed"],
                "threshold": source["threshold"],
                "inference_seconds": inference_seconds,
                "inference_ms_per_row": 1_000.0 * inference_seconds / len(y),
                "score_sha256": hashlib.sha256(score_bytes).hexdigest(),
                "score_path_local_only": str(score_path),
                **metric,
            })
        key = "fpr" if spec["label"] == 0 else "fnr"
        values = [item[key] for item in seed_metrics]
        per_capture[capture_id] = {
            "publisher_capture_label": spec["label_name"],
            "support": len(y),
            "target_csv_sha256": gate_item["sha256"],
            "target_source_pcap_sha256": gate_item["source_pcap_sha256"],
            "per_seed": seed_metrics,
            "seed_metric_name": key,
            "seed_metric_mean": statistics.fmean(values),
            "seed_metric_sd_sample": statistics.stdev(values),
            "score_distribution_by_seed": [{
                "seed": item["seed"],
                "min": float(np.min(np.frombuffer((score_dir / f"{capture_id}-seed{item['seed']}-scores.f64le").read_bytes(), dtype="<f8"))),
                "median": float(np.median(np.frombuffer((score_dir / f"{capture_id}-seed{item['seed']}-scores.f64le").read_bytes(), dtype="<f8"))),
                "max": float(np.max(np.frombuffer((score_dir / f"{capture_id}-seed{item['seed']}-scores.f64le").read_bytes(), dtype="<f8"))),
            } for item in seed_metrics],
            "auc": None,
            "auc_reason": "Each PCAP has a single publisher capture-level class label.",
        }

    result = {
        "schema_version": 1,
        "status": "completed_exploratory_external_stage1_transfer",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_dataset": "CICIDS-2017",
        "target_dataset": "MedBIoT fine-grained Mirai lock captures",
        "scope": (
            "Five hash-verified CICIDS Stage 1 LightGBM E1 models and source validation thresholds "
            "scored on two score-blind-gated MedBIoT capture files; source scaling only, no refit. "
            "Each capture is reported separately with publisher capture-level labels."
        ),
        "protocol_sha256": sha256(PROTOCOL),
        "protocol_amendment_sha256": sha256(AMENDMENT),
        "preflight_receipt_sha256": sha256(PREFLIGHT),
        "source_transform_sha256": sha256(TRANSFORM),
        "source_transform_bundle_sha256": sha256(TRANSFORM_BUNDLE),
        "runtime": {
            "container_image": "xai-ids:benchmark",
            "container_image_id": args.runtime_image_id,
            "python": sys.version,
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
            "lightgbm": lightgbm.__version__,
            "cpu_limit": 2,
            "memory_limit": "7g",
        },
        "feature_names": list(E1_15_TARGET_FEATURES),
        "models": model_receipts,
        "per_capture": per_capture,
        "aggregate": "not pooled: the target class label is constant within each separate capture file",
        "limits": [
            "This was selected after earlier transfer analyses and is supplementary post-hoc evidence, outside E1/E6 denominators.",
            "The publisher provides capture/source-level labels; this project did not independently adjudicate each flow.",
            "Class is confounded with capture file, device scenario, and PCAP provenance; per-file FPR/FNR are diagnostic only.",
            "No pooled AUC, pooled confusion matrix, flow-independent confidence interval, capture-population estimate, or production claim is made.",
            "A low-flow-volume attack capture and much larger benign capture are not exchangeable samples or workload prevalence estimates.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "per_capture": {
        k: {"support": v["support"], "metric": v["seed_metric_name"],
            "mean": v["seed_metric_mean"], "sd": v["seed_metric_sd_sample"]}
        for k, v in per_capture.items()}, "out": str(args.out)}, sort_keys=True))


if __name__ == "__main__":
    main()
