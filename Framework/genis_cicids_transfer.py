"""Score GeNIS flows with frozen CICIDS-trained Stage 1 transfer models."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import time

import lightgbm as lgb
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from genis_cfm_join import TARGET_FEATURES, sha256


SEEDS = (42, 43, 44, 45, 46)


def _load_source_recipe(source_receipt_path: Path, model_dir: Path) -> tuple[dict, list[dict]]:
    source_receipt = json.loads(source_receipt_path.read_text(encoding="utf-8"))
    source = source_receipt.get("source", {})
    if (source_receipt.get("dataset") != "IoT-23 v1"
            or source.get("dataset") != "CICIDS-2017"
            or source.get("model") != "LightGBM binary Normal/Attack"):
        raise ValueError("Source receipt must identify the frozen CICIDS-2017 Stage 1 models")
    features = source.get("features", [])
    expected_sources = [
        "Packet Length Std", "Total Length of Bwd Packets",
        "Bwd Packet Length Mean", "Bwd Packet Length Max",
        "Total Length of Fwd Packets", "Packet Length Mean", "Max Packet Length",
    ]
    if ([item.get("source") for item in features] != expected_sources
            or [item.get("target") for item in features] != list(TARGET_FEATURES)):
        raise ValueError("Frozen source feature names/order do not match GeNIS CICFlowMeter fields")
    if source.get("threshold", {}).get("validation_max_fpr") != 0.01:
        raise ValueError("Frozen source receipt is not locked to the 1% validation FPR budget")
    if source.get("parameters", {}).get("seeds") != list(SEEDS):
        raise ValueError("Source receipt seed list does not match the locked five-seed protocol")
    models = source_receipt.get("models", [])
    if [item.get("seed") for item in models] != list(SEEDS):
        raise ValueError("Source receipt does not contain exactly the locked five seed models")
    checked = []
    for item in models:
        file_info = item.get("model", {})
        path = Path(model_dir) / Path(file_info.get("path", "")).name
        if (not path.is_file() or sha256(path) != file_info.get("sha256")
                or not math.isfinite(float(item["source_validation"]["threshold"]))):
            raise ValueError(f"Saved source model or threshold failed receipt verification: {path}")
        model = lgb.Booster(model_file=str(path))
        expected_names = [f"Column_{index}" for index in range(len(features))]
        if model.feature_name() != expected_names or model.num_feature() != len(features):
            raise ValueError(f"Frozen model input width/order mismatch: {path}")
        checked.append({
            "seed": int(item["seed"]),
            "path": path,
            "sha256": sha256(path),
            "threshold": float(item["source_validation"]["threshold"]),
            "booster": model,
            "best_iteration": int(item.get("best_iteration", model.current_iteration())),
        })
    return source_receipt, checked


def _read_mapped_target(mapped_csv: Path, join_receipt_path: Path,
                        scales: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int]:
    join_receipt = json.loads(join_receipt_path.read_text(encoding="utf-8"))
    mapped_meta = join_receipt.get("label_alignment", {}).get("mapped_csv", {})
    if (join_receipt.get("dataset") != "GeNIS: GECAD Network Intrusion Scenarios, Zenodo v1.0.0"
            or mapped_meta.get("sha256") != sha256(mapped_csv)
            or mapped_meta.get("bytes") != Path(mapped_csv).stat().st_size):
        raise ValueError("Mapped GeNIS CSV does not match its join receipt")
    xs, ys, details, capture_ids = [], [], [], []
    with Path(mapped_csv).open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        required = set(TARGET_FEATURES) | {"label", "detail_label", "capture_id"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("Mapped GeNIS CSV has an unexpected schema")
        for row in reader:
            try:
                values = np.asarray([float(row[name]) for name in TARGET_FEATURES], dtype=np.float64)
            except (TypeError, ValueError) as exc:
                raise ValueError("Mapped GeNIS target contains an invalid feature") from exc
            if not np.isfinite(values).all():
                raise ValueError("Mapped GeNIS target contains a non-finite feature")
            label = row["label"].strip()
            if label not in {"Benign", "Malicious"}:
                raise ValueError(f"Unexpected GeNIS binary label: {label}")
            xs.append(values)
            ys.append(label == "Malicious")
            details.append(row["detail_label"].strip())
            capture_id = row["capture_id"].strip()
            if not capture_id:
                raise ValueError("Mapped GeNIS target has an empty capture ID")
            capture_ids.append(capture_id)
    x = np.asarray(xs, dtype=np.float32)
    y = np.asarray(ys, dtype=np.uint8)
    detail = np.asarray(details, dtype=object)
    capture_ids_array = np.asarray(capture_ids, dtype=object)
    if (x.ndim != 2 or x.shape[1] != len(TARGET_FEATURES) or len(y) == 0
            or set(np.unique(y)) != {0, 1}):
        raise ValueError("Mapped GeNIS target must have both labels and seven features")
    x = (x / scales.astype(np.float32)).astype(np.float32, copy=False)
    if not np.isfinite(x).all():
        raise ValueError("Scaled GeNIS target contains a non-finite feature")
    if not (len(x) == len(detail) == len(capture_ids_array)):
        raise ValueError("Mapped target arrays have inconsistent length")
    if len(x) != int(join_receipt["label_alignment"]["mapped_support"]["Benign"]
                     + join_receipt["label_alignment"]["mapped_support"]["Malicious"]):
        raise ValueError("Mapped target row count differs from the join receipt")
    return x, y, detail, capture_ids_array, len(x)


def _metrics(y: np.ndarray, score: np.ndarray, threshold: float,
             details: np.ndarray) -> dict:
    alert = score >= threshold
    benign, attack = y == 0, y == 1
    tn = int(np.count_nonzero(benign & ~alert))
    fp = int(np.count_nonzero(benign & alert))
    fn = int(np.count_nonzero(attack & ~alert))
    tp = int(np.count_nonzero(attack & alert))
    n_benign, n_attack = int(benign.sum()), int(attack.sum())
    per_detail = {}
    for detail in sorted(set(details)):
        mask = details == detail
        support = int(mask.sum())
        if np.all(y[mask] == 0):
            false_positive = int(np.count_nonzero(alert[mask]))
            per_detail[detail] = {"label": "Benign", "support": support,
                                  "false_positive": false_positive,
                                  "fpr": false_positive / support}
        elif np.all(y[mask] == 1):
            false_negative = int(np.count_nonzero(~alert[mask]))
            per_detail[detail] = {"label": "Malicious", "support": support,
                                  "false_negative": false_negative,
                                  "fnr": false_negative / support}
        else:
            raise ValueError(f"Detailed label crosses binary classes: {detail}")
    return {
        "n_benign": n_benign, "n_attack": n_attack,
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "fpr": fp / n_benign, "fnr": fn / n_attack,
        "recall": tp / n_attack,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "roc_auc": float(roc_auc_score(y, score)),
        "average_precision": float(average_precision_score(y, score)),
        "per_detail_label": per_detail,
    }


def _capture_summary(capture_ids: np.ndarray, y: np.ndarray) -> tuple[list[str], str, str]:
    capture_ids = np.asarray(capture_ids, dtype=object)
    y = np.asarray(y, dtype=np.uint8)
    if (capture_ids.ndim != 1 or y.shape != capture_ids.shape
            or set(np.unique(y)) != {0, 1}):
        raise ValueError("GeNIS capture IDs and binary labels must be aligned")
    unique_capture_ids = sorted(set(capture_ids.tolist()))
    attack_capture_ids = sorted(set(capture_ids[y == 1].tolist()))
    benign_capture_ids = sorted(set(capture_ids[y == 0].tolist()))
    if (len(unique_capture_ids) != 2 or len(attack_capture_ids) != 1
            or len(benign_capture_ids) != 1 or attack_capture_ids[0] == benign_capture_ids[0]):
        raise ValueError("Each GeNIS scoring input must map one benign and one attack capture")
    return unique_capture_ids, benign_capture_ids[0], attack_capture_ids[0]


def run_transfer(mapped_csv: Path, join_receipt_path: Path,
                 source_receipt_path: Path, model_dir: Path,
                 out_json: Path) -> dict:
    out_json = Path(out_json)
    if out_json.exists():
        raise FileExistsError(f"Refusing to overwrite prior GeNIS transfer result: {out_json}")
    started = time.perf_counter()
    source_receipt, models = _load_source_recipe(source_receipt_path, model_dir)
    feature_info = source_receipt["source"]["features"]
    scales = np.asarray([float(item["source_maxabs_scale"]) for item in feature_info],
                        dtype=np.float64)
    if not np.isfinite(scales).all() or (scales <= 0).any():
        raise ValueError("Invalid source-only maximum-absolute scales")
    x, y, details, capture_ids, rows = _read_mapped_target(mapped_csv, join_receipt_path, scales)
    unique_capture_ids, benign_capture_id, attack_capture_id = _capture_summary(capture_ids, y)
    runs = []
    for item in models:
        start = time.perf_counter()
        score = np.asarray(item["booster"].predict(x, num_threads=2), dtype=np.float64)
        inference_seconds = time.perf_counter() - start
        if score.shape != (rows,) or not np.isfinite(score).all():
            raise ValueError(f"Invalid prediction output for seed {item['seed']}")
        runs.append({
            "seed": item["seed"],
            "threshold": item["threshold"],
            "best_iteration": item["best_iteration"],
            "model_sha256": item["sha256"],
            "inference_seconds": inference_seconds,
            "milliseconds_per_flow": inference_seconds * 1000 / rows,
            "test": _metrics(y, score, item["threshold"], details),
        })
    summary = {}
    for metric in ("fpr", "fnr", "recall", "precision", "roc_auc", "average_precision",
                   "milliseconds_per_flow"):
        values = ([float(run["test"][metric]) for run in runs]
                  if metric != "milliseconds_per_flow"
                  else [float(run[metric]) for run in runs])
        summary[metric] = {"mean": statistics.fmean(values),
                           "sd_sample": statistics.stdev(values)}
    join_receipt = json.loads(Path(join_receipt_path).read_text(encoding="utf-8"))
    report = {
        "schema_version": 1,
        "status": "completed_supplementary_external_stage1_transfer",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": "GeNIS: GECAD Network Intrusion Scenarios, Zenodo v1.0.0",
        "doi": "10.5281/zenodo.14919237",
        "license": "CC BY 4.0",
        "capture_ids": unique_capture_ids,
        "benign_capture_id": benign_capture_id,
        "attack_capture_id": attack_capture_id,
        "scope": "source-only CICIDS-2017 Stage 1 transfer; excluded from E1 denominator",
        "source": {
            "dataset": "CICIDS-2017",
            "model_type": "frozen LightGBM binary Normal/Attack",
            "fit_data": "CICIDS-2017 training rows only; source validation used only for early stopping and threshold selection",
            "threshold_policy": "Per-seed threshold frozen from CICIDS-2017 validation at max FPR 1%; no GeNIS target tuning",
            "features": feature_info,
            "source_transfer_receipt_sha256": sha256(source_receipt_path),
            "source_model_sha256": {str(item["seed"]): item["sha256"] for item in models},
        },
        "target": {
            "join_receipt_sha256": sha256(join_receipt_path),
            "mapped_csv_sha256": sha256(mapped_csv),
            "mapped_rows": rows,
            "label_support": {"Benign": int(np.count_nonzero(y == 0)),
                              "Malicious": int(np.count_nonzero(y == 1))},
            "detail_support": dict(Counter(details.tolist())),
            "cfm_extractor": "CICFlowMeter 4.0",
        },
        "runs": runs,
        "mean_sd_across_seeds": summary,
        "runtime": {"python": platform.python_version(), "platform": platform.platform(),
                    "model_execution": "LightGBM CPU inference; saved source models were not retrained"},
        "elapsed_seconds": time.perf_counter() - started,
        "limitations": join_receipt["limitations"],
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
                        encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapped-csv", type=Path, required=True)
    parser.add_argument("--join-receipt", type=Path, required=True)
    parser.add_argument("--source-transfer-receipt", type=Path, required=True)
    parser.add_argument("--source-model-dir", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()
    result = run_transfer(args.mapped_csv, args.join_receipt,
                          args.source_transfer_receipt, args.source_model_dir,
                          args.out_json)
    print(json.dumps({"status": result["status"],
                      "support": result["target"]["label_support"],
                      "mean_sd_across_seeds": result["mean_sd_across_seeds"]},
                     sort_keys=True))


if __name__ == "__main__":
    main()
