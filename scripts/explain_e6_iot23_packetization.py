#!/usr/bin/env python3
"""Audit paired TreeSHAP stability on IoT-23 packetization variants."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
from pathlib import Path
import sys
import warnings

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))
sys.path.insert(0, str(ROOT / "scripts"))

from genis_cfm_join import E1_15_TARGET_FEATURES, sha256  # noqa: E402
from score_genis_e1_15_transfer import load_source_models  # noqa: E402


def _values(explainer, values: np.ndarray) -> tuple[np.ndarray, float]:
    raw = np.asarray(explainer.shap_values(values))
    if raw.ndim == 3:
        contribution = np.asarray(raw[0, :, 1], dtype=float)
    elif raw.ndim == 2:
        contribution = np.asarray(raw[0], dtype=float)
    else:
        raise ValueError(f"unexpected TreeSHAP output shape: {raw.shape}")
    if contribution.shape != (len(E1_15_TARGET_FEATURES),) or not np.isfinite(contribution).all():
        raise ValueError("TreeSHAP returned invalid contribution values")
    base = np.asarray(explainer.expected_value, dtype=float).reshape(-1)
    return contribution, float(base[-1] if len(base) > 1 else base[0])


def _top_indices(values: np.ndarray, k: int = 5) -> list[int]:
    return [int(i) for i in np.argsort(-np.abs(values), kind="stable")[:k]]


def _average_ranks(values: np.ndarray) -> np.ndarray:
    order = np.argsort(values, kind="stable")
    ranks = np.empty(len(values), dtype=float)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and values[order[end]] == values[order[start]]:
            end += 1
        ranks[order[start:end]] = (start + 1 + end) / 2.0
        start = end
    return ranks


def _paired_metrics(original: np.ndarray, variant: np.ndarray) -> dict:
    o, v = np.asarray(original, dtype=float), np.asarray(variant, dtype=float)
    if o.shape != v.shape or o.ndim != 1 or not np.isfinite(o).all() or not np.isfinite(v).all():
        raise ValueError("paired attribution vectors must be finite 1D arrays of equal shape")
    oi, vi = _top_indices(o), _top_indices(v)
    os, vs = set(oi), set(vi)
    denom = float(np.linalg.norm(o) * np.linalg.norm(v))
    cosine = float(np.dot(o, v) / denom) if denom else None
    rank = float(np.corrcoef(_average_ranks(-np.abs(o)), _average_ranks(-np.abs(v)))[0, 1])
    l1 = float(np.abs(o).sum())
    return {
        "top5_jaccard": float(len(os & vs) / len(os | vs)) if os | vs else 1.0,
        "top5_overlap_count": len(os & vs),
        "spearman_abs_attribution_rank": rank,
        "signed_contribution_cosine": cosine,
        "normalized_l1_change": float(np.abs(v - o).sum() / l1) if l1 else None,
        "mean_absolute_contribution_change": float(np.abs(v - o).mean()),
        "original_top5_features": [E1_15_TARGET_FEATURES[i] for i in oi],
        "variant_top5_features": [E1_15_TARGET_FEATURES[i] for i in vi],
    }


def _aggregate(rows: list[dict]) -> dict:
    if not rows:
        return {"flows": 0, "paired_model_flow_explanations": 0,
                "mean_top5_jaccard": None, "mean_spearman_abs_rank": None,
                "mean_signed_contribution_cosine": None,
                "mean_normalized_l1_change": None, "decision_flips": 0}
    metrics = [r["paired_tree_shap_stability"] for r in rows]
    cosines = [m["signed_contribution_cosine"] for m in metrics
               if m["signed_contribution_cosine"] is not None]
    normalized = [m["normalized_l1_change"] for m in metrics
                  if m["normalized_l1_change"] is not None]
    return {
        "flows": len({r["case_id"] for r in rows}),
        "paired_model_flow_explanations": len(rows),
        "mean_top5_jaccard": float(np.mean([m["top5_jaccard"] for m in metrics])),
        "median_top5_jaccard": float(np.median([m["top5_jaccard"] for m in metrics])),
        "mean_spearman_abs_rank": float(np.mean([m["spearman_abs_attribution_rank"] for m in metrics])),
        "mean_signed_contribution_cosine": float(np.mean(cosines)) if cosines else None,
        "mean_normalized_l1_change": float(np.mean(normalized)) if normalized else None,
        "decision_flips": int(sum(r["decision_changed"] for r in rows)),
        "max_absolute_additivity_error": float(max(
            max(abs(r["original_additivity_error"]), abs(r["variant_additivity_error"]))
            for r in rows
        )),
    }


def _seed_means(rows: list[dict]) -> list[dict]:
    result = []
    for seed in sorted({int(r["seed"]) for r in rows}):
        seed_rows = [r for r in rows if int(r["seed"]) == seed]
        metrics = [r["paired_tree_shap_stability"] for r in seed_rows]
        result.append({
            "seed": seed,
            "flows": len(seed_rows),
            "mean_top5_jaccard": float(np.mean([m["top5_jaccard"] for m in metrics])),
            "mean_spearman_abs_rank": float(np.mean([m["spearman_abs_attribution_rank"] for m in metrics])),
            "mean_signed_contribution_cosine": float(np.mean([
                m["signed_contribution_cosine"] for m in metrics
                if m["signed_contribution_cosine"] is not None
            ])),
            "mean_normalized_l1_change": float(np.mean([
                m["normalized_l1_change"] for m in metrics
                if m["normalized_l1_change"] is not None
            ])),
        })
    return result


def _mean_sd_across_seeds(seed_rows: list[dict]) -> dict:
    keys = (
        "mean_top5_jaccard", "mean_spearman_abs_rank",
        "mean_signed_contribution_cosine", "mean_normalized_l1_change",
    )
    return {
        key: {"mean": float(np.mean([r[key] for r in seed_rows])),
              "sd": float(np.std([r[key] for r in seed_rows], ddof=1))}
        for key in keys
    }


def _decision_diagnostics(rows: list[dict]) -> dict:
    groups = {}
    for changed, name in ((False, "decision_unchanged"), (True, "decision_changed")):
        selected = [r for r in rows if r["decision_changed"] is changed]
        margins = [r["minimum_probability_distance_to_threshold"] for r in selected]
        groups[name] = {
            **_aggregate(selected),
            "median_minimum_probability_distance_to_threshold": (
                float(np.median(margins)) if margins else None
            ),
            "maximum_minimum_probability_distance_to_threshold": (
                float(np.max(margins)) if margins else None
            ),
        }
    transitions = {}
    for label in ("Normal", "Attack"):
        selected = [r for r in rows if r["binary_label"] == label]
        transitions[label] = {
            "Normal_to_Normal": sum(not r["original_alert"] and not r["variant_alert"] for r in selected),
            "Normal_to_Alert": sum(not r["original_alert"] and r["variant_alert"] for r in selected),
            "Alert_to_Normal": sum(r["original_alert"] and not r["variant_alert"] for r in selected),
            "Alert_to_Alert": sum(r["original_alert"] and r["variant_alert"] for r in selected),
        }
    return {"by_decision_change": groups, "decision_transitions_by_label": transitions}


def explain_receipt(*, score_receipt: Path, source_transform: Path) -> dict:
    score_receipt, source_transform = Path(score_receipt), Path(source_transform)
    score = json.loads(score_receipt.read_text(encoding="utf-8"))
    if score.get("status") != "scored_label_matched_packetization_sensitivity":
        raise ValueError("score receipt is not a completed frozen-model packetization score")
    if score.get("paired_support") != {"Attack": 19, "Normal": 19}:
        raise ValueError("unexpected frozen paired support")
    recorded_transform = score.get("inputs", {}).get("source_transform", {})
    if recorded_transform.get("sha256") != sha256(source_transform):
        raise ValueError("source transform hash differs from the frozen scoring receipt")
    transform = json.loads(source_transform.read_text(encoding="utf-8"))
    if transform.get("feature_names") != list(E1_15_TARGET_FEATURES):
        raise ValueError("source transform feature order differs from CICIDS E1")
    scales = np.asarray(transform.get("scale"), dtype=np.float32)
    if scales.shape != (len(E1_15_TARGET_FEATURES),) or not np.isfinite(scales).all() or (scales <= 0).any():
        raise ValueError("invalid CICIDS E1 source transform")

    scored_models = {int(r["seed"]): r for r in score.get("per_seed", [])}
    models = load_source_models()
    model_by_seed = {int(r["seed"]): r for r in models}
    if set(scored_models) != set(model_by_seed):
        raise ValueError("frozen model seed inventory differs from score receipt")
    for seed, source in model_by_seed.items():
        for case in score.get("per_case", []):
            rows = [r for r in case["per_seed"] if int(r["seed"]) == seed]
            if not rows or rows[0].get("source_model_sha256") != source["model_sha256"]:
                raise ValueError(f"seed {seed}: frozen model hash differs from score receipt")
            if rows[0].get("source_e1_receipt_sha256") != source["source_receipt_sha256"]:
                raise ValueError(f"seed {seed}: E1 source receipt differs from score receipt")
            if rows[0].get("source_bundle_sha256") != source["source_bundle_sha256"]:
                raise ValueError(f"seed {seed}: source bundle differs from score receipt")
            if not np.isclose(rows[0]["threshold_locked_from_cicids_validation"],
                              source["threshold"], rtol=0, atol=0):
                raise ValueError(f"seed {seed}: threshold differs from frozen CICIDS E1")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        import shap
    warnings.filterwarnings(
        "ignore", message="LightGBM binary classifier with TreeExplainer shap values output has changed.*",
        category=UserWarning,
    )
    explainers = {seed: shap.TreeExplainer(row["model"]) for seed, row in model_by_seed.items()}

    paired = []
    per_case = []
    for case in score.get("per_case", []):
        original = np.asarray([case["original_interval"]["features"][name]
                               for name in E1_15_TARGET_FEATURES], dtype=np.float32)
        variant = np.asarray([case["variant_interval"]["features"][name]
                              for name in E1_15_TARGET_FEATURES], dtype=np.float32)
        xo, xv = (original / scales).reshape(1, -1), (variant / scales).reshape(1, -1)
        seed_rows = {int(r["seed"]): r for r in case["per_seed"]}
        case_rows = []
        for seed, source in sorted(model_by_seed.items()):
            model = source["model"]
            vo, bo = _values(explainers[seed], xo)
            vv, bv = _values(explainers[seed], xv)
            mo = float(model.predict(xo, raw_score=True)[0])
            mv = float(model.predict(xv, raw_score=True)[0])
            err_o = bo + float(vo.sum()) - mo
            err_v = bv + float(vv.sum()) - mv
            if not np.isclose(err_o, 0, rtol=0, atol=1e-8) or not np.isclose(err_v, 0, rtol=0, atol=1e-8):
                raise ValueError(f"seed {seed}: TreeSHAP additivity failed for {case['case_id']}")
            pred_o = float(model.predict_proba(xo)[0, 1])
            pred_v = float(model.predict_proba(xv)[0, 1])
            existing = seed_rows.get(seed)
            if existing is None or not np.isclose(pred_o, existing["original_probability"], rtol=0, atol=1e-12):
                raise ValueError(f"seed {seed}: original probability differs from frozen score receipt")
            if not np.isclose(pred_v, existing["variant_probability"], rtol=0, atol=1e-12):
                raise ValueError(f"seed {seed}: variant probability differs from frozen score receipt")
            result = {
                "case_id": case["case_id"],
                "binary_label": case["binary_label"],
                "publisher_label": case["publisher_label"],
                "seed": seed,
                "threshold_locked_from_cicids_validation": float(source["threshold"]),
                "original_probability": pred_o,
                "variant_probability": pred_v,
                "minimum_probability_distance_to_threshold": float(min(
                    abs(pred_o - float(source["threshold"])),
                    abs(pred_v - float(source["threshold"])),
                )),
                "original_alert": bool(existing["original_alert"]),
                "variant_alert": bool(existing["variant_alert"]),
                "decision_changed": existing["decision_changed"],
                "original_additivity_error": float(err_o),
                "variant_additivity_error": float(err_v),
                "changed_features": sorted(case["changed_features"]),
                "paired_tree_shap_stability": _paired_metrics(vo, vv),
            }
            paired.append(result)
            case_rows.append(result)
        per_case.append({"case_id": case["case_id"], "per_seed": case_rows})

    if len(paired) != 190:
        raise ValueError(f"expected 190 paired explanations, got {len(paired)}")
    by_label = {
        label: _aggregate([r for r in paired if r["binary_label"] == label])
        for label in ("Normal", "Attack")
    }
    seed_means = _seed_means(paired)
    by_label_seed_means = {
        label: _seed_means([r for r in paired if r["binary_label"] == label])
        for label in ("Normal", "Attack")
    }
    return {
        "schema_version": 1,
        "status": "completed_exploratory_packetization_paired_tree_shap_stability",
        "scope": "Post-score paired raw-margin TreeSHAP sensitivity for the same frozen IoT-23 Capture 3 sample and CICIDS E1 models; not primary E6 faithfulness or independent holdout evidence.",
        "inputs": {
            "score_receipt": {"sha256": sha256(score_receipt)},
            "source_transform": {"sha256": sha256(source_transform)},
        },
        "code_sha256": {"paired_tree_shap_runner": sha256(Path(__file__))},
        "feature_order": list(E1_15_TARGET_FEATURES),
        "source_models": [{key: row[key] for key in (
            "seed", "model_sha256", "source_receipt_sha256", "source_bundle_sha256",
            "source_score_manifest_sha256", "threshold",
        )} for row in models],
        "versions": {"python": sys.version.split()[0], "shap": importlib.metadata.version("shap"),
                     "lightgbm": importlib.metadata.version("lightgbm")},
        "counts": {"flows": 38, "model_seeds": 5, "paired_explanations": len(paired),
                   "flows_with_decision_change": len({r["case_id"] for r in paired if r["decision_changed"]})},
        "overall": _aggregate(paired),
        **_decision_diagnostics(paired),
        "mean_sd_across_five_model_seeds": _mean_sd_across_seeds(seed_means),
        "per_seed_means": seed_means,
        "by_binary_label": by_label,
        "by_binary_label_mean_sd_across_five_model_seeds": {
            label: _mean_sd_across_seeds(rows)
            for label, rows in by_label_seed_means.items()
        },
        "by_binary_label_per_seed_means": by_label_seed_means,
        "per_case": per_case,
        "limitations": [
            "This is the same post-hoc hash-selected exploratory sample; it is not a new or confirmatory holdout.",
            "Publisher Zeek labels are interval-aligned and have not received independent adjudication.",
            "TreeSHAP decomposes model raw margin; this stability comparison does not prove semantic faithfulness, causality, or analyst utility.",
            "Packetized variants and explanations remain outside the original E1/E6 acceptance denominators.",
        ],
    }


def main() -> None:
    root = Path(".local/runs/e6-iot23-capture3-preflight-20261219")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score-receipt", type=Path, default=root / "score-receipt.json")
    parser.add_argument("--source-transform", type=Path, default=Path(".local/runs/cic-seed42/cic-transform.json"))
    parser.add_argument("--output", type=Path, default=root / "tree-shap-stability.json")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite receipt: {args.output}")
    result = explain_receipt(score_receipt=args.score_receipt, source_transform=args.source_transform)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "counts": result["counts"],
                      "overall": result["overall"],
                      **_decision_diagnostics([r for case in result["per_case"] for r in case["per_seed"]]),
                      "mean_sd_across_five_model_seeds": result["mean_sd_across_five_model_seeds"],
                      "by_binary_label_mean_sd_across_five_model_seeds": result["by_binary_label_mean_sd_across_five_model_seeds"]}, indent=2))


if __name__ == "__main__":
    main()
