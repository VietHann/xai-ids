#!/usr/bin/env python3
"""Post-score descriptive feature-shift audit, using source train-only bins."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import pickle
import statistics
import sys

import numpy as np

from genis_cfm_join import E1_15_CFM_COLUMNS, E1_15_TARGET_FEATURES, sha256


ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / ".local/runs/medbiot-mirai-lock-20261220"
PREFLIGHT = ROOT / "docs/results/e6-medbiot-mirai-lock-preflight-20261220.json"
TRANSFER = ROOT / "docs/results/e6-medbiot-mirai-lock-transfer-20261220.json"
TRAIN = ROOT / ".local/runs/cic-seed42/prepared/X_train.pkl"
META = ROOT / ".local/runs/cic-seed42/prepared/meta.json"
TRANSFORM = ROOT / ".local/runs/cic-seed42/cic-transform.json"
TRANSFORM_BUNDLE = ROOT / ".local/runs/cic-seed42/bundle.json"


def psi_with_reference_quantile_bins(reference, target, *, epsilon: float = 1e-6) -> dict:
    """Calculate PSI with decile boundaries fit only on source training values."""
    ref = np.asarray(reference, dtype=np.float64)
    tgt = np.asarray(target, dtype=np.float64)
    ref = ref[np.isfinite(ref)]
    tgt = tgt[np.isfinite(tgt)]
    if len(ref) == 0 or len(tgt) == 0:
        raise ValueError("PSI requires nonempty finite source and target values")
    cutpoints = np.unique(np.quantile(ref, np.linspace(0.1, 0.9, 9)))
    edges = np.concatenate(([-np.inf], cutpoints, [np.inf]))
    ref_counts = np.histogram(ref, bins=edges)[0].astype(np.float64)
    tgt_counts = np.histogram(tgt, bins=edges)[0].astype(np.float64)
    k = len(ref_counts)
    ref_share = (ref_counts + epsilon) / (len(ref) + epsilon * k)
    tgt_share = (tgt_counts + epsilon) / (len(tgt) + epsilon * k)
    psi = float(np.sum((tgt_share - ref_share) * np.log(tgt_share / ref_share)))
    return {
        "psi": psi,
        "bins": k,
        "source_train_rows": int(len(ref)),
        "target_rows": int(len(tgt)),
        "source_train_zero_fraction": float(np.mean(ref == 0)),
        "target_zero_fraction": float(np.mean(tgt == 0)),
        "source_train_q50": float(np.quantile(ref, 0.5)),
        "target_q50": float(np.quantile(tgt, 0.5)),
        "source_train_q95": float(np.quantile(ref, 0.95)),
        "target_q95": float(np.quantile(tgt, 0.95)),
        "source_bin_counts": [int(x) for x in ref_counts],
        "target_bin_counts": [int(x) for x in tgt_counts],
    }


def validate_receipt_bindings(preflight: dict, transfer: dict, *, preflight_sha256: str,
                              transform_sha256: str, transform_bundle_sha256: str) -> None:
    """Reject a shift audit if it is not tied to the exact scored inputs."""
    if transfer.get("preflight_receipt_sha256") != preflight_sha256:
        raise ValueError("Transfer score is not bound to the current preflight receipt")
    if transfer.get("source_transform_sha256") != transform_sha256:
        raise ValueError("Transfer score uses a different CICIDS feature transform")
    if transfer.get("source_transform_bundle_sha256") != transform_bundle_sha256:
        raise ValueError("Transfer score uses a different CICIDS source bundle")
    for capture_id, gate_item in preflight.get("captures", {}).items():
        scored = transfer.get("per_capture", {}).get(capture_id)
        if scored is None:
            raise ValueError(f"Transfer receipt is missing capture: {capture_id}")
        if (scored.get("target_csv_sha256") != gate_item.get("sha256")
                or scored.get("target_source_pcap_sha256") != gate_item.get("source_pcap_sha256")
                or scored.get("support") != gate_item.get("eligible_finite_15_feature_rows")):
            raise ValueError(f"Transfer receipt target identity/support differs: {capture_id}")


def load_target(capture_id: str, preflight: dict) -> np.ndarray:
    item = preflight["captures"][capture_id]
    csv_path = ROOT / item["path"]
    if sha256(csv_path) != item["sha256"]:
        raise ValueError(f"Target CSV changed since preflight: {capture_id}")
    cols = [E1_15_CFM_COLUMNS.get(name, name) for name in E1_15_TARGET_FEATURES]
    scale = np.asarray(json.loads(TRANSFORM.read_text())["scale"], dtype=np.float32)
    vectors = []
    with csv_path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or any(name not in reader.fieldnames for name in cols):
            raise ValueError("Target CFM columns differ from frozen 15-feature contract")
        for row in reader:
            values = np.asarray([float(row[name]) for name in cols], dtype=np.float32)
            if np.isfinite(values).all():
                vectors.append(values)
    X = np.asarray(vectors, dtype=np.float32) / scale
    if len(X) != item["eligible_finite_15_feature_rows"] or not np.isfinite(X).all():
        raise ValueError(f"Target support/finite values changed: {capture_id}")
    return X


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/results/e6-medbiot-mirai-lock-shift-20261220.json")
    parser.add_argument("--runtime-image-id", required=True)
    args = parser.parse_args()
    pre = json.loads(PREFLIGHT.read_text(encoding="utf-8"))
    transfer = json.loads(TRANSFER.read_text(encoding="utf-8"))
    if pre.get("status") != "preflight_passed_score_blind" or not pre.get("scoring_permitted"):
        raise ValueError("Score-blind preflight is not passed")
    bundle = json.loads(TRANSFORM_BUNDLE.read_text(encoding="utf-8"))
    if bundle.get("files", {}).get("cic-transform.json") != sha256(TRANSFORM):
        raise ValueError("Source transform differs from CICIDS source bundle")
    validate_receipt_bindings(
        pre, transfer, preflight_sha256=sha256(PREFLIGHT),
        transform_sha256=sha256(TRANSFORM),
        transform_bundle_sha256=sha256(TRANSFORM_BUNDLE),
    )
    meta = json.loads(META.read_text(encoding="utf-8"))
    if (meta.get("dataset") != "CICIDS-2017" or meta.get("scaler") != "maxabs"
            or meta.get("oversample") != "none"
            or meta.get("feature_names") != list(E1_15_TARGET_FEATURES)):
        raise ValueError("CICIDS training split metadata does not match frozen E1 feature contract")
    prepared_hashes = json.loads(TRANSFORM.read_text(encoding="utf-8")).get("prepared_sha256", {})
    if prepared_hashes.get("meta.json") != sha256(META) or prepared_hashes.get("X_train.pkl") != sha256(TRAIN):
        raise ValueError("CICIDS source train/meta hashes differ from the frozen transform")
    with TRAIN.open("rb") as stream:
        frame = pickle.load(stream)
    train_names = list(frame.columns)
    expected_names = list(E1_15_TARGET_FEATURES)
    if train_names != expected_names:
        raise ValueError("CICIDS source train feature names/order do not match E1")
    X_train = frame.to_numpy(dtype=np.float32)
    if X_train.ndim != 2 or X_train.shape[1] != len(E1_15_TARGET_FEATURES) or not np.isfinite(X_train).all():
        raise ValueError("CICIDS source training matrix is invalid")

    by_capture = {}
    for capture_id in ("mirai_leg_lock", "mirai_mal_CC_lock"):
        X_target = load_target(capture_id, pre)
        items = []
        for idx, name in enumerate(E1_15_TARGET_FEATURES):
            stats = psi_with_reference_quantile_bins(X_train[:, idx], X_target[:, idx])
            stats["feature"] = name
            items.append(stats)
        items.sort(key=lambda item: (-item["psi"], item["feature"]))
        by_capture[capture_id] = {
            "target_rows": int(len(X_target)),
            "target_capture_sha256": pre["captures"][capture_id]["source_pcap_sha256"],
            "features_ranked_by_train_decile_psi": items,
            "largest_shift_features": items[:5],
        }
    result = {
        "schema_version": 1,
        "status": "completed_post_score_descriptive_shift_audit",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_comparison": "CICIDS-2017 E1 source training split vs MedBIoT Mirai lock capture files",
        "protocol_status": "post-hoc descriptive audit after transfer score; no threshold/model/explanation changes",
        "preflight_receipt_sha256": sha256(PREFLIGHT),
        "transfer_receipt_sha256": sha256(TRANSFER),
        "source_train_sha256": sha256(TRAIN),
        "source_train_rows": int(len(X_train)),
        "source_meta_sha256": sha256(META),
        "transform_sha256": sha256(TRANSFORM),
        "feature_names": list(E1_15_TARGET_FEATURES),
        "method": {
            "reference": "CICIDS E1 X_train only; preprocessing is source max-absolute scaling",
            "bins": "unique source-training decile cutpoints, fitted per feature only on X_train",
            "metric": "population stability index (PSI) with 1e-6 count pseudocount",
            "target_labels_used": False,
            "interpretation": "univariate distribution-shift description; not causal or multivariate drift proof",
        },
        "runtime": {"container_image": "xai-ids:benchmark", "image_id": args.runtime_image_id,
                    "python": sys.version, "cpu_limit": 2, "memory_limit": "7g"},
        "by_capture": by_capture,
        "limits": [
            "This analysis was chosen after observing transfer metrics and is post-hoc.",
            "Univariate PSI cannot determine why a particular model seed failed or prove causal feature effects.",
            "Source and target differ by dataset/testbed; even with CICFlowMeter on both sides, measurement and capture context may differ.",
            "Publisher labels are capture-level and were not used in this feature-shift calculation.",
            "This does not change the score-blind gate, model, threshold, E1 denominator, or transfer metrics.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: {"top_feature": value["largest_shift_features"][0]["feature"],
                            "top_psi": value["largest_shift_features"][0]["psi"]}
                      for key, value in by_capture.items()}, sort_keys=True))


if __name__ == "__main__":
    main()
