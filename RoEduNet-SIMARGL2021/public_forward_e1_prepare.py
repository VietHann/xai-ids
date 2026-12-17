"""Prepare the label-blind temporal SIMARGL2021 supplement for Framework E1."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))
from experiment_identity import atomic_text  # noqa: E402
from public_archive_audit import CLASSES, LABELS, MEMBERS, POLICY_TRAIN, POLICY_VAL, POLICY_TEST, TOP_FEATURES  # noqa: E402
from public_forward_stage1 import (  # noqa: E402
    COUNT, HASH, LABEL, NUMERIC, PROTO, make_splits, read_cache, transform, validate_member,
)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    cache_manifest = json.loads((args.cache / "manifest.json").read_text())
    audit = json.loads(args.audit.read_text())
    if (cache_manifest.get("source_schema") != "public-LABEL"
            or cache_manifest.get("archive_sha256") != audit["provenance"]["archive_sha256"]
            or cache_manifest.get("labels") != LABELS
            or cache_manifest.get("top_features") != TOP_FEATURES):
        parser.error("Cache or archive audit is not the approved SIMARGL2021 public-LABEL source")
    expected_files = json.loads((args.cache / "cache-files.json").read_text())["member_sha256"]
    parts = {}
    for member in MEMBERS:
        path = args.cache / f"{member}.npz"
        if sha256(path) != expected_files[member]:
            parser.error(f"Cache checksum mismatch: {member}")
        frame = read_cache(path)
        validate_member(frame, audit["parts"][member])
        parts[member] = frame

    train, validation, test, val_new, test_new = make_splits(parts)
    for split, frame, mask in (("validation", validation, val_new), ("test", test, test_new)):
        for index, name in enumerate(CLASSES):
            count = int((mask & frame[LABEL].eq(index).to_numpy()).sum())
            audited = audit["forward_file_split"][split]["by_class"][name]["remaining_unique_same_label_vectors"]
            if count != audited:
                raise ValueError(f"{split}/{name} strict support differs from archive audit")
    strict_val, strict_test = validation[val_new], test[test_new]
    x_train, x_val, x_test = transform(train, (strict_val, strict_test))
    ys = [frame[LABEL].to_numpy(dtype=np.int8) for frame in (train, strict_val, strict_test)]
    if (set(np.unique(ys[0] != 0)) != {False, True}
            or set(np.unique(ys[1] != 0)) != {False, True}
            or set(np.unique(ys[2] != 0)) != {False, True}):
        raise ValueError("Each strict split must contain Normal and Attack labels")

    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    for name, value in (("X_train.pkl", x_train), ("Y_train.pkl", pd.Series(ys[0])),
                        ("X_val.pkl", x_val), ("Y_val.pkl", pd.Series(ys[1])),
                        ("X_test.pkl", x_test), ("Y_test.pkl", pd.Series(ys[2]))):
        value.to_pickle(out / name)
    meta = {
        "dataset": "RoEduNet-SIMARGL2021", "class_names": list(CLASSES), "normal_class": "Normal",
        "feature_names": list(x_train.columns), "categorical_columns": [PROTO], "scaler": "maxabs",
        "oversample": "none", "n_train": len(ys[0]), "n_val": len(ys[1]), "n_test": len(ys[2]),
        "source_schema": "public-LABEL", "split_policy": "forward-strict-feature-novelty",
        "train_members": list(POLICY_TRAIN), "validation_member": POLICY_VAL, "test_member": POLICY_TEST,
        "source_identity": {key: cache_manifest[key] for key in
                            ("source", "source_schema", "archive_sha256", "audit_sha256")},
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2, allow_nan=False) + "\n")
    receipt = {
        "protocol": "part1+part2 train; part3 strict-new validation; part4 strict-new test",
        "novelty_key": "12 top input fields before scaling; feature hashes compared without labels",
        "conflicting_labels": "Retained as distinct feature/label pairs; no archive-wide label curation",
        "source_rows": {"train": int(train[COUNT].sum()), "validation_strict": int(strict_val[COUNT].sum()),
                        "test_strict": int(strict_test[COUNT].sum())},
        "unique_label_pairs": {"train": len(train), "validation_strict": len(strict_val),
                               "test_strict": len(strict_test)},
        "attack_support": {"train": int(np.count_nonzero(ys[0] != 0)),
                           "validation_strict": int(np.count_nonzero(ys[1] != 0)),
                           "test_strict": int(np.count_nonzero(ys[2] != 0))},
        "input_sha256": {"cache_manifest.json": sha256(args.cache / "manifest.json"),
                         "archive_audit.json": sha256(args.audit),
                         **{f"{member}.npz": sha256(args.cache / f"{member}.npz") for member in MEMBERS}},
        "prepared_sha256": {name: sha256(out / name) for name in
                            ("meta.json", "X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl",
                             "X_test.pkl", "Y_test.pkl")},
        "preparation_code_sha256": sha256(Path(__file__)),
    }
    atomic_text(out / "strict-preparation.json", json.dumps(receipt, indent=2, allow_nan=False) + "\n", out)
    print(json.dumps({"rows": {"train": len(ys[0]), "validation_strict": len(ys[1]),
                               "test_strict": len(ys[2])}, "attack_support": receipt["attack_support"]}))


if __name__ == "__main__":
    main()
