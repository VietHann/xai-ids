"""Prepare a supplemental SIMARGL2021 split grouped by feature vector.

Unlike the primary random split, this protocol keeps conflicting labels and
assigns every identical raw feature vector to exactly one split before fitting
any transform. It is a supplemental robustness check, not a replacement for the
primary E1 denominator or a capture-independent holdout.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from prep_utils import split_scale_save
from public_archive_audit import CLASSES, LABELS, MEMBERS, NUMERIC, TOP_FEATURES
from public_e1_prepare import source_manifest, sha256_file
from public_forward_stage1 import COUNT, HASH, LABEL, collapse, read_cache, validate_member
from simargl_preprocessing import CATEGORICAL


SPLIT_POLICY = "grouped-vector-random-keep-label-conflicts"


def grouped_split(frame, seed=42, *, test_size=0.3, val_size=0.1):
    """Split whole feature-hash groups; preserve every vector/label pair."""
    if not 0 < test_size < 1 or not 0 < val_size < 1 or test_size + val_size >= 1:
        raise ValueError("Invalid grouped split fractions")
    if frame[HASH].isna().any() or frame.duplicated([HASH, LABEL]).any():
        raise ValueError("Input must contain unique feature-vector/label pairs")
    y = frame[LABEL].to_numpy()
    groups = frame[HASH].to_numpy()
    splitter = GroupShuffleSplit(n_splits=1, train_size=1 - test_size - val_size,
                                 test_size=test_size + val_size, random_state=seed)
    train_idx, remainder_idx = next(splitter.split(np.zeros((len(frame), 1)), y, groups))
    remainder = frame.iloc[remainder_idx]
    val_fraction_of_remainder = val_size / (val_size + test_size)
    splitter = GroupShuffleSplit(n_splits=1, train_size=val_fraction_of_remainder,
                                 test_size=1 - val_fraction_of_remainder,
                                 random_state=(seed + 1) % (2**32))
    val_relative, test_relative = next(splitter.split(
        np.zeros((len(remainder), 1)), remainder[LABEL].to_numpy(), remainder[HASH].to_numpy()))
    split = {
        "train": frame.iloc[train_idx].reset_index(drop=True),
        "val": remainder.iloc[val_relative].reset_index(drop=True),
        "test": remainder.iloc[test_relative].reset_index(drop=True),
    }
    group_sets = {name: set(part[HASH].tolist()) for name, part in split.items()}
    if (group_sets["train"] & group_sets["val"] or group_sets["train"] & group_sets["test"]
            or group_sets["val"] & group_sets["test"]):
        raise ValueError("A feature vector crossed grouped split boundaries")
    if any(set(part[LABEL].unique()) != set(range(len(CLASSES))) for part in split.values()):
        raise ValueError("Every grouped split must contain all SIMARGL classes")
    return split


def split_audit(frame, split):
    conflicts = int((frame.groupby(HASH, sort=False)[LABEL].nunique() > 1).sum())
    groups = {name: set(part[HASH].tolist()) for name, part in split.items()}
    result = {
        "split_policy": SPLIT_POLICY,
        "conflicting_label_vector_groups_retained": conflicts,
        "unique_vector_label_pairs": int(len(frame)),
        "unique_feature_vectors": int(frame[HASH].nunique()),
        "split": {},
        "pairwise_feature_vector_overlap": {
            "train_val": len(groups["train"] & groups["val"]),
            "train_test": len(groups["train"] & groups["test"]),
            "val_test": len(groups["val"] & groups["test"]),
        },
    }
    for name, part in split.items():
        result["split"][name] = {
            "pair_rows": int(len(part)),
            "feature_vectors": int(part[HASH].nunique()),
            "source_rows_by_label": {
                label: int(part.loc[part[LABEL] == i, COUNT].sum())
                for i, label in enumerate(CLASSES)
            },
            "unique_pairs_by_label": {
                label: int((part[LABEL] == i).sum())
                for i, label in enumerate(CLASSES)
            },
            "conflicting_label_vector_groups": int(
                (part.groupby(HASH, sort=False)[LABEL].nunique() > 1).sum()),
        }
    return result


def load_verified_cache(cache, audit_path):
    cache, audit_path = Path(cache), Path(audit_path)
    audit_bytes = audit_path.read_bytes()
    audit = json.loads(audit_bytes)
    marker = json.loads((cache / "manifest.json").read_text(encoding="utf-8"))
    if (marker.get("source") != "h2020simargl/simargl2021-network-intrusion-detection-dataset"
            or marker.get("source_schema") != "public-LABEL"
            or marker.get("archive_sha256") != audit.get("provenance", {}).get("archive_sha256")
            or marker.get("audit_sha256") != hashlib.sha256(audit_bytes).hexdigest()
            or marker.get("labels") != LABELS or marker.get("top_features") != TOP_FEATURES):
        raise ValueError("SIMARGL cache manifest does not bind the approved source audit")
    expected = source_manifest(marker["archive_sha256"], marker["audit_sha256"], audit,
                               marker["chunk_rows"])
    if marker != expected:
        raise ValueError("SIMARGL cache manifest does not match current preparation source/runtime")
    cache_receipt = json.loads((cache / "cache-files.json").read_text(encoding="utf-8"))
    expected_manifest_hash = hashlib.sha256(json.dumps(marker, sort_keys=True).encode()).hexdigest()
    if (cache_receipt.get("source_manifest_sha256") != expected_manifest_hash
            or set(cache_receipt.get("member_sha256", {})) != set(MEMBERS)):
        raise ValueError("SIMARGL cache receipt inventory mismatch")
    parts = []
    for member in MEMBERS:
        path = cache / f"{member}.npz"
        digest = sha256_file(path)
        if digest != cache_receipt["member_sha256"][member]:
            raise ValueError(f"SIMARGL cache member hash mismatch: {member}")
        part = read_cache(path)
        validate_member(part, audit["parts"][member])
        parts.append(part)
    data = collapse(pd.concat(parts, ignore_index=True)).reset_index(drop=True)
    if (data.duplicated([HASH, LABEL]).any()
            or set(data[LABEL].unique()) != set(range(len(CLASSES)))):
        raise ValueError("Invalid SIMARGL unique vector/label-pair inventory")
    # The cached uint64 key must represent the exact raw model input. Inspect all
    # cross-label collisions before allowing the key to define split groups.
    duplicated = data.loc[data[HASH].duplicated(keep=False)]
    if not duplicated.empty:
        for _, group in duplicated.groupby(HASH, sort=False):
            if len(group[[*NUMERIC, "PROTOCOL_MAP"]].drop_duplicates()) != 1:
                raise ValueError("Feature hash collision: one key maps to different raw vectors")
    return data, marker, cache_receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--test-size", type=float, default=0.3)
    parser.add_argument("--val-size", type=float, default=0.1)
    args = parser.parse_args()
    if not 0 <= args.seed < 2**32:
        parser.error("Invalid split seed")
    if args.out.exists() and (args.out.is_symlink() or any(args.out.iterdir())):
        parser.error("Prepared output must be a new or empty directory")
    try:
        data, manifest, cache_receipt = load_verified_cache(args.cache, args.audit)
        split = grouped_split(data, args.seed, test_size=args.test_size, val_size=args.val_size)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        parser.error(str(error))
    audit = split_audit(data, split)
    audit["grouped_preparer_sha256"] = sha256_file(Path(__file__).resolve())
    audit["shared_preprocessing_sha256"] = sha256_file(
        Path(__file__).resolve().parents[1] / "Framework" / "prep_utils.py")
    for name, part in split.items():
        for label in CLASSES:
            if audit["split"][name]["unique_pairs_by_label"][label] < 20:
                parser.error(f"Insufficient {name} support for {label}")
    raw_split = {
        name: (part[[*NUMERIC, "PROTOCOL_MAP"]].copy(), part[LABEL].to_numpy(dtype=np.int64))
        for name, part in split.items()
    }
    args.out.mkdir(parents=True, exist_ok=True)
    prep_meta = split_scale_save(
        data[[*NUMERIC, "PROTOCOL_MAP"]].copy(), data[LABEL].to_numpy(dtype=np.int64),
        list(CLASSES), args.out, categorical_cols=CATEGORICAL, test_size=args.test_size,
        val_size=args.val_size, scaler="maxabs", oversample="none", seed=args.seed,
        normal_class="Normal", raw_split=raw_split,
        meta_extra={
            "dataset": "RoEduNet-SIMARGL2021", "source_identity": manifest,
            "source_schema": "public-LABEL", "split_policy": SPLIT_POLICY,
            "split_seed": args.seed, "top_feature_names": TOP_FEATURES,
            "grouped_split_audit": audit,
            "grouped_preparation_code_sha256": audit["grouped_preparer_sha256"],
            "shared_preprocessing_code_sha256": audit["shared_preprocessing_sha256"],
            "cache_member_sha256": cache_receipt["member_sha256"],
        },
    )
    report = {"manifest": manifest, "cache_member_sha256": cache_receipt["member_sha256"],
              "preprocessing": audit,
              "split_rows": {key: prep_meta[f"n_{key}"] for key in ("train", "val", "test")},
              "class_names": list(CLASSES), "feature_names": prep_meta["feature_names"]}
    path = args.out / "source-audit.json"
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(audit, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
