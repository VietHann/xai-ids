"""Describe feature, score and TreeSHAP shifts on the frozen TRUST Lab transfer."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import platform
import time
import zipfile

import lightgbm as lgb
import numpy as np
import pandas as pd

from cic_improved_transfer import (
    FEATURES,
    TRAIN,
    VALID,
    frames,
    load_bundle,
    output,
    verify_directory,
)
from trustlab_transfer import (
    EXPECTED_CATEGORIES,
    FEATURES as TRANSFER_FEATURES,
    LABELS,
    TARGET_FEATURES,
    target_text_stream,
    validate_preflight,
    verified_files,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def quantiles(values: np.ndarray) -> dict:
    q = np.quantile(np.asarray(values, dtype=np.float64),
                    [0.01, 0.05, 0.25, 0.50, 0.75, 0.95, 0.99])
    return dict(zip(("q01", "q05", "q25", "q50", "q75", "q95", "q99"),
                    map(float, q)))


def psi(reference: np.ndarray, target: np.ndarray, bins: int = 10) -> float:
    """Population stability index using reference quantile bins, ties collapsed."""
    ref = np.asarray(reference, dtype=np.float64)
    dst = np.asarray(target, dtype=np.float64)
    edges = np.unique(np.quantile(ref, np.linspace(0.0, 1.0, bins + 1)))
    interior = edges[1:-1]
    ref_counts = np.histogram(ref, bins=np.r_[-np.inf, interior, np.inf])[0].astype(float)
    dst_counts = np.histogram(dst, bins=np.r_[-np.inf, interior, np.inf])[0].astype(float)
    # Jeffreys-style half-count smoothing keeps empty bins finite.
    ref_share = (ref_counts + 0.5) / (ref_counts.sum() + 0.5 * len(ref_counts))
    dst_share = (dst_counts + 0.5) / (dst_counts.sum() + 0.5 * len(dst_counts))
    return float(np.sum((dst_share - ref_share) * np.log(dst_share / ref_share)))


def feature_shift(source: np.ndarray, target: np.ndarray) -> dict:
    source = np.asarray(source, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    if (source.ndim != 2 or target.ndim != 2 or source.shape[1] != len(FEATURES)
            or target.shape[1] != len(FEATURES) or not len(source) or not len(target)
            or not np.isfinite(source).all() or not np.isfinite(target).all()):
        raise ValueError("Feature shift inputs must be finite non-empty matrices in the frozen feature order")
    output = {}
    for index, name in enumerate(FEATURES):
        reference = source[:, index]
        values = target[:, index]
        low, high = np.quantile(reference, [0.01, 0.99])
        output[name] = {
            "source_train_quantiles": quantiles(reference),
            "target_quantiles": quantiles(values),
            "target_outside_source_q01_q99_share": float(np.mean((values < low) | (values > high))),
            "psi_source_quantile_bins": psi(reference, values),
            "source_q01": float(low),
            "source_q99": float(high),
        }
    return output


def score_summary(probabilities: np.ndarray, threshold: float, positive: bool) -> dict:
    p = np.asarray(probabilities, dtype=np.float64)
    predicted_positive = p >= threshold
    result = {"rows": int(len(p)), "mean_probability": float(p.mean()),
              "probability_quantiles": quantiles(p),
              "fixed_source_threshold": float(threshold),
              "predicted_attack_rows": int(predicted_positive.sum()),
              "predicted_attack_rate": float(predicted_positive.mean())}
    if positive:
        result.update({"fn": int((~predicted_positive).sum()),
                      "tp": int(predicted_positive.sum()),
                      "fnr": float((~predicted_positive).mean())})
    else:
        result.update({"tn": int((~predicted_positive).sum()),
                      "fp": int(predicted_positive.sum()),
                      "fpr": float(predicted_positive.mean())})
    return result


def retrospective_operating_frontier(labels: np.ndarray, scores: np.ndarray,
                                     fpr_caps: tuple[float, ...] = (0.001, 0.01, 0.05, 0.10)) -> dict:
    """Describe target ROC operating points after frozen scores; never selects a deployable cutoff."""
    y = np.asarray(labels, dtype=np.uint8)
    p = np.asarray(scores, dtype=np.float64)
    if (y.ndim != 1 or p.shape != y.shape or not len(y) or not np.isfinite(p).all()
            or not np.isin(y, (0, 1)).all() or not np.any(y == 0) or not np.any(y == 1)):
        raise ValueError("Operating frontier requires aligned finite scores and both binary classes")
    if any(not 0 <= cap <= 1 for cap in fpr_caps):
        raise ValueError("FPR caps must be between zero and one")

    order = np.argsort(-p, kind="mergesort")
    sorted_scores = p[order]
    sorted_labels = y[order]
    ends = np.r_[np.flatnonzero(sorted_scores[:-1] != sorted_scores[1:]), len(y) - 1]
    tp = np.cumsum(sorted_labels, dtype=np.int64)[ends]
    fp = (ends + 1) - tp
    positives = int(y.sum())
    negatives = len(y) - positives
    thresholds = sorted_scores[ends]
    # Include the valid predict-none operating point, even when its FPR is zero.
    tpr = np.r_[0.0, tp / positives]
    fpr = np.r_[0.0, fp / negatives]
    cutoffs = np.r_[np.nextafter(sorted_scores[0], np.inf), thresholds]

    points = {}
    for cap in fpr_caps:
        feasible = np.flatnonzero(fpr <= cap)
        best_recall = np.max(tpr[feasible])
        tied = feasible[tpr[feasible] == best_recall]
        # Among equal-recall points, report the least false-positive operating point.
        best = tied[np.argmin(fpr[tied])]
        points[f"{cap:.3f}"] = {
            "fpr_cap": float(cap),
            "threshold": float(cutoffs[best]),
            "observed_fpr": float(fpr[best]),
            "observed_attack_recall": float(tpr[best]),
            "observed_fnr": float(1.0 - tpr[best]),
            "tp": int(round(tpr[best] * positives)),
            "fp": int(round(fpr[best] * negatives)),
        }
    return {
        "purpose": "Retrospective target-label diagnostic after frozen scoring; not a selected or deployable threshold.",
        "rows": int(len(y)), "attack_support": positives, "benign_support": negatives,
        "points_by_target_fpr_cap": points,
    }


def top_contributions(model: lgb.Booster, X: np.ndarray, scores: np.ndarray,
                      threshold: float, *, attack: bool) -> dict:
    """Sampled TreeSHAP summaries in raw-margin space; never used for tuning."""
    contrib = np.asarray(model.predict(X, pred_contrib=True, num_threads=2), dtype=np.float64)
    raw = np.asarray(model.predict(X, raw_score=True, num_threads=2), dtype=np.float64)
    if contrib.shape != (len(X), len(FEATURES) + 1):
        raise ValueError("Unexpected TreeSHAP output shape")
    error = np.abs(contrib.sum(axis=1) - raw)
    predicted = scores >= threshold
    groups = {}
    masks = ({"missed_attack": ~predicted, "detected_attack": predicted} if attack else
             {"benign_alert": predicted, "benign_clear": ~predicted})
    for label, mask in masks.items():
        block = contrib[mask, :-1]
        groups[label] = {
            "rows": int(mask.sum()),
            "mean_signed_contribution_raw_margin": {
                name: float(value) for name, value in zip(FEATURES, block.mean(axis=0))
            } if len(block) else {},
            "mean_absolute_contribution_raw_margin": {
                name: float(value) for name, value in zip(FEATURES, np.abs(block).mean(axis=0))
            } if len(block) else {},
            "top3_by_mean_absolute": sorted(
                ({"feature": name, "mean_absolute": float(value)}
                 for name, value in zip(FEATURES, np.abs(block).mean(axis=0))),
                key=lambda row: (-row["mean_absolute"], row["feature"]),
            )[:3] if len(block) else [],
        }
    return {"rows": int(len(X)), "groups": groups,
            "additivity_max_abs_error_raw_margin": float(error.max(initial=0.0))}


def source_data(archive_path: Path):
    with zipfile.ZipFile(archive_path) as archive:
        with open(Path(__file__).resolve().parent / "cic_improved_manifest.json", encoding="utf-8") as f:
            manifest = json.load(f)
        verify_directory(archive, manifest["2017"])
        values = {"train": [], "validation": []}
        labels = {"train": [], "validation": []}
        for member in (*TRAIN, VALID):
            split = "validation" if member == VALID else "train"
            for X, y, _attempted in frames(archive, member, "2017", manifest, 65000):
                values[split].append(np.asarray(X, dtype=np.float64))
                labels[split].append(np.asarray(y, dtype=np.uint8))
    return {
        split: (np.concatenate(values[split]), np.concatenate(labels[split]))
        for split in values
    }


def reservoir_sample(X: np.ndarray, scores: np.ndarray, maximum: int,
                     rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    if len(X) <= maximum:
        return X, scores
    selected = rng.choice(len(X), size=maximum, replace=False)
    return X[selected], scores[selected]


def run(*, archive: Path, bundle: Path, freeze_sha256: str,
        preflight_path: Path, data_root: Path, reference_score_path: Path,
        out: Path, max_shap_per_category: int = 5000) -> dict:
    if max_shap_per_category < 1:
        raise ValueError("max_shap_per_category must be positive")
    started = time.perf_counter()
    preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
    validate_preflight(preflight)
    if set(FEATURES) != set(TRANSFER_FEATURES):
        raise ValueError("Source model features differ from the pinned transfer scorer")
    lock_path = bundle / "lock.json"
    lock_sha = sha256_file(lock_path)
    if lock_sha != freeze_sha256:
        raise ValueError("Frozen model lock digest mismatch")
    model, threshold, _source_keys, _label_bits = load_bundle(bundle, freeze_sha256)
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    if lock["recipe"]["features"] != FEATURES:
        raise ValueError("Frozen source feature order mismatch")
    if sha256_file(archive) != lock["training_zip_sha256"]:
        raise ValueError("Source improved archive hash differs from frozen model")
    reference_score = json.loads(reference_score_path.read_text(encoding="utf-8"))
    reference_source = reference_score["source"]
    if (reference_source["model_lock_sha256"] != freeze_sha256
            or reference_source["input_manifest_sha256"] != sha256_file(preflight_path)):
        raise ValueError("Reference transfer receipt does not match model or target inventory")

    source = source_data(archive)
    source_predictions = {}
    for split, (X, y) in source.items():
        p = np.asarray(model.predict(X, num_threads=2), dtype=np.float64)
        if p.shape != (len(y),) or not np.isfinite(p).all():
            raise ValueError(f"Invalid frozen model scores for source {split}")
        source_predictions[split] = p

    category_data = {}
    for record in preflight["categories"]:
        category = record["category"]
        owner, text_stream = target_text_stream(category, verified_files(record, data_root))
        try:
            header = [value.strip() for value in next(csv.reader(text_stream))]
            if len(header) != len(set(header)):
                raise ValueError(f"Duplicate target headers in {category}")
            mapped = [TARGET_FEATURES[name] for name in FEATURES]
            if not set(mapped + ["Label"]) <= set(header):
                raise ValueError(f"Target schema mismatch in {category}")
            rows = 0
            X_parts = []
            p_parts = []
            for chunk in pd.read_csv(text_stream, names=header, usecols=mapped + ["Label"],
                                     chunksize=65000, float_precision="round_trip"):
                labels = chunk["Label"].astype("string").str.strip().str.casefold()
                if not labels.eq(LABELS[category]).all():
                    raise ValueError(f"TRUST Lab label/category mismatch in {category}")
                X = chunk[mapped].to_numpy(dtype=np.float64)
                if not np.isfinite(X).all():
                    raise ValueError(f"Non-finite target feature in {category}")
                probabilities = np.asarray(model.predict(X, num_threads=2), dtype=np.float64)
                if probabilities.shape != (len(X),) or not np.isfinite(probabilities).all():
                    raise ValueError(f"Invalid frozen model scores for target {category}")
                X_parts.append(X)
                p_parts.append(probabilities)
                rows += len(X)
        finally:
            text_stream.close()
            owner.close()
        if rows != int(record["rows"]):
            raise ValueError(f"Target row count mismatch for {category}: {rows}")
        category_data[category] = (np.concatenate(X_parts), np.concatenate(p_parts))

    train_X, train_y = source["train"]
    validation_X, validation_y = source["validation"]
    if (len(train_y) != int(lock["training_rows"])
            or int(train_y.sum()) != int(lock["training_attacks"])
            or len(validation_y) != int(lock["validation_rows"])):
        raise ValueError("Re-read source rows/classes differ from the frozen model lock")
    target_benign_X, target_benign_p = category_data["Benign"]
    target_attack_X = np.concatenate([category_data[name][0] for name in sorted(EXPECTED_CATEGORIES - {"Benign"})])
    target_attack_p = np.concatenate([category_data[name][1] for name in sorted(EXPECTED_CATEGORIES - {"Benign"})])

    # Reproduce the pinned all-row score before adding any diagnostic analysis.
    counts = np.bincount(
        np.r_[np.zeros(len(target_benign_p), dtype=np.int8), np.ones(len(target_attack_p), dtype=np.int8)] * 2
        + np.r_[(target_benign_p >= threshold).astype(np.int8), (target_attack_p >= threshold).astype(np.int8)],
        minlength=4,
    )
    expected = reference_score["primary_micro"]
    observed = {"tn": int(counts[0]), "fp": int(counts[1]), "fn": int(counts[2]), "tp": int(counts[3])}
    if any(observed[key] != expected[key] for key in observed):
        raise ValueError(f"Frozen target score differs from published transfer receipt: {observed}")

    source_validation_alert = source_predictions["validation"] >= threshold
    source_validation_counts = np.bincount(
        validation_y.astype(np.int8) * 2 + source_validation_alert.astype(np.int8), minlength=4
    )
    source_validation_observed = {
        "tn": int(source_validation_counts[0]), "fp": int(source_validation_counts[1]),
        "fn": int(source_validation_counts[2]), "tp": int(source_validation_counts[3]),
    }
    source_validation_locked = lock["validation"]
    if any(source_validation_observed[key] != source_validation_locked[key]
           for key in source_validation_observed):
        raise ValueError("Re-scored source Friday validation differs from the frozen model lock")

    feature_report = {}
    source_class = {"Benign": train_X[train_y == 0], "Attack": train_X[train_y == 1]}
    validation_class = {
        "Benign": validation_X[validation_y == 0],
        "Attack": validation_X[validation_y == 1],
    }
    target_class = {"Benign": target_benign_X, "Attack": target_attack_X}
    for label in ("Benign", "Attack"):
        feature_report[f"source_train_{label.lower()}_vs_target_{label.lower()}"] = feature_shift(
            source_class[label], target_class[label]
        )
        feature_report[
            f"source_train_{label.lower()}_vs_source_validation_{label.lower()}"
        ] = feature_shift(source_class[label], validation_class[label])

    target_score_reports = {
        "source_train_normal": score_summary(source_predictions["train"][train_y == 0], threshold, False),
        "source_train_attack": score_summary(source_predictions["train"][train_y == 1], threshold, True),
        "source_validation_normal": score_summary(
            source_predictions["validation"][validation_y == 0], threshold, False),
        "source_validation_attack": score_summary(
            source_predictions["validation"][validation_y == 1], threshold, True),
        "target_benign": score_summary(target_benign_p, threshold, False),
        "target_attack": score_summary(target_attack_p, threshold, True),
        "target_attack_by_category": {
            name: score_summary(probabilities, threshold, True)
            for name, (_X, probabilities) in category_data.items() if name != "Benign"
        },
    }
    target_labels = np.r_[np.zeros(len(target_benign_p), dtype=np.uint8),
                          np.ones(len(target_attack_p), dtype=np.uint8)]
    target_scores = np.r_[target_benign_p, target_attack_p]
    operating_frontier = retrospective_operating_frontier(target_labels, target_scores)

    rng = np.random.default_rng(42)
    shap_report = {"method": "LightGBM pred_contrib TreeSHAP; raw-margin (log-odds) space",
                   "sampling": f"Uniform without replacement, at most {max_shap_per_category} rows per TRUST Lab category; seed 42",
                   "target_by_category": {}}
    for category, (X, probabilities) in category_data.items():
        X_sample, p_sample = reservoir_sample(X, probabilities, max_shap_per_category, rng)
        shap_report["target_by_category"][category] = top_contributions(
            model, X_sample, p_sample, threshold, attack=(category != "Benign")
        )
    validation_shap = {}
    for label, positive in (("normal", False), ("attack", True)):
        mask = validation_y == int(positive)
        X_sample, p_sample = reservoir_sample(validation_X[mask],
                                              source_predictions["validation"][mask],
                                              max_shap_per_category * 4, rng)
        validation_shap[label] = top_contributions(model, X_sample, p_sample,
                                                   threshold, attack=positive)
    shap_report["source_validation_by_class"] = validation_shap

    result = {
        "schema_version": 1,
        "date": "2026-12-17",
        "scope": "Post-score, descriptive diagnostic of the already frozen CICIDS2017 improved to TRUST Lab transfer; no target tuning.",
        "provenance": {
            "source_archive_sha256": sha256_file(archive),
            "source_model_lock_sha256": freeze_sha256,
            "target_preflight_sha256": sha256_file(preflight_path),
            "target_commit": preflight["commit"],
            "reference_transfer_receipt_sha256": sha256_file(reference_score_path),
            "feature_order": FEATURES,
            "target_feature_mapping": TARGET_FEATURES,
            "diagnostic_code_sha256": sha256_file(Path(__file__).resolve()),
        },
        "fixed_threshold_reproduction": {
            "threshold": threshold,
            "counts": observed,
            "matches_registered_transfer_receipt": True,
            "reference_receipt_primary_micro": expected,
        },
        "source_validation_reproduction": {
            "rows": int(len(validation_y)),
            "counts": source_validation_observed,
            "matches_frozen_model_lock": True,
            "locked_threshold": lock["cutoff"]["threshold"],
        },
        "source_target_feature_shift": feature_report,
        "fixed_threshold_score_distributions": target_score_reports,
        "retrospective_target_operating_frontier": operating_frontier,
        "tree_shap": shap_report,
        "runtime": {"python": platform.python_version(),
                    "lightgbm": lgb.__version__, "numpy": np.__version__,
                    "pandas": pd.__version__, "elapsed_seconds": time.perf_counter() - started},
        "interpretation_limits": [
            "Feature-distribution distances and model TreeSHAP contributions are descriptive; they do not identify causal reasons for transfer failure.",
            "PSI uses source-train decile boundaries; it is not an inferential test or a universal drift threshold.",
            "The target attack classes are single-class sessions and row-level supports are correlated.",
            "The source model uses seven mapped measurements; full extractor/schema equivalence is not established.",
            "The original frozen threshold and model were reproduced exactly; no target labels were used for fitting or threshold selection.",
            "The target operating frontier uses labels only after frozen scoring to quantify the threshold-versus-ranking trade-off; it is retrospective and not an operational threshold recommendation.",
        ],
    }
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    output(out, result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--reference-score", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-shap-per-category", type=int, default=5000)
    args = parser.parse_args()
    result = run(archive=args.archive, bundle=args.bundle, freeze_sha256=args.freeze_sha256,
                 preflight_path=args.preflight, data_root=args.data_root,
                 reference_score_path=args.reference_score, out=args.out,
                 max_shap_per_category=args.max_shap_per_category)
    print(json.dumps({"out": str(args.out), "rows": result["fixed_threshold_reproduction"]["counts"],
                      "threshold": result["fixed_threshold_reproduction"]["threshold"],
                      "elapsed_seconds": result["runtime"]["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
