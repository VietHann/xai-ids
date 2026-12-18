#!/usr/bin/env python3
"""Score frozen real IoT-23 flows and label-matched packetization variants."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys

import numpy as np
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))
sys.path.insert(0, str(ROOT / "scripts"))

from genis_cfm_join import E1_15_TARGET_FEATURES, sha256  # noqa: E402
from prepare_e6_iot23_packetization_sample import _read_one_cfm_row  # noqa: E402
from score_genis_e1_15_transfer import load_source_models  # noqa: E402


def score_sample(*, sample_manifest: Path, packetization_receipt: Path,
                 original_cfm_dir: Path, variant_cfm_dir: Path,
                 source_transform: Path) -> dict:
    sample_manifest = Path(sample_manifest)
    packetization_receipt = Path(packetization_receipt)
    original_cfm_dir, variant_cfm_dir = Path(original_cfm_dir), Path(variant_cfm_dir)
    source_transform = Path(source_transform)
    sample = json.loads(sample_manifest.read_text(encoding="utf-8"))
    packet = json.loads(packetization_receipt.read_text(encoding="utf-8"))
    if sample.get("status") != "selected_before_model_scoring":
        raise ValueError("sample is not frozen before model scoring")
    if sample.get("no_model_scores_accessed") is not True:
        raise ValueError("sample receipt does not attest to score-blind selection")
    if packet.get("sample_manifest", {}).get("sha256") != sha256(sample_manifest):
        raise ValueError("packetization receipt binds a different sample manifest")
    packet_by_id = {row["case_id"]: row for row in packet.get("variants", [])}
    packet_failures = {row["case_id"]: row for row in packet.get("failures", [])}
    if set(packet_by_id) & set(packet_failures):
        raise ValueError("packetization receipt marks a case both successful and failed")

    transform = json.loads(source_transform.read_text(encoding="utf-8"))
    if transform.get("feature_names") != list(E1_15_TARGET_FEATURES):
        raise ValueError("source transform feature order differs from CICIDS E1")
    prepared_bundle_path = Path(".local/runs/cic-seed42/bundle.json")
    prepared_bundle = json.loads(prepared_bundle_path.read_text(encoding="utf-8"))
    if prepared_bundle.get("files", {}).get("cic-transform.json") != sha256(source_transform):
        raise ValueError("source transform is not bound by the CICIDS bundle")
    scales = np.asarray(transform["scale"], dtype=np.float32)
    if (scales.shape != (len(E1_15_TARGET_FEATURES),) or not np.isfinite(scales).all()
            or np.any(scales <= 0)):
        raise ValueError("invalid source-only CICIDS scale vector")

    source_models = load_source_models()
    model_by_seed = {int(row["seed"]): row for row in source_models}
    per_case = []
    excluded_after_freeze = []
    for case in sample["cases"]:
        case_id = case["case_id"]
        packet_case = packet_by_id.get(case_id)
        if packet_case is None:
            excluded_after_freeze.append({
                "case_id": case_id,
                "binary_label": case["binary_label"],
                "reason": packet_failures.get(case_id, {}).get(
                    "reason", "missing packetization receipt"
                ),
            })
            continue
        if sha256(Path(packet_case["variant_pcap"])) != packet_case["variant_pcap_sha256"]:
            raise ValueError(f"variant PCAP hash mismatch: {case_id}")
        original_path = Path(case["original_cfm_csv"])
        variant_path = variant_cfm_dir / f"{case_id}.pcap_Flow.csv"
        if original_path.parent.resolve() != original_cfm_dir.resolve():
            raise ValueError(f"frozen original CICFlowMeter path escaped its run directory: {case_id}")
        if not original_path.is_file() or not variant_path.is_file():
            excluded_after_freeze.append({
                "case_id": case_id, "binary_label": case["binary_label"],
                "reason": "missing original or variant CICFlowMeter CSV",
            })
            continue
        if sha256(original_path) != case["original_cfm_csv_sha256"]:
            raise ValueError(f"frozen original CICFlowMeter CSV hash changed: {case_id}")
        try:
            original_row, original_join = _read_one_cfm_row(original_path, case)
            variant_row, variant_join = _read_one_cfm_row(variant_path, case)
        except (ValueError, KeyError) as exc:
            excluded_after_freeze.append({
                "case_id": case_id, "binary_label": case["binary_label"],
                "reason": f"strict CICFlowMeter tuple/time join failed: {exc}",
            })
            continue
        original = np.asarray(
            [original_join["features"][name] for name in E1_15_TARGET_FEATURES],
            dtype=np.float32,
        )
        frozen = np.asarray(
            [case["original_cfm_features"][name] for name in E1_15_TARGET_FEATURES],
            dtype=np.float32,
        )
        if not np.array_equal(original, frozen):
            raise ValueError(f"frozen original features changed: {case_id}")
        variant = np.asarray(
            [variant_join["features"][name] for name in E1_15_TARGET_FEATURES],
            dtype=np.float32,
        )
        x_original = (original / scales).reshape(1, -1)
        x_variant = (variant / scales).reshape(1, -1)
        seed_results = []
        for seed, source in sorted(model_by_seed.items()):
            model = source["model"]
            source_score = float(model.predict_proba(x_original)[0, 1])
            variant_score = float(model.predict_proba(x_variant)[0, 1])
            threshold = float(source["threshold"])
            source_alert = source_score >= threshold
            variant_alert = variant_score >= threshold
            seed_results.append({
                "seed": seed,
                "source_model_sha256": source["model_sha256"],
                "source_e1_receipt_sha256": source["source_receipt_sha256"],
                "source_bundle_sha256": source["source_bundle_sha256"],
                "threshold_locked_from_cicids_validation": threshold,
                "original_probability": source_score,
                "variant_probability": variant_score,
                "probability_delta": variant_score - source_score,
                "original_alert": bool(source_alert),
                "variant_alert": bool(variant_alert),
                "decision_changed": bool(source_alert != variant_alert),
            })
        per_case.append({
            "case_id": case_id,
            "binary_label": case["binary_label"],
            "publisher_label": case["publisher_label"],
            "detailed_label": case["detailed_label"],
            "selection_key_sha256": case["selection_key_sha256"],
            "original_cfm_csv_sha256": sha256(original_path),
            "variant_cfm_csv_sha256": sha256(variant_path),
            "original_interval": original_join,
            "variant_interval": variant_join,
            "changed_features": {
                name: float(variant[i] - original[i])
                for i, name in enumerate(E1_15_TARGET_FEATURES)
                if float(variant[i]) != float(original[i])
            },
            "per_seed": seed_results,
        })

    labels = np.asarray([row["binary_label"] == "Attack" for row in per_case], dtype=np.uint8)
    if not per_case or set(labels.tolist()) != {0, 1}:
        raise ValueError("no paired cases remain with both binary classes")
    summaries = []
    for seed, source in sorted(model_by_seed.items()):
        selected = [(case, next(row for row in case["per_seed"] if row["seed"] == seed))
                    for case in per_case]
        y = np.asarray([case["binary_label"] == "Attack" for case, _ in selected], dtype=np.uint8)
        original_scores = np.asarray([result["original_probability"] for _, result in selected])
        variant_scores = np.asarray([result["variant_probability"] for _, result in selected])
        changed = np.asarray([result["decision_changed"] for _, result in selected], dtype=bool)
        threshold = float(source["threshold"])
        original_alert = original_scores >= threshold
        variant_alert = variant_scores >= threshold
        summaries.append({
            "seed": seed,
            "threshold": threshold,
            "paired_support": {"Normal": int(np.count_nonzero(y == 0)),
                               "Attack": int(np.count_nonzero(y == 1))},
            "decision_changes": int(changed.sum()),
            "decision_change_rate": float(changed.mean()),
            "benign_alert_removed": int(np.count_nonzero((y == 0) & original_alert & ~variant_alert)),
            "benign_new_alert": int(np.count_nonzero((y == 0) & ~original_alert & variant_alert)),
            "attack_miss_introduced": int(np.count_nonzero((y == 1) & original_alert & ~variant_alert)),
            "attack_alert_recovered": int(np.count_nonzero((y == 1) & ~original_alert & variant_alert)),
            "original_selected_sample_fpr": float(np.mean(original_alert[y == 0])),
            "variant_selected_sample_fpr": float(np.mean(variant_alert[y == 0])),
            "original_selected_sample_fnr": float(np.mean(~original_alert[y == 1])),
            "variant_selected_sample_fnr": float(np.mean(~variant_alert[y == 1])),
            "original_selected_sample_auc": float(roc_auc_score(y, original_scores)),
            "variant_selected_sample_auc": float(roc_auc_score(y, variant_scores)),
            "mean_probability_delta": float(np.mean(variant_scores - original_scores)),
            "median_probability_delta": float(np.median(variant_scores - original_scores)),
            "source_model_sha256": source["model_sha256"],
            "source_e1_receipt_sha256": source["source_receipt_sha256"],
            "source_bundle_sha256": source["source_bundle_sha256"],
            "source_score_manifest_sha256": source["source_score_manifest_sha256"],
        })
    flip_rates = [row["decision_change_rate"] for row in summaries]
    return {
        "schema_version": 1,
        "status": "scored_label_matched_packetization_sensitivity",
        "protocol_id": sample["protocol_id"],
        "scope": (
            "Supplementary exploratory paired packetization sensitivity on a hash-selected "
            "IoT-23 Capture 3 sample. The variants are scored only after the real-flow sample "
            "and packetization recipe were frozen."
        ),
        "inputs": {
            "sample_manifest": {"path": str(sample_manifest), "sha256": sha256(sample_manifest)},
            "packetization_receipt": {"path": str(packetization_receipt),
                                      "sha256": sha256(packetization_receipt)},
            "source_transform": {"path": str(source_transform), "sha256": sha256(source_transform)},
            "source_bundle": {"path": str(prepared_bundle_path),
                              "sha256": sha256(prepared_bundle_path)},
        },
        "selection_and_join": {
            "selected_before_model_scoring": True,
            "publisher_labels": True,
            "label_rule": "retain only strict tuple/time CICFlowMeter rows inside the publisher-labeled Zeek flow window",
            "thresholds_or_model_parameters_changed": False,
            "packetization_failures_after_sample_freeze": excluded_after_freeze,
        },
        "paired_support": {
            "Normal": sum(row["binary_label"] == "Normal" for row in per_case),
            "Attack": sum(row["binary_label"] == "Attack" for row in per_case),
        },
        "per_seed": summaries,
        "aggregate_across_five_model_seeds": {
            "mean_decision_change_rate": statistics.mean(flip_rates),
            "sd_decision_change_rate": statistics.stdev(flip_rates),
            "total_decision_changes": sum(row["decision_changes"] for row in summaries),
            "total_paired_case_seed_comparisons": sum(
                row["paired_support"]["Normal"] + row["paired_support"]["Attack"]
                for row in summaries
            ),
        },
        "per_case": per_case,
        "limitations": [
            "IoT-23 Capture 3 was selected after earlier IoT-23 preflight work; this is exploratory, not a preregistered independent holdout.",
            "The 20-per-class sample is hash selected and balanced by design. Per-sample FPR/FNR are descriptive and are not capture prevalence estimates.",
            "Flow labels are publisher-provided Zeek labels aligned by strict tuple/time windows; they are not independently adjudicated by new analysts.",
            "CICFlowMeter 4.0 features on IoT-23 are an external extractor domain; the model, transform, and thresholds remain frozen from CICIDS E1.",
            "Packetization failures and strict-join failures are retained as exclusions after sample freeze; no replacement was selected after scores.",
            "This is pipeline sensitivity, not a causal explanation or SOC-utility result. Existing E6 faithfulness metrics remain separate.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-manifest", type=Path, required=True)
    parser.add_argument("--packetization-receipt", type=Path, required=True)
    parser.add_argument("--original-cfm-dir", type=Path, required=True)
    parser.add_argument("--variant-cfm-dir", type=Path, required=True)
    parser.add_argument("--source-transform", type=Path,
                        default=Path(".local/runs/cic-seed42/cic-transform.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite score receipt: {args.output}")
    receipt = score_sample(
        sample_manifest=args.sample_manifest,
        packetization_receipt=args.packetization_receipt,
        original_cfm_dir=args.original_cfm_dir,
        variant_cfm_dir=args.variant_cfm_dir,
        source_transform=args.source_transform,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(json.dumps({"status": receipt["status"], "support": receipt["paired_support"],
                      "decision_changes": receipt["aggregate_across_five_model_seeds"],
                      "output": str(args.output)}, indent=2))


if __name__ == "__main__":
    main()
