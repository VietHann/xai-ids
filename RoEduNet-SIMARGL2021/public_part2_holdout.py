"""SIMARGL2021 Stage 1 supplement with part 2 held out by source file/date."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))

from All_models import build_and_train_model  # noqa: E402
from experiment_identity import atomic_text  # noqa: E402
from public_archive_audit import CLASSES, LABELS, MEMBERS, TOP_FEATURES  # noqa: E402
from public_forward_stage1 import (  # noqa: E402
    COUNT, HASH, LABEL, collapse, read_cache, transform, validate_member,
    weighted_metrics,
)
from threshold_audit import select_threshold  # noqa: E402

PROTOCOL = "part1-only-development-grouped-vector-part2-file-date-holdout-v1"
SEEDS = (42, 43, 44, 45, 46)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def environment() -> dict:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {name: importlib.metadata.version(name)
                     for name in ("numpy", "pandas", "scikit-learn", "lightgbm")},
    }


def split_parts(part1: pd.DataFrame, part2: pd.DataFrame, seed: int = 42):
    """Group part 1 by feature hash; strict-filter all prior hashes from part 2."""
    if part1.duplicated([HASH, LABEL]).any() or part2.duplicated([HASH, LABEL]).any():
        raise ValueError("Inputs must be collapsed to unique feature/label pairs")
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed)
    train_idx, val_idx = next(splitter.split(part1, part1[LABEL], groups=part1[HASH]))
    train = part1.iloc[train_idx].copy().reset_index(drop=True)
    validation = part1.iloc[val_idx].copy().reset_index(drop=True)
    seen = np.union1d(train[HASH].to_numpy(), validation[HASH].to_numpy())
    test_mask = ~np.isin(part2[HASH].to_numpy(), seen)
    test = part2.loc[test_mask].copy().reset_index(drop=True)

    hash_sets = [set(frame[HASH].tolist()) for frame in (train, validation, test)]
    if any(hash_sets[i] & hash_sets[j] for i in range(3) for j in range(i + 1, 3)):
        raise ValueError("Feature hash crosses train, validation, or test")
    for name, frame in (("train", train), ("validation", validation), ("test", test)):
        labels = set(frame[LABEL].unique())
        if 0 not in labels or not labels.difference({0}):
            raise ValueError(f"{name} does not contain both binary Normal/Attack labels")
        if not np.isin(frame[LABEL].to_numpy(), [0, 1, 2]).all():
            raise ValueError(f"Unknown source class in {name}")
    if not (set(train[LABEL].unique()) == {0, 2}
            and set(validation[LABEL].unique()) == {0, 2}
            and set(test[LABEL].unique()) == {0, 1}):
        raise ValueError("Unexpected support: expected Normal/Port Scan development and Normal/DoS test")
    return train, validation, test, int((~test_mask).sum())


def support(frame: pd.DataFrame) -> dict:
    labels = {index: name for index, name in enumerate(CLASSES)}
    classes = {}
    for index, name in labels.items():
        selected = frame[frame[LABEL] == index]
        if len(selected):
            classes[name] = {
                "unique_feature_label_pairs": int(len(selected)),
                "unique_feature_vectors": int(selected[HASH].nunique()),
                "source_rows": int(selected[COUNT].sum()),
            }
    binary = frame.assign(_binary=frame[LABEL].ne(0).astype(np.int8))
    conflict_vectors = int((binary.groupby(HASH)["_binary"].nunique() > 1).sum())
    return {
        "unique_feature_label_pairs": int(len(frame)),
        "unique_feature_vectors": int(frame[HASH].nunique()),
        "source_rows": int(frame[COUNT].sum()),
        "binary_conflict_vectors": conflict_vectors,
        "classes": classes,
    }


def atomic_json(path: Path, payload: dict, root: Path) -> None:
    atomic_text(path, json.dumps(payload, indent=2, allow_nan=False) + "\n", root)


def load_inputs(cache: Path, audit_path: Path, archive: Path):
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    cache_manifest_path = cache / "manifest.json"
    cache_manifest = json.loads(cache_manifest_path.read_text(encoding="utf-8"))
    if sha256(archive) != audit["provenance"]["archive_sha256"]:
        raise ValueError("Source archive hash differs from the verified audit")
    if (cache_manifest.get("source_schema") != "public-LABEL"
            or cache_manifest.get("archive_sha256") != audit["provenance"]["archive_sha256"]
            or cache_manifest.get("labels") != LABELS
            or cache_manifest.get("top_features") != TOP_FEATURES):
        raise ValueError("Cache does not match the approved public-LABEL source/schema")
    cache_hashes = json.loads((cache / "cache-files.json").read_text(encoding="utf-8"))
    frames = {}
    for member in MEMBERS[:2]:
        path = cache / f"{member}.npz"
        if sha256(path) != cache_hashes["member_sha256"][member]:
            raise ValueError(f"Cache checksum mismatch: {member}")
        frame = read_cache(path)
        validate_member(frame, audit["parts"][member])
        frames[member] = frame
    return audit, frames


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS))
    parser.add_argument("--validation-split-seed", type=int, default=42)
    parser.add_argument("--max-fpr", type=float, default=0.01)
    parser.add_argument("--max-epochs", type=int, default=200)
    parser.add_argument("--patience", type=int, default=10)
    args = parser.parse_args()
    if not args.seeds or len(set(args.seeds)) != len(args.seeds):
        parser.error("Seeds must be nonempty and unique")
    if not 0 <= args.max_fpr <= 1 or args.max_epochs < 1 or args.patience < 1:
        parser.error("Invalid FPR/epoch/patience options")

    audit, frames = load_inputs(args.cache, args.audit, args.archive)
    train, validation, test, removed_test_pairs = split_parts(
        frames[MEMBERS[0]], frames[MEMBERS[1]], args.validation_split_seed)
    x_train, x_val, x_test = transform(train, (validation, test))
    y_train, y_val, y_test = (
        frame[LABEL].ne(0).to_numpy(dtype=np.int8) for frame in (train, validation, test)
    )
    if any(set(np.unique(y)) != {0, 1} for y in (y_train, y_val, y_test)):
        raise ValueError("Every binary split must contain Normal and Attack")

    config = {
        "protocol": PROTOCOL,
        "dataset": "RoEduNet-SIMARGL2021 public v1 LABEL",
        "archive_sha256": audit["provenance"]["archive_sha256"],
        "audit_sha256": sha256(args.audit),
        "cache_manifest_sha256": sha256(args.cache / "manifest.json"),
        "cache_file_sha256": {member: sha256(args.cache / f"{member}.npz") for member in MEMBERS[:2]},
        "code_sha256": {
            str(path.relative_to(ROOT)): sha256(path)
            for path in (Path(__file__), ROOT / "Framework/All_models.py",
                         ROOT / "Framework/threshold_audit.py",
                         ROOT / "Framework/experiment_identity.py",
                         ROOT / "RoEduNet-SIMARGL2021/public_archive_audit.py",
                         ROOT / "RoEduNet-SIMARGL2021/public_forward_stage1.py")
        },
        "runtime": environment(),
        "feature_names": list(TOP_FEATURES),
        "feature_hash": "audited top 12 raw input columns before scaling/one-hot; labels are excluded",
        "train_source": "dataset-part1.csv; grouped 80/20 by unique feature hash with validation-split-seed",
        "test_source": "dataset-part2.csv; all feature hashes present in part1 train or validation removed",
        "seeds": args.seeds,
        "validation_split_seed": args.validation_split_seed,
        "threshold_policy": {"max_fpr": args.max_fpr, "selection_split": "validation unique pairs"},
        "model": "LightGBM Stage 1 binary Normal/Attack",
        "training": {"max_epochs": args.max_epochs, "patience": args.patience},
        "preprocessing": "MaxAbsScaler and protocol OneHotEncoder fitted on train only; no resampling",
        "support": {"train": support(train), "validation": support(validation),
                    "part2_strict_new_test": support(test),
                    "part2_removed_seen_feature_label_pairs": removed_test_pairs},
        "scope_limit": (
            "Supplemental whole-source-file/date transfer; part2 has Normal and DoS, no Port Scanning. "
            "The public schema does not provide validated session IDs or raw PCAP provenance; this is not "
            "described as an independent session or packet-capture holdout."
        ),
    }
    args.out.mkdir(parents=True, exist_ok=True)
    manifest_path = args.out / "manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text(encoding="utf-8")) != config:
            parser.error("Resume refused: source, code, split, seeds, or options changed")
    elif any(args.out.iterdir()):
        parser.error("Refusing to adopt a nonempty output directory without a matching manifest")
    else:
        atomic_json(manifest_path, config, args.out)

    per_seed = []
    for seed in args.seeds:
        result_path = args.out / f"seed{seed}.json"
        model_path = args.out / "models" / f"seed{seed}.txt"
        if result_path.exists():
            existing = json.loads(result_path.read_text(encoding="utf-8"))
            if (existing.get("seed") != seed or existing.get("manifest_sha256") != sha256(manifest_path)
                    or not model_path.is_file() or existing.get("model_sha256") != sha256(model_path)):
                parser.error(f"Existing seed artifact failed identity checks: {result_path}")
            per_seed.append(existing)
            print(f"Verified existing seed {seed}", flush=True)
            continue
        if model_path.exists():
            parser.error(f"Unpaired model artifact retained; refusing to overwrite: {model_path}")

        model, model_name, info, train_seconds = build_and_train_model(
            "lgbm", x_train, y_train, x_val, y_val, n_classes=2, seed=seed,
            max_epochs=args.max_epochs, patience=args.patience,
        )
        if model_name != "lgbm" or list(model.classes_) != [0, 1]:
            raise ValueError("Unexpected Stage 1 model or class order")
        p_val = model.predict_proba(x_val)[:, 1]
        threshold = select_threshold(y_val, p_val, args.max_fpr)
        cutoff = threshold["threshold"]
        validation_metrics = weighted_metrics(
            y_val, p_val, cutoff, np.ones(len(validation), dtype=np.int64))
        start = time.perf_counter()
        p_test = model.predict_proba(x_test)[:, 1]
        inference_seconds = time.perf_counter() - start
        distinct_metrics = weighted_metrics(y_test, p_test, cutoff, np.ones(len(test), dtype=np.int64))
        source_weighted_metrics = weighted_metrics(
            y_test, p_test, cutoff, test[COUNT].to_numpy(dtype=np.int64))
        model_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_model = model_path.with_suffix(".tmp")
        model.booster_.save_model(str(tmp_model))
        tmp_model.replace(model_path)
        payload = {
            "protocol": PROTOCOL, "manifest_sha256": sha256(manifest_path),
            "seed": seed, "model": model_name, "training_info": info,
            "train_seconds": train_seconds, "test_inference_seconds": inference_seconds,
            "threshold": threshold,
            "validation_distinct_pairs": validation_metrics,
            "test_distinct_pairs": distinct_metrics,
            "test_source_row_weighted": source_weighted_metrics,
            "test_attack_subtype": "Denial of Service (R-U-Dead-Yet and Slowloris combined)",
            "test_support": config["support"]["part2_strict_new_test"],
            "model_sha256": sha256(model_path),
        }
        atomic_json(result_path, payload, args.out)
        per_seed.append(payload)
        print(json.dumps({"seed": seed, "threshold": cutoff,
                          "test_fpr": source_weighted_metrics["fpr"],
                          "test_fnr": source_weighted_metrics["fnr"],
                          "model_sha256": payload["model_sha256"]}), flush=True)

    metrics = ("fpr", "fnr", "recall", "precision", "f1", "roc_auc", "average_precision")
    summary = {
        "protocol": PROTOCOL,
        "manifest_sha256": sha256(manifest_path),
        "seeds": [row["seed"] for row in per_seed],
        "test_source_row_weighted_mean_sd": {
            metric: {"mean": float(np.mean([r["test_source_row_weighted"][metric] for r in per_seed])),
                     "sample_sd": float(np.std([r["test_source_row_weighted"][metric] for r in per_seed], ddof=1))
                     if len(per_seed) > 1 else 0.0}
            for metric in metrics
        },
        "test_distinct_pair_mean_sd": {
            metric: {"mean": float(np.mean([r["test_distinct_pairs"][metric] for r in per_seed])),
                     "sample_sd": float(np.std([r["test_distinct_pairs"][metric] for r in per_seed], ddof=1))
                     if len(per_seed) > 1 else 0.0}
            for metric in metrics
        },
        "per_seed": per_seed,
        "limitation": config["scope_limit"],
    }
    atomic_json(args.out / "summary.json", summary, args.out)
    print(json.dumps(summary["test_source_row_weighted_mean_sd"], sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
