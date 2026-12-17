#!/usr/bin/env python3
"""Score a real GeNIS flow and its packetization-only perturbation as an E6 pilot."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import shap

from genis_cfm_join import (
    E1_15_CFM_COLUMNS,
    E1_15_TARGET_FEATURES,
    map_capture_rows,
    read_ground_truth,
    sha256,
)
from score_genis_e1_15_transfer import load_source_models


def _map_one(benign: Path, attack: Path, windows: list[dict], capture_id: str,
             detail: str) -> tuple[np.ndarray, dict]:
    rows, counts = map_capture_rows(
        benign, attack, windows,
        benign_capture_id="benign-background-activity",
        attack_capture_id=capture_id,
        feature_names=E1_15_TARGET_FEATURES,
        input_columns=E1_15_CFM_COLUMNS,
    )
    matched = [row for row in rows if row["capture_id"] == capture_id]
    if len(matched) != 1 or matched[0]["detail_label"] != detail:
        raise ValueError(f"Expected one strictly joined {detail} row, got {counts}")
    return np.asarray([matched[0][name] for name in E1_15_TARGET_FEATURES], dtype=np.float32), counts


def _explain(model, values: np.ndarray, seed: int, model_sha: str) -> dict:
    explainer = shap.TreeExplainer(model)
    explanation = explainer.shap_values(values)
    explanation = np.asarray(explanation)
    if explanation.ndim == 3:
        explanation = explanation[0, :, 1]
    elif explanation.ndim == 2:
        explanation = explanation[0]
    baseline = np.asarray(explainer.expected_value).reshape(-1)
    base_value = float(baseline[-1] if len(baseline) > 1 else baseline[0])
    raw_margin = float(model.predict(values, raw_score=True)[0])
    error = base_value + float(explanation.sum()) - raw_margin
    if not np.isclose(error, 0.0, rtol=0, atol=1e-8):
        raise ValueError(f"TreeSHAP additivity error for seed {seed}: {error}")
    top = np.argsort(-np.abs(explanation))[:5]
    return {
        "seed": seed,
        "model_sha256": model_sha,
        "anchor": "original real PCAP-derived flow only",
        "base_value": base_value,
        "raw_margin": raw_margin,
        "additivity_error": float(error),
        "top5_signed_contributions": {
            E1_15_TARGET_FEATURES[int(index)]: float(explanation[int(index)])
            for index in top
        },
    }


def main() -> None:
    default_root = Path(".local/runs/e6-genis-packet-preflight-20261217")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_root)
    parser.add_argument("--ground-truth", type=Path,
                        default=Path(".local/data/genis-preflight-20261217/info/0-info/genis-ground-truth.csv"))
    parser.add_argument("--benign-cfm-csv", type=Path,
                        default=Path(".local/runs/genis-preflight/cfm-output/benign-background.pcap_Flow.csv"))
    parser.add_argument("--full-attack-cfm-csv", type=Path,
                        default=Path(".local/runs/genis-multicapture-20261217/cfm-output/attack-bruteforce-smb.pcap_Flow.csv"))
    parser.add_argument("--original-cfm-csv", type=Path,
                        default=default_root / "cfm-classic/smb-flow-exact-classic.pcap_Flow.csv")
    parser.add_argument("--variant-cfm-csv", type=Path,
                        default=default_root / "cfm-segmented/smb-flow-segmented.pcap_Flow.csv")
    parser.add_argument("--packet-receipt", type=Path,
                        default=default_root / "extraction-segmentation-receipt.json")
    parser.add_argument("--source-transform", type=Path,
                        default=Path(".local/runs/cic-seed42/cic-transform.json"))
    parser.add_argument("--output", type=Path,
                        default=Path(".local/runs/e6-genis-packet-preflight-20261217/paired-packetization-receipt.json"))
    parser.add_argument("--src-ip", default="192.168.132.99")
    parser.add_argument("--src-port", type=int, default=42534)
    parser.add_argument("--dst-ip", default="192.168.130.10")
    parser.add_argument("--dst-port", type=int, default=445)
    parser.add_argument("--attack-detail", default="bruteforce-smb")
    parser.add_argument("--capture-id", default="attack-bruteforce-smb")
    args = parser.parse_args()

    packet_receipt = json.loads(args.packet_receipt.read_text(encoding="utf-8"))
    original_pcap = Path(packet_receipt["original_pcap"]["path"])
    variant_pcap = Path(packet_receipt["variant_pcap"]["path"])
    for key, path in (("original_pcap", original_pcap), ("variant_pcap", variant_pcap)):
        if packet_receipt[key]["sha256"] != sha256(path):
            raise ValueError(f"Packet receipt hash mismatch for {key}")
    tuple_data = packet_receipt["tuple"]
    expected_tuple = (args.src_ip, args.src_port, args.dst_ip, args.dst_port)
    recorded_tuple = (tuple_data["src_ip"], tuple_data["src_port"],
                      tuple_data["dst_ip"], tuple_data["dst_port"])
    if expected_tuple != recorded_tuple:
        raise ValueError("requested five-tuple differs from packet extraction receipt")

    windows = read_ground_truth(args.ground_truth, args.attack_detail)
    original, original_counts = _map_one(args.benign_cfm_csv, args.original_cfm_csv,
                                         windows, args.capture_id, args.attack_detail)
    variant, variant_counts = _map_one(args.benign_cfm_csv, args.variant_cfm_csv,
                                       windows, args.capture_id, args.attack_detail)
    flow_id = f"{args.src_ip}-{args.dst_ip}-{args.src_port}-{args.dst_port}-6"
    full_rows = []
    with args.full_attack_cfm_csv.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if row["Flow ID"] == flow_id:
                full_rows.append(np.asarray([
                    float(row[E1_15_CFM_COLUMNS.get(name, name)])
                    for name in E1_15_TARGET_FEATURES
                ], dtype=np.float32))
    if len(full_rows) != 1 or not np.array_equal(full_rows[0], original):
        raise ValueError("isolated original flow is not identical to its full-capture CFM row")

    transform = json.loads(args.source_transform.read_text(encoding="utf-8"))
    if transform["feature_names"] != list(E1_15_TARGET_FEATURES):
        raise ValueError("source transform feature order differs from E1")
    scales = np.asarray(transform["scale"], dtype=np.float32)
    if scales.shape != (len(E1_15_TARGET_FEATURES),) or not np.isfinite(scales).all() or (scales <= 0).any():
        raise ValueError("invalid source-only max-absolute scales")
    x_original = (original / scales).reshape(1, -1)
    x_variant = (variant / scales).reshape(1, -1)
    models = load_source_models()
    per_seed = []
    for source in models:
        model = source["model"]
        original_score = float(model.predict_proba(x_original)[0, 1])
        variant_score = float(model.predict_proba(x_variant)[0, 1])
        threshold = float(source["threshold"])
        original_attack = original_score >= threshold
        variant_attack = variant_score >= threshold
        per_seed.append({
            "seed": int(source["seed"]),
            "model_sha256": source["model_sha256"],
            "source_e1_receipt_sha256": source["source_receipt_sha256"],
            "threshold": threshold,
            "p_attack_original": original_score,
            "p_attack_variant": variant_score,
            "score_delta_variant_minus_original": variant_score - original_score,
            "original_decision": "Attack" if original_attack else "Normal",
            "variant_decision": "Attack" if variant_attack else "Normal",
            "decision_changed": original_attack != variant_attack,
        })

    alert_seed = next((row for row in per_seed if row["original_decision"] == "Attack"), None)
    if alert_seed is None:
        raise ValueError("pilot flow does not trigger an alert on any source seed")
    models_by_seed = {int(entry["seed"]): entry for entry in models}
    explanations = {
        str(seed): _explain(models_by_seed[seed]["model"], x_original, seed,
                            models_by_seed[seed]["model_sha256"])
        for seed in (42, int(alert_seed["seed"]))
    }

    feature_deltas = {
        name: float(variant[index] - original[index])
        for index, name in enumerate(E1_15_TARGET_FEATURES)
        if variant[index] != original[index]
    }
    packet_code = Path("Framework/e6_packetization.py")
    scoring_code = Path(__file__)
    receipt = {
        "schema_version": 1,
        "status": "completed_single_real_flow_packetization_pilot",
        "scope": (
            "Exploratory paired perturbation of one captured GeNIS SMB TCP flow. "
            "The original real flow is the only alert explanation anchor; the "
            "packetized variant is scored only as a perturbation, never as an "
            "alert/explanation example. Not an E6 denominator or confirmatory result."
        ),
        "dataset": "GeNIS GECAD v1.0.0; attack-bruteforce-smb",
        "attack_detail_label": args.attack_detail,
        "tuple": tuple_data,
        "ground_truth_windows": windows,
        "code_sha256": {"packetization_module": sha256(packet_code),
                        "scoring_runner": sha256(scoring_code)},
        "input_sha256": {
            "ground_truth": sha256(args.ground_truth),
            "benign_cfm_csv": sha256(args.benign_cfm_csv),
            "full_attack_cfm_csv": sha256(args.full_attack_cfm_csv),
            "isolated_original_cfm_csv": sha256(args.original_cfm_csv),
            "packetized_variant_cfm_csv": sha256(args.variant_cfm_csv),
            "packet_extraction_receipt": sha256(args.packet_receipt),
            "source_transform": sha256(args.source_transform),
        },
        "packetization_receipt": packet_receipt,
        "strict_join": {
            "original": original_counts,
            "variant": variant_counts,
            "original_matches_full_capture_features_exactly": True,
            "original_detail_label": args.attack_detail,
            "variant_detail_label": args.attack_detail,
        },
        "feature_order": list(E1_15_TARGET_FEATURES),
        "original_feature_vector": {name: float(original[i])
                                     for i, name in enumerate(E1_15_TARGET_FEATURES)},
        "variant_feature_vector": {name: float(variant[i])
                                   for i, name in enumerate(E1_15_TARGET_FEATURES)},
        "changed_features": feature_deltas,
        "source_models": [{key: source[key] for key in (
            "seed", "source_receipt_sha256", "source_bundle_sha256",
            "source_score_manifest_sha256", "model_sha256", "threshold",
            "best_iteration",
        )} for source in models],
        "per_seed": per_seed,
        "explanations_of_real_anchor_only": explanations,
        "limitations": [
            "Single TCP flow; no estimate of prevalence or stability across captures.",
            "Packetization variant preserves the captured TCP application-byte streams, five-tuple and attack window, but was generated offline and is a candidate label-preserving intervention, not an independently analyst-verified event.",
            "Two of five frozen source-seed decisions changed in this one paired example. This is a sensitivity observation, not an E6 faithfulness estimate or evidence of general operational behavior.",
            "CICFlowMeter 4.0 differs from the source CICIDS extractor; model scores are external transfer diagnostics.",
            "TreeSHAP was computed only for the original real PCAP-derived flow; no explanation was calculated on the packetized variant.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "changed_features": feature_deltas,
        "decision_flips": sum(row["decision_changed"] for row in per_seed),
        "seed44_anchor_top5": explanations.get("44", {}).get("top5_signed_contributions"),
        "max_shap_additivity_error": max(abs(x["additivity_error"])
                                          for x in explanations.values()),
    }, indent=2))


if __name__ == "__main__":
    main()
