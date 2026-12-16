"""CICIDS-2017 source-only Stage 1 transfer to mapped IoT-23 PCAP flows."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
import tempfile
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import average_precision_score, roc_auc_score

from threshold_audit import operating_point, select_threshold


SEEDS = (42, 43, 44, 45, 46)
MAX_FPR = 0.01
SOURCE_FEATURES = (
    "Packet Length Std",
    "Total Length of Bwd Packets",
    "Bwd Packet Length Mean",
    "Bwd Packet Length Max",
    "Total Length of Fwd Packets",
    "Packet Length Mean",
    "Max Packet Length",
)
TARGET_FEATURES = (
    "Packet Length Std",
    "Total Length of Bwd Packet",
    "Bwd Packet Length Mean",
    "Bwd Packet Length Max",
    "Total Length of Fwd Packet",
    "Packet Length Mean",
    "Packet Length Max",
)
MODEL_PARAMS = {
    "n_estimators": 1000,
    "class_weight": "balanced",
    "verbosity": -1,
    "n_jobs": 2,
    "deterministic": True,
    "force_col_wise": True,
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json_new(path: Path, payload: dict) -> None:
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite earlier IoT-23 result: {path}")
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


def load_source(source_npz: Path, source_manifest: Path) -> tuple[dict, dict]:
    manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    if (manifest.get("dataset") != "CICIDS-2017"
            or manifest.get("source_npz_sha256") != sha256(source_npz)
            or manifest.get("source_split") != "existing seed-42 CICIDS-2017 train/validation only; source test not loaded"
            or [item.get("source") for item in manifest.get("features", [])] != list(SOURCE_FEATURES)
            or manifest.get("seeds") != list(SEEDS)):
        raise ValueError("CICIDS source NPZ or manifest identity does not match the registered recipe")
    with np.load(source_npz, allow_pickle=False) as source:
        arrays = {name: np.asarray(source[name]) for name in
                  ("X_train", "y_train", "X_val", "y_val", "source_scales")}
    x_train = arrays["X_train"].astype(np.float32, copy=False)
    y_train = arrays["y_train"].astype(np.uint8, copy=False)
    x_val = arrays["X_val"].astype(np.float32, copy=False)
    y_val = arrays["y_val"].astype(np.uint8, copy=False)
    scales = arrays["source_scales"].astype(np.float64, copy=False)
    if (x_train.ndim != 2 or x_val.ndim != 2 or x_train.shape[1] != len(SOURCE_FEATURES)
            or x_val.shape[1] != len(SOURCE_FEATURES) or scales.shape != (len(SOURCE_FEATURES),)
            or len(y_train) != len(x_train) or len(y_val) != len(x_val)
            or not np.isfinite(x_train).all() or not np.isfinite(x_val).all()
            or not np.isfinite(scales).all() or (scales <= 0).any()
            or set(np.unique(y_train)) != {0, 1} or set(np.unique(y_val)) != {0, 1}):
        raise ValueError("Invalid CICIDS source-only fit/validation arrays")
    return manifest, {"X_train": x_train, "y_train": y_train, "X_val": x_val,
                      "y_val": y_val, "scales": scales}


def read_target(mapped_csv: Path, scales: np.ndarray) -> dict:
    frame = pd.read_csv(mapped_csv)
    required = set(TARGET_FEATURES) | {"label", "detail_label", "zeek_uid_count"}
    if not required.issubset(frame.columns):
        raise ValueError("Mapped IoT-23 CSV lacks required seven-feature join columns")
    values = frame.loc[:, TARGET_FEATURES].to_numpy(dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError("Mapped IoT-23 target features contain non-finite values")
    labels = frame["label"].astype(str).to_numpy()
    if not set(np.unique(labels)) <= {"Benign", "Malicious"} or set(np.unique(labels)) != {"Benign", "Malicious"}:
        raise ValueError("Mapped IoT-23 target must contain both Benign and Malicious rows")
    details = frame["detail_label"].astype(str).to_numpy()
    y = (labels == "Malicious").astype(np.uint8)
    x = (values / scales).astype(np.float32)
    if not np.isfinite(x).all():
        raise ValueError("Scaled IoT-23 target has non-finite values")
    return {"X": x, "y": y, "labels": labels, "details": details,
            "rows": len(frame), "source_uid_count": frame["zeek_uid_count"].astype(int)}


def target_metrics(y: np.ndarray, scores: np.ndarray, threshold: float,
                   labels: np.ndarray, details: np.ndarray) -> dict:
    predicted_alert = scores >= threshold
    result = {
        **operating_point(y, scores, threshold),
        "threshold": float(threshold),
        "roc_auc": float(roc_auc_score(y, scores)),
        "average_precision": float(average_precision_score(y, scores)),
        "per_capture_label": {},
    }
    for detail in sorted(set(details)):
        mask = details == detail
        support = int(mask.sum())
        is_benign = bool(np.all(labels[mask] == "Benign"))
        if is_benign:
            fp = int(np.count_nonzero(predicted_alert[mask]))
            result["per_capture_label"][detail] = {
                "binary_label": "Benign", "support": support,
                "false_positive": fp, "fpr": fp / support,
            }
        else:
            tp = int(np.count_nonzero(predicted_alert[mask]))
            result["per_capture_label"][detail] = {
                "binary_label": "Malicious", "support": support,
                "true_positive": tp, "false_negative": support - tp,
                "recall": tp / support, "fnr": (support - tp) / support,
            }
    return result


def run_transfer(mapped_csv: Path, mapping_receipt: Path, source_npz: Path,
                 source_manifest: Path, output_json: Path, model_dir: Path) -> dict:
    mapped_csv, mapping_receipt = Path(mapped_csv), Path(mapping_receipt)
    source_npz, source_manifest = Path(source_npz), Path(source_manifest)
    output_json, model_dir = Path(output_json), Path(model_dir)
    if output_json.exists() or model_dir.exists():
        raise FileExistsError("Refusing to overwrite an earlier IoT-23 run or model directory")
    mapping = json.loads(mapping_receipt.read_text(encoding="utf-8"))
    if (mapping.get("dataset") != "IoT-23 v1"
            or mapping.get("extraction", {}).get("mapped_csv", {}).get("sha256") != sha256(mapped_csv)
            or mapping.get("extraction", {}).get("mapped_csv", {}).get("bytes") != mapped_csv.stat().st_size
            or mapping.get("extraction", {}).get("cfm_feature_count") < len(TARGET_FEATURES)):
        raise ValueError("IoT-23 mapped CSV differs from its label-join receipt")
    source_meta, source = load_source(source_npz, source_manifest)
    target = read_target(mapped_csv, source["scales"])
    if target["rows"] != mapping["extraction"]["mapped_rows"]:
        raise ValueError("Mapped CSV row count differs from the join receipt")

    model_dir.mkdir(parents=True)
    results = []
    for seed in SEEDS:
        model = lgb.LGBMClassifier(**MODEL_PARAMS, random_state=seed)
        fit_start = time.perf_counter()
        model.fit(
            source["X_train"], source["y_train"],
            eval_set=[(source["X_val"], source["y_val"])],
            eval_metric="binary_logloss",
            callbacks=[lgb.early_stopping(50, verbose=False)],
        )
        train_seconds = time.perf_counter() - fit_start
        val_scores = model.predict_proba(source["X_val"], num_threads=2)[:, 1]
        cutoff = select_threshold(source["y_val"], val_scores, MAX_FPR)
        if cutoff["val_fpr"] > MAX_FPR + 1e-12:
            raise ValueError("Source validation cutoff exceeds the registered FPR cap")

        inference_start = time.perf_counter()
        target_scores = model.predict_proba(target["X"], num_threads=2)[:, 1]
        inference_seconds = time.perf_counter() - inference_start
        model_path = model_dir / f"cicids-source-seed{seed}.txt"
        model.booster_.save_model(str(model_path))
        val_point = operating_point(source["y_val"], val_scores, cutoff["threshold"])
        results.append({
            "seed": seed,
            "best_iteration": int(model.best_iteration_),
            "training_seconds": train_seconds,
            "target_inference_seconds": inference_seconds,
            "target_ms_per_flow": 1000 * inference_seconds / target["rows"],
            "source_validation": {
                **val_point,
                "threshold": float(cutoff["threshold"]),
                "roc_auc": float(roc_auc_score(source["y_val"], val_scores)),
                "average_precision": float(average_precision_score(source["y_val"], val_scores)),
            },
            "target": target_metrics(target["y"], target_scores, cutoff["threshold"],
                                     target["labels"], target["details"]),
            "model": {"path": str(model_path), "sha256": sha256(model_path)},
        })

    summary = {}
    for metric in ("fpr", "fnr", "recall", "roc_auc", "average_precision"):
        values = [float(result["target"][metric]) for result in results]
        summary[metric] = {"mean": float(np.mean(values)),
                           "sd_sample": float(np.std(values, ddof=1))}
    summary["target_ms_per_flow"] = {
        "mean": float(np.mean([result["target_ms_per_flow"] for result in results])),
        "sd_sample": float(np.std([result["target_ms_per_flow"] for result in results], ddof=1)),
    }

    report = {
        "schema_version": 1,
        "status": "completed_external_stage1_capture_transfer",
        "dataset": "IoT-23 v1",
        "capture_id": mapping["capture_id"],
        "scope": "supplementary CICIDS-2017 source-only Stage 1 transfer to an independent IoT-23 capture; excluded from E1 denominator",
        "source": {
            "dataset": "CICIDS-2017",
            "split": source_meta["source_split"],
            "bundle_sha256": source_meta["source_bundle_sha256"],
            "source_npz_sha256": sha256(source_npz),
            "source_manifest_sha256": sha256(source_manifest),
            "features": [{"source": s, "target": t, "source_maxabs_scale": float(scale)}
                         for s, t, scale in zip(SOURCE_FEATURES, TARGET_FEATURES,
                                                source["scales"].tolist())],
            "model": "LightGBM binary Normal/Attack",
            "parameters": {**MODEL_PARAMS, "early_stopping_metric": "binary_logloss",
                           "early_stopping_rounds": 50, "seeds": list(SEEDS)},
            "threshold": {"validation_max_fpr": MAX_FPR,
                          "selection_source": "CICIDS-2017 validation only"},
        },
        "target": {
            "pcap_sha256": mapping["source_files"]["pcap"]["sha256"],
            "zeek_log_sha256": mapping["source_files"]["zeek_conn_log_labeled"]["sha256"],
            "cicflowmeter_csv_sha256": mapping["source_files"]["cicflowmeter_csv"]["sha256"],
            "join_receipt_sha256": sha256(mapping_receipt),
            "mapped_csv_sha256": sha256(mapped_csv),
            "mapped_rows": target["rows"],
            "binary_support": {label: int((target["labels"] == label).sum())
                               for label in ("Benign", "Malicious")},
            "detail_support": {detail: int((target["details"] == detail).sum())
                               for detail in sorted(set(target["details"]))},
            "zeek_uids_per_cfm_flow": dict(Counter(target["source_uid_count"].astype(str))),
        },
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
                    "lightgbm": lgb.__version__, "hardware": "local Docker CPU; 2 threads"},
        "code_sha256": {"iot23_transfer.py": sha256(Path(__file__)),
                        "threshold_audit.py": sha256(Path(__file__).with_name("threshold_audit.py"))},
        "models": results,
        "mean_sd_across_seeds": summary,
        "limitations": [
            "This is a supplementary external transfer and is not added to the three-source E1 denominator.",
            "The 7-feature LightGBM models are fitted only on CICIDS-2017 train and validation; target labels are used only to calculate post-fit metrics.",
            "The IoT-23 flow map is a conservative label-homogeneous interval alignment, not a one-to-one reproduction of all publisher Zeek rows.",
            "Only C&C attack flows have meaningful support in this capture after mapping; other attack families are absent or too sparse.",
            "This transfer does not evaluate the 15-feature CICIDS E1 checkpoint, Stage 2, packet-structural perturbation, or production operation.",
        ],
    }
    write_json_new(output_json, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapped-csv", type=Path, required=True)
    parser.add_argument("--mapping-receipt", type=Path, required=True)
    parser.add_argument("--source-npz", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    args = parser.parse_args()
    report = run_transfer(args.mapped_csv, args.mapping_receipt, args.source_npz,
                          args.source_manifest, args.output_json, args.model_dir)
    print(json.dumps({"capture_id": report["capture_id"],
                      "mapped_rows": report["target"]["mapped_rows"],
                      "support": report["target"]["binary_support"],
                      "mean_sd_across_seeds": report["mean_sd_across_seeds"],
                      "output": str(args.output_json)}, sort_keys=True))


if __name__ == "__main__":
    main()
