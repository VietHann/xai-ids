"""Post-score feature-shift and TreeSHAP audit for frozen CICIDS→GeNIS transfers."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import tempfile

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from genis_cfm_join import TARGET_FEATURES
from trustlab_shift_diagnostic import psi


SEEDS = (42, 43, 44, 45, 46)
SOURCE_TRANSFER_FEATURES = (
    "Packet Length Std",
    "Total Length of Bwd Packets",
    "Bwd Packet Length Mean",
    "Bwd Packet Length Max",
    "Total Length of Fwd Packets",
    "Packet Length Mean",
    "Max Packet Length",
)
TARGET_TO_SOURCE = dict(zip(TARGET_FEATURES, SOURCE_TRANSFER_FEATURES))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_json_new(path: Path, payload: dict) -> None:
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite earlier diagnostic: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as stream:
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


def _source_training(source_transfer: dict, source_bundle: Path) -> tuple[np.ndarray, np.ndarray, dict]:
    bundle_path = Path(source_bundle) / "bundle.json"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    if sha256(bundle_path) != source_transfer.get("source", {}).get("bundle_sha256"):
        raise ValueError("CICIDS source bundle does not match the frozen transfer receipt")
    files = bundle.get("files", {})
    prepared = Path(source_bundle) / "prepared"
    meta_path = prepared / "meta.json"
    x_path = prepared / "X_train.pkl"
    y_path = prepared / "Y_train.pkl"
    for path, key in ((meta_path, "prepared/meta.json"),
                      (x_path, "prepared/X_train.pkl"),
                      (y_path, "prepared/Y_train.pkl")):
        expected = files.get(key)
        if not expected or sha256(path) != expected:
            raise ValueError(f"Source training artifact is not covered by the bundle hash: {path}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    feature_names = meta.get("feature_names", [])
    if (meta.get("dataset") != "CICIDS-2017" or meta.get("seed") != 42
            or meta.get("scaler") != "maxabs" or meta.get("oversample") != "none"
            or meta.get("n_train") != 555550):
        raise ValueError("CICIDS source split metadata differs from the registered seed-42 recipe")
    transform_path = Path(source_bundle) / "cic-transform.json"
    transform = json.loads(transform_path.read_text(encoding="utf-8"))
    if sha256(transform_path) != files.get("cic-transform.json"):
        raise ValueError("CICIDS source feature transform is not covered by the bundle hash")
    transform_names = transform.get("feature_names", [])
    transform_scales = transform.get("scale", [])
    feature_scales = source_transfer.get("source", {}).get("features", [])
    if [item.get("source") for item in feature_scales] != list(SOURCE_TRANSFER_FEATURES):
        raise ValueError("Frozen transfer feature order is unexpected")
    expected_scales = [float(item["source_maxabs_scale"]) for item in feature_scales]
    positions = []
    for name, scale in zip(SOURCE_TRANSFER_FEATURES, expected_scales):
        if name not in feature_names or name not in transform_names:
            raise ValueError(f"Source train matrix is missing registered feature {name}")
        pos = transform_names.index(name)
        if feature_names.index(name) != pos or not np.isclose(float(transform_scales[pos]), scale,
                                                               rtol=0, atol=1e-9):
            raise ValueError(f"Source feature scaling/order differs for {name}")
        positions.append(pos)
    x_frame = pd.read_pickle(x_path)
    y_class = np.asarray(pd.read_pickle(y_path))
    if list(x_frame.columns) != feature_names or x_frame.shape != (meta["n_train"], len(feature_names)):
        raise ValueError("Source CICIDS training matrix schema/shape differs from metadata")
    class_names = meta.get("class_names", [])
    normal_class = meta.get("normal_class")
    if (y_class.shape != (len(x_frame),) or not np.issubdtype(y_class.dtype, np.integer)
            or not class_names or normal_class not in class_names
            or y_class.min(initial=0) < 0 or y_class.max(initial=0) >= len(class_names)):
        raise ValueError("Source CICIDS training class IDs are malformed")
    # The stored source rows are already scaled with max-absolute values fitted on train only.
    x_source = x_frame.iloc[:, positions].to_numpy(dtype=np.float64)
    y_source = (y_class != class_names.index(normal_class)).astype(np.uint8)
    if set(np.unique(y_source)) != {0, 1} or not np.isfinite(x_source).all():
        raise ValueError("Source training features or binary labels are invalid")
    return x_source, y_source, {
        "bundle_sha256": sha256(bundle_path),
        "prepared_meta_sha256": sha256(meta_path),
        "x_train_sha256": sha256(x_path),
        "y_train_sha256": sha256(y_path),
        "cic_transform_sha256": sha256(transform_path),
        "split": "CICIDS-2017 seed-42 training rows only; no validation or test rows",
        "rows": int(len(x_source)),
        "label_support": {"Benign": int(np.count_nonzero(y_source == 0)),
                          "Malicious": int(np.count_nonzero(y_source == 1))},
        "feature_order": list(SOURCE_TRANSFER_FEATURES),
        "values": "max-absolute-scaled with CICIDS train-only transform; scale verified against frozen transfer recipe",
    }


def _read_target(mapped_csv: Path, join_receipt_path: Path,
                 transfer: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
    join = json.loads(Path(join_receipt_path).read_text(encoding="utf-8"))
    target_receipt = transfer.get("target", {})
    if (join.get("dataset") != "GeNIS: GECAD Network Intrusion Scenarios, Zenodo v1.0.0"
            or sha256(mapped_csv) != target_receipt.get("mapped_csv_sha256")
            or sha256(join_receipt_path) != target_receipt.get("join_receipt_sha256")
            or join.get("label_alignment", {}).get("mapped_csv", {}).get("sha256") != sha256(mapped_csv)
            or join.get("label_alignment", {}).get("mapped_csv", {}).get("bytes") != Path(mapped_csv).stat().st_size):
        raise ValueError("GeNIS mapped rows, join receipt, and transfer receipt are not the same run")
    frame = pd.read_csv(mapped_csv)
    if not set(TARGET_FEATURES + ("label", "detail_label", "capture_id")).issubset(frame.columns):
        raise ValueError("GeNIS mapped CSV does not have the registered feature/label columns")
    capture_ids = sorted(frame["capture_id"].astype(str).unique())
    if capture_ids != sorted(str(item) for item in transfer.get("capture_ids", [])):
        raise ValueError("GeNIS mapped capture IDs differ from the transfer receipt")
    raw = frame.loc[:, TARGET_FEATURES].to_numpy(dtype=np.float64)
    features = frame["detail_label"].astype(str).to_numpy()
    label_text = frame["label"].astype(str).to_numpy()
    if not np.isfinite(raw).all() or set(np.unique(label_text)) != {"Benign", "Malicious"}:
        raise ValueError("GeNIS mapped target features or labels are invalid")
    scales = np.asarray([float(item["source_maxabs_scale"])
                         for item in transfer["source"]["features"]], dtype=np.float64)
    if [item["source"] for item in transfer["source"]["features"]] != list(SOURCE_TRANSFER_FEATURES):
        raise ValueError("GeNIS source transfer feature order changed")
    x_target = (raw / scales).astype(np.float32)
    y_target = (label_text == "Malicious").astype(np.uint8)
    if len(frame) != int(target_receipt.get("mapped_rows", -1)):
        raise ValueError("GeNIS target row count differs from its transfer receipt")
    return x_target.astype(np.float64), y_target, features, capture_ids


def _top_shap(contributions: np.ndarray, mask: np.ndarray,
              feature_names: tuple[str, ...]) -> dict:
    if not np.any(mask):
        return {"rows": 0, "top_by_mean_abs_raw_margin": []}
    block = contributions[mask, :-1]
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


def _sample_group(mask: np.ndarray, *, seed: int, max_rows: int = 2000) -> np.ndarray:
    """Return deterministic row indices for a bounded, without-replacement SHAP sample."""
    indices = np.flatnonzero(mask)
    if len(indices) <= max_rows:
        return indices
    return np.sort(np.random.default_rng(seed).choice(indices, size=max_rows, replace=False))


def _diagnose_capture(mapped_csv: Path, join_receipt_path: Path, transfer_path: Path,
                      source_transfer: dict, source_models: dict[int, dict],
                      source_x: np.ndarray, source_y: np.ndarray) -> dict:
    transfer = json.loads(Path(transfer_path).read_text(encoding="utf-8"))
    if (transfer.get("dataset") != "GeNIS: GECAD Network Intrusion Scenarios, Zenodo v1.0.0"
            or transfer.get("source", {}).get("source_transfer_receipt_sha256") != source_transfer["_sha256"]):
        raise ValueError("GeNIS scoring receipt does not point to the frozen source transfer receipt")
    x_target, y_target, details, capture_ids = _read_target(mapped_csv, join_receipt_path, transfer)
    source_feature_names = tuple(SOURCE_TRANSFER_FEATURES)
    feature_values = {}
    label_reference = {0: "Benign", 1: "Malicious"}
    for target_name, source_name in TARGET_TO_SOURCE.items():
        idx = source_feature_names.index(source_name)
        source_values = source_x[:, idx]
        target_values = x_target[:, idx]
        feature_values[target_name] = {
            "source_train_vs_all_target_psi": float(psi(source_values, target_values, bins=10)),
            "label_conditional_psi": {},
            "target_quantiles_by_label": {},
            "source_train_quantiles_by_label": {},
        }
        for label in (0, 1):
            source_mask = source_y == label
            target_mask = y_target == label
            if not source_mask.any() or not target_mask.any():
                raise ValueError(f"Missing source or target support for {label_reference[label]}")
            target_group = target_values[target_mask]
            source_group = source_values[source_mask]
            feature_values[target_name]["label_conditional_psi"][label_reference[label]] = float(
                psi(source_group, target_group, bins=10))
            feature_values[target_name]["source_train_quantiles_by_label"][label_reference[label]] = {
                "q01": float(np.quantile(source_group, .01)),
                "q50": float(np.quantile(source_group, .50)),
                "q99": float(np.quantile(source_group, .99)),
            }
            feature_values[target_name]["target_quantiles_by_label"][label_reference[label]] = {
                "q01": float(np.quantile(target_group, .01)),
                "q50": float(np.quantile(target_group, .50)),
                "q99": float(np.quantile(target_group, .99)),
            }
    per_detail_shift = {}
    for detail in sorted(set(details)):
        mask = details == detail
        if np.unique(y_target[mask]).size != 1:
            raise ValueError(f"GeNIS detailed label spans binary classes: {detail}")
        per_detail_shift[detail] = {
            "binary_label": label_reference[int(y_target[mask][0])],
            "support": int(mask.sum()),
            "psi_by_feature": {
                feature: float(psi(source_x[:, j] if y_target[mask][0] == 0 else source_x[source_y == 1, j],
                                   x_target[mask, j], bins=10))
                for j, feature in enumerate(TARGET_FEATURES)
            },
        }
    seed_results = []
    for model_receipt in transfer.get("runs", []):
        seed = int(model_receipt["seed"])
        frozen = source_models.get(seed)
        if frozen is None or model_receipt.get("model_sha256") != frozen["sha256"]:
            raise ValueError(f"GeNIS seed {seed} model hash differs from source transfer receipt")
        model = frozen["booster"]
        scores = np.asarray(model.predict(x_target, num_threads=2), dtype=np.float64)
        threshold = float(model_receipt["threshold"])
        alert = scores >= threshold
        benign, attack = y_target == 0, y_target == 1
        groups = {
            "missed_attack": attack & ~alert,
            "true_positive": attack & alert,
            "false_positive": benign & alert,
            "true_negative": benign & ~alert,
        }
        sample_indices = {
            name: _sample_group(mask, seed=20261217 + seed * 10 + index)
            for index, (name, mask) in enumerate(groups.items())
        }
        all_indices = np.unique(np.concatenate(tuple(sample_indices.values())))
        raw_scores = np.asarray(model.predict(x_target[all_indices], raw_score=True, num_threads=2),
                                dtype=np.float64)
        contrib = np.asarray(model.predict(x_target[all_indices], pred_contrib=True, num_threads=2),
                             dtype=np.float64)
        if contrib.shape != (len(all_indices), len(SOURCE_TRANSFER_FEATURES) + 1):
            raise ValueError("Unexpected GeNIS TreeSHAP contribution shape")
        if not np.allclose(contrib.sum(axis=1), raw_scores, rtol=0, atol=1e-10):
            raise ValueError("GeNIS TreeSHAP contributions do not add to raw model margin")
        tp = int(np.count_nonzero(attack & alert))
        fp = int(np.count_nonzero(benign & alert))
        fn = int(np.count_nonzero(attack & ~alert))
        tn = int(np.count_nonzero(benign & ~alert))
        auc = float(roc_auc_score(y_target, scores))
        ap = float(average_precision_score(y_target, scores))
        saved = model_receipt["test"]
        parity = {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
                  "roc_auc": auc, "average_precision": ap}
        for key, value in parity.items():
            if not np.isclose(value, saved[key], rtol=0, atol=1e-12):
                raise ValueError(f"GeNIS score replay differs from frozen transfer receipt at seed {seed}: {key}")
        seed_results.append({
            "seed": seed,
            "model_sha256": frozen["sha256"],
            "threshold_from_cicids_validation": threshold,
            "score_replay_parity": parity,
            "score_summary": {
                "attack_missed_mean": float(np.mean(scores[attack & ~alert])) if fn else None,
                "attack_detected_mean": float(np.mean(scores[attack & alert])) if tp else None,
                "benign_alert_mean": float(np.mean(scores[benign & alert])) if fp else None,
                "benign_not_alert_mean": float(np.mean(scores[benign & ~alert])) if tn else None,
            },
            "tree_shap": {
                "output_space": "raw margin (log-odds)",
                "sampling": "Deterministic simple random sample without replacement, capped at 2,000 rows per outcome; transfer metrics use all mapped rows.",
                "max_additivity_abs_error": float(np.max(np.abs(contrib.sum(axis=1) - raw_scores))),
                "missed_attack": _top_shap(contrib, np.isin(all_indices, sample_indices["missed_attack"]), SOURCE_TRANSFER_FEATURES),
                "true_positive": _top_shap(contrib, np.isin(all_indices, sample_indices["true_positive"]), SOURCE_TRANSFER_FEATURES),
                "false_positive": _top_shap(contrib, np.isin(all_indices, sample_indices["false_positive"]), SOURCE_TRANSFER_FEATURES),
                "true_negative": _top_shap(contrib, np.isin(all_indices, sample_indices["true_negative"]), SOURCE_TRANSFER_FEATURES),
            },
        })
    return {
        "capture_ids": capture_ids,
        "attack_detail_labels": sorted(set(details[y_target == 1])),
        "transfer_receipt_sha256": sha256(transfer_path),
        "join_receipt_sha256": sha256(join_receipt_path),
        "mapped_csv_sha256": sha256(mapped_csv),
        "target_rows": int(len(y_target)),
        "target_support": {"Benign": int(np.count_nonzero(y_target == 0)),
                           "Malicious": int(np.count_nonzero(y_target == 1))},
        "detail_support": {detail: int(np.count_nonzero(details == detail)) for detail in sorted(set(details))},
        "feature_shift": {
            "method": "source CICIDS train decile bins, 10 bins, half-count smoothing; label-conditional comparisons use source train rows of the same binary class",
            "values": feature_values,
            "ranking_by_target_attack_psi": sorted(
                TARGET_FEATURES,
                key=lambda feature: feature_values[feature]["label_conditional_psi"]["Malicious"],
                reverse=True),
            "per_detail_label": per_detail_shift,
            "limitation": "PSI describes marginal feature distribution shift and is not a test of causality or a correction for extractor differences.",
        },
        "per_seed": seed_results,
    }


def run_diagnostic(source_bundle: Path, source_transfer_path: Path,
                   source_model_dir: Path, capture_inputs: list[tuple[Path, Path, Path]],
                   output_json: Path) -> dict:
    if len(capture_inputs) < 1:
        raise ValueError("Supply at least one GeNIS capture triplet")
    source_transfer_path = Path(source_transfer_path)
    source_transfer = json.loads(source_transfer_path.read_text(encoding="utf-8"))
    if (source_transfer.get("dataset") != "IoT-23 v1"
            or source_transfer.get("capture_id") != "CTU-IoT-Malware-Capture-8-1"
            or source_transfer.get("source", {}).get("dataset") != "CICIDS-2017"
            or source_transfer.get("source", {}).get("threshold", {}).get("validation_max_fpr") != .01
            or source_transfer.get("source", {}).get("parameters", {}).get("seeds") != list(SEEDS)):
        raise ValueError("Source transfer receipt is not the registered five-seed CICIDS recipe")
    source_transfer["_sha256"] = sha256(source_transfer_path)
    source_x, source_y, source_info = _source_training(source_transfer, source_bundle)
    source_models = {}
    for run in source_transfer.get("models", []):
        seed = int(run["seed"])
        path = Path(source_model_dir) / Path(run["model"]["path"]).name
        digest = sha256(path)
        if seed in source_models or digest != run["model"]["sha256"]:
            raise ValueError(f"Frozen source model hash/seed failed: {path}")
        booster = lgb.Booster(model_file=str(path))
        if booster.num_feature() != len(SOURCE_TRANSFER_FEATURES):
            raise ValueError(f"Frozen source model has wrong feature width: {path}")
        source_models[seed] = {"sha256": digest, "booster": booster}
    if tuple(sorted(source_models)) != SEEDS:
        raise ValueError("Frozen source model set must contain seeds 42–46")
    captures = []
    seen_ids = set()
    for mapped_csv, join_receipt, transfer_path in capture_inputs:
        result = _diagnose_capture(Path(mapped_csv), Path(join_receipt), Path(transfer_path),
                                   source_transfer, source_models, source_x, source_y)
        capture_key = "+".join(result["capture_ids"])
        if capture_key in seen_ids:
            raise ValueError(f"Duplicate GeNIS capture run: {capture_key}")
        seen_ids.add(capture_key)
        captures.append(result)
    report = {
        "schema_version": 1,
        "status": "completed_post_score_transfer_shift_diagnostic",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": "GeNIS: GECAD Network Intrusion Scenarios, Zenodo v1.0.0",
        "doi": "10.5281/zenodo.14919237",
        "purpose": "After-fit descriptive feature-shift and TreeSHAP audit of frozen CICIDS→GeNIS transfer results; no target data were used to fit models, select seeds, or tune thresholds.",
        "code_sha256": {
            "genis_shift_diagnostic.py": sha256(Path(__file__)),
            "genis_cicids_transfer.py": sha256(Path(__file__).with_name("genis_cicids_transfer.py")),
            "trustlab_shift_diagnostic.py": sha256(Path(__file__).with_name("trustlab_shift_diagnostic.py")),
        },
        "source": {
            "transfer_receipt_sha256": source_transfer["_sha256"],
            "training_data": source_info,
            "threshold_policy": "per-seed threshold frozen on CICIDS-2017 validation at 1% max FPR",
            "models": {str(seed): source_models[seed]["sha256"] for seed in SEEDS},
        },
        "captures": captures,
        "limitations": [
            "Exploratory capture scenarios were selected after preflight; results are not confirmatory or representative of all GeNIS traffic.",
            "The source rows were CICIDS-2017 train-only rows reconstructed from the exact seed-42 bundle; source test rows were not read.",
            "GeNIS target labels and features come from strict tuple/window joins of CICFlowMeter 4.0 flows to publisher ground-truth windows; this is not a reproduction of HERA flow rows.",
            "CICFlowMeter 4.0 differs from the CICIDS publisher extractor, so observed feature shift can include extractor effects.",
            "Benign background flows are reused across capture runs; do not aggregate their repeated PSI, FPR, or support as independent observations.",
            "PSI and TreeSHAP are descriptive. Neither is causal evidence, an inferential test, a target-threshold selection procedure, or proof of explanation faithfulness.",
            "This diagnostic does not validate E1, Stage 2, a live sensor, or production SLA.",
        ],
    }
    _write_json_new(output_json, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-bundle", type=Path, required=True)
    parser.add_argument("--source-transfer-receipt", type=Path, required=True)
    parser.add_argument("--source-model-dir", type=Path, required=True)
    parser.add_argument("--capture", nargs=3, action="append", required=True,
                        metavar=("MAPPED_CSV", "JOIN_RECEIPT", "TRANSFER_JSON"),
                        help="Repeat once for each capture-run, in mapped/join/scoring order")
    parser.add_argument("--output-json", type=Path, required=True)
    args = parser.parse_args()
    captures = [tuple(Path(item).resolve() for item in group) for group in args.capture]
    report = run_diagnostic(args.source_bundle.resolve(), args.source_transfer_receipt.resolve(),
                            args.source_model_dir.resolve(), captures, args.output_json.resolve())
    print(json.dumps({"status": report["status"], "capture_count": len(report["captures"]),
                      "target_attack_psi_top_feature": {
                          "+".join(item["capture_ids"]): item["feature_shift"]["ranking_by_target_attack_psi"][0]
                          for item in report["captures"]},
                      "output": str(args.output_json.resolve())}, sort_keys=True))


if __name__ == "__main__":
    main()
