#!/usr/bin/env python3
"""Measure paired TreeSHAP stability on real flows and packetized variants."""
from __future__ import annotations

import argparse
from collections import defaultdict
import importlib.metadata
import json
from pathlib import Path
import sys
import warnings

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from genis_cfm_join import E1_15_TARGET_FEATURES, read_ground_truth, sha256
from score_e6_genis_packetization_sample import _strict_row
from score_genis_e1_15_transfer import load_source_models
from explain_e6_genis_packetization_anchors import _explanation, _tree_explainer

warnings.filterwarnings(
    "ignore",
    message="LightGBM binary classifier with TreeExplainer shap values output has changed.*",
    category=UserWarning,
)


def _top_indices(values: np.ndarray, k: int = 5) -> list[int]:
    return [int(index) for index in np.argsort(-np.abs(values), kind="stable")[:k]]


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
        raise ValueError("paired TreeSHAP vectors must be finite and have equal 1D shape")
    ot, vt = set(_top_indices(o)), set(_top_indices(v))
    denominator = float(np.linalg.norm(o) * np.linalg.norm(v))
    cosine = float(np.dot(o, v) / denominator) if denominator else None
    original_rank = _average_ranks(-np.abs(o))
    variant_rank = _average_ranks(-np.abs(v))
    spearman = float(np.corrcoef(original_rank, variant_rank)[0, 1])
    original_l1 = float(np.abs(o).sum())
    return {
        "top5_jaccard": float(len(ot & vt) / len(ot | vt)) if ot | vt else 1.0,
        "top5_overlap_count": len(ot & vt),
        "spearman_abs_attribution_rank": spearman,
        "signed_contribution_cosine": cosine,
        "normalized_l1_change": float(np.abs(v - o).sum() / original_l1)
        if original_l1 else None,
        "mean_absolute_contribution_change": float(np.abs(v - o).mean()),
        "original_top5_features": [E1_15_TARGET_FEATURES[i] for i in _top_indices(o)],
        "variant_top5_features": [E1_15_TARGET_FEATURES[i] for i in _top_indices(v)],
    }


