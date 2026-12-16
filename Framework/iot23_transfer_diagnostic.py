"""Post-score PSI and TreeSHAP diagnostics for an IoT-23 transfer receipt."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from iot23_transfer import SOURCE_FEATURES, TARGET_FEATURES, read_target, sha256
from trustlab_shift_diagnostic import psi


def top_attributions(values: np.ndarray, feature_names: tuple[str, ...], mask: np.ndarray) -> dict:
    if not np.any(mask):
        return {"rows": 0, "top_by_mean_abs_raw_margin": []}
    block = values[mask, :-1]
    order = np.argsort(np.mean(np.abs(block), axis=0))[::-1]
    return {
        "rows": int(mask.sum()),
        "top_by_mean_abs_raw_margin": [
            {"feature": feature_names[int(i)],
             "mean_abs_raw_margin": float(np.mean(np.abs(block[:, i]))),
             "mean_signed_raw_margin": float(np.mean(block[:, i]))}
            for i in order[:len(feature_names)]
        ],
    }


def write_json_new(path: Path, payload: dict) -> None:
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite earlier diagnostic: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False,
                                     encoding="utf-8") as stream:
        temp = Path(stream.name)
        try:
            json.dump(payload, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.rename(path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def run_diagnostic(mapped_csv: Path, mapping_receipt: Path, source_npz: Path,
                   source_manifest: Path, transfer_json: Path, output_json: Path) -> dict:
    mapping = json.loads(Path(mapping_receipt).read_text(encoding="utf-8"))
    transfer = json.loads(Path(transfer_json).read_text(encoding="utf-8"))
    if (transfer.get("dataset") != "IoT-23 v1"
            or transfer.get("capture_id") != mapping.get("capture_id")
            or transfer.get("target", {}).get("join_receipt_sha256") != sha256(mapping_receipt)
            or transfer.get("target", {}).get("mapped_csv_sha256") != sha256(mapped_csv)):
        raise ValueError("Transfer JSON, mapping receipt, and mapped rows are not the same run")
    source_meta = json.loads(Path(source_manifest).read_text(encoding="utf-8"))
    if (source_meta.get("source_npz_sha256") != sha256(source_npz)
            or transfer.get("source", {}).get("source_npz_sha256") != sha256(source_npz)):
        raise ValueError("CICIDS source array identity differs from the transfer receipt")
    with np.load(source_npz, allow_pickle=False) as source:
        source_train = np.asarray(source["X_train"], dtype=np.float64)
        scales = np.asarray(source["source_scales"], dtype=np.float64)
    if source_train.ndim != 2 or source_train.shape[1] != len(SOURCE_FEATURES):
        raise ValueError("CICIDS source train feature schema mismatch")
    target = read_target(mapped_csv, scales)
    features = target["X"].astype(np.float64)
    psi_by_feature = {
        name: psi(source_train[:, i], features[:, i], bins=10)
        for i, name in enumerate(SOURCE_FEATURES)
    }
    target_labels = target["labels"]
    y = target["y"]
    diagnostics = []
    for model_receipt in transfer["models"]:
        model_path = Path(model_receipt["model"]["path"])
        if not model_path.is_file() or sha256(model_path) != model_receipt["model"]["sha256"]:
            raise ValueError(f"Seed {model_receipt['seed']} model file does not match its saved hash")
        model = lgb.Booster(model_file=str(model_path))
        scores = model.predict(target["X"], num_threads=2)
        raw = model.predict(target["X"], raw_score=True, num_threads=2)
        contributions = np.asarray(model.predict(target["X"], pred_contrib=True, num_threads=2),
                                   dtype=np.float64)
        if contributions.shape != (len(scores), len(SOURCE_FEATURES) + 1):
            raise ValueError("Unexpected TreeSHAP contribution shape")
        additivity_error = np.abs(contributions.sum(axis=1) - raw)
        threshold = float(model_receipt["source_validation"]["threshold"])
        alert = scores >= threshold
        tp = int(np.count_nonzero(alert & (y == 1)))
        fp = int(np.count_nonzero(alert & (y == 0)))
        fn = int(np.count_nonzero(~alert & (y == 1)))
        tn = int(np.count_nonzero(~alert & (y == 0)))
        parity = {
            "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "roc_auc": float(roc_auc_score(y, scores)),
            "average_precision": float(average_precision_score(y, scores)),
        }
        saved = model_receipt["target"]
        for name, value in parity.items():
            if name in saved and not np.isclose(value, saved[name], rtol=0, atol=1e-12):
                raise ValueError(f"Seed {model_receipt['seed']} score parity failed for {name}")
        diagnostics.append({
            "seed": model_receipt["seed"],
            "model_sha256": sha256(model_path),
            "threshold_from_source_validation": threshold,
            "score_replay_parity": parity,
            "tree_shap": {
                "output_space": "raw margin (log-odds)",
                "max_additivity_abs_error": float(additivity_error.max(initial=0.0)),
                "mean_additivity_abs_error": float(additivity_error.mean()),
                "alert_false_positive": top_attributions(contributions, SOURCE_FEATURES,
                                                          (target_labels == "Benign") & alert),
                "missed_attack": top_attributions(contributions, SOURCE_FEATURES,
                                                   (target_labels == "Malicious") & ~alert),
                "true_positive": top_attributions(contributions, SOURCE_FEATURES,
                                                  (target_labels == "Malicious") & alert),
                "true_negative": top_attributions(contributions, SOURCE_FEATURES,
                                                  (target_labels == "Benign") & ~alert),
            },
        })
    report = {
        "schema_version": 1,
        "status": "completed_post_score_transfer_diagnostic",
        "dataset": transfer["dataset"],
        "capture_id": transfer["capture_id"],
        "purpose": "After-fit descriptive feature-shift and TreeSHAP audit; never used to fit, select seeds, or tune thresholds.",
        "inputs": {
            "mapping_receipt_sha256": sha256(mapping_receipt),
            "mapped_csv_sha256": sha256(mapped_csv),
            "source_npz_sha256": sha256(source_npz),
            "transfer_json_sha256": sha256(transfer_json),
        },
        "feature_shift": {
            "method": "PSI with CICIDS source-training decile boundaries, 10 bins, half-count smoothing",
            "values": psi_by_feature,
            "ranking_descending": sorted(psi_by_feature, key=psi_by_feature.get, reverse=True),
            "limitation": "Descriptive distribution shift, not a causal attribution or inferential test.",
        },
        "target_support": transfer["target"]["binary_support"],
        "per_seed": diagnostics,
        "limitation": "TreeSHAP describes each frozen LightGBM model's score, including its false positives and missed attacks; explanations do not make the negative transfer operationally useful or establish causality.",
    }
    write_json_new(output_json, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapped-csv", type=Path, required=True)
    parser.add_argument("--mapping-receipt", type=Path, required=True)
    parser.add_argument("--source-npz", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--transfer-json", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    args = parser.parse_args()
    report = run_diagnostic(args.mapped_csv, args.mapping_receipt, args.source_npz,
                            args.source_manifest, args.transfer_json, args.output_json)
    print(json.dumps({"capture_id": report["capture_id"],
                      "psi_by_feature": report["feature_shift"]["values"],
                      "seed_count": len(report["per_seed"]),
                      "max_tree_shap_additivity_error": max(
                          item["tree_shap"]["max_additivity_abs_error"] for item in report["per_seed"]),
                      "output": str(args.output_json)}, sort_keys=True))


if __name__ == "__main__":
    main()
