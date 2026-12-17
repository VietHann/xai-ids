#!/usr/bin/env python3
"""Score strict-joined GeNIS flows with saved, source-verified CICIDS models."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import statistics
import time

import joblib
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from All_models import load_artifacts, load_dataset_meta
from e1_stage1_bench import report_metrics, scores
from genis_cfm_join import E1_15_TARGET_FEATURES, sha256


SEEDS = (42, 43, 44, 45, 46)
FEATURES = list(E1_15_TARGET_FEATURES)
METRIC_KEYS = (
    "n_normal", "n_attack", "tn", "fp", "fn", "tp", "fpr", "fnr",
    "recall", "precision", "f1", "roc_auc", "average_precision",
)


def load_source_models() -> list[dict]:
    prepared = Path(".local/runs/cic-seed42/prepared")
    _, normal_id = load_dataset_meta(prepared)
    _, X_val, X_test, _, y_val_raw, y_test_raw = load_artifacts(prepared)
    y_val = (np.asarray(y_val_raw) != normal_id).astype(np.int8)
    y_test = (np.asarray(y_test_raw) != normal_id).astype(np.int8)
    entries = []
    for seed in SEEDS:
        source_receipt_path = Path(
            f".local/runs/e1-xai-stage1-cicids/cicids-2017/lgbm/seed{seed}.json"
        )
        source_receipt = json.loads(source_receipt_path.read_text(encoding="utf-8"))
        root = Path(f".local/runs/cic-seed{seed}")
        bundle_path = root / "bundle.json"
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        relative_model = f"experiment/cicids-2017/stage1/seed{seed}/model.joblib"
        model_path = root / relative_model
        relative_dir = Path(relative_model).parent
        scores_dir = root / relative_dir
        threshold_path = scores_dir / "threshold.json"
        manifest_path = scores_dir / "score_manifest.json"
        score_val_path = scores_dir / "p_attack_val.npy"
        score_test_path = scores_dir / "p_attack_test.npy"
        metrics_path = scores_dir / "metrics.json"

        model_digest = sha256(model_path)
        if bundle.get("files", {}).get(relative_model) != model_digest:
            raise ValueError(f"Seed {seed}: saved model does not match bundle hash")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected_data = manifest.get("data_sha256", {})
        for filename, digest in expected_data.items():
            if bundle.get("files", {}).get(f"prepared/{filename}") != digest:
                raise ValueError(f"Seed {seed}: score manifest input hash mismatch: {filename}")
        for path in (score_val_path, score_test_path):
            if sha256(path) != manifest["scores_sha256"][path.name]:
                raise ValueError(f"Seed {seed}: saved score array hash mismatch: {path.name}")

        threshold = json.loads(threshold_path.read_text(encoding="utf-8"))
        source_threshold = float(source_receipt["threshold"]["threshold"])
        if (float(threshold["threshold"]) != source_threshold
                or threshold.get("max_fpr") != 0.01):
            raise ValueError(f"Seed {seed}: saved source threshold differs from E1 receipt")
        model = joblib.load(model_path)
        if (int(model.n_features_in_) != len(FEATURES)
                or list(model.feature_names_in_) != [name.replace(" ", "_") for name in FEATURES]):
            raise ValueError(f"Seed {seed}: saved model feature order/width differs from E1")
        if int(model.best_iteration_) != int(source_receipt["training_info"]["best_iteration"]):
            raise ValueError(f"Seed {seed}: saved model best_iteration differs from E1")

        replay_val = scores(model, "lgbm", X_val)
        replay_test = scores(model, "lgbm", X_test)
        stored_val = np.load(score_val_path, allow_pickle=False)
        stored_test = np.load(score_test_path, allow_pickle=False)
        if not (np.array_equal(replay_val, stored_val)
                and np.array_equal(replay_test, stored_test)):
            raise ValueError(f"Seed {seed}: source model replay differs from stored score arrays")
        for split, labels, predicted in (
            ("validation", y_val, replay_val), ("test", y_test, replay_test),
        ):
            actual = report_metrics(labels, predicted, source_threshold)
            expected = source_receipt[split]
            differences = {
                key: (actual[key], expected[key])
                for key in METRIC_KEYS
                if not np.isclose(actual[key], expected[key], rtol=0, atol=1e-12)
            }
            if differences:
                raise ValueError(f"Seed {seed}: {split} metrics differ from E1: {differences}")
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        if metrics.get("training_info", {}).get("best_iteration") != source_receipt["training_info"]["best_iteration"]:
            raise ValueError(f"Seed {seed}: Core metrics receipt best_iteration differs from E1")
        entries.append({
            "seed": seed,
            "source_receipt": source_receipt,
            "source_receipt_sha256": sha256(source_receipt_path),
            "source_artifact_root": root,
            "source_bundle_sha256": sha256(bundle_path),
            "source_score_manifest_sha256": sha256(manifest_path),
            "model_path": model_path,
            "model_sha256": model_digest,
            "threshold": source_threshold,
            "best_iteration": int(model.best_iteration_),
            "model": model,
        })
    return entries


def load_target(mapped_csv: Path, join_receipt_path: Path, scales: np.ndarray):
    join = json.loads(join_receipt_path.read_text(encoding="utf-8"))
    alignment = join.get("label_alignment", {})
    mapped_meta = alignment.get("mapped_csv", {})
    if (mapped_meta.get("sha256") != sha256(mapped_csv)
            or mapped_meta.get("bytes") != mapped_csv.stat().st_size
            or join.get("dataset") != "GeNIS: GECAD Network Intrusion Scenarios, Zenodo v1.0.0"
            or alignment.get("features") != FEATURES):
        raise ValueError("Mapped GeNIS file/feature list differs from its join receipt")
    xs, ys, details, capture_ids = [], [], [], []
    with mapped_csv.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        expected_header = [*FEATURES, "label", "detail_label", "capture_id"]
        if reader.fieldnames != expected_header:
            raise ValueError("Mapped GeNIS CSV feature order differs from E1")
        for row in reader:
            values = np.asarray([float(row[name]) for name in FEATURES], dtype=np.float64)
            if not np.isfinite(values).all():
                raise ValueError("Mapped GeNIS CSV has invalid/non-finite feature values")
            if row["label"] not in {"Benign", "Malicious"} or not row["capture_id"].strip():
                raise ValueError("Mapped GeNIS CSV has invalid labels/capture IDs")
            xs.append(values)
            ys.append(row["label"] == "Malicious")
            details.append(row["detail_label"].strip())
            capture_ids.append(row["capture_id"].strip())
    X = np.asarray(xs, dtype=np.float32) / scales.astype(np.float32)
    y = np.asarray(ys, dtype=np.uint8)
    detail = np.asarray(details, dtype=object)
    capture_ids = np.asarray(capture_ids, dtype=object)
    support = alignment["mapped_support"]
    benign_capture_id = alignment["benign_capture_id"]
    attack_capture_id = alignment["attack_capture_id"]
    if (X.shape != (len(y), len(FEATURES)) or len(y) == 0
            or set(np.unique(y)) != {0, 1}
            or len(y) != int(support["Benign"] + support["Malicious"])
            or set(capture_ids[y == 0]) != {benign_capture_id}
            or set(capture_ids[y == 1]) != {attack_capture_id}
            or {benign_capture_id, attack_capture_id} != set(capture_ids)
            or not np.isfinite(X).all()):
        raise ValueError("Mapped target support or shape differs from join receipt")
    return X, y, detail, capture_ids, join


def summarize(y: np.ndarray, score: np.ndarray, threshold: float, details: np.ndarray) -> dict:
    alert = score >= threshold
    benign, attack = y == 0, y == 1
    tn = int(np.count_nonzero(benign & ~alert))
    fp = int(np.count_nonzero(benign & alert))
    fn = int(np.count_nonzero(attack & ~alert))
    tp = int(np.count_nonzero(attack & alert))
    per_detail = {}
    for label in sorted(set(details)):
        mask = details == label
        if np.all(y[mask] == 0):
            errors = int(np.count_nonzero(alert[mask]))
            per_detail[label] = {"label": "Benign", "support": int(mask.sum()),
                                 "false_positive": errors, "fpr": errors / int(mask.sum())}
        elif np.all(y[mask] == 1):
            errors = int(np.count_nonzero(~alert[mask]))
            per_detail[label] = {"label": "Malicious", "support": int(mask.sum()),
                                 "false_negative": errors, "fnr": errors / int(mask.sum())}
        else:
            raise ValueError(f"Detailed label crosses binary classes: {label}")
    n_benign, n_attack = int(benign.sum()), int(attack.sum())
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


def main() -> None:
    base = Path(".local/runs/genis-multicapture-20261217")
    mapped_dir = base / "mapped-e1-15"
    transform_path = Path(".local/runs/cic-seed42/cic-transform.json")
    transform = json.loads(transform_path.read_text(encoding="utf-8"))
    prepared_bundle = json.loads(Path(".local/runs/cic-seed42/bundle.json").read_text(encoding="utf-8"))
    if prepared_bundle.get("files", {}).get("cic-transform.json") != sha256(transform_path):
        raise ValueError("CICIDS source transform is not bound by its bundle hash")
    if transform.get("feature_names") != FEATURES:
        raise ValueError("CICIDS source transform feature order differs from E1")
    scales = np.asarray(transform["scale"], dtype=np.float32)
    if scales.shape != (len(FEATURES),) or (scales <= 0).any() or not np.isfinite(scales).all():
        raise ValueError("Invalid CICIDS source-only max-absolute scales")
    source_models = load_source_models()

    runs = []
    for receipt_path in sorted(mapped_dir.glob("*.json")):
        mapped_csv = receipt_path.with_suffix(".csv")
        if not mapped_csv.is_file():
            raise FileNotFoundError(mapped_csv)
        X, y, details, capture_ids, join = load_target(mapped_csv, receipt_path, scales)
        item = {
            "capture_id": join["label_alignment"]["attack_capture_id"],
            "join_receipt": receipt_path.name,
            "join_sha256": sha256(receipt_path),
            "mapped_csv_sha256": sha256(mapped_csv),
            "support": {"Benign": int(np.count_nonzero(y == 0)),
                        "Malicious": int(np.count_nonzero(y == 1))},
            "per_seed": [],
        }
        for source in source_models:
            model = source["model"]
            started = time.perf_counter()
            prediction = np.asarray(model.predict_proba(X)[:, 1], dtype=np.float64)
            inference_seconds = time.perf_counter() - started
            if prediction.shape != (len(y),) or not np.isfinite(prediction).all():
                raise ValueError(f"Seed {source['seed']}: invalid GeNIS prediction")
            item["per_seed"].append({
                "seed": source["seed"],
                "threshold": source["threshold"],
                "best_iteration": source["best_iteration"],
                "model_sha256": source["model_sha256"],
                "source_e1_receipt_sha256": source["source_receipt_sha256"],
                "source_bundle_sha256": source["source_bundle_sha256"],
                "source_score_manifest_sha256": source["source_score_manifest_sha256"],
                "inference_seconds": inference_seconds,
                **summarize(y, prediction, source["threshold"], details),
            })
        item["summary"] = {}
        for metric in ("fpr", "fnr", "recall", "precision", "roc_auc", "average_precision"):
            values = [float(row[metric]) for row in item["per_seed"]]
            item["summary"][metric] = {
                "mean": statistics.fmean(values),
                "sd_sample": statistics.stdev(values),
            }
        runs.append(item)
        print(item["capture_id"], item["support"], item["summary"]["fnr"], flush=True)

    output = {
        "schema_version": 2,
        "status": "completed_supplementary_external_stage1_transfer",
        "scope": (
            "Saved CICIDS Core Stage 1 LightGBM artifacts with verified 15-feature "
            "inputs and exact score-array replay; each seed's source threshold, "
            "best_iteration, and validation/test metrics match its E1 receipt. "
            "Excluded from E1 denominator; no GeNIS fitting or threshold tuning."
        ),
        "source_dataset": "CICIDS-2017",
        "target_dataset": "GeNIS GECAD v1.0.0",
        "feature_order": FEATURES,
        "transform_sha256": sha256(transform_path),
        "source_artifact_origin": (
            "Saved Stage 1 binary models inside the hash-verified CICIDS Core "
            "two-stage experiment bundles; model predictions replay exactly from "
            "their stored validation/test score arrays. E1 receipts do not contain "
            "model hashes, so bitwise identity with the historical E1 checkpoints "
            "cannot be asserted. These are saved source models whose E1 thresholds, "
            "best_iteration, and validation/test metrics were verified."
        ),
        "source_models": [
            {key: source[key] for key in (
                "seed", "source_receipt_sha256", "source_bundle_sha256",
                "source_score_manifest_sha256", "model_sha256", "threshold",
                "best_iteration",
            )}
            for source in source_models
        ],
        "runs": runs,
    }
    output_path = base / "genis-e1-15-transfer.json"
    output_path.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print("wrote", output_path, sha256(output_path))


if __name__ == "__main__":
    main()