def explain_pairs(*, selection_manifest: Path, packet_receipt: Path,
                  score_receipt: Path, original_cfm_dir: Path,
                  variant_cfm_dir: Path, full_cfm_dir: Path,
                  ground_truth: Path, source_transform: Path,
                  output: Path) -> dict:
    sample = json.loads(selection_manifest.read_text(encoding="utf-8"))
    packet = json.loads(packet_receipt.read_text(encoding="utf-8"))
    score = json.loads(score_receipt.read_text(encoding="utf-8"))
    if sample.get("status") != "selected_before_model_scoring":
        raise ValueError("sample manifest was not frozen before model scoring")
    if packet.get("status") != "packet_pairs_prepared_before_model_scoring":
        raise ValueError("packet pairs were not frozen before scoring")
    if score.get("status") != "completed_exploratory_multiflow_packetization_sensitivity":
        raise ValueError("missing completed packetization score receipt")
    if score.get("sampling_manifest_sha256") != sha256(selection_manifest):
        raise ValueError("score receipt points to a different sample manifest")
    if packet.get("sample_manifest", {}).get("sha256") != sha256(selection_manifest):
        raise ValueError("packet receipt points to a different sample manifest")
    if score.get("packet_preparation_receipt_sha256") != sha256(packet_receipt):
        raise ValueError("score receipt points to a different packet receipt")
    if score.get("counts", {}).get("flows") != len(sample.get("cases", [])):
        raise ValueError("sample and score case counts differ")

    transform = json.loads(source_transform.read_text(encoding="utf-8"))
    if transform.get("feature_names") != list(E1_15_TARGET_FEATURES):
        raise ValueError("source transform feature order differs from E1")
    scales = np.asarray(transform["scale"], dtype=np.float32)
    if scales.shape != (len(E1_15_TARGET_FEATURES),) or not np.isfinite(scales).all() or (scales <= 0).any():
        raise ValueError("invalid frozen source-only transform")

    models = load_source_models()
    scored_models = {int(row["seed"]): row for row in score["source_models"]}
    if set(scored_models) != {int(row["seed"]) for row in models}:
        raise ValueError("source model inventory differs from score receipt")
    explainers = {}
    for source in models:
        seed = int(source["seed"])
        scored = scored_models[seed]
        for key in ("model_sha256", "source_receipt_sha256", "source_bundle_sha256",
                    "source_score_manifest_sha256", "threshold", "best_iteration"):
            if source[key] != scored.get(key):
                raise ValueError(f"seed {seed}: {key} differs from score receipt")
        explainers[seed] = _tree_explainer(source["model"])

    score_cases = {row["case_id"]: row for row in score["cases"]}
    packet_cases = {row["case_id"]: row for row in packet["cases"]}
    case_ids = {row["case_id"] for row in sample["cases"]}
    if set(score_cases) != case_ids or set(packet_cases) != case_ids:
        raise ValueError("case inventory differs across selection, packet and score receipts")

    paired = []
    for case in sample["cases"]:
        cid = case["case_id"]
        scored_case, packet_case = score_cases[cid], packet_cases[cid]
        if not scored_case.get("original_equals_full_capture_features"):
            raise ValueError(f"original anchor lacks exact full-capture parity: {cid}")
        for kind in ("original", "variant"):
            entry = packet_case[kind]
            path = Path(entry["path"])
            if not path.is_file() or sha256(path) != entry["sha256"]:
                raise ValueError(f"{kind} PCAP hash mismatch: {cid}")
        full_path = Path(full_cfm_dir) / Path(case["cfm_csv"]).name
        original_path = Path(original_cfm_dir) / f"{cid}.pcap_Flow.csv"
        variant_path = Path(variant_cfm_dir) / f"{cid}.pcap_Flow.csv"
        for path, digest in ((full_path, case["cfm_csv_sha256"]),
                             (Path(case["capture_file"]), case["capture_sha256"])):
            if not path.is_file() or sha256(path) != digest:
                raise ValueError(f"source input hash mismatch: {cid} {path}")
        windows = read_ground_truth(ground_truth, case["label"])
        full, full_join = _strict_row(
            full_path, windows, case["label"], case["tuple"],
            expected_start_seconds=float(case["flow_start_seconds"]),
            expected_duration_microseconds=float(case["flow_duration_microseconds"]),
            expected_flow_id=case["source_flow_id"],
        )
        original, original_join = _strict_row(
            original_path, windows, case["label"], case["tuple"], expected_features=full,
            expected_start_seconds=float(case["flow_start_seconds"]),
        )
        variant, variant_join = _strict_row(
            variant_path, windows, case["label"], case["tuple"],
            expected_start_seconds=float(case["flow_start_seconds"]),
            expected_duration_microseconds=float(case["flow_duration_microseconds"]),
        )
        if not np.array_equal(full, original):
            raise ValueError(f"original isolated vector differs from full-capture row: {cid}")
        if original_join["window_label"] != case["label"] or variant_join["window_label"] != case["label"]:
            raise ValueError(f"publisher-window labels differ across pair: {cid}")
        x_original, x_variant = (original / scales).reshape(1, -1), (variant / scales).reshape(1, -1)
        per_seed = []
        score_seed_rows = {int(row["seed"]): row for row in scored_case["per_seed"]}
        for source in models:
            seed, model = int(source["seed"]), source["model"]
            original_values, original_detail = _explanation(model, explainers[seed], x_original)
            variant_values, variant_detail = _explanation(model, explainers[seed], x_variant)
            srow = score_seed_rows[seed]
            original_probability = float(model.predict_proba(x_original)[0, 1])
            variant_probability = float(model.predict_proba(x_variant)[0, 1])
            if not np.isclose(original_probability, srow["p_attack_original"], rtol=0, atol=1e-12):
                raise ValueError(f"seed {seed}: original score differs from frozen receipt: {cid}")
            if not np.isclose(variant_probability, srow["p_attack_variant"], rtol=0, atol=1e-12):
                raise ValueError(f"seed {seed}: variant score differs from frozen receipt: {cid}")
            per_seed.append({
                "seed": seed,
                "publisher_window_label": case["label"],
                "generated_variant_used_as_explanation_anchor": True,
                "threshold": float(source["threshold"]),
                "p_attack_original": original_probability,
                "p_attack_variant": variant_probability,
                "decision_changed": bool(srow["decision_changed"]),
                "original_additivity_error": original_detail["additivity_error"],
                "variant_additivity_error": variant_detail["additivity_error"],
                "paired_tree_shap_stability": _paired_metrics(original_values, variant_values),
                "original_top5_signed_contributions": original_detail["top5_signed_contributions"],
                "variant_top5_signed_contributions": variant_detail["top5_signed_contributions"],
            })
        changed = scored_case["changed_features"]
        # This is a per-seed diagnostic: did any changed feature enter the variant's top five?
        for row in per_seed:
            top5 = set(row["paired_tree_shap_stability"]["variant_top5_features"])
            row["changed_feature_overlap_with_variant_top5"] = sorted(top5 & set(changed))
            paired.append({
                "case_id": cid,
                "detail_label": case["label"],
                "changed_features": sorted(changed),
                "changed_feature_count": len(changed),
                **row,
            })
        scored_case["paired_tree_shap"] = per_seed

    def aggregate(rows: list[dict]) -> dict:
        if not rows:
            return {
                "flows": 0,
                "paired_model_flow_explanations": 0,
                "mean_top5_jaccard": None,
                "mean_spearman_abs_rank": None,
                "mean_signed_contribution_cosine": None,
                "mean_normalized_l1_change": None,
                "decision_flips": 0,
            }
        metrics = [row["paired_tree_shap_stability"] for row in rows]
        cosines = [m["signed_contribution_cosine"] for m in metrics
                   if m["signed_contribution_cosine"] is not None]
        normalized = [m["normalized_l1_change"] for m in metrics
                      if m["normalized_l1_change"] is not None]
        return {
            "flows": len({row["case_id"] for row in rows}),
            "paired_model_flow_explanations": len(rows),
            "mean_top5_jaccard": float(np.mean([m["top5_jaccard"] for m in metrics])),
            "mean_spearman_abs_rank": float(np.mean([m["spearman_abs_attribution_rank"] for m in metrics])),
            "mean_signed_contribution_cosine": float(np.mean(cosines)) if cosines else None,
            "mean_normalized_l1_change": float(np.mean(normalized)) if normalized else None,
            "decision_flips": int(sum(row["decision_changed"] for row in rows)),
        }

    by_label = {}
    for label in sorted({row["detail_label"] for row in paired}):
        rows = [r for r in paired if r["detail_label"] == label]
        by_label[label] = aggregate(rows)
    all_metrics = [r["paired_tree_shap_stability"] for r in paired]
    unchanged_input_pairs = [r for r in paired if r["changed_feature_count"] == 0]
    changed_input_pairs = [r for r in paired if r["changed_feature_count"] > 0]
    receipt = {
        "schema_version": 1,
        "status": "completed_exploratory_packetization_paired_tree_shap_stability",
        "scope": (
            "Paired raw-margin TreeSHAP stability on 20 original real GeNIS TCP flows and their "
            "packetized, payload-preserving variants, under five frozen CICIDS source LightGBM models. "
            "Variants are perturbation anchors only; this does not use them as real alert cases. "
            "Exploratory and outside the E1/E6 acceptance denominators."
        ),
        "dataset": "GeNIS GECAD v1.0.0; four previously examined attack captures",
        "selection_manifest_sha256": sha256(selection_manifest),
        "packet_receipt_sha256": sha256(packet_receipt),
        "score_receipt_sha256": sha256(score_receipt),
        "source_transform_sha256": sha256(source_transform),
        "ground_truth_sha256": sha256(ground_truth),
        "feature_order": list(E1_15_TARGET_FEATURES),
        "source_models": [{key: row[key] for key in (
            "seed", "model_sha256", "source_receipt_sha256", "source_bundle_sha256",
            "source_score_manifest_sha256", "threshold", "best_iteration",
        )} for row in models],
        "code_sha256": {
            "paired_runner": sha256(Path(__file__)),
            "anchor_explanation_runner": sha256(Path("scripts/explain_e6_genis_packetization_anchors.py")),
            "packetization_scorer": sha256(Path("scripts/score_e6_genis_packetization_sample.py")),
            "strict_join_module": sha256(Path("Framework/genis_cfm_join.py")),
        },
        "versions": {
            "python": sys.version.split()[0],
            "shap": importlib.metadata.version("shap"),
            "lightgbm": importlib.metadata.version("lightgbm"),
        },
        "counts": {
            "real_flows": len(sample["cases"]),
            "model_seeds": len(models),
            "paired_explanations": len(paired),
            "pairs_with_decision_flip": int(sum(row["decision_changed"] for row in paired)),
        },
        "overall": {
            **aggregate(paired),
            "median_top5_jaccard": float(np.median([m["top5_jaccard"] for m in all_metrics])),
            "max_absolute_additivity_error": float(max(
                max(abs(r["original_additivity_error"]), abs(r["variant_additivity_error"]))
                for r in paired
            )),
        },
        "by_detail_label": by_label,
        "by_feature_vector_change": {
            "unchanged_15_feature_vector": aggregate(unchanged_input_pairs),
            "one_or_more_changed_15_feature_values": aggregate(changed_input_pairs),
        },
        "cases": [
            {
                "case_id": cid,
                "detail_label": case["label"],
                "original_packet_sha256": packet_cases[cid]["original"]["sha256"],
                "variant_packet_sha256": packet_cases[cid]["variant"]["sha256"],
                "source_capture_sha256": case["capture_sha256"],
                "full_capture_feature_csv_sha256": case["cfm_csv_sha256"],
                "isolated_original_feature_csv_sha256": sha256(Path(original_cfm_dir) / f"{cid}.pcap_Flow.csv"),
                "isolated_variant_feature_csv_sha256": sha256(Path(variant_cfm_dir) / f"{cid}.pcap_Flow.csv"),
                "original_full_capture_feature_parity": bool(score_cases[cid]["original_equals_full_capture_features"]),
                "changed_features": score_cases[cid]["changed_features"],
                "label_join": score_cases[cid]["strict_label_join"],
                "per_seed": score_cases[cid]["paired_tree_shap"],
            }
            for case in sample["cases"]
            for cid in [case["case_id"]]
        ],
        "limitations": [
            "This post-hoc analysis uses 20 flows from four captures already examined; it is not a new holdout or a confirmatory estimate.",
            "Publisher attack-window membership is a candidate label, not independent per-flow adjudication.",
            "CICFlowMeter 4.0 differs from the source-data extractor; some packetized vectors change by more than packet count alone.",
            "TreeSHAP additivity establishes decomposition of the model raw margin, not explanation faithfulness to packet semantics.",
            "Packetized variants are valid perturbation inputs only within the recorded offline transformation; this is not live IDS, analyst utility, causal attribution, or deployment evidence.",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return receipt


def main() -> None:
    root = Path(".local/runs/e6-genis-packetization-multiflow-20261217")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-manifest", type=Path, default=Path("docs/results/e6-genis-packetization-sample-20261217.json"))
    parser.add_argument("--packet-receipt", type=Path, default=root / "final-packets/packet-preparation.json")
    parser.add_argument("--score-receipt", type=Path, default=root / "score-receipt.json")
    parser.add_argument("--original-cfm-dir", type=Path, default=root / "final-packets/cfm-original")
    parser.add_argument("--variant-cfm-dir", type=Path, default=root / "final-packets/cfm-variant")
    parser.add_argument("--full-cfm-dir", type=Path, default=Path(".local/runs/genis-multicapture-20261217/cfm-output"))
    parser.add_argument("--ground-truth", type=Path, default=Path(".local/data/genis-preflight-20261217/info/0-info/genis-ground-truth.csv"))
    parser.add_argument("--source-transform", type=Path, default=Path(".local/runs/cic-seed42/cic-transform.json"))
    parser.add_argument("--output", type=Path, default=root / "paired-tree-shap-stability.json")
    args = parser.parse_args()
    result = explain_pairs(**vars(args))
    print(json.dumps({"output": str(args.output), "counts": result["counts"], "overall": result["overall"], "by_detail_label": result["by_detail_label"]}, indent=2))


if __name__ == "__main__":
    main()
