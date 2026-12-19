#!/usr/bin/env python3
"""Post-hoc, full-archive CICIDS2017 E1/E2 → CICIDS2018 two-stage transfer."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import tempfile
import time
from zipfile import ZipFile

import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_MANIFEST = HERE / "cic_improved_manifest.json"
SEEDS = tuple(range(42, 47))
CLASS_NAMES = ("BENIGN", "DoS/DDoS", "PortScan", "Brute Force",
               "Web Attack", "Bot", "Infiltration")
E2_TRAINING_CODE_COMMON = {
    "stage2.py": "b34bd2789f2b8468c8c6aaae6684157456ca5c3db7c21c58ae22c6e951dac52c",
    "All_models.py": "861f893abb4b674569952a9df65018952a7366845296bfe5b5920fdee9780757",
    "tabnet_model.py": "2ae7adc1e3ef4e3656ee46f93060de1d2cbec971f0e3cc8c86ef5529ed8b3679",
    "threshold_audit.py": "48ba58cb6a6be2f956d47042565adcefafff9b3f6eb98bfbae92136f73402c3c",
}
E2_TRAINING_CODE_OVERRIDES = {
    "42": {
        "e2_budget_matrix.py": "651567ee26b5c8c18588cbdc76c640f0786838a6b63423b3d63dd15f524be12f",
        "experiment_identity.py": "1ebcf413e4f2e4a35391952eb9d00ed184adb3132732bf2e690850a75cbdde2f",
        "prep_utils.py": "f5443490d97a3fd38cdfaca57d88d83f91a7ebb90ab41169ca93f170beb1f8a4",
    },
    "43-46": {
        "e2_budget_matrix.py": "172c51807fdc0ef37dd4a551cf044bda4c2fca52f3de2278a6491b2186223352",
        "experiment_identity.py": "a535ae5990936823c27e39db0504babb6212c6894463ed43b76337caceb561ac",
        "prep_utils.py": "d464f17524864c9ead780ab26ca75413b29471fe9780462fc3a6ed2d2069b5b5",
    },
}
E2_TRAINING_CODE_COMMITS = {
    "42": "b06994b0f842c01b84e6527c46e807d39353c933",
    "43-46": "9509ade4f70dc232106faef7386d80f1871054c7",
}
SOURCE_FEATURES = (
    "Packet Length Std", "Total Length of Bwd Packets", "Subflow Bwd Bytes",
    "Destination Port", "Packet Length Variance", "Bwd Packet Length Mean",
    "Avg Bwd Segment Size", "Bwd Packet Length Max", "Init_Win_bytes_backward",
    "Total Length of Fwd Packets", "Subflow Fwd Bytes", "Init_Win_bytes_forward",
    "Average Packet Size", "Packet Length Mean", "Max Packet Length",
)
TARGET_FEATURES = (
    "Packet Length Std", "Total Length of Bwd Packet", "Subflow Bwd Bytes",
    "Dst Port", "Packet Length Variance", "Bwd Packet Length Mean",
    "Bwd Segment Size Avg", "Bwd Packet Length Max", "Bwd Init Win Bytes",
    "Total Length of Fwd Packet", "Subflow Fwd Bytes", "FWD Init Win Bytes",
    "Average Packet Size", "Packet Length Mean", "Packet Length Max",
)
LABEL_RULE = {
    "BENIGN": "BENIGN",
    "DoS/DDoS": "labels starting with DoS or DDoS",
    "Brute Force": "labels starting with FTP-BruteForce or SSH-BruteForce",
    "Web Attack": "labels starting with Web Attack",
    "Bot": "labels starting with Botnet",
    "Infiltration": "labels starting with Infiltration",
    "PortScan": "no standalone target label; Infiltration - NMAP Portscan maps to Infiltration",
}
CLASS_ID = {name: index for index, name in enumerate(CLASS_NAMES)}
ATTACK_CLASS_NAMES = CLASS_NAMES[1:]
ATTACK_CLASS_ID = {name: index for index, name in enumerate(ATTACK_CLASS_NAMES)}
COUNTS = ("tn", "fp", "fn", "tp")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_sha256(value: dict) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def target_family(label: str) -> str:
    value = str(label).strip()
    if value == "BENIGN":
        return "BENIGN"
    if value.startswith(("DoS", "DDoS")):
        return "DoS/DDoS"
    if value.startswith(("FTP-BruteForce", "SSH-BruteForce")):
        return "Brute Force"
    if value.startswith("Web Attack"):
        return "Web Attack"
    if value.startswith("Botnet"):
        return "Bot"
    if value.startswith("Infiltration"):
        return "Infiltration"
    raise ValueError(f"Target label has no frozen CICIDS2017 family mapping: {value!r}")


def validate_target_schema(manifest: dict) -> None:
    if tuple(manifest.get("csv_columns", ())) == ():
        raise ValueError("Target manifest has no CSV schema")
    columns = manifest["csv_columns"]
    if len(columns) != len(set(columns)):
        raise ValueError("Target CSV schema contains duplicate columns")
    if len(SOURCE_FEATURES) != len(TARGET_FEATURES) or len(set(TARGET_FEATURES)) != len(TARGET_FEATURES):
        raise ValueError("Frozen source/target feature mappings are not one-to-one")
    if not set(TARGET_FEATURES) <= set(columns):
        missing = sorted(set(TARGET_FEATURES) - set(columns))
        raise ValueError(f"Target archive lacks mapped features: {missing}")
    if not {"Label", "Attempted Category"} <= set(columns):
        raise ValueError("Target archive lacks required label audit columns")
    labels = manifest.get("labels", {}).get("2018", [])
    if not labels or len(labels) != len(set(labels)):
        raise ValueError("Target label inventory is empty or duplicated")
    mapped = {label: target_family(label) for label in labels}
    if set(mapped.values()) - set(CLASS_NAMES):
        raise ValueError("Target label map produces an unknown source class")


def verify_zip_metadata(zf: ZipFile, expected_members: dict) -> None:
    infos = zf.infolist()
    if len(infos) != len(expected_members) or {item.filename for item in infos} != set(expected_members):
        raise ValueError("Target ZIP member names/count differ from the pinned 2018 manifest")
    for info in infos:
        item = expected_members[info.filename]
        if (f"{info.CRC:08x}", info.file_size, info.compress_size) != (
                item["crc32"], item["bytes"], item["compressed_bytes"]):
            raise ValueError(f"Target ZIP metadata differs from pinned manifest: {info.filename}")


def _verified_stage2(run_root: Path, seed: int, source_meta: dict,
                     expected_features: tuple[str, ...]) -> tuple[Path, dict]:
    run = run_root / f"cic-seed{seed}"
    experiment = run / "experiment"
    manifest_path = experiment / "manifest.json"
    manifest = read_json(manifest_path)
    if manifest.get("dataset") != "cicids-2017" or manifest.get("scope") != "one two-stage configuration; not an E2/E3 matrix":
        raise ValueError(f"Unexpected E2 experiment identity for seed {seed}")
    data = manifest.get("datasets", {}).get("cicids-2017", {})
    if data.get("seeds") != [seed]:
        raise ValueError(f"E2 manifest seed mismatch for seed {seed}")
    stage2_dir = experiment / f"cicids-2017/tabnet_kmeans_smote/seed{seed}"
    complete = read_json(stage2_dir / "complete.json")
    binding = complete.get("binding", {})
    if (complete.get("dataset") != "cicids-2017" or complete.get("model") != "tabnet"
            or complete.get("resampling_method") != "kmeans_smote"
            or complete.get("seed") != seed or binding.get("all_classes") is not False
            or binding.get("manifest_sha256") != sha256_file(manifest_path)):
        raise ValueError(f"E2 completion identity/hash mismatch for seed {seed}")
    if complete.get("binding", {}).get("classes") != list(CLASS_NAMES):
        raise ValueError(f"E2 source class order mismatch for seed {seed}")
    model_dir = stage2_dir / "runs/tabnet_kmeans_smote" / f"seed{seed}"
    files = complete.get("files_sha256", {})
    required = {"model.zip", "model.json", "label_map.json"}
    if not required <= set(files):
        raise ValueError(f"E2 receipt omits required model metadata for seed {seed}")
    for name, expected in files.items():
        path = model_dir / name
        if not path.is_file() or sha256_file(path) != expected:
            raise ValueError(f"E2 artifact hash mismatch for seed {seed}: {name}")
    label_map = read_json(model_dir / "label_map.json")
    if label_map.get("names") != list(ATTACK_CLASS_NAMES):
        raise ValueError(f"E2 attack class order mismatch for seed {seed}")
    if label_map.get("original_ids") != list(range(1, len(CLASS_NAMES))):
        raise ValueError(f"E2 label ids mismatch for seed {seed}")
    model_meta = read_json(model_dir / "model.json")
    if (model_meta.get("seed") != seed or model_meta.get("n_classes") != len(ATTACK_CLASS_NAMES)
            or model_meta.get("feature_names") != list(expected_features)):
        raise ValueError(f"E2 model metadata mismatch for seed {seed}")
    code_hashes = complete.get("binding", {}).get("code_sha256", {})
    code_variant = "42" if seed == 42 else "43-46"
    expected_code_hashes = {**E2_TRAINING_CODE_COMMON, **E2_TRAINING_CODE_OVERRIDES[code_variant]}
    if code_hashes != expected_code_hashes:
        raise ValueError(f"E2 training code receipt differs from the audited source revision for seed {seed}")
    return model_dir / "model.zip", complete


def freeze_inputs(run_root: Path, archive: Path, manifest_path: Path = DEFAULT_MANIFEST) -> dict:
    run_root, archive, manifest_path = Path(run_root), Path(archive), Path(manifest_path)
    manifest = read_json(manifest_path)
    validate_target_schema(manifest)
    if not archive.is_file():
        raise FileNotFoundError(archive)
    with ZipFile(archive) as zf:
        verify_zip_metadata(zf, manifest.get("2018", {}))

    source_path = run_root / "cic-seed42/prepared/meta.json"
    source_meta = read_json(source_path)
    if source_meta.get("dataset") != "CICIDS-2017" or source_meta.get("class_names") != list(CLASS_NAMES):
        raise ValueError("Source E1/E2 artifacts are not the locked CICIDS2017 15-feature task")
    if source_meta.get("feature_names") != list(SOURCE_FEATURES):
        raise ValueError("Source feature order differs from frozen E1/E2 feature order")

    lock = {
        "schema_version": 1,
        "study": "post-hoc-full-archive-cicids2017-e1-e2-to-cicids2018-transfer",
        "target_archive_sha256": sha256_file(archive),
        "target_archive_bytes": archive.stat().st_size,
        "target_manifest_sha256": sha256_file(manifest_path),
        "target_members": {
            name: {key: entry[key] for key in ("rows", "benign", "attempted", "bytes", "compressed_bytes", "crc32")}
            for name, entry in manifest["2018"].items()
        },
        "target_total_rows": sum(item["rows"] for item in manifest["2018"].values()),
        "source_features": list(SOURCE_FEATURES),
        "target_features": list(TARGET_FEATURES),
        "target_labels": list(manifest["labels"]["2018"]),
        "label_mapping": LABEL_RULE,
        "target_binary_rule": "BENIGN=Normal; every other target label including Attempted=Attack",
        "source_identity": {
            "prepared_meta_sha256": sha256_file(source_path),
            "class_names": list(CLASS_NAMES),
            "feature_names": list(SOURCE_FEATURES),
            "transform_kind": "maxabs_float32",
        },
        "seeds": {},
        "runtime": {
            "python": platform.python_version(), "numpy": np.__version__,
            "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
        },
        "runner_sha256": sha256_file(Path(__file__)),
    }

    for seed in SEEDS:
        run = run_root / f"cic-seed{seed}"
        bundle = read_json(run / "bundle.json")
        if bundle.get("seed") != seed or bundle.get("recipe") != "cicids-2017-e2-e3-cpu-v1":
            raise ValueError(f"Source E1 bundle identity mismatch for seed {seed}")
        files = bundle.get("files", {})
        for relative, expected in files.items():
            path = run / relative
            if not path.is_file() or sha256_file(path) != expected:
                raise ValueError(f"Source E1 bundle artifact hash mismatch for seed {seed}: {relative}")
        transform = read_json(run / "cic-transform.json")
        if (transform.get("kind") != "maxabs_float32"
                or transform.get("feature_names") != list(SOURCE_FEATURES)
                or not all(math.isfinite(value) and value > 0 for value in transform.get("scale", []))
                or len(transform.get("scale", [])) != len(SOURCE_FEATURES)):
            raise ValueError(f"Source E1 transform identity mismatch for seed {seed}")
        stage1_dir = run / f"experiment/cicids-2017/stage1/seed{seed}"
        threshold = read_json(stage1_dir / "threshold.json")
        if (threshold.get("rule") != "min_threshold_within_max_fpr"
                or threshold.get("max_fpr") != 0.01
                or not 0.0 <= threshold.get("threshold", math.nan) <= 1.0
                or not 0.0 <= threshold.get("val_fpr", math.nan) <= 0.01):
            raise ValueError(f"Source E1 threshold is not validation-bound at 1% FPR for seed {seed}")
        model_path = stage1_dir / "model.joblib"
        expected_stage1 = files.get(f"experiment/cicids-2017/stage1/seed{seed}/model.joblib")
        expected_threshold = files.get(f"experiment/cicids-2017/stage1/seed{seed}/threshold.json")
        if not expected_stage1 or sha256_file(model_path) != expected_stage1 or sha256_file(stage1_dir / "threshold.json") != expected_threshold:
            raise ValueError(f"Stage 1 model/threshold is not bound by source bundle for seed {seed}")
        stage2_path, complete = _verified_stage2(run_root, seed, source_meta, SOURCE_FEATURES)
        stage2_model_meta = read_json(stage2_path.with_suffix(".json"))
        lock["seeds"][str(seed)] = {
            "source_bundle_sha256": sha256_file(run / "bundle.json"),
            "transform_sha256": sha256_file(run / "cic-transform.json"),
            "transform_scale": transform["scale"],
            "stage1_model_sha256": sha256_file(model_path),
            "stage1_threshold_sha256": sha256_file(stage1_dir / "threshold.json"),
            "stage1_threshold": threshold["threshold"],
            "stage2_model_sha256": sha256_file(stage2_path),
            "stage2_metadata_sha256": sha256_file(stage2_path.with_suffix(".json")),
            "stage2_complete_sha256": sha256_file(run_root / f"cic-seed{seed}/experiment/cicids-2017/tabnet_kmeans_smote/seed{seed}/complete.json"),
            "stage2_class_order": list(ATTACK_CLASS_NAMES),
            "stage2_feature_order": stage2_model_meta["feature_names"],
            "stage2_best_epoch": stage2_model_meta["training_info"]["best_epoch"],
            "stage2_code_receipt_sha256": complete["binding"]["manifest_sha256"],
            "stage2_training_code_sha256": complete["binding"]["code_sha256"],
            "stage2_training_code_commit": E2_TRAINING_CODE_COMMITS[
                "42" if seed == 42 else "43-46"],
        }
        if lock["seeds"][str(seed)]["stage2_feature_order"] != list(SOURCE_FEATURES):
            raise ValueError(f"Stage 2 feature order mismatch for seed {seed}")

    scales = {tuple(lock["seeds"][str(seed)]["transform_scale"]) for seed in SEEDS}
    if len(scales) != 1:
        raise ValueError("The primary E1/E2 seeds do not share one frozen source transformation")
    lock["lock_sha256"] = canonical_sha256(lock)
    return lock


def write_exclusive_json(path: Path, value: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def verified_probabilities(model, frame: pd.DataFrame, classes: int) -> np.ndarray:
    result = np.asarray(model.predict_proba(frame), dtype=np.float64)
    if (result.shape != (len(frame), classes) or not np.isfinite(result).all()
            or (result < 0).any() or (result > 1).any()
            or not np.allclose(result.sum(axis=1), 1.0, atol=1e-5, rtol=1e-5)):
        raise ValueError("Model returned malformed/non-finite probabilities")
    return result


def confusion_binary(y: np.ndarray, prediction: np.ndarray) -> np.ndarray:
    return np.bincount(y.astype(np.int8) * 2 + prediction.astype(np.int8), minlength=4).astype(np.int64)


def confusion_multi(y: np.ndarray, prediction: np.ndarray, classes: int) -> np.ndarray:
    return np.bincount(y.astype(np.int64) * classes + prediction.astype(np.int64),
                       minlength=classes * classes).reshape(classes, classes).astype(np.int64)


def binary_metrics(counts: np.ndarray) -> dict:
    tn, fp, fn, tp = (int(value) for value in counts)
    normal, attack = tn + fp, fn + tp
    predicted = fp + tp
    precision = tp / predicted if predicted else None
    recall = tp / attack if attack else None
    f1 = (2 * precision * recall / (precision + recall)
          if precision is not None and recall is not None and precision + recall else 0.0
          if precision is not None and recall is not None else None)
    return {"tn": tn, "fp": fp, "fn": fn, "tp": tp,
            "normal_support": normal, "attack_support": attack,
            "fpr": fp / normal if normal else None,
            "fnr": fn / attack if attack else None,
            "precision": precision, "recall": recall, "f1": f1}


def multiclass_metrics(matrix: np.ndarray, names: tuple[str, ...]) -> dict:
    result = {}
    f1_present, f1_all = [], []
    for index, name in enumerate(names):
        tp = int(matrix[index, index])
        support = int(matrix[index].sum())
        predicted = int(matrix[:, index].sum())
        fp, fn = predicted - tp, support - tp
        precision = tp / predicted if predicted else None
        recall = tp / support if support else None
        f1 = (2 * precision * recall / (precision + recall)
              if precision is not None and recall is not None and precision + recall else 0.0
              if precision is not None and recall is not None else None)
        result[name] = {"support": support, "predicted": predicted,
                        "precision": precision, "recall": recall, "f1": f1}
        if support:
            f1_present.append(float(f1 or 0.0))
        f1_all.append(float(f1 or 0.0))
    total = int(matrix.sum())
    return {"confusion_matrix": matrix.astype(int).tolist(), "classes": result,
            "accuracy": int(np.trace(matrix)) / total if total else None,
            "macro_f1_present_classes": float(np.mean(f1_present)) if f1_present else None,
            "macro_f1_all_classes_zero_fill": float(np.mean(f1_all)) if f1_all else None}


def mean_sd(values: list[float | None]) -> dict:
    valid = np.asarray([value for value in values if value is not None], dtype=np.float64)
    if len(valid) == 0:
        return {"mean": None, "sd_sample": None, "seed_count": 0}
    return {"mean": float(valid.mean()),
            "sd_sample": float(valid.std(ddof=1)) if len(valid) > 1 else 0.0,
            "seed_count": int(len(valid))}


def seed_summary(per_seed: dict) -> dict:
    binary_names = ("fpr", "fnr", "precision", "recall", "f1", "roc_auc")
    summary = {"stage1": {name: mean_sd([per_seed[str(seed)]["stage1"][name] for seed in SEEDS])
                           for name in binary_names}}
    for stage in ("stage2_conditional", "end_to_end"):
        summary[stage] = {
            metric: mean_sd([per_seed[str(seed)][stage][metric] for seed in SEEDS])
            for metric in ("accuracy", "macro_f1_present_classes", "macro_f1_all_classes_zero_fill")
        }
    return summary


def score_archive(run_root: Path, archive: Path, lock_path: Path, lock_sha256: str,
                  out_path: Path, chunksize: int = 100_000, device: str = "cpu",
                  manifest_path: Path = DEFAULT_MANIFEST) -> dict:
    run_root, archive, lock_path, out_path = map(Path, (run_root, archive, lock_path, out_path))
    if out_path.exists():
        raise FileExistsError(f"Refusing to overwrite completed report: {out_path}")
    if chunksize < 1:
        raise ValueError("chunksize must be positive")
    lock = read_json(lock_path)
    supplied = lock.get("lock_sha256")
    unsigned_lock = {key: value for key, value in lock.items() if key != "lock_sha256"}
    if supplied != canonical_sha256(unsigned_lock) or supplied != lock_sha256:
        raise ValueError("Freeze receipt digest mismatch")
    current_lock = freeze_inputs(run_root, archive, manifest_path)
    if current_lock != lock:
        raise ValueError("Current target/source/mapping/runtime identity differs from frozen receipt")

    manifest = read_json(manifest_path)
    source_meta = read_json(run_root / "cic-seed42/prepared/meta.json")
    scales = np.asarray(lock["seeds"]["42"]["transform_scale"], dtype=np.float64)
    if scales.shape != (len(SOURCE_FEATURES),) or not np.isfinite(scales).all() or (scales <= 0).any():
        raise ValueError("Invalid source transform scales")

    import joblib
    import sys
    sys.path.insert(0, str(HERE))
    from tabnet_model import TabNetModel

    stage1_models, stage2_models = {}, {}
    for seed in SEEDS:
        run = run_root / f"cic-seed{seed}"
        stage1_dir = run / f"experiment/cicids-2017/stage1/seed{seed}"
        stage1_models[seed] = joblib.load(stage1_dir / "model.joblib")
        stage2_path = (run / f"experiment/cicids-2017/tabnet_kmeans_smote/seed{seed}"
                       / "runs/tabnet_kmeans_smote" / f"seed{seed}/model.zip")
        stage2_models[seed] = TabNetModel.load(stage2_path, device=device)
        if stage1_models[seed].n_features_in_ != len(SOURCE_FEATURES):
            raise ValueError(f"Stage 1 feature count differs for seed {seed}")
        if stage2_models[seed].feature_names_ != list(SOURCE_FEATURES):
            raise ValueError(f"Stage 2 feature order differs for seed {seed}")

    total_rows = int(lock["target_total_rows"])
    all_true = np.empty(total_rows, dtype=np.uint8)
    all_prob = {seed: np.empty(total_rows, dtype=np.float32) for seed in SEEDS}
    accum = {seed: {"stage1": np.zeros(4, dtype=np.int64),
                    "stage2_conditional": np.zeros((6, 6), dtype=np.int64),
                    "end_to_end": np.zeros((7, 7), dtype=np.int64),
                    "days": {}} for seed in SEEDS}
    offset = 0
    member_summaries = []
    t0 = time.perf_counter()
    with ZipFile(archive) as zf:
        for member, expected in manifest["2018"].items():
            member_start = offset
            observed = {"rows": 0, "benign": 0, "attempted": 0,
                        "class_support": np.zeros(7, dtype=np.int64)}
            day_acc = {seed: {"stage1": np.zeros(4, dtype=np.int64),
                              "stage2_conditional": np.zeros((6, 6), dtype=np.int64),
                              "end_to_end": np.zeros((7, 7), dtype=np.int64)} for seed in SEEDS}
            with zf.open(member, "r") as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream:
                header = [value.strip() for value in next(csv.reader(stream))]
                if header != manifest["csv_columns"]:
                    raise ValueError(f"CSV header differs from pinned manifest: {member}")
                wanted = list(TARGET_FEATURES) + ["Label", "Attempted Category"]
                for block in pd.read_csv(stream, names=header, usecols=wanted,
                                         chunksize=chunksize, float_precision="round_trip"):
                    features = block.loc[:, TARGET_FEATURES].to_numpy(dtype=np.float64, copy=True)
                    if not np.isfinite(features).all():
                        raise ValueError(f"Non-finite target feature encountered in {member}")
                    labels = block["Label"].astype(str).str.strip().to_numpy()
                    if not set(np.unique(labels)) <= set(manifest["labels"]["2018"]):
                        raise ValueError(f"Unknown target label encountered in {member}")
                    category = pd.to_numeric(block["Attempted Category"], errors="raise").to_numpy(dtype=np.float64)
                    if (not np.isfinite(category).all() or (category < -1).any()
                            or (category != np.floor(category)).any()):
                        raise ValueError(f"Invalid Attempted Category in {member}")
                    attempted = category >= 0
                    label_attempted = np.fromiter((value.endswith(" - Attempted") for value in labels),
                                                  dtype=np.bool_, count=len(labels))
                    if not np.array_equal(attempted, label_attempted):
                        raise ValueError(f"Attempted Category/Label mismatch in {member}")
                    family_names = [target_family(value) for value in labels]
                    y = np.fromiter((CLASS_ID[value] for value in family_names),
                                    dtype=np.uint8, count=len(family_names))
                    x = np.asarray(features / scales, dtype=np.float32)
                    if not np.isfinite(x).all():
                        raise ValueError(f"Non-finite transformed target feature in {member}")
                    frame = pd.DataFrame(x, columns=SOURCE_FEATURES)
                    binary = (y != 0).astype(np.uint8)
                    n = len(block)
                    end = offset + n
                    if end > total_rows:
                        raise ValueError("Target archive contains more rows than its frozen manifest")
                    all_true[offset:end] = y
                    observed["rows"] += n
                    observed["benign"] += int(np.count_nonzero(y == 0))
                    observed["attempted"] += int(attempted.sum())
                    observed["class_support"] += np.bincount(y, minlength=7)
                    for seed in SEEDS:
                        probabilities = verified_probabilities(stage1_models[seed], frame, 2)[:, 1]
                        all_prob[seed][offset:end] = probabilities.astype(np.float32)
                        threshold = float(lock["seeds"][str(seed)]["stage1_threshold"])
                        alerts = probabilities >= threshold
                        predicted = np.zeros(n, dtype=np.uint8)
                        alert_rows = np.flatnonzero(alerts)
                        if len(alert_rows):
                            q = verified_probabilities(stage2_models[seed], frame.iloc[alert_rows], 6)
                            predicted[alert_rows] = (np.argmax(q, axis=1) + 1).astype(np.uint8)
                        b_conf = confusion_binary(binary, alerts.astype(np.uint8))
                        e2e_conf = confusion_multi(y, predicted, 7)
                        detected_attacks = alerts & (y != 0)
                        if detected_attacks.any():
                            conditional = confusion_multi(
                                y[detected_attacks] - 1,
                                predicted[detected_attacks] - 1, 6,
                            )
                        else:
                            conditional = np.zeros((6, 6), dtype=np.int64)
                        accum[seed]["stage1"] += b_conf
                        accum[seed]["end_to_end"] += e2e_conf
                        accum[seed]["stage2_conditional"] += conditional
                        day_acc[seed]["stage1"] += b_conf
                        day_acc[seed]["end_to_end"] += e2e_conf
                        day_acc[seed]["stage2_conditional"] += conditional
                    offset = end
            if observed["rows"] != expected["rows"] or observed["benign"] != expected["benign"] or observed["attempted"] != expected["attempted"]:
                raise ValueError(f"Target row/support mismatch for {member}: {observed}")
            member_summaries.append({"member": member, "crc32": expected["crc32"],
                                     "rows": observed["rows"], "benign": observed["benign"],
                                     "attempted": observed["attempted"],
                                     "class_support": {CLASS_NAMES[i]: int(v) for i, v in enumerate(observed["class_support"])},
                                     "seeds": {str(seed): {
                                         "stage1": binary_metrics(day_acc[seed]["stage1"]),
                                         "stage2_conditional": multiclass_metrics(day_acc[seed]["stage2_conditional"], ATTACK_CLASS_NAMES),
                                         "end_to_end": multiclass_metrics(day_acc[seed]["end_to_end"], CLASS_NAMES),
                                     } for seed in SEEDS}})
            print(f"[TRANSFER] {member}: {observed['rows']} rows; support validated", flush=True)

    if offset != total_rows:
        raise ValueError(f"Target archive row total mismatch: {offset} != {total_rows}")
    total_support = np.bincount(all_true, minlength=7)
    expected_support = np.sum([np.asarray([m["class_support"][c] for c in CLASS_NAMES], dtype=np.int64)
                               for m in member_summaries], axis=0)
    if not np.array_equal(total_support, expected_support):
        raise ValueError("Target label support did not reconcile across members")

    per_seed = {}
    for seed in SEEDS:
        prob = all_prob[seed]
        auc = float(roc_auc_score(all_true != 0, prob))
        per_seed[str(seed)] = {
            "stage1": {**binary_metrics(accum[seed]["stage1"]), "roc_auc": auc},
            "stage2_conditional": multiclass_metrics(accum[seed]["stage2_conditional"], ATTACK_CLASS_NAMES),
            "end_to_end": multiclass_metrics(accum[seed]["end_to_end"], CLASS_NAMES),
        }
    micro = {
        "stage1": {str(seed): per_seed[str(seed)]["stage1"] for seed in SEEDS},
        "target_class_support": {CLASS_NAMES[i]: int(value) for i, value in enumerate(total_support)},
    }
    report = {
        "schema_version": 1,
        "study": "post-hoc-full-archive-cicids2017-e1-e2-to-cicids2018-transfer",
        "freeze_sha256": lock_sha256,
        "target_archive_sha256": lock["target_archive_sha256"],
        "target_manifest_sha256": lock["target_manifest_sha256"],
        "target_rows_scored": offset,
        "capture_day_count": len(member_summaries),
        "capture_days": member_summaries,
        "target_class_support": {CLASS_NAMES[i]: int(value) for i, value in enumerate(total_support)},
        "seeds": per_seed,
        "mean_sd_across_seeds": seed_summary(per_seed),
        "limits": [
            "Post-hoc: this target archive was previously examined in a separate seven-feature binary transfer.",
            "CICIDS2018 labels are publisher labels and were not independently adjudicated.",
            "CICIDS2018 has no standalone PortScan label; its CICIDS2017 target class support is zero.",
            "Attempted target labels are treated as attacks to match the CICIDS2017 primary source preprocessor.",
            "Infiltration - NMAP Portscan follows its publisher parent family Infiltration.",
            "Per-flow rows are correlated within the ten capture-day members; seed spread is not capture uncertainty.",
            "No target row was used for model fitting, threshold selection, or model choice.",
            "This is external transfer evidence, not a prospective capture holdout, SOC review, structural faithfulness test, or live SLA.",
        ],
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
                    "elapsed_seconds": time.perf_counter() - t0, "device": device,
                    "chunksize": chunksize},
        "coverage": "complete",
        "members": len(member_summaries),
    }
    write_exclusive_json(out_path, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    freeze = sub.add_parser("freeze", help="verify inputs and create a score-blind receipt")
    freeze.add_argument("--run-root", type=Path, required=True)
    freeze.add_argument("--archive", type=Path, required=True)
    freeze.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    freeze.add_argument("--out", type=Path, required=True)
    score = sub.add_parser("score", help="score the complete frozen archive")
    score.add_argument("--run-root", type=Path, required=True)
    score.add_argument("--archive", type=Path, required=True)
    score.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    score.add_argument("--freeze", type=Path, required=True)
    score.add_argument("--freeze-sha256", required=True)
    score.add_argument("--out", type=Path, required=True)
    score.add_argument("--chunksize", type=int, default=100_000)
    score.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    if args.action == "freeze":
        lock = freeze_inputs(args.run_root, args.archive, args.manifest)
        write_exclusive_json(args.out, lock)
        print(lock["lock_sha256"])
    else:
        report = score_archive(args.run_root, args.archive, args.freeze,
                               args.freeze_sha256, args.out, args.chunksize,
                               args.device, args.manifest)
        print(json.dumps({"coverage": report["coverage"],
                          "rows": report["target_rows_scored"],
                          "members": report["members"], "out": str(args.out)}, sort_keys=True))


if __name__ == "__main__":
    main()
