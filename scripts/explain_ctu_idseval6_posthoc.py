#!/usr/bin/env python3
"""Post-hoc TreeSHAP summaries for all frozen CTU-IDSEVAL-6 transfer rows."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import importlib.metadata
import json
from pathlib import Path
import sys
import warnings

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "Framework"), str(REPO / "scripts")]

from ctu_idseval6_transfer import FEATURES, sha256
from score_genis_e1_15_transfer import load_source_models


def load_rows(mapped_csv: Path, score: dict, preflight_path: Path,
              transform_path: Path):
    if score.get("status") != "completed_cross_dataset_cross_extractor_stage1_transfer":
        raise ValueError("CTU transfer score receipt is not complete")
    if score.get("primary_e1_denominator_changed") is not False:
        raise ValueError("CTU transfer receipt unexpectedly changes the E1 denominator")
    if score.get("mapped_csv_sha256") != sha256(mapped_csv):
        raise ValueError("Mapped CTU CSV differs from the scored input")
    if score.get("preflight_sha256") != sha256(preflight_path):
        raise ValueError("CTU preflight bytes differ from the score receipt")
    preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
    if preflight.get("status") != "eligible_for_frozen_scoring":
        raise ValueError("CTU score-blind preflight is not eligible")
    if score.get("protocol_sha256") != preflight.get("protocol_sha256"):
        raise ValueError("Protocol identity differs between preflight and score receipts")
    if score.get("amendment_sha256") != preflight.get("amendment_sha256"):
        raise ValueError("Protocol amendment differs between preflight and score receipts")
    if score.get("amendment_2_sha256") != preflight.get("amendment_2_sha256"):
        raise ValueError("Protocol amendment 2 differs between preflight and score receipts")

    transform = json.loads(transform_path.read_text(encoding="utf-8"))
    if score.get("source_identity", {}).get("transform_sha256") != sha256(transform_path):
        raise ValueError("Source transform differs from the CTU score receipt")
    if transform.get("feature_names") != list(FEATURES):
        raise ValueError("Source transform feature order differs from the frozen E1 order")
    scales = np.asarray(transform.get("scale"), dtype=np.float32)
    if scales.shape != (len(FEATURES),) or not np.isfinite(scales).all() or (scales <= 0).any():
        raise ValueError("Invalid source-only MaxAbs scales")

    xs, labels, details, captures = [], [], [], []
    with mapped_csv.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != [*FEATURES, "label", "detailed_label", "capture_id"]:
            raise ValueError("Mapped CTU CSV schema/order differs from locked E1 features")
        for row in reader:
            values = np.asarray([float(row[name]) for name in FEATURES], dtype=np.float32)
            if not np.isfinite(values).all() or row["label"] not in {"Benign", "Malicious", "Background"}:
                raise ValueError("Mapped CTU CSV contains invalid features or binary labels")
            if not row["capture_id"].strip() or not row["detailed_label"].strip():
                raise ValueError("Mapped CTU CSV contains an empty capture or detailed label")
            if row["label"] == "Background":
                continue
            xs.append(values)
            labels.append("Normal" if row["label"] == "Benign" else "Attack")
            details.append(row["detailed_label"])
            captures.append(row["capture_id"])
    X = np.asarray(xs, dtype=np.float32) / scales
    y = np.asarray(labels, dtype=object)
    detail = np.asarray(details, dtype=object)
    capture = np.asarray(captures, dtype=object)
    expected = score.get("target_support", {})
    if (len(y) != int(expected.get("Normal", -1) + expected.get("Attack", -1))
            or set(y) != {"Normal", "Attack"}
            or np.count_nonzero(y == "Normal") != expected.get("Normal")
            or np.count_nonzero(y == "Attack") != expected.get("Attack")
            or not np.isfinite(X).all()):
        raise ValueError("Mapped row support differs from the scored target support")
    return X, y, detail, capture, scales


def explain(score_path: Path, preflight_path: Path, mapped_csv: Path,
            transform_path: Path, protocol_path: Path, output_dir: Path,
            batch_size: int = 1024) -> dict:
    score = json.loads(score_path.read_text(encoding="utf-8"))
    X, y, detail, capture, _ = load_rows(mapped_csv, score, preflight_path, transform_path)
    if score.get("source_identity", {}).get("features") != list(FEATURES):
        raise ValueError("Score receipt feature order differs from the frozen E1 order")
    sources = load_source_models()
    recorded = {int(row["seed"]): row for row in score.get("source_identity", {}).get("models", [])}
    scored = {int(row["seed"]): row for row in score.get("seeds", [])}
    if set(recorded) != {42, 43, 44, 45, 46} or set(scored) != set(recorded):
        raise ValueError("CTU score receipt does not contain the five frozen source seeds")
    for source in sources:
        seed = int(source["seed"])
        for key in ("model_sha256", "source_bundle_sha256", "source_receipt_sha256",
                    "source_score_manifest_sha256", "threshold", "best_iteration"):
            if source[key] != recorded[seed].get(key) or source[key] != scored[seed].get(key):
                raise ValueError(f"Seed {seed}: {key} differs from the scored frozen model")

    try:
        import shap
    except ImportError as exc:
        raise RuntimeError("Pinned packet image must provide SHAP") from exc

    cohort_acc = defaultdict(lambda: {
        "rows": 0,
        "abs_sum": np.zeros(len(FEATURES), dtype=np.float64),
        "signed_sum": np.zeros(len(FEATURES), dtype=np.float64),
        "top5": Counter(),
    })
    max_additivity = 0.0
    checked = 0
    seed_rows = []
    for source in sources:
        model = source["model"]
        seed = int(source["seed"])
        explainer = shap.TreeExplainer(model, model_output="raw")
        before = checked
        for start in range(0, len(X), batch_size):
            stop = min(start + batch_size, len(X))
            batch = X[start:stop]
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message=".*TreeExplainer.*", category=UserWarning)
                values = np.asarray(explainer.shap_values(batch), dtype=np.float64)
            if values.ndim == 3:
                if values.shape[2] != 2:
                    raise ValueError(f"Seed {seed}: unexpected SHAP class dimension {values.shape}")
                values = values[:, :, 1]
            if values.shape != (len(batch), len(FEATURES)) or not np.isfinite(values).all():
                raise ValueError(f"Seed {seed}: invalid SHAP values shape/content {values.shape}")
            base = np.asarray(explainer.expected_value, dtype=np.float64).reshape(-1)
            base_value = float(base[-1] if len(base) > 1 else base[0])
            raw_margin = np.asarray(model.predict(batch, raw_score=True), dtype=np.float64)
            errors = base_value + values.sum(axis=1) - raw_margin
            if not np.isfinite(raw_margin).all() or np.max(np.abs(errors), initial=0.0) > 1e-8:
                raise ValueError(f"Seed {seed}: TreeSHAP raw-margin additivity check failed")
            max_additivity = max(max_additivity, float(np.max(np.abs(errors), initial=0.0)))
            probability = np.asarray(model.predict_proba(batch)[:, 1], dtype=np.float64)
            if not np.isfinite(probability).all():
                raise ValueError(f"Seed {seed}: nonfinite frozen-model probabilities")
            threshold = float(source["threshold"])
            actual = y[start:stop]
            predicted = np.where(probability >= threshold, "Attack", "Normal")
            for i in range(len(batch)):
                label = str(actual[i])
                decision = ("false_negative" if label == "Attack" and predicted[i] == "Normal" else
                            "true_positive" if label == "Attack" else
                            "false_positive" if predicted[i] == "Attack" else "true_negative")
                key = (str(capture[start + i]), label, decision)
                acc = cohort_acc[(seed, *key)]
                row_values = values[i]
                acc["rows"] += 1
                acc["abs_sum"] += np.abs(row_values)
                acc["signed_sum"] += row_values
                top = np.argsort(-np.abs(row_values), kind="stable")[:5]
                acc["top5"].update(int(j) for j in top)
            checked += len(batch)
        seed_rows.append({"seed": seed, "rows_explained": checked - before,
                          "threshold": threshold, "model_sha256": source["model_sha256"]})
        print(f"seed={seed} rows={checked-before} max_additivity={max_additivity:.3g}", flush=True)

    cohorts = []
    for (seed, cap, label, decision), acc in sorted(cohort_acc.items()):
        n = acc["rows"]
        ranked = sorted(acc["top5"].items(), key=lambda item: (-item[1], item[0]))
        cohorts.append({
            "seed": seed, "capture_id": cap, "publisher_label": label,
            "frozen_threshold_outcome": decision, "support_rows": n,
            "mean_abs_raw_margin_shap": {FEATURES[i]: float(acc["abs_sum"][i] / n)
                                          for i in range(len(FEATURES))},
            "mean_signed_raw_margin_shap": {FEATURES[i]: float(acc["signed_sum"][i] / n)
                                              for i in range(len(FEATURES))},
            "top5_feature_frequency": {FEATURES[i]: int(count) for i, count in ranked},
        })
    receipt = {
        "schema_version": 1,
        "status": "completed_posthoc_exploratory_ctu_tree_shap",
        "scope": "All mapped CTU rows x all five frozen CICIDS E1 Stage 1 LightGBM seeds; supplementary post-hoc analysis outside E1/E6 acceptance denominators.",
        "dataset": "CTU-IDSEVAL-6 Zenodo 21027042 v1; publisher Normal/Attack labels",
        "counts": {"mapped_rows": len(y), "seeds": len(sources),
                   "row_seed_explanations": len(y) * len(sources),
                   "normal_rows": int(np.count_nonzero(y == "Normal")),
                   "attack_rows": int(np.count_nonzero(y == "Attack")),
                   "capture_count": len(set(capture))},
        "method": {"explainer": "SHAP TreeExplainer", "output_space": "raw_margin",
                   "batch_size": batch_size, "additivity_tolerance": 1e-8,
                   "max_observed_absolute_additivity_error": max_additivity,
                   "verified_explanations": checked,
                   "versions": {"shap": importlib.metadata.version("shap"),
                                "lightgbm": importlib.metadata.version("lightgbm")}},
        "input_sha256": {"score_receipt": sha256(score_path),
                         "score_blind_preflight": sha256(preflight_path),
                         "mapped_joined_csv": sha256(mapped_csv),
                         "source_transform": sha256(transform_path),
                         "locked_explanation_protocol": sha256(protocol_path),
                         "explanation_runner": sha256(Path(__file__))},
        "source_models": [{key: row[key] for key in (
            "seed", "model_sha256", "source_receipt_sha256", "source_bundle_sha256",
            "source_score_manifest_sha256", "threshold", "best_iteration")}
            for row in sources],
        "per_seed": seed_rows,
        "cohorts": cohorts,
        "interpretation_limits": [
            "Explains frozen model raw margins; additivity does not establish explanation faithfulness to traffic events.",
            "Publisher labels are not independently adjudicated; only 8.33% of extracted CFM rows joined in the preceding diagnostic.",
            "Source CICFlowMeter provenance is unbound; target/source are cross-extractor.",
            "Small capture/outcome cohorts are descriptive; this is post-hoc supplementary evidence, not E1/E6 acceptance or operational validation.",
        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "ctu-idseval6-posthoc-xai.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    lines = [
        "# CTU-IDSEVAL-6 post-hoc TreeSHAP diagnostic", "",
        "**Status:** supplementary exploratory analysis; outside E1/E6 acceptance denominators.", "",
        f"Explained {len(y):,} hash-bound joined rows across five frozen CICIDS E1 seeds "
        f"({len(y)*len(sources):,} row-seed explanations). Maximum raw-margin additivity error: "
        f"{max_additivity:.3g} (tolerance 1e-8).", "",
        "Mean absolute contributions are averaged within each capture, publisher label, "
        "frozen threshold outcome and seed. Values are in raw model-margin units.", "",
        "| Capture | Label | Outcome | Seed | Rows | Top 5 features by frequency |",
        "|---|---|---|---:|---:|---|",
    ]
    for row in cohorts:
        tops = ", ".join(f"{name} ({count})" for name, count in list(row["top5_feature_frequency"].items())[:5])
        lines.append(f"| {row['capture_id']} | {row['publisher_label']} | {row['frozen_threshold_outcome']} | {row['seed']} | {row['support_rows']} | {tops} |")
    lines.extend(["", "## Limits", "",
                  "TreeSHAP additivity verifies decomposition of each frozen model output. It does not establish causal effects, faithfulness to the underlying network event, label correctness, SOC utility, or operational alert quality. The joined subset has low capture-dependent coverage, publisher labels are not independently adjudicated, and source extractor provenance is unbound. Interpret small cohorts descriptively.", ""])
    (output_dir / "ctu-idseval6-posthoc-xai.md").write_text("\n".join(lines), encoding="utf-8")
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", type=Path, required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--mapped-csv", type=Path, required=True)
    parser.add_argument("--source-transform", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=1024)
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    result = explain(args.score, args.preflight, args.mapped_csv,
                     args.source_transform, args.protocol, args.out_dir, args.batch_size)
    print(json.dumps({"status": result["status"], "counts": result["counts"],
                      "max_additivity_error": result["method"]["max_observed_absolute_additivity_error"]},
                     sort_keys=True))


if __name__ == "__main__":
    main()
