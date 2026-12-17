#!/usr/bin/env python3
"""Explain only the real GeNIS flow anchors from a frozen packetization sample."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import importlib.metadata
import json
from pathlib import Path
import sys
import warnings

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

from genis_cfm_join import E1_15_TARGET_FEATURES, read_ground_truth, sha256
from score_e6_genis_packetization_sample import _strict_row
from score_genis_e1_15_transfer import load_source_models

warnings.filterwarnings(
    "ignore",
    message="LightGBM binary classifier with TreeExplainer shap values output has changed.*",
    category=UserWarning,
)


def _explanation(model, explainer, values: np.ndarray) -> tuple[np.ndarray, dict]:
    raw = np.asarray(explainer.shap_values(values))
    if raw.ndim == 3:
        contributions = np.asarray(raw[0, :, 1], dtype=float)
    elif raw.ndim == 2:
        contributions = np.asarray(raw[0], dtype=float)
    else:
        raise ValueError(f"Unexpected TreeSHAP shape: {raw.shape}")
    if contributions.shape != (len(E1_15_TARGET_FEATURES),) or not np.isfinite(contributions).all():
        raise ValueError("TreeSHAP returned invalid contributions")
    baseline = np.asarray(explainer.expected_value, dtype=float).reshape(-1)
    base_value = float(baseline[-1] if len(baseline) > 1 else baseline[0])
    raw_margin = float(model.predict(values, raw_score=True)[0])
    error = base_value + float(contributions.sum()) - raw_margin
    if not np.isclose(error, 0.0, rtol=0, atol=1e-8):
        raise ValueError(f"TreeSHAP additivity error: {error}")
    ranking = np.argsort(-np.abs(contributions), kind="stable")
    top5 = [int(index) for index in ranking[:5]]
    return contributions, {
        "base_value": base_value,
        "raw_margin": raw_margin,
        "additivity_error": float(error),
        "top5_signed_contributions": {
            E1_15_TARGET_FEATURES[index]: float(contributions[index]) for index in top5
        },
    }


def _tree_explainer(model):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        import shap
    return shap.TreeExplainer(model)


def explain_sample(*, selection_manifest: Path, packet_receipt: Path,
                   score_receipt: Path, original_cfm_dir: Path,
                   full_cfm_dir: Path, ground_truth: Path, source_transform: Path,
                   output: Path) -> dict:
    sample = json.loads(selection_manifest.read_text(encoding="utf-8"))
    packet = json.loads(packet_receipt.read_text(encoding="utf-8"))
    score = json.loads(score_receipt.read_text(encoding="utf-8"))
    if sample.get("status") != "selected_before_model_scoring":
        raise ValueError("sample manifest was not frozen before scoring")
    if packet.get("status") != "packet_pairs_prepared_before_model_scoring":
        raise ValueError("packet pairs were not prepared before model scoring")
    if score.get("status") != "completed_exploratory_multiflow_packetization_sensitivity":
        raise ValueError("missing completed frozen-model packetization score receipt")
    if score.get("sampling_manifest_sha256") != sha256(selection_manifest):
        raise ValueError("score receipt references a different selection manifest")
    if packet.get("sample_manifest", {}).get("sha256") != sha256(selection_manifest):
        raise ValueError("packet receipt references a different selection manifest")
    if score.get("packet_preparation_receipt_sha256") != sha256(packet_receipt):
        raise ValueError("score receipt references a different packet preparation receipt")
    if score.get("counts", {}).get("flows") != len(sample.get("cases", [])):
        raise ValueError("score receipt case count differs from selection manifest")

    transform = json.loads(source_transform.read_text(encoding="utf-8"))
    if transform.get("feature_names") != list(E1_15_TARGET_FEATURES):
        raise ValueError("source transform feature order differs from E1")
    scales = np.asarray(transform["scale"], dtype=np.float32)
    if (scales.shape != (len(E1_15_TARGET_FEATURES),) or not np.isfinite(scales).all()
            or (scales <= 0).any()):
        raise ValueError("invalid source-only max-absolute scales")

    models = load_source_models()
    scored_models = {int(row["seed"]): row for row in score["source_models"]}
    if set(scored_models) != {int(row["seed"]) for row in models}:
        raise ValueError("score receipt seed inventory differs from frozen source models")
    explainers = {}
    for source in models:
        seed = int(source["seed"])
        recorded = scored_models[seed]
        for key in ("model_sha256", "source_receipt_sha256", "source_bundle_sha256",
                    "source_score_manifest_sha256", "threshold", "best_iteration"):
            if source[key] != recorded.get(key):
                raise ValueError(f"seed {seed}: {key} differs from packetization score receipt")
        explainers[seed] = _tree_explainer(source["model"])

    score_cases = {row["case_id"]: row for row in score["cases"]}
    if set(score_cases) != {case["case_id"] for case in sample["cases"]}:
        raise ValueError("score receipt case inventory differs from selection manifest")
    models_by_seed = {int(source["seed"]): source for source in models}
    per_case = []
    by_label_features: dict[str, Counter] = defaultdict(Counter)
    changed_feature_overlap: dict[str, list[int]] = defaultdict(list)
    additivity = []
    for case in sample["cases"]:
        scored_case = score_cases[case["case_id"]]
        if not scored_case.get("original_equals_full_capture_features"):
            raise ValueError(f"original anchor lacks full-capture parity: {case['case_id']}")
        full_path = Path(full_cfm_dir) / Path(case["cfm_csv"]).name
        original_path = Path(original_cfm_dir) / f"{case['case_id']}.pcap_Flow.csv"
        for path, digest in ((full_path, case["cfm_csv_sha256"]),
                             (Path(case["capture_file"]), case["capture_sha256"])):
            if not path.is_file() or sha256(path) != digest:
                raise ValueError(f"source input hash mismatch for {case['case_id']}: {path}")
        windows = read_ground_truth(ground_truth, case["label"])
        full, _ = _strict_row(
            full_path, windows, case["label"], case["tuple"],
            expected_start_seconds=float(case["flow_start_seconds"]),
            expected_duration_microseconds=float(case["flow_duration_microseconds"]),
            expected_flow_id=case["source_flow_id"],
        )
        feature_row, original_join = _strict_row(
            original_path, windows, case["label"], case["tuple"], expected_features=full,
            expected_start_seconds=float(case["flow_start_seconds"]),
        )
        if original_join["window_label"] != case["label"]:
            raise ValueError(f"original anchor label differs from frozen case: {case['case_id']}")
        x = (feature_row / scales).reshape(1, -1)
        seed_explanations = []
        seed_predictions = {int(row["seed"]): row for row in scored_case["per_seed"]}
        for seed, source in models_by_seed.items():
            contributions, details = _explanation(source["model"], explainers[seed], x)
            original_score = float(source["model"].predict_proba(x)[0, 1])
            scored = seed_predictions[seed]
            if not np.isclose(original_score, float(scored["p_attack_original"]), rtol=0, atol=1e-12):
                raise ValueError(f"seed {seed}: anchor score differs from frozen packetization receipt")
            top_indices = np.argsort(-np.abs(contributions), kind="stable")[:5]
            top_features = {E1_15_TARGET_FEATURES[int(index)] for index in top_indices}
            changed = scored_case["changed_features"]
            overlap = sorted(top_features & set(changed))
            for index in top_indices:
                by_label_features[case["label"]][E1_15_TARGET_FEATURES[int(index)]] += 1
            changed_feature_overlap[case["label"]].append(len(overlap))
            additivity.append(abs(details["additivity_error"]))
            seed_explanations.append({
                "seed": seed,
                "p_attack_original": original_score,
                "source_threshold": float(source["threshold"]),
                "original_decision": scored["original_decision"],
                "changed_features_present_in_original_top5": overlap,
                **details,
            })
        per_case.append({
            "case_id": case["case_id"],
            "detail_label": case["label"],
            "original_flow_id_sha256": scored_case["tuple_sha256"],
            "anchor_source": "real original capture flow; exact full-capture 15-feature parity",
            "isolated_original_cfm_csv_sha256": sha256(original_path),
            "variant_used_as_explanation_anchor": False,
            "variant_explanations_computed": False,
            "features_changed_by_packetization_extractor": sorted(scored_case["changed_features"]),
            "per_seed_original_anchor_tree_shap": seed_explanations,
        })

    summary = {}
    for label, counts in sorted(by_label_features.items()):
        summary[label] = {
            "real_original_flows": sum(row["detail_label"] == label for row in per_case),
            "per_seed_explanations": sum(len(row["per_seed_original_anchor_tree_shap"])
                                          for row in per_case if row["detail_label"] == label),
            "top5_feature_frequency_across_anchor_seed_pairs": dict(counts.most_common()),
            "changed_packetization_feature_overlap_with_top5": {
                "anchor_seed_pairs": len(changed_feature_overlap[label]),
                "pairs_with_overlap": int(sum(value > 0 for value in changed_feature_overlap[label])),
                "mean_changed_features_in_top5": float(np.mean(changed_feature_overlap[label])),
            },
        }
    receipt = {
        "schema_version": 1,
        "status": "completed_exploratory_real_anchor_tree_shap_packetization_diagnostic",
        "scope": (
            "TreeSHAP is computed only for the 20 original, real GeNIS capture flows, each with "
            "exact full-capture feature parity. Packetized variants are never explanation anchors; "
            "their previously computed score/decision sensitivity is only used to identify changed "
            "feature names. Exploratory transfer diagnostic, outside E1/E6 acceptance denominators."
        ),
        "dataset": "GeNIS GECAD v1.0.0, four previously examined attack captures",
        "selection_manifest_sha256": sha256(selection_manifest),
        "packet_preparation_receipt_sha256": sha256(packet_receipt),
        "packetization_score_receipt_sha256": sha256(score_receipt),
        "source_transform_sha256": sha256(source_transform),
        "ground_truth_sha256": sha256(ground_truth),
        "code_sha256": {
            "explanation_runner": sha256(Path(__file__)),
            "packetization_score_runner": sha256(Path("scripts/score_e6_genis_packetization_sample.py")),
            "strict_join_module": sha256(Path("Framework/genis_cfm_join.py")),
        },
        "versions": {
            "python": sys.version.split()[0],
            "shap": importlib.metadata.version("shap"),
            "lightgbm": importlib.metadata.version("lightgbm"),
        },
        "source_models": [{key: row[key] for key in (
            "seed", "model_sha256", "source_receipt_sha256", "source_bundle_sha256",
            "source_score_manifest_sha256", "threshold", "best_iteration",
        )} for row in models],
        "counts": {"real_original_flows": len(per_case),
                   "model_seeds": len(models),
                   "real_anchor_explanations": sum(len(row["per_seed_original_anchor_tree_shap"])
                                                    for row in per_case)},
        "max_absolute_tree_shap_additivity_error": float(max(additivity)),
        "by_detail_label": summary,
        "cases": per_case,
        "limitations": [
            "The four captures were previously examined for transfer; this is exploratory, not a new holdout.",
            "Publisher-window membership remains a candidate per-flow label, not independent adjudication.",
            "CICFlowMeter 4.0 differs from the CICIDS source extractor, and packetization changed some derived vectors.",
            "TreeSHAP is evaluated only on real original anchors; no XAI explanation or attribution is computed for generated variants.",
            "Top-feature overlap is descriptive and does not establish causal or operational faithfulness.",
        ],
    }
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return receipt


def main() -> None:
    root = Path(".local/runs/e6-genis-packetization-multiflow-20261217")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-manifest", type=Path,
                        default=Path("docs/results/e6-genis-packetization-sample-20261217.json"))
    parser.add_argument("--packet-receipt", type=Path,
                        default=root / "final-packets-v3/packet-preparation.json")
    parser.add_argument("--score-receipt", type=Path, default=root / "score-receipt.json")
    parser.add_argument("--original-cfm-dir", type=Path, default=root / "final-packets/cfm-original",
                        help="CICFlowMeter output for original PCAPs; exact feature parity is rechecked")
    parser.add_argument("--full-cfm-dir", type=Path,
                        default=Path(".local/runs/genis-multicapture-20261217/cfm-output"))
    parser.add_argument("--ground-truth", type=Path,
                        default=Path(".local/data/genis-preflight-20261217/info/0-info/genis-ground-truth.csv"))
    parser.add_argument("--source-transform", type=Path, default=Path(".local/runs/cic-seed42/cic-transform.json"))
    parser.add_argument("--output", type=Path,
                        default=root / "real-anchor-tree-shap-receipt.json")
    args = parser.parse_args()
    result = explain_sample(
        selection_manifest=args.selection_manifest, packet_receipt=args.packet_receipt,
        score_receipt=args.score_receipt, original_cfm_dir=args.original_cfm_dir,
        full_cfm_dir=args.full_cfm_dir, ground_truth=args.ground_truth,
        source_transform=args.source_transform,
        output=args.output,
    )
    print(json.dumps({
        "output": str(args.output),
        "counts": result["counts"],
        "max_absolute_tree_shap_additivity_error": result["max_absolute_tree_shap_additivity_error"],
    }, indent=2))


if __name__ == "__main__":
    main()
