"""Version-locked CICIDS-2017 -> CIC-ToN-IoT binary Stage 1 transfer audit."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import tempfile
import time
import zipfile

import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import average_precision_score, roc_auc_score

from threshold_audit import operating_point, select_threshold


ARCHIVE_BYTES = 565_356_342
ARCHIVE_SHA256 = "d3f6b20242d1dbcedeb740f357bf4b231391548f45eb74872b4d261acaaf7245"
CSV_MEMBER = "a40a412453292fe6_MOHANAD_A4706/data/CIC-ToN-IoT.csv"
CSV_BYTES = 2_989_504_284
CSV_CRC32 = "4d337eaf"
CSV_SHA1 = "5a1e5954512212b4511adbd60ba509bd5d19fc5c"
CSV_SHA256 = "545ce5ea0554c4dd7998df8bf2e84cd5a4139a4bff8af8b0f3b6a459d50610ba"
FEATURE_MAP = {
    "Packet Length Std": "Pkt Len Std",
    "Total Length of Bwd Packets": "TotLen Bwd Pkts",
    "Bwd Packet Length Mean": "Bwd Pkt Len Mean",
    "Bwd Packet Length Max": "Bwd Pkt Len Max",
    "Total Length of Fwd Packets": "TotLen Fwd Pkts",
    "Packet Length Mean": "Pkt Len Mean",
    "Max Packet Length": "Pkt Len Max",
}
CLASS_COUNTS = {
    "Benign": 2_515_236,
    "Backdoor": 27_145,
    "DoS": 145,
    "DDoS": 202,
    "Injection": 277_696,
    "MITM": 517,
    "Password": 340_208,
    "Ransomware": 5_098,
    "Scanning": 36_205,
    "XSS": 2_149_308,
}
LABELS_BY_FOLDED = {name.casefold(): name for name in CLASS_COUNTS}
TARGET_ROWS = sum(CLASS_COUNTS.values())
SEEDS = (42, 43, 44, 45, 46)
MAX_FPR = 0.01


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_archive(path: Path) -> dict:
    path = Path(path)
    if path.stat().st_size != ARCHIVE_BYTES or file_sha256(path) != ARCHIVE_SHA256:
        raise ValueError("CIC-ToN-IoT archive size or SHA-256 differs from the pinned UQ RDM artifact")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or CSV_MEMBER not in names:
            raise ValueError("CIC-ToN-IoT archive member inventory is invalid")
        info = archive.getinfo(CSV_MEMBER)
        if info.file_size != CSV_BYTES or f"{info.CRC:08x}" != CSV_CRC32:
            raise ValueError("CIC-ToN-IoT CSV size or ZIP CRC differs from the pinned receipt")
        sha1 = hashlib.sha1()
        sha256 = hashlib.sha256()
        size = 0
        with archive.open(CSV_MEMBER) as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                sha1.update(block)
                sha256.update(block)
                size += len(block)
        if (size != CSV_BYTES or sha1.hexdigest() != CSV_SHA1
                or sha256.hexdigest() != CSV_SHA256):
            raise ValueError("CIC-ToN-IoT CSV digest or size differs from the pinned receipt")
    return {
        "archive_bytes": ARCHIVE_BYTES,
        "archive_sha256": ARCHIVE_SHA256,
        "archive_member": CSV_MEMBER,
        "csv_bytes": CSV_BYTES,
        "csv_crc32": CSV_CRC32,
        "csv_bagit_sha1": CSV_SHA1,
        "csv_sha256": CSV_SHA256,
        "archive_members": len(names),
    }


def read_target(path: Path, scales: np.ndarray, *, chunksize: int = 100_000) -> dict:
    """Read and validate the locked external artifact; never fit on its labels."""
    import zlib

    path = Path(path)
    provenance = verify_archive(path)
    x_parts, y_parts, class_parts = [], [], []
    observed = {name: 0 for name in CLASS_COUNTS}
    rows = 0
    features = list(FEATURE_MAP.values())
    with zipfile.ZipFile(path) as archive, archive.open(CSV_MEMBER) as raw:
        text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
        header = [value.strip() for value in next(csv.reader(text))]
        if len(header) != 85 or len(header) != len(set(header)):
            raise ValueError("CIC-ToN-IoT header is not the pinned 83-feature plus label schema")
        if not set(features + ["Label", "Attack"]).issubset(header):
            raise ValueError("CIC-ToN-IoT missing a pre-registered feature or label column")
        reader = pd.read_csv(
            text, names=header, usecols=features + ["Label", "Attack"], chunksize=chunksize,
            float_precision="round_trip",
        )
        for chunk in reader:
            raw_names = chunk["Attack"].astype(str).str.strip().to_numpy()
            folded = np.char.lower(raw_names.astype(str))
            canonical = np.asarray([LABELS_BY_FOLDED.get(name, "") for name in folded], dtype=object)
            if np.any(canonical == ""):
                raise ValueError("Unknown CIC-ToN-IoT Attack label")
            numeric = pd.to_numeric(chunk["Label"], errors="raise").to_numpy(dtype=np.float64)
            if (not np.isfinite(numeric).all() or not np.isin(numeric, [0, 1]).all()
                    or not np.array_equal(numeric.astype(np.uint8), (canonical != "Benign").astype(np.uint8))):
                raise ValueError("CIC-ToN-IoT numeric Label disagrees with Attack class")
            x = chunk[features].apply(pd.to_numeric, errors="raise").to_numpy(dtype=np.float64)
            if not np.isfinite(x).all():
                raise ValueError("Non-finite pre-registered CIC-ToN-IoT feature")
            scaled = np.asarray(x / scales.reshape(1, -1), dtype=np.float32, order="C")
            y = numeric.astype(np.uint8)
            classes, amounts = np.unique(canonical, return_counts=True)
            for name, amount in zip(classes.tolist(), amounts.tolist()):
                observed[name] += int(amount)
            x_parts.append(scaled)
            y_parts.append(y)
            class_parts.append(canonical)
            rows += len(y)
        if text.read(1):
            raise ValueError("CIC-ToN-IoT CSV reader did not consume the full archive member")
    if rows != TARGET_ROWS or observed != CLASS_COUNTS:
        raise ValueError("CIC-ToN-IoT inventory differs from the official UQ v4 inventory")
    return {
        "X": np.concatenate(x_parts),
        "y": np.concatenate(y_parts),
        "classes": np.concatenate(class_parts),
        "class_counts": observed,
        "rows": rows,
        "provenance": provenance,
    }


def _metrics(y: np.ndarray, scores: np.ndarray, threshold: float, classes: np.ndarray) -> dict:
    point = operating_point(y, scores, threshold)
    result = {
        **point,
        "threshold": float(threshold),
        "roc_auc": float(roc_auc_score(y, scores)),
        "average_precision": float(average_precision_score(y, scores)),
        "per_attack_family": {},
    }
    alert = scores >= threshold
    for name in CLASS_COUNTS:
        mask = classes == name
        support = int(mask.sum())
        if not support:
            raise ValueError(f"CIC-ToN-IoT class has zero support: {name}")
        if name == "Benign":
            fp = int(np.count_nonzero(alert[mask]))
            result["per_attack_family"][name] = {
                "support": support,
                "false_positive": fp,
                "fpr": fp / support,
            }
        else:
            tp = int(np.count_nonzero(alert[mask]))
            result["per_attack_family"][name] = {
                "support": support,
                "true_positive": tp,
                "fn": support - tp,
                "recall": tp / support,
                "fnr": (support - tp) / support,
            }
    return result


def _write_new_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False,
                                     encoding="utf-8") as stream:
        temp = Path(stream.name)
        try:
            json.dump(payload, stream, indent=2, sort_keys=True, allow_nan=False)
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


def run_transfer(archive: Path, source_npz: Path, source_manifest: Path,
                 output_path: Path, *, download_metadata: dict | None = None) -> dict:
    """Train source-only models and score the external target at frozen thresholds."""
    archive, source_npz, source_manifest = map(Path, (archive, source_npz, source_manifest))
    output_path = Path(output_path)
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite an earlier CIC-ToN-IoT result: {output_path}")
    manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    if (manifest.get("dataset") != "CICIDS-2017"
            or manifest.get("source_npz_sha256") != file_sha256(source_npz)
            or manifest.get("source_split") != "existing seed-42 CICIDS-2017 train/validation only; source test not loaded"
            or len(manifest.get("features", [])) != len(FEATURE_MAP)):
        raise ValueError("CIC-ToN-IoT transfer source array or manifest identity mismatch")
    with np.load(source_npz, allow_pickle=False) as source:
        x_train = np.asarray(source["X_train"], dtype=np.float32)
        y_train = np.asarray(source["y_train"], dtype=np.uint8)
        x_val = np.asarray(source["X_val"], dtype=np.float32)
        y_val = np.asarray(source["y_val"], dtype=np.uint8)
        scales = np.asarray(source["source_scales"], dtype=np.float64)
    expected_features = [
        {"source": source_name, "target": target_name, "source_maxabs_scale": float(scale)}
        for (source_name, target_name), scale in zip(FEATURE_MAP.items(), scales.tolist())
    ]
    if (manifest.get("features") != expected_features
            or manifest.get("rows") != {"train": len(y_train), "val": len(y_val)}
            or manifest.get("attack_rows") != {"train": int(y_train.sum()), "val": int(y_val.sum())}):
        raise ValueError("CICIDS-2017 source split, features, or train-fitted scales differ from its receipt")
    if (x_train.ndim != 2 or x_val.ndim != 2 or x_train.shape[1] != len(FEATURE_MAP)
            or x_val.shape[1] != len(FEATURE_MAP) or len(scales) != len(FEATURE_MAP)
            or not np.isfinite(x_train).all() or not np.isfinite(x_val).all()
            or not np.isfinite(scales).all() or (scales <= 0).any()
            or set(np.unique(y_train)) != {0, 1} or set(np.unique(y_val)) != {0, 1}):
        raise ValueError("Invalid CICIDS-2017 source training/validation arrays")

    target = read_target(archive, scales)
    results = []
    for seed in SEEDS:
        start = time.perf_counter()
        model = lgb.LGBMClassifier(
            n_estimators=1000, class_weight="balanced", random_state=seed,
            verbosity=-1, n_jobs=2, deterministic=True, force_col_wise=True,
        )
        model.fit(
            x_train, y_train, eval_set=[(x_val, y_val)], eval_metric="binary_logloss",
            callbacks=[lgb.early_stopping(50, verbose=False)],
        )
        train_seconds = time.perf_counter() - start
        val_scores = model.predict_proba(x_val, num_threads=2)[:, 1]
        cutoff = select_threshold(y_val, val_scores, MAX_FPR)
        if cutoff["val_fpr"] > MAX_FPR + 1e-12:
            raise ValueError("Source validation threshold exceeded the registered FPR budget")
        start_score = time.perf_counter()
        target_scores = model.predict_proba(target["X"], num_threads=2)[:, 1]
        score_seconds = time.perf_counter() - start_score
        results.append({
            "seed": seed,
            "best_iteration": int(model.best_iteration_),
            "train_seconds": train_seconds,
            "target_inference_seconds": score_seconds,
            "threshold_selection_source": "CICIDS-2017 validation only",
            "threshold": cutoff,
            "source_validation": {
                **operating_point(y_val, val_scores, cutoff["threshold"]),
                "threshold": float(cutoff["threshold"]),
                "roc_auc": float(roc_auc_score(y_val, val_scores)),
                "average_precision": float(average_precision_score(y_val, val_scores)),
            },
            "target": _metrics(target["y"], target_scores, cutoff["threshold"], target["classes"]),
        })

    summary = {}
    for key in ("fpr", "fnr", "recall", "roc_auc", "average_precision", "train_seconds",
                "target_inference_seconds"):
        values = [float(row["target"].get(key)) if key in row["target"] else float(row[key])
                  for row in results]
        if key in {"train_seconds", "target_inference_seconds"}:
            values = [float(row[key]) for row in results]
        summary[key] = {"mean": float(np.mean(values)),
                        "sd_sample": float(np.std(values, ddof=1))}
    report = {
        "schema_version": 1,
        "status": "completed_external_stage1_transfer",
        "dataset": "CIC-ToN-IoT",
        "dataset_variant": "UQ CICFlowMeter-v4 artifact; 5,351,760-row official inventory",
        "scope": "supplementary external Stage 1 transfer; excluded from E1 denominator",
        "inventory_basis": {
            "publisher_page": "https://www.cyber.uq.edu.au/project/machine-learning-based-nids-datasets",
            "legacy_page_with_different_inventory": "https://staff.itee.uq.edu.au/marius/NIDS_datasets/",
            "dataset_record": "https://researchdata.edu.au/cic-ton-iot/3370539",
            "publication_confirming_v4_inventory": "https://doi.org/10.1016/j.bdr.2022.100359",
            "rows": target["rows"],
            "class_counts": target["class_counts"],
            "inventory_match": True,
        },
        "source": {
            "dataset": "CICIDS-2017",
            "split": manifest["source_split"],
            "bundle_sha256": manifest["source_bundle_sha256"],
            "source_npz_sha256": file_sha256(source_npz),
            "source_manifest_sha256": file_sha256(source_manifest),
            "features": FEATURE_MAP,
            "model": "LightGBM binary Normal/Attack",
            "parameters": {"n_estimators": 1000, "class_weight": "balanced", "n_jobs": 2,
                           "deterministic": True, "force_col_wise": True, "early_stopping_rounds": 50},
            "threshold": {"validation_max_fpr": MAX_FPR, "seeds": list(SEEDS)},
        },
        "target_provenance": target["provenance"],
        "download_metadata": download_metadata,
        "code_sha256": {
            "cic_ton_transfer.py": file_sha256(Path(__file__)),
            "threshold_audit.py": file_sha256(Path(__file__).with_name("threshold_audit.py")),
        },
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
                    "lightgbm": lgb.__version__, "hardware": "Colab CPU; LightGBM GPU unused"},
        "models": results,
        "mean_sd_across_seeds": summary,
        "limitations": [
            "This is an external labeled flow-file transfer, not a verified session-independent capture holdout.",
            "Target labels and the full target inventory were read only for post-fit evaluation; the cutoff was selected on source validation.",
            "Only seven matched CICFlowMeter features were used; this does not validate the 15-column E1 model, Stage 2, or production operation.",
            "DoS and DDoS target supports are only 145 and 202 rows, so their per-class rates are imprecise.",
            "The legacy UQ staff page publishes a different inventory; this report binds to the exact SHA-verified archive and the current UQ Cyber Research Centre inventory matching its counts.",
        ],
    }
    _write_new_json(output_path, report)
    return report
