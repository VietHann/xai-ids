"""Preflight, then run frozen CICIDS-2017 -> CIC-UNSW-NB15 transfer on Colab."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import tempfile
import time
import urllib.request

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "LOKY_MAX_CPU_COUNT"):
    os.environ.setdefault(_name, "2")

SOURCE_NPZ = Path("/content/cic-unsw-transfer-source.npz")
SOURCE_META = Path("/content/cic-unsw-transfer-source.json")
CSV_PATH = Path("/content/CICFlowMeter_out.csv")
PREFLIGHT = Path("/content/cic-unsw-preflight-inventory.json")
RESULT = Path("/content/cic-unsw-transfer-result.json")
URL = "https://huggingface.co/datasets/bencorn/CIC-UNSW-NB15/resolve/8b5e371bf1cfb32683a958f62acacc6be19b5c58/CICFlowMeter_out.csv"
MIRROR_COMMIT = "8b5e371bf1cfb32683a958f62acacc6be19b5c58"
EXPECTED_BYTES = 1914305081
EXPECTED_SHA256 = "025a94239f29521e154be3a65d65268404d4c58600b66b94a4235eae87dbd8b5"
FEATURES = [
    ("Packet Length Std", "Packet Length Std"),
    ("Total Length of Bwd Packets", "Total Length of Bwd Packet"),
    ("Bwd Packet Length Mean", "Bwd Packet Length Mean"),
    ("Bwd Packet Length Max", "Bwd Packet Length Max"),
    ("Total Length of Fwd Packets", "Total Length of Fwd Packet"),
    ("Packet Length Mean", "Packet Length Mean"),
    ("Max Packet Length", "Packet Length Max"),
]
EXPECTED_CLASSES = {
    "Benign": 3450658,
    "Analysis": 385,
    "Backdoor": 452,
    "DoS": 4467,
    "Exploits": 30951,
    "Fuzzers": 29613,
    "Generic": 4632,
    "Reconnaissance": 16735,
    "Shellcode": 2102,
    "Worms": 246,
}
EXPECTED_TIMESTAMP_DATE_ROWS = {
    "2015-01-22": 1765922,
    "2015-02-17": 498890,
    "2015-02-18": 1275429,
}
SEEDS = [42, 43, 44, 45, 46]
CHUNK = 100000


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path: Path, value: dict) -> None:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite an audit/result artifact: {path}")
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(value, stream, allow_nan=False, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def download() -> str:
    if CSV_PATH.exists():
        digest = sha256(CSV_PATH)
        if CSV_PATH.stat().st_size == EXPECTED_BYTES and digest == EXPECTED_SHA256:
            return digest
        raise ValueError(f"Existing CIC-UNSW file does not match pinned size/hash: {CSV_PATH}")
    temp = CSV_PATH.with_suffix(".csv.partial")
    request = urllib.request.Request(URL, headers={"User-Agent": "xai-ids-research-preflight/1.0"})
    digest = hashlib.sha256()
    size = 0
    with urllib.request.urlopen(request, timeout=180) as response, temp.open("wb") as stream:
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            stream.write(block)
            digest.update(block)
            size += len(block)
        stream.flush()
        os.fsync(stream.fileno())
    if size != EXPECTED_BYTES or digest.hexdigest() != EXPECTED_SHA256:
        temp.unlink(missing_ok=True)
        raise ValueError(f"Pinned CIC-UNSW mirror file size/hash mismatch: bytes={size}; sha256={digest.hexdigest()}")
    temp.replace(CSV_PATH)
    return digest.hexdigest()


def read_source():
    import numpy as np

    if not SOURCE_NPZ.is_file() or not SOURCE_META.is_file():
        raise FileNotFoundError("Upload source NPZ and JSON before running")
    meta = json.loads(SOURCE_META.read_text(encoding="utf-8"))
    if sha256(SOURCE_NPZ) != meta.get("source_npz_sha256"):
        raise ValueError("CICIDS source NPZ hash differs from its lock")
    pairs = [(item["source"], item["target"]) for item in meta.get("features", [])]
    if pairs != FEATURES or meta.get("seeds") != SEEDS:
        raise ValueError("Source recipe differs from the locked features/seeds")
    with np.load(SOURCE_NPZ, allow_pickle=False) as arrays:
        x_train = arrays["X_train"].astype(np.float32, copy=False)
        y_train = arrays["y_train"].astype(np.uint8, copy=False)
        x_val = arrays["X_val"].astype(np.float32, copy=False)
        y_val = arrays["y_val"].astype(np.uint8, copy=False)
        scales = arrays["source_scales"].astype(np.float64, copy=False)
    if (x_train.shape != (meta["rows"]["train"], 7) or y_train.shape != (len(x_train),)
            or x_val.shape != (meta["rows"]["val"], 7) or y_val.shape != (len(x_val),)
            or scales.shape != (7,) or not np.isfinite(x_train).all() or not np.isfinite(x_val).all()
            or not np.isfinite(scales).all() or (scales <= 0).any()
            or set(np.unique(y_train)) != {0, 1} or set(np.unique(y_val)) != {0, 1}):
        raise ValueError("Invalid source CICIDS split arrays")
    return meta, x_train, y_train, x_val, y_val, scales


def inventory_and_verify(expected_sha: str) -> tuple[dict, list[str]]:
    import numpy as np
    import pandas as pd

    header = list(pd.read_csv(CSV_PATH, nrows=0).columns)
    targets = [target for _, target in FEATURES]
    if (len(header) != 84 or len(set(header)) != len(header) or "Label" not in header or "Timestamp" not in header
            or any(name not in header for name in targets)):
        raise ValueError(f"Unexpected CIC-UNSW CICFlowMeter schema: columns={len(header)}")

    rows = benign = attack = 0
    counts = {name: 0 for name in EXPECTED_CLASSES}
    nonfinite = {name: 0 for name in targets}
    capture_dates: dict[str, dict] = {}
    total_chunks = 0
    for block in pd.read_csv(CSV_PATH, usecols=targets + ["Label", "Timestamp"], chunksize=CHUNK,
                             float_precision="round_trip"):
        labels_raw = block["Label"].astype(str).str.strip().to_numpy()
        unknown = sorted(set(labels_raw) - set(EXPECTED_CLASSES))
        if unknown:
            raise ValueError(f"Unknown CIC-UNSW labels: {unknown}")
        names, amounts = np.unique(labels_raw, return_counts=True)
        for name, amount in zip(names.tolist(), amounts.tolist()):
            counts[name] += int(amount)
        values = block[targets].apply(pd.to_numeric, errors="raise").to_numpy(dtype=np.float64)
        bad = ~np.isfinite(values)
        if bad.any():
            per_feature = bad.sum(axis=0)
            for name, amount in zip(targets, per_feature.tolist()):
                nonfinite[name] += int(amount)
        rows += len(block)
        y = (labels_raw != "Benign").astype(np.uint8)
        benign += int(np.count_nonzero(y == 0))
        attack += int(np.count_nonzero(y == 1))
        dates_raw = pd.to_datetime(block["Timestamp"], format="%d/%m/%Y %I:%M:%S %p", errors="raise")
        if dates_raw.isna().any():
            raise ValueError("Missing CIC-UNSW timestamp in full capture inventory")
        dates = dates_raw.dt.strftime("%Y-%m-%d").to_numpy()
        for date in np.unique(dates):
            mask = dates == date
            date_counts = capture_dates.setdefault(str(date), {"rows": 0, "benign": 0, "attack": 0,
                                                                 "class_counts": {name: 0 for name in EXPECTED_CLASSES}})
            date_counts["rows"] += int(mask.sum())
            date_counts["benign"] += int(np.count_nonzero(y[mask] == 0))
            date_counts["attack"] += int(np.count_nonzero(y[mask] == 1))
            day_names, day_amounts = np.unique(labels_raw[mask], return_counts=True)
            for day_name, day_amount in zip(day_names.tolist(), day_amounts.tolist()):
                date_counts["class_counts"][day_name] += int(day_amount)
        total_chunks += 1
        if total_chunks % 5 == 0:
            print(json.dumps({"stage": "inventory_preflight", "chunks": total_chunks,
                              "rows": rows}), flush=True)

    report = {
        "dataset": "CIC-UNSW-NB15 CICFlowMeter_out.csv",
        "mirror_commit": MIRROR_COMMIT,
        "expected_file_bytes": EXPECTED_BYTES,
        "actual_file_bytes": CSV_PATH.stat().st_size,
        "expected_sha256": EXPECTED_SHA256,
        "actual_sha256": expected_sha,
        "sha256_match": expected_sha == EXPECTED_SHA256,
        "rows": rows,
        "benign": benign,
        "attack": attack,
        "class_counts": counts,
        "capture_days": capture_dates,
        "capture_day_count": len(capture_dates),
        "timestamp_date_rows": {date: counts["rows"] for date, counts in capture_dates.items()},
        "expected_publisher_inventory": EXPECTED_CLASSES,
        "nonfinite_selected_features": nonfinite,
        "selected_features_present": True,
        "csv_columns": len(header),
        "chunk_count": total_chunks,
        "inventory_only_no_model_scores": True,
    }
    atomic_json(PREFLIGHT, report)
    print(json.dumps({"stage": "inventory_preflight_complete", **report}, sort_keys=True), flush=True)
    if (rows != sum(EXPECTED_CLASSES.values()) or counts != EXPECTED_CLASSES
            or report["timestamp_date_rows"] != EXPECTED_TIMESTAMP_DATE_ROWS
            or any(nonfinite.values()) or not report["sha256_match"]):
        raise ValueError("CIC-UNSW archive failed exact published inventory/finite-feature preflight; model fitting/scoring not started")
    return report, targets


def threshold_for(y, p, max_fpr=0.01):
    import numpy as np
    from sklearn.metrics import roc_curve

    if (set(np.unique(y)) != {0, 1} or p.shape != y.shape or not np.isfinite(p).all()
            or ((p < 0) | (p > 1)).any()):
        raise ValueError("Invalid source validation labels/probabilities")
    fpr, tpr, thresholds = roc_curve(y, p, drop_intermediate=False)
    candidates = np.flatnonzero((fpr <= max_fpr) & np.isfinite(thresholds))
    if not len(candidates):
        return {"threshold": 2.0, "rule": "no_alert_within_budget", "max_fpr": max_fpr,
                "val_fpr": 0.0, "val_fnr": 1.0}
    i = candidates[np.argmin(thresholds[candidates])]
    return {"threshold": float(thresholds[i]), "rule": "min_threshold_within_max_fpr",
            "max_fpr": float(max_fpr), "val_fpr": float(fpr[i]), "val_fnr": float(1 - tpr[i])}


def metrics(y, p, threshold, labels):
    import numpy as np
    from sklearn.metrics import average_precision_score, roc_auc_score

    alert = p >= threshold
    normal, attack = y == 0, y == 1
    fp = int(np.count_nonzero(alert & normal))
    fn = int(np.count_nonzero(~alert & attack))
    tn, tp = int(normal.sum()) - fp, int(attack.sum()) - fn
    f1den = 2 * tp + fp + fn
    class_metrics = {}
    for index, name in enumerate(EXPECTED_CLASSES):
        if name == "Benign":
            continue
        mask = labels == index
        support = int(mask.sum())
        missed = int(np.count_nonzero(mask & ~alert))
        class_metrics[name] = {"support": support, "fn": missed,
                               "tp": support - missed, "fnr": missed / support if support else None,
                               "recall": (support - missed) / support if support else None}
    z = 1.959963984540054
    rate, n = fp / int(normal.sum()), int(normal.sum())
    den = 1 + z*z/n
    center = (rate + z*z/(2*n))/den
    half = z*math.sqrt((rate*(1-rate)+z*z/(4*n))/n)/den
    return {
        "n_normal": int(normal.sum()), "n_attack": int(attack.sum()), "tn": tn, "fp": fp,
        "fn": fn, "tp": tp, "fpr": rate, "fnr": fn / int(attack.sum()),
        "recall": tp / int(attack.sum()), "precision": tp/(tp+fp) if tp+fp else None,
        "f1": 2*tp/f1den if f1den else 0.0,
        "roc_auc": float(roc_auc_score(y, p)),
        "average_precision": float(average_precision_score(y, p)),
        "fpr_wilson_95_row_level": [max(0.0, center-half), min(1.0, center+half)],
        "attack_classes": class_metrics,
    }


def run():
    import lightgbm as lgb
    import numpy as np
    import pandas as pd
    from lightgbm import LGBMClassifier
    from sklearn.metrics import average_precision_score, roc_auc_score

    if RESULT.exists() or PREFLIGHT.exists():
        raise FileExistsError("Refusing to replace an earlier CIC-UNSW receipt")
    source_meta, x_train, y_train, x_val, y_val, scales = read_source()
    csv_sha = download()
    inventory, targets = inventory_and_verify(csv_sha)

    models, training = [], []
    for seed in SEEDS:
        model = LGBMClassifier(n_estimators=1000, class_weight="balanced", random_state=seed,
                               n_jobs=2, verbose=-1, deterministic=True, force_col_wise=True)
        start = time.perf_counter()
        model.fit(x_train, y_train, eval_set=[(x_val, y_val)], eval_metric="binary_logloss",
                  callbacks=[lgb.early_stopping(50, verbose=False)])
        seconds = time.perf_counter() - start
        probabilities = np.asarray(model.predict_proba(x_val), dtype=np.float64)
        if probabilities.shape != (len(y_val), 2) or list(model.classes_) != [0, 1]:
            raise ValueError("Invalid CICIDS validation probabilities/class order")
        threshold = threshold_for(y_val, probabilities[:, 1], 0.01)
        models.append(model)
        training.append({"seed": seed, "best_iteration": int(model.best_iteration_),
                         "training_seconds": seconds, "threshold": threshold,
                         "validation_roc_auc": float(roc_auc_score(y_val, probabilities[:, 1])),
                         "validation_average_precision": float(average_precision_score(y_val, probabilities[:, 1]))})
        print(json.dumps({"stage": "source_fit", "seed": seed,
                          "best_iteration": int(model.best_iteration_),
                          "validation_fpr": threshold["val_fpr"],
                          "validation_fnr": threshold["val_fnr"]}), flush=True)

    n_rows = int(inventory["rows"])
    y_all = np.empty(n_rows, dtype=np.uint8)
    label_ids = np.empty(n_rows, dtype=np.uint8)
    capture_ids = np.empty(n_rows, dtype=np.uint8)
    probs = np.empty((len(models), n_rows), dtype=np.float32)
    code = {name: index for index, name in enumerate(EXPECTED_CLASSES)}
    date_codes = {name: index for index, name in enumerate(sorted(inventory["capture_days"]))}
    date_names = {value: key for key, value in date_codes.items()}
    inference = np.zeros(len(models), dtype=np.float64)
    offset = chunk_no = 0
    for block in pd.read_csv(CSV_PATH, usecols=targets + ["Label", "Timestamp"], chunksize=CHUNK,
                             float_precision="round_trip"):
        names = block["Label"].astype(str).str.strip().to_numpy()
        y = (names != "Benign").astype(np.uint8)
        xraw = block[targets].apply(pd.to_numeric, errors="raise").to_numpy(dtype=np.float64)
        if not np.isfinite(xraw).all():
            raise ValueError(f"Non-finite target features in scoring chunk {chunk_no}")
        x = (xraw / scales).astype(np.float32)
        if not np.isfinite(x).all():
            raise ValueError(f"Non-finite source-scaled target features in chunk {chunk_no}")
        stop = offset + len(block)
        y_all[offset:stop] = y
        label_ids[offset:stop] = np.fromiter((code[name] for name in names), dtype=np.uint8, count=len(names))
        dates_raw = pd.to_datetime(block["Timestamp"], format="%d/%m/%Y %I:%M:%S %p", errors="raise")
        dates = dates_raw.dt.strftime("%Y-%m-%d").to_numpy()
        capture_ids[offset:stop] = np.fromiter((date_codes[date] for date in dates), dtype=np.uint8, count=len(dates))
        for i, model in enumerate(models):
            start = time.perf_counter()
            p = np.asarray(model.predict_proba(x), dtype=np.float64)
            inference[i] += time.perf_counter() - start
            if p.shape != (len(block), 2) or not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
                raise ValueError(f"Invalid target probabilities in chunk {chunk_no}")
            probs[i, offset:stop] = p[:, 1]
        offset = stop
        chunk_no += 1
        if chunk_no % 5 == 0:
            print(json.dumps({"stage": "external_score", "chunks": chunk_no, "rows": offset,
                              "rows_expected": n_rows}), flush=True)
    if offset != n_rows:
        raise ValueError(f"Target score row count changed after inventory: {offset} != {n_rows}")

    runs = []
    for i, (seed, fit, model) in enumerate(zip(SEEDS, training, models)):
        p = probs[i].astype(np.float64)
        test = metrics(y_all, p, fit["threshold"]["threshold"], label_ids)
        by_day = {}
        for day_id, day in date_names.items():
            mask = capture_ids == day_id
            by_day[day] = {"support": int(mask.sum()),
                           "normal_support": int(np.count_nonzero(y_all[mask] == 0)),
                           "attack_support": int(np.count_nonzero(y_all[mask] == 1)),
                           **metrics(y_all[mask], p[mask], fit["threshold"]["threshold"], label_ids[mask])}
        runs.append({**fit, "test": test, "test_by_calendar_date": by_day,
                     "test_inference_seconds": float(inference[i]),
                     "test_inference_rows_per_second": n_rows / float(inference[i])})
        print(json.dumps({"stage": "seed_complete", "seed": seed,
                          "test_fpr": test["fpr"], "test_fnr": test["fnr"],
                          "test_roc_auc": test["roc_auc"]}), flush=True)

    metric_names = ("fpr", "fnr", "f1", "roc_auc", "average_precision", "precision", "recall",
                    "training_seconds", "test_inference_seconds", "test_inference_rows_per_second")
    summary = {}
    for metric in metric_names:
        values = [run["test"].get(metric) if metric in run["test"] else run.get(metric) for run in runs]
        summary[metric] = {"mean": statistics.mean(values), "sample_sd": statistics.stdev(values), "n": len(values)}
    day_summary = {}
    for day in date_codes:
        day_summary[day] = {}
        for metric in ("fpr", "fnr", "recall", "f1", "roc_auc", "average_precision"):
            values = [run["test_by_calendar_date"][day][metric] for run in runs]
            day_summary[day][metric] = {"mean": statistics.mean(values),
                                        "sample_sd": statistics.stdev(values), "n": len(values)}
    summary["test_fpr_wilson_95_row_level"] = {
        "lower_mean": statistics.mean([r["test"]["fpr_wilson_95_row_level"][0] for r in runs]),
        "upper_mean": statistics.mean([r["test"]["fpr_wilson_95_row_level"][1] for r in runs]),
        "interpretation": "row-level interval; flows from a two-day capture are dependent",
    }
    versions = {}
    for package in ("numpy", "pandas", "scikit-learn", "lightgbm"):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    try:
        import torch
        gpu = [torch.cuda.get_device_name(0)] if torch.cuda.is_available() else []
    except Exception:
        gpu = []
    result = {
        "schema_version": 1,
        "dataset": "CIC-UNSW-NB15 CICFlowMeter_out.csv",
        "scope": "supplementary external transfer diagnostic; not an E1 denominator run",
        "provenance": {"official_publisher": "Canadian Institute for Cybersecurity, University of New Brunswick",
                       "official_page": "https://www.unb.ca/cic/datasets/cic-unsw-nb15.html",
                       "download_source": "pinned public Hugging Face mirror",
                       "mirror_repo": "bencorn/CIC-UNSW-NB15", "mirror_commit": MIRROR_COMMIT,
                       "file": "CICFlowMeter_out.csv", "file_bytes": EXPECTED_BYTES,
                       "file_sha256": csv_sha, "publisher_inventory_match": True,
                       "academic_use": "UNSW page grants academic research use with citation; commercial use requires author agreement"},
        "source": {"dataset": source_meta["dataset"], "bundle_sha256": source_meta["source_bundle_sha256"],
                   "source_transform_sha256": source_meta["source_transform_sha256"],
                   "source_data_sha256": source_meta["source_data_sha256"], "seed_bundle": 42,
                   "source_test_used": False, "train_rows": len(x_train), "val_rows": len(x_val),
                   "train_attack_rows": int(y_train.sum()), "val_attack_rows": int(y_val.sum()),
                   "features": source_meta["features"]},
        "protocol": {"seeds": SEEDS, "model": "LightGBM", "n_estimators": 1000,
                     "class_weight": "balanced", "early_stopping_rounds": 50,
                     "early_stopping_metric": "binary_logloss", "threshold_fpr_budget": 0.01,
                     "threshold_source": "CICIDS-2017 validation only, per seed",
                     "external_threshold_tuning": False, "external_rows_used_for_fit": False,
                     "binary_labels": {"Benign": 0, "all other registered attack categories": 1},
                     "target_rows": n_rows, "target_normal_rows": int((y_all == 0).sum()),
                     "target_attack_rows": int((y_all == 1).sum()), "target_class_counts": inventory["class_counts"]},
        "preflight": inventory,
        "runs": runs, "summary_mean_sample_sd": summary,
        "summary_by_calendar_date_mean_sample_sd": day_summary,
        "runtime": {"python": sys.version, "platform": platform.platform(), "packages": versions,
                    "gpu_devices": gpu,
                    "compute_note": "LightGBM ran on Colab CPU threads; accelerator was allocated but not used by this model"},
        "limitations": [
            "Supplementary transfer result, excluded from the E1 primary denominator.",
            "UNB describes the raw traffic as collected over two days, while the published flow Timestamp spans three calendar dates; those dates are reported separately and are not assumed to be capture/session partitions.",
            "The CICFlowMeter_out.csv file contains CICFlowMeter-derived features, but exporter/version differences remain a domain-shift factor.",
            "The external file was used only after exact SHA-256, row-count, class-count, label, schema and finite-feature checks.",
            "CICIDS-2017 source uses an existing row-random prepared split; source test rows were not loaded.",
        ],
    }
    atomic_json(RESULT, result)
    print(json.dumps({"complete": True, "result": str(RESULT), "rows": n_rows,
                      "file_sha256": csv_sha,
                      "summary": {name: summary[name] for name in ("fpr", "fnr", "roc_auc", "average_precision")}}, indent=2), flush=True)


if __name__ == "__main__":
    run()
