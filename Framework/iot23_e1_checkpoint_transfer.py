"""Score frozen CICIDS-2017 E1 LightGBM checkpoints on mapped IoT-23 flows.

This is a supplementary external transfer only. It does not train on IoT-23,
retune thresholds, or change the primary E1 denominator.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import statistics
import sys
import tempfile
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from genis_cfm_join import E1_15_CFM_COLUMNS  # noqa: E402
from threshold_audit import operating_point

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "CICIDS-2017"))
from cicids_preprocessing import TOP_FEATURES  # noqa: E402

SEEDS = (42, 43, 44, 45, 46)
MAX_FPR = 0.01
EXPECTED_PREPARED_KEYS = (
    "X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl", "X_test.pkl", "Y_test.pkl",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _same_number(left: float, right: float) -> bool:
    return math.isclose(float(left), float(right), rel_tol=0.0, abs_tol=1e-12)


def map_target_features(frame: pd.DataFrame, scales: np.ndarray) -> np.ndarray:
    """Map CICFlowMeter 4.0 column aliases into the frozen source feature order."""
    if not frame.columns.is_unique:
        raise ValueError("Mapped IoT-23 CSV has duplicate column names")
    target_columns = [E1_15_CFM_COLUMNS.get(name, name) for name in TOP_FEATURES]
    missing = sorted(set(target_columns) - set(frame.columns))
    if missing:
        raise ValueError(f"Mapped IoT-23 CSV lacks E1 feature columns: {missing}")
    try:
        raw = frame.loc[:, target_columns].to_numpy(dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError("Mapped IoT-23 E1 features must be numeric") from exc
    scales = np.asarray(scales, dtype=np.float64)
    if (raw.ndim != 2 or raw.shape[1] != len(TOP_FEATURES) or not len(raw)
            or scales.shape != (len(TOP_FEATURES),) or not np.isfinite(scales).all()
            or (scales <= 0).any() or not np.isfinite(raw).all()):
        raise ValueError("Invalid target matrix or source-fitted MaxAbs scales")
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        values = (raw / scales).astype(np.float32)
    if not np.isfinite(values).all():
        raise ValueError("Source-scaled IoT-23 feature matrix is non-finite")
    return values


def target_metrics(y: np.ndarray, scores: np.ndarray, threshold: float,
                   details: np.ndarray) -> dict:
    y = np.asarray(y, dtype=np.uint8)
    scores = np.asarray(scores, dtype=np.float64)
    details = np.asarray(details, dtype=str)
    if (y.ndim != 1 or scores.shape != y.shape or details.shape != y.shape or not len(y)
            or set(np.unique(y)) != {0, 1} or not np.isfinite(scores).all()
            or not math.isfinite(float(threshold))):
        raise ValueError("Invalid IoT-23 labels, scores, detail labels, or threshold")
    result = {
        **operating_point(y, scores, float(threshold)),
        "threshold": float(threshold),
        "roc_auc": float(roc_auc_score(y, scores)),
        "average_precision": float(average_precision_score(y, scores)),
        "per_detail_label": {},
    }
    predicted = scores >= threshold
    for detail in sorted(set(details)):
        mask = details == detail
        labels = np.unique(y[mask])
        if labels.size != 1:
            raise ValueError(f"IoT-23 detail label crosses binary classes: {detail}")
        support = int(mask.sum())
        if labels[0] == 0:
            fp = int(np.count_nonzero(predicted[mask]))
            result["per_detail_label"][detail] = {
                "binary_label": "Benign", "support": support,
                "false_positive": fp, "fpr": fp / support,
            }
        else:
            tp = int(np.count_nonzero(predicted[mask]))
            result["per_detail_label"][detail] = {
                "binary_label": "Malicious", "support": support,
                "true_positive": tp, "false_negative": support - tp,
                "recall": tp / support, "fnr": (support - tp) / support,
            }
    return result


def _psi(reference: np.ndarray, target: np.ndarray, bins: int = 10) -> float:
    reference = np.asarray(reference, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    if (reference.ndim != 1 or target.ndim != 1 or not len(reference) or not len(target)
            or not np.isfinite(reference).all() or not np.isfinite(target).all()):
        raise ValueError("PSI requires non-empty finite reference and target vectors")
    edges = np.unique(np.quantile(reference, np.linspace(0.0, 1.0, bins + 1)))
    interior = edges[1:-1]
    boundaries = np.r_[-np.inf, interior, np.inf]
    ref_counts = np.histogram(reference, bins=boundaries)[0].astype(np.float64)
    target_counts = np.histogram(target, bins=boundaries)[0].astype(np.float64)
    ref_share = (ref_counts + 0.5) / (ref_counts.sum() + 0.5 * len(ref_counts))
    target_share = (target_counts + 0.5) / (target_counts.sum() + 0.5 * len(target_counts))
    return float(np.sum((target_share - ref_share) * np.log(target_share / ref_share)))


def feature_shift(source_train: np.ndarray, source_labels: np.ndarray,
                  target: np.ndarray, target_labels: np.ndarray) -> dict:
    """Descriptive post-score PSI; target labels never alter fit or threshold."""
    source_train = np.asarray(source_train, dtype=np.float64)
    source_labels = np.asarray(source_labels, dtype=np.uint8)
    target = np.asarray(target, dtype=np.float64)
    target_labels = np.asarray(target_labels, dtype=np.uint8)
    if (source_train.ndim != 2 or target.ndim != 2
            or source_train.shape[1] != len(TOP_FEATURES)
            or target.shape[1] != len(TOP_FEATURES)
            or len(source_train) != len(source_labels) or len(target) != len(target_labels)
            or set(np.unique(source_labels)) != {0, 1}
            or set(np.unique(target_labels)) != {0, 1}
            or not np.isfinite(source_train).all() or not np.isfinite(target).all()):
        raise ValueError("Feature-shift matrices or binary labels have invalid shape/support")
    output = {}
    for index, name in enumerate(TOP_FEATURES):
        source_values = source_train[:, index]
        target_values = target[:, index]
        q01, q50, q99 = np.quantile(source_values, [0.01, 0.50, 0.99])
        conditional = {}
        for class_id, label in ((0, "Benign"), (1, "Malicious")):
            conditional[label] = _psi(source_values[source_labels == class_id],
                                      target_values[target_labels == class_id])
        output[name] = {
            "source_train_q01": float(q01), "source_train_median": float(q50),
            "source_train_q99": float(q99),
            "target_median": float(np.median(target_values)),
            "target_outside_source_q01_q99_share": float(
                np.mean((target_values < q01) | (target_values > q99))),
            "psi_source_deciles": _psi(source_values, target_values),
            "label_conditional_psi_source_deciles": conditional,
        }
    ranking = sorted(TOP_FEATURES, key=lambda name: output[name]["psi_source_deciles"],
                     reverse=True)
    return {"method": "Source-training decile bins with half-count smoothing; descriptive only.",
            "features": output, "ranking_by_all_target_psi": ranking}


def _verify_bundle(bundle_dir: Path, seed: int, reference: dict,
                   expected_prepared_hashes: dict) -> dict:
    bundle_dir = Path(bundle_dir)
    bundle_path = bundle_dir / "bundle.json"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    if (bundle.get("recipe") != "cicids-2017-e2-e3-cpu-v1"
            or bundle.get("dataset") not in (None, "CICIDS-2017")
            or bundle.get("seed") != seed or bundle.get("split_seed") != 42
            or not _same_number(bundle.get("validation_max_fpr", -1), MAX_FPR)):
        raise ValueError(f"Unexpected CICIDS source bundle identity for seed {seed}")
    files = bundle.get("files", {})
    prepared = {}
    for name in EXPECTED_PREPARED_KEYS:
        rel = f"prepared/{name}"
        path = bundle_dir / rel
        if not path.is_file() or files.get(rel) != sha256(path):
            raise ValueError(f"CICIDS source bundle hash mismatch: {seed}/{rel}")
        if files[rel] != expected_prepared_hashes[name]:
            raise ValueError(f"CICIDS seed {seed} training arrays differ from E1 receipt: {name}")
        prepared[name] = path

    meta_path = bundle_dir / "prepared/meta.json"
    if files.get("prepared/meta.json") != sha256(meta_path):
        raise ValueError(f"CICIDS source bundle metadata hash mismatch for seed {seed}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if (meta.get("dataset") != "CICIDS-2017" or meta.get("feature_names") != TOP_FEATURES
            or meta.get("scaler") != "maxabs" or meta.get("oversample") != "none"
            or meta.get("max_rows") is not None or meta.get("seed") != 42):
        raise ValueError(f"CICIDS source bundle preprocessing metadata mismatch for seed {seed}")

    transform_path = bundle_dir / "cic-transform.json"
    transform_rel = "cic-transform.json"
    if not transform_path.is_file() or files.get(transform_rel) != sha256(transform_path):
        raise ValueError(f"CICIDS source transform hash mismatch for seed {seed}")
    transform = json.loads(transform_path.read_text(encoding="utf-8"))
    if (transform.get("kind") != "maxabs_float32" or transform.get("feature_names") != TOP_FEATURES
            or transform.get("prepared_sha256") != {
                key: files[f"prepared/{key}"] for key in ("meta.json", "X_train.pkl", "Y_train.pkl")
            }):
        raise ValueError(f"CICIDS source transform is not bound to seed {seed} training data")
    scales = np.asarray(transform.get("scale"), dtype=np.float64)
    if (scales.shape != (len(TOP_FEATURES),) or not np.isfinite(scales).all()
            or (scales <= 0).any()):
        raise ValueError(f"Invalid source-only scale coefficients for seed {seed}")

    model_rel = f"experiment/cicids-2017/stage1/seed{seed}/model.joblib"
    model_path = bundle_dir / model_rel
    if not model_path.is_file() or files.get(model_rel) != sha256(model_path):
        raise ValueError(f"CICIDS source model hash mismatch for seed {seed}")
    model = joblib.load(model_path)
    if (getattr(model, "n_features_in_", None) != len(TOP_FEATURES)
            or not np.array_equal(np.asarray(model.classes_), np.asarray([0, 1]))):
        raise ValueError(f"CICIDS source model schema mismatch for seed {seed}")

    run_rel = f"experiment/cicids-2017/stage1/seed{seed}"
    threshold_path = bundle_dir / run_rel / "threshold.json"
    score_manifest_path = bundle_dir / run_rel / "score_manifest.json"
    for path, rel in ((threshold_path, f"{run_rel}/threshold.json"),
                      (score_manifest_path, f"{run_rel}/score_manifest.json")):
        if not path.is_file() or files.get(rel) != sha256(path):
            raise ValueError(f"CICIDS source run artifact hash mismatch for seed {seed}: {rel}")
    threshold = json.loads(threshold_path.read_text(encoding="utf-8"))
    score_manifest = json.loads(score_manifest_path.read_text(encoding="utf-8"))
    if not _same_number(threshold.get("max_fpr", -1), MAX_FPR):
        raise ValueError(f"CICIDS source threshold budget mismatch for seed {seed}")
    if (not _same_number(threshold["threshold"], reference["threshold"]["threshold"])
            or not _same_number(threshold["val_fpr"], reference["validation"]["fpr"])
            or not _same_number(threshold["val_fnr"], reference["validation"]["fnr"])):
        raise ValueError(f"Saved seed {seed} threshold differs from primary E1 run receipt")

    # Replay both saved source score arrays. This binds each model and threshold
    # to the source-validation/test behavior before scoring the external capture.
    for name in ("X_val.pkl", "Y_val.pkl", "X_test.pkl", "Y_test.pkl", "meta.json"):
        source_path = bundle_dir / "prepared" / name
        if score_manifest.get("data_sha256", {}).get(name) != sha256(source_path):
            raise ValueError(f"CICIDS source score manifest data mismatch for seed {seed}: {name}")
    for split, x_name, p_name, reference_key in (
        ("val", "X_val.pkl", "p_attack_val.npy", "validation"),
        ("test", "X_test.pkl", "p_attack_test.npy", "test"),
    ):
        p_path = bundle_dir / run_rel / p_name
        expected_p_hash = score_manifest.get("scores_sha256", {}).get(p_name)
        if (not p_path.is_file() or files.get(f"{run_rel}/{p_name}") != sha256(p_path)
                or expected_p_hash != sha256(p_path)):
            raise ValueError(f"CICIDS source {split} score hash mismatch for seed {seed}")
        x = pd.read_pickle(prepared[x_name])
        y_name = "Y_val.pkl" if split == "val" else "Y_test.pkl"
        y_multiclass = np.asarray(pd.read_pickle(prepared[y_name]), dtype=np.uint8)
        y = (y_multiclass != 0).astype(np.uint8)
        scores = np.asarray(model.predict_proba(x.to_numpy(dtype=np.float32))[:, 1], dtype=np.float64)
        saved_scores = np.load(p_path, allow_pickle=False)
        if scores.shape != saved_scores.shape or not np.array_equal(scores, saved_scores):
            raise ValueError(f"CICIDS source {split} predictions do not replay for seed {seed}")
        receipt_metrics = reference[reference_key]
        replay = operating_point(y, scores, threshold["threshold"])
        if (not _same_number(replay["fpr"], receipt_metrics["fpr"])
                or not _same_number(replay["fnr"], receipt_metrics["fnr"])
                or replay["fp"] != receipt_metrics["fp"]
                or replay["fn"] != receipt_metrics["fn"]):
            raise ValueError(f"CICIDS source {split} metrics fail the primary E1 receipt for seed {seed}")
    reference_training = reference.get("training_info", {})
    if ("best_iteration" in reference_training
            and getattr(model, "best_iteration_", reference_training["best_iteration"])
            != reference_training["best_iteration"]):
        raise ValueError(f"CICIDS source best iteration differs from E1 receipt for seed {seed}")
    source_train = source_train_y = None
    if seed == SEEDS[0]:
        source_train = pd.read_pickle(prepared["X_train.pkl"]).to_numpy(dtype=np.float32)
        source_train_labels = np.asarray(pd.read_pickle(prepared["Y_train.pkl"]), dtype=np.uint8)
        source_train_y = (source_train_labels != 0).astype(np.uint8)
    return {
        "seed": seed, "model": model, "threshold": float(threshold["threshold"]),
        "model_sha256": sha256(model_path), "threshold_sha256": sha256(threshold_path),
        "transform_sha256": sha256(transform_path), "scales": scales,
        "source_train": source_train, "source_train_y": source_train_y,
        "source_validation": {"fpr": float(reference["validation"]["fpr"]),
                              "fnr": float(reference["validation"]["fnr"]),
                              "false_positive": int(reference["validation"]["fp"]),
                              "false_negative": int(reference["validation"]["fn"])},
    }


def _mapped_target(mapped_csv: Path, join_receipt_path: Path) -> tuple[pd.DataFrame, dict]:
    join_receipt = json.loads(Path(join_receipt_path).read_text(encoding="utf-8"))
    capture_id = str(join_receipt.get("capture_id", ""))
    if (join_receipt.get("dataset") not in {"IoT-23 v1", "IoT-23 v2"}
            or not re.fullmatch(r"CTU-(?:IoT-Malware|Honeypot)-Capture-\d+-\d+", capture_id)):
        raise ValueError("Expected a hash-bound IoT-23 v1/v2 individual-capture join receipt")
    mapped_info = join_receipt.get("extraction", {}).get("mapped_csv", {})
    if (mapped_info.get("sha256") != sha256(mapped_csv)
            or mapped_info.get("bytes") != Path(mapped_csv).stat().st_size):
        raise ValueError("Mapped IoT-23 CSV does not match its join receipt")
    frame = pd.read_csv(mapped_csv)
    required = {"label", "detail_label"} | {E1_15_CFM_COLUMNS.get(name, name) for name in TOP_FEATURES}
    if not required.issubset(frame.columns):
        raise ValueError("Mapped IoT-23 CSV lacks required 15-feature E1 columns")
    labels = frame["label"].astype(str)
    if set(labels) != {"Benign", "Malicious"}:
        raise ValueError("IoT-23 target must contain Benign and Malicious labels")
    details = frame["detail_label"].astype(str)
    if not details.str.strip().all():
        raise ValueError("IoT-23 target has an empty detail label")
    support = join_receipt["extraction"]["mapped_detail_label_counts"]
    if Counter(details) != Counter({str(key): int(value) for key, value in support.items()}):
        raise ValueError("Mapped target detail-label support differs from the join receipt")
    if len(frame) != int(join_receipt["extraction"]["mapped_rows"]):
        raise ValueError("Mapped target row count differs from the join receipt")
    return frame, join_receipt


def run_transfer(mapped_csv: Path, join_receipt_path: Path, source_run_receipt: Path,
                 source_bundles_dir: Path, output_json: Path) -> dict:
    output_json = Path(output_json)
    if output_json.exists():
        raise FileExistsError(f"Refusing to overwrite previous transfer receipt: {output_json}")
    started = time.perf_counter()
    source_run_receipt = Path(source_run_receipt)
    source_e1 = json.loads(source_run_receipt.read_text(encoding="utf-8"))
    if (source_e1.get("schema") != "e1-cic-uncapped-v1"
            or source_e1.get("models") is None or "lgbm" not in source_e1["models"]
            or source_e1.get("seeds") != list(SEEDS)
            or source_e1.get("options", {}).get("max_fpr") != MAX_FPR):
        raise ValueError("Source receipt is not the registered full CICIDS E1 run matrix")
    references = {row["seed"]: row for row in source_e1["runs"]
                  if row.get("dataset") == "CICIDS-2017" and row.get("model") == "lgbm"}
    if set(references) != set(SEEDS):
        raise ValueError("The primary CICIDS E1 receipt lacks one or more LightGBM seeds")
    expected_hashes = {name: source_e1["input_sha256"][name]
                       for name in EXPECTED_PREPARED_KEYS}

    verified_models = []
    for seed in SEEDS:
        verified_models.append(_verify_bundle(
            Path(source_bundles_dir) / f"cic-seed{seed}", seed,
            references[seed], expected_hashes,
        ))
    if any(not np.array_equal(verified_models[0]["scales"], item["scales"])
           for item in verified_models[1:]):
        raise ValueError("Saved CICIDS seed bundles disagree on source-fitted feature scales")

    frame, join_receipt = _mapped_target(Path(mapped_csv), Path(join_receipt_path))
    scales = verified_models[0]["scales"]
    x_target = map_target_features(frame, scales)
    labels = frame["label"].astype(str).to_numpy()
    y_target = (labels == "Malicious").astype(np.uint8)
    details = frame["detail_label"].astype(str).to_numpy()
    runs = []
    for item in verified_models:
        start = time.perf_counter()
        score = np.asarray(item["model"].predict_proba(x_target)[:, 1], dtype=np.float64)
        inference_seconds = time.perf_counter() - start
        if score.shape != (len(frame),) or not np.isfinite(score).all():
            raise ValueError(f"Invalid target scores for seed {item['seed']}")
        runs.append({
            "seed": item["seed"], "threshold": item["threshold"],
            "source_validation": item["source_validation"],
            "target": target_metrics(y_target, score, item["threshold"], details),
            "inference_seconds": inference_seconds,
            "milliseconds_per_flow": inference_seconds * 1000 / len(frame),
            "model_sha256": item["model_sha256"],
            "threshold_sha256": item["threshold_sha256"],
        })
    summary = {}
    for metric in ("fpr", "fnr", "recall", "precision", "roc_auc", "average_precision"):
        values = [float(run["target"][metric]) for run in runs]
        summary[metric] = {"mean": statistics.fmean(values),
                           "sd_sample": statistics.stdev(values)}
    timing = [float(run["milliseconds_per_flow"]) for run in runs]
    summary["milliseconds_per_flow"] = {"mean": statistics.fmean(timing),
                                         "sd_sample": statistics.stdev(timing)}
    shift_diagnostic = feature_shift(
        verified_models[0]["source_train"], verified_models[0]["source_train_y"],
        x_target, y_target,
    )
    result = {
        "schema_version": 1,
        "status": "completed_supplementary_external_stage1_transfer",
        "dataset": "IoT-23 v1",
        "capture_id": join_receipt["capture_id"],
        "scope": "Frozen 15-feature CICIDS-2017 E1 LightGBM seed 42-46; external transfer only, excluded from primary E1 denominator.",
        "source": {
            "dataset": "CICIDS-2017",
            "e1_receipt_sha256": sha256(source_run_receipt),
            "model_family": "LightGBM binary Normal/Attack",
            "seeds": list(SEEDS),
            "features": list(TOP_FEATURES),
            "fit_scope": "CICIDS training split only; validation is used for early stopping/threshold selection; IoT-23 labels are used post-score only.",
            "threshold_policy": "Per-seed cutoff from the saved CICIDS validation threshold, frozen at FPR <= 1%; no target tuning.",
            "source_model_sha256": {str(item["seed"]): item["model_sha256"] for item in verified_models},
            "source_threshold_sha256": {str(item["seed"]): item["threshold_sha256"] for item in verified_models},
            "source_transform_sha256": {str(item["seed"]): item["transform_sha256"] for item in verified_models},
            "source_validation_replay": "Saved validation and test score arrays replayed bitwise; per-seed threshold and source FPR/FNR/counts match the primary E1 runs.json receipt.",
            "training_array_hashes_match_e1": {
                key: source_e1["input_sha256"][key]
                for key in EXPECTED_PREPARED_KEYS
            },
        },
        "target": {
            "join_receipt_sha256": sha256(join_receipt_path),
            "mapped_csv_sha256": sha256(mapped_csv),
            "mapped_rows": len(frame),
            "label_support": {"Benign": int(np.count_nonzero(y_target == 0)),
                              "Malicious": int(np.count_nonzero(y_target == 1))},
            "detail_support": dict(sorted(Counter(details.tolist()).items())),
            "extractor": join_receipt["extraction"]["extractor"],
            "feature_mapping": {source: E1_15_CFM_COLUMNS.get(source, source)
                                for source in TOP_FEATURES},
            "feature_transform": "Source CICIDS train-fitted MaxAbs scales reused; no target fitting.",
        },
        "runs": runs,
        "mean_sd_across_seeds": summary,
        "post_score_shift_diagnostic": shift_diagnostic,
        "code_sha256": {
            "iot23_e1_checkpoint_transfer.py": sha256(Path(__file__)),
            "genis_cfm_join.py": sha256(Path(__file__).resolve().parent / "genis_cfm_join.py"),
            "threshold_audit.py": sha256(Path(__file__).resolve().parent / "threshold_audit.py"),
        },
        "runtime": {"python": platform.python_version(), "platform": platform.platform(),
                    "model_execution": "Frozen LightGBM CPU inference; no training on IoT-23."},
        "elapsed_seconds": time.perf_counter() - started,
        "limitations": [
            "This selected capture is supplementary and does not change the three-source E1 denominator.",
            f"IoT-23 {join_receipt['capture_id']} was selected for a supplementary transfer after the original research began; it is not a preregistered confirmatory result.",
            "The PCAP-to-Zeek/CICFlowMeter mapping is interval-based and label-homogeneous, not a one-to-one publisher-flow reconstruction.",
            "CICFlowMeter 4.0 feature implementations can differ from the CICIDS-2017 source extractor; extractor shift and domain shift remain confounded.",
            "IoT-23 detail families with fewer than 30 mapped rows do not support family-level performance conclusions.",
            "This transfer does not close independent capture/session holdout acceptance or packet-level E6 faithfulness.",
        ],
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=output_json.parent, delete=False,
                                     encoding="utf-8") as stream:
        temp = Path(stream.name)
        try:
            json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.rename(output_json)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapped-csv", type=Path, required=True)
    parser.add_argument("--join-receipt", type=Path, required=True)
    parser.add_argument("--source-run-receipt", type=Path, required=True)
    parser.add_argument("--source-bundles-dir", type=Path, required=True,
                        help="Parent with cic-seed42 through cic-seed46 bundle directories")
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()
    result = run_transfer(args.mapped_csv, args.join_receipt, args.source_run_receipt,
                          args.source_bundles_dir, args.out_json)
    print(json.dumps({"status": result["status"], "support": result["target"]["label_support"],
                      "mean_sd_across_seeds": result["mean_sd_across_seeds"]}, sort_keys=True))


if __name__ == "__main__":
    main()
