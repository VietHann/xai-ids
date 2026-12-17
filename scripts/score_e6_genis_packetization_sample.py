#!/usr/bin/env python3
"""Replay frozen CICIDS source models on a label-stratified GeNIS packetization sample."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from genis_cfm_join import (
    E1_15_CFM_COLUMNS,
    E1_15_TARGET_FEATURES,
    _matching_windows,
    _valid_flow_features,
    read_ground_truth,
    sha256,
)
from score_genis_e1_15_transfer import load_source_models


def _tuple_matches(flow: dict, tuple_data: dict) -> bool:
    return (flow["_src_ip"], flow["_src_port"], flow["_dst_ip"], flow["_dst_port"]) == (
        tuple_data["src_ip"], tuple_data["src_port"],
        tuple_data["dst_ip"], tuple_data["dst_port"],
    )


def _strict_row(csv_path: Path, windows: list[dict], label: str,
                tuple_data: dict, *, expected_features: np.ndarray | None = None,
                expected_start_seconds: float | None = None,
                expected_duration_microseconds: float | None = None,
                expected_flow_id: str | None = None,
                invariant_features: dict[str, float] | None = None) -> tuple[np.ndarray, dict]:
    matching = []
    with Path(csv_path).open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if expected_flow_id is not None and row.get("Flow ID") != expected_flow_id:
                continue
            flow, invalid = _valid_flow_features(
                row, E1_15_TARGET_FEATURES, E1_15_CFM_COLUMNS
            )
            if invalid or not _tuple_matches(flow, tuple_data):
                continue
            label_windows = [window for window in _matching_windows(flow, windows)
                             if window["label"] == label]
            if len(label_windows) == 1:
                features = np.asarray([flow[name] for name in E1_15_TARGET_FEATURES],
                                      dtype=np.float32)
                if (expected_features is not None
                        and not np.array_equal(features, expected_features)):
                    continue
                if (expected_start_seconds is not None
                        and abs(flow["_start"] - expected_start_seconds) > 1.0):
                    continue
                if invariant_features is not None and any(
                    float(features[E1_15_TARGET_FEATURES.index(name)]) != value
                    for name, value in invariant_features.items()
                ):
                    continue
                matching.append((features, flow, label_windows[0]))
    candidate_count_before_tiebreak = len(matching)
    if len(matching) > 1 and expected_duration_microseconds is not None:
        target_duration = expected_duration_microseconds / 1_000_000.0
        distances = [abs((flow["_end"] - flow["_start"]) - target_duration)
                     for _features, flow, _window in matching]
        nearest = min(distances)
        nearest_indices = [index for index, distance in enumerate(distances)
                           if np.isclose(distance, nearest, rtol=0, atol=1e-9)]
        if len(nearest_indices) == 1:
            matching = [matching[nearest_indices[0]]]
    if len(matching) != 1:
        raise ValueError(f"Expected one strictly joined {label} flow in {csv_path}; got {len(matching)}")
    features, flow, window = matching[0]
    return features, {"flow_start_seconds": flow["_start"],
                      "flow_end_seconds": flow["_end"],
                      "window_label": window["label"],
                      "strict_join_candidates_before_tiebreak": candidate_count_before_tiebreak,
                      "duration_tiebreak_used": (candidate_count_before_tiebreak > 1
                                                 and expected_duration_microseconds is not None)}


def _changed_features(original: np.ndarray, variant: np.ndarray) -> dict:
    return {name: float(variant[index] - original[index])
            for index, name in enumerate(E1_15_TARGET_FEATURES)
            if variant[index] != original[index]}


def _aggregate(rows: list[dict]) -> dict:
    deltas = np.asarray([row["score_delta_variant_minus_original"] for row in rows],
                        dtype=float)
    return {
        "paired_model_seed_comparisons": len(rows),
        "decision_flips": int(sum(row["decision_changed"] for row in rows)),
        "original_attack_decisions": int(sum(row["original_decision"] == "Attack" for row in rows)),
        "variant_attack_decisions": int(sum(row["variant_decision"] == "Attack" for row in rows)),
        "mean_score_delta_variant_minus_original": float(deltas.mean()) if len(deltas) else None,
        "median_score_delta_variant_minus_original": float(np.median(deltas)) if len(deltas) else None,
        "score_delta_q25_q75": [float(x) for x in np.quantile(deltas, [0.25, 0.75])]
        if len(deltas) else None,
    }


def score_sample(*, selection_manifest: Path, packet_receipt: Path,
                 original_cfm_dir: Path, variant_cfm_dir: Path,
                 full_cfm_dir: Path, ground_truth: Path, source_transform: Path,
                 extractor_jar: Path, native_library: Path, output: Path) -> dict:
    selection_manifest, packet_receipt = Path(selection_manifest), Path(packet_receipt)
    sample = json.loads(selection_manifest.read_text(encoding="utf-8"))
    packet = json.loads(packet_receipt.read_text(encoding="utf-8"))
    if sample.get("status") != "selected_before_model_scoring":
        raise ValueError("selection manifest is not marked as frozen before scoring")
    if packet.get("status") != "packet_pairs_prepared_before_model_scoring":
        raise ValueError("packet pairs were not prepared before scoring")
    if packet["sample_manifest"]["sha256"] != sha256(selection_manifest):
        raise ValueError("packet preparation receipt references a different sample manifest")
    packet_cases = {case["case_id"]: case for case in packet["cases"]}
    if set(packet_cases) != {case["case_id"] for case in sample["cases"]}:
        raise ValueError("sample and packet preparation case inventories differ")

    transform = json.loads(Path(source_transform).read_text(encoding="utf-8"))
    if transform["feature_names"] != list(E1_15_TARGET_FEATURES):
        raise ValueError("source transform feature order differs from E1")
    scales = np.asarray(transform["scale"], dtype=np.float32)
    if scales.shape != (len(E1_15_TARGET_FEATURES),) or not np.isfinite(scales).all() or (scales <= 0).any():
        raise ValueError("invalid source-only max-absolute scales")
    models = load_source_models()
    model_meta = [{key: source[key] for key in (
        "seed", "source_receipt_sha256", "source_bundle_sha256",
        "source_score_manifest_sha256", "model_sha256", "threshold",
        "best_iteration",
    )} for source in models]

    per_case = []
    per_seed_by_label: dict[str, list[dict]] = defaultdict(list)
    all_seed_rows = []
    for case in sample["cases"]:
        packet_case = packet_cases[case["case_id"]]
        for kind, entry in (("original", packet_case["original"]),
                            ("variant", packet_case["variant"])):
            path = Path(entry["path"])
            if not path.is_file() or sha256(path) != entry["sha256"]:
                raise ValueError(f"packet hash mismatch: {case['case_id']} {kind}")
        detail = case["label"]
        windows = read_ground_truth(ground_truth, detail)
        original_path = Path(original_cfm_dir) / f"{case['case_id']}.pcap_Flow.csv"
        variant_path = Path(variant_cfm_dir) / f"{case['case_id']}.pcap_Flow.csv"
        full_path = Path(full_cfm_dir) / Path(case["cfm_csv"]).name
        for path, expected_hash, name in (
            (full_path, case["cfm_csv_sha256"], "full-capture CFM CSV"),
            (Path(case["capture_file"]), case["capture_sha256"], "raw source capture"),
        ):
            if not path.is_file() or sha256(path) != expected_hash:
                raise ValueError(f"{name} hash mismatch for {case['case_id']}")
        full, full_join = _strict_row(
            full_path, windows, detail, case["tuple"],
            expected_start_seconds=float(case["flow_start_seconds"]),
            expected_duration_microseconds=float(case["flow_duration_microseconds"]),
            expected_flow_id=case["source_flow_id"],
        )
        expected = full
        original, original_join = _strict_row(
            original_path, windows, detail, case["tuple"],
            expected_features=full,
            expected_start_seconds=float(case["flow_start_seconds"]),
        )
        variant, variant_join = _strict_row(
            variant_path, windows, detail, case["tuple"],
            expected_start_seconds=float(case["flow_start_seconds"]),
            expected_duration_microseconds=float(case["flow_duration_microseconds"]),
        )
        if not np.array_equal(original, expected) or not np.array_equal(original, full):
            raise ValueError(f"original isolated vector does not exactly match full-capture row: {case['case_id']}")
        if (original_join["window_label"] != detail or
                variant_join["window_label"] != detail or
                full_join["window_label"] != detail):
            raise ValueError(f"publisher-window label changed for {case['case_id']}")
        x_original, x_variant = (original / scales).reshape(1, -1), (variant / scales).reshape(1, -1)
        seed_rows = []
        for source in models:
            model = source["model"]
            score_original = float(model.predict_proba(x_original)[0, 1])
            score_variant = float(model.predict_proba(x_variant)[0, 1])
            threshold = float(source["threshold"])
            decision_original = "Attack" if score_original >= threshold else "Normal"
            decision_variant = "Attack" if score_variant >= threshold else "Normal"
            row = {
                "seed": int(source["seed"]),
                "p_attack_original": score_original,
                "p_attack_variant": score_variant,
                "score_delta_variant_minus_original": score_variant - score_original,
                "threshold": threshold,
                "original_decision": decision_original,
                "variant_decision": decision_variant,
                "decision_changed": decision_original != decision_variant,
            }
            seed_rows.append(row)
            per_seed_by_label[detail].append(row)
            all_seed_rows.append(row)
        per_case.append({
            "case_id": case["case_id"],
            "detail_label": detail,
            "capture_id": Path(case["capture_file"]).stem.replace("attack-", ""),
            "tuple_sha256": hashlib.sha256(json.dumps(case["tuple"], sort_keys=True).encode()).hexdigest(),
            "selection_key_sha256": case["selection_key_sha256"],
            "source_capture_sha256": case["capture_sha256"],
            "source_cfm_csv_sha256": case["cfm_csv_sha256"],
            "packet_hashes": {
                "original": packet_case["original"]["sha256"],
                "variant": packet_case["variant"]["sha256"],
            },
            "original_packet_count": packet_case["original"]["selected_packets"],
            "variant_packet_count": packet_case["variant"]["output_packets"],
            "application_payload_sha256_by_direction": packet_case["variant"]["payload_sha256_by_direction"],
            "source_window_margins_seconds": case["label_window"],
            "original_equals_full_capture_features": True,
            "strict_label_join": {
                "original_isolated": original_join,
                "variant_isolated": variant_join,
                "original_full_capture": full_join,
            },
            "changed_features": _changed_features(original, variant),
            "transport_byte_and_window_feature_deltas": {
                name: float(variant[E1_15_TARGET_FEATURES.index(name)]
                            - original[E1_15_TARGET_FEATURES.index(name)])
                for name in (
                    "Total Length of Bwd Packets", "Subflow Bwd Bytes",
                    "Destination Port", "Init_Win_bytes_backward",
                    "Total Length of Fwd Packets", "Subflow Fwd Bytes",
                    "Init_Win_bytes_forward",
                )
                if variant[E1_15_TARGET_FEATURES.index(name)]
                != original[E1_15_TARGET_FEATURES.index(name)]
            },
            "per_seed": seed_rows,
            "aggregate": _aggregate(seed_rows),
        })

    by_label = {}
    labels = sorted(per_seed_by_label)
    for label in labels:
        by_label[label] = _aggregate(per_seed_by_label[label])
    receipt = {
        "schema_version": 1,
        "status": "completed_exploratory_multiflow_packetization_sensitivity",
        "scope": (
            "20 source-captured GeNIS TCP attack flows, 5 each from four publisher detail labels, "
            "selected by a frozen feature/label-only SHA-256 sampling rule before model scoring. "
            "Variants are paired perturbations only; no XAI is computed on them and none is used "
            "as an alert explanation example. Excluded from E1 and E6 acceptance denominators."
        ),
        "dataset": "GeNIS GECAD v1.0.0, CC BY 4.0",
        "protocol": sample["sampling_protocol"],
        "sampling_manifest_sha256": sha256(selection_manifest),
        "packet_preparation_receipt_sha256": sha256(packet_receipt),
        "code_sha256": {
            "packetization_module": sha256(Path("Framework/e6_packetization.py")),
            "sample_selector": sha256(Path("scripts/select_e6_genis_packetization_sample.py")),
            "packet_preparer": sha256(Path("scripts/prepare_e6_genis_packetization_sample.py")),
            "scoring_runner": sha256(Path(__file__)),
        },
        "input_sha256": {
            "ground_truth": sha256(ground_truth),
            "source_transform": sha256(source_transform),
            "cicflowmeter_4_0_jar": sha256(extractor_jar),
            "jnetpcap_native_library": sha256(native_library),
            "full_capture_cfm_csvs": {str(Path(row["cfm_csv"]["path"]).name): row["cfm_csv"]["sha256"]
                                       for row in sample["sources"]},
            "raw_capture_pcaps": {str(Path(row["capture"]["path"]).name): row["capture"]["sha256"]
                                  for row in sample["sources"]},
        },
        "source_models": model_meta,
        "feature_order": list(E1_15_TARGET_FEATURES),
        "counts": {"flows": len(per_case), "labels": len(labels),
                   "model_seeds": len(models), "paired_comparisons": len(all_seed_rows)},
        "overall": _aggregate(all_seed_rows),
        "by_label": by_label,
        "cases": per_case,
        "limitations": [
            "This is exploratory post-preflight analysis on captures already examined for transfer; it is not a confirmatory holdout or preregistered study.",
            "The sample is four attack labels from four captures, with five flows per capture; flows within each capture are clustered and must not be treated as independent capture replicates.",
            "Publisher window membership is a candidate flow label and does not independently adjudicate that each individual flow's semantics.",
            "Packetization preserves captured directional TCP payload bytes and tuple; offline variant generation does not prove protocol-level reassembly or operational label retention.",
            "CICFlowMeter 4.0 differs from the CICIDS source extractor; source model transfer scores are sensitive to this domain shift.",
            "No explanations are computed on variants. This score/decision sensitivity experiment is not an explanation faithfulness estimate, causal attribution, live IDS test, or SLA evaluation.",
        ],
    }
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-manifest", type=Path, required=True)
    parser.add_argument("--packet-receipt", type=Path, required=True)
    parser.add_argument("--original-cfm-dir", type=Path, required=True)
    parser.add_argument("--variant-cfm-dir", type=Path, required=True)
    parser.add_argument("--full-cfm-dir", type=Path, required=True)
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--source-transform", type=Path, required=True)
    parser.add_argument("--extractor-jar", type=Path, required=True)
    parser.add_argument("--native-library", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = score_sample(
        selection_manifest=args.selection_manifest, packet_receipt=args.packet_receipt,
        original_cfm_dir=args.original_cfm_dir, variant_cfm_dir=args.variant_cfm_dir,
        full_cfm_dir=args.full_cfm_dir, ground_truth=args.ground_truth,
        source_transform=args.source_transform, extractor_jar=args.extractor_jar,
        native_library=args.native_library, output=args.output,
    )
    print(json.dumps({"output": str(args.output), "counts": receipt["counts"],
                      "overall": receipt["overall"], "by_label": receipt["by_label"]}, indent=2))


if __name__ == "__main__":
    main()
