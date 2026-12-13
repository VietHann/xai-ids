"""Prepare an explicitly identified public SIMARGL2021-LABEL E1 split."""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path

import numpy as np
import pandas as pd

from public_archive_audit import CLASSES, LABELS, MEMBERS, TOP_FEATURES
from public_forward_stage1 import COUNT, HASH, LABEL, collapse, extract_member, read_cache, validate_member, write_cache
from simargl_preprocessing import CATEGORICAL


def sha256_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def remove_conflicting_vectors(frame):
    """Discard every input vector whose public labels disagree across source rows."""
    per_vector = frame.groupby(HASH, sort=False)[LABEL].nunique()
    conflicting = per_vector.index[per_vector > 1]
    kept = frame.loc[~frame[HASH].isin(conflicting)].drop_duplicates(HASH, keep="first").copy()
    if kept[HASH].duplicated().any():
        raise ValueError("A feature vector remains more than once after conflict removal")
    return kept, int(len(conflicting))


def source_manifest(archive_sha, audit_sha, audit, chunk_rows):
    repo = Path(__file__).resolve().parents[1]
    code_files = (
        Path(__file__).name, "public_archive_audit.py", "public_forward_stage1.py",
        "simargl_preprocessing.py", "../Framework/prep_utils.py",
    )
    return {
        "source": "h2020simargl/simargl2021-network-intrusion-detection-dataset",
        "source_schema": "public-LABEL",
        "archive_sha256": archive_sha,
        "audit_sha256": audit_sha,
        "chunk_rows": chunk_rows,
        "labels": LABELS,
        "top_features": TOP_FEATURES,
        "code_sha256": {name: hashlib.sha256((Path(__file__).parent / name).resolve().read_bytes()).hexdigest()
                        for name in code_files},
        "versions": {name: version(name) for name in ("numpy", "pandas", "scikit-learn")},
    }


def read_archive(archive, audit, cache, manifest, chunk_rows):
    cache.mkdir(parents=True, exist_ok=True)
    marker = cache / "manifest.json"
    if marker.exists() and json.loads(marker.read_text(encoding="utf-8")) != manifest:
        raise ValueError("Public SIMARGL cache is bound to different source or code")
    if not marker.exists():
        if any(cache.iterdir()):
            raise ValueError("Refusing to adopt a nonempty public SIMARGL cache without its manifest")
        marker.write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    cache_manifest = cache / "cache-files.json"
    cache_receipt = {"source_manifest_sha256": hashlib.sha256(
        json.dumps(manifest, sort_keys=True).encode()).hexdigest(), "member_sha256": {}}
    if cache_manifest.exists():
        stored = json.loads(cache_manifest.read_text(encoding="utf-8"))
        if stored.get("source_manifest_sha256") != cache_receipt["source_manifest_sha256"]:
            raise ValueError("Public SIMARGL cache receipts refer to different input/code")
        cache_receipt = stored

    def save_cache_receipt():
        temp = cache_manifest.with_suffix(".tmp")
        temp.write_text(json.dumps(cache_receipt, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        temp.replace(cache_manifest)

    parts = []
    with __import__("zipfile").ZipFile(archive) as z:
        names = set(z.namelist())
        if names != set(MEMBERS):
            raise ValueError("Public SIMARGL archive inventory differs from the audited four-member version")
        for member in MEMBERS:
            path = cache / f"{member}.npz"
            if path.exists():
                expected_sha = cache_receipt["member_sha256"].get(member)
                actual_sha = sha256_file(path)
                if expected_sha != actual_sha:
                    raise ValueError(f"Public SIMARGL cache checksum mismatch: {member}")
                frame = read_cache(path)
            else:
                print(f"Reading {member}", flush=True)
                frame = extract_member(z, member, chunk_rows)
                write_cache(path, frame)
                cache_receipt["member_sha256"][member] = sha256_file(path)
                save_cache_receipt()
            validate_member(frame, audit["parts"][member])
            print(f"{member}: {len(frame):,} unique vector/label pairs", flush=True)
            parts.append(frame)
    combined = collapse(pd.concat(parts, ignore_index=True))
    kept, conflicts = remove_conflicting_vectors(combined)
    y = kept[LABEL].to_numpy(dtype=np.int64)
    x = kept[TOP_FEATURES].copy()
    if (not len(x) or set(np.unique(y)) != set(range(len(CLASSES)))
            or len(x) != len(np.unique(kept[HASH]))):
        raise ValueError("Expected unique, nonconflicting inputs from all three public SIMARGL classes")
    counts = {name: int(np.count_nonzero(y == i)) for i, name in enumerate(CLASSES)}
    rows = {name: int(kept.loc[kept[LABEL] == i, COUNT].sum()) for i, name in enumerate(CLASSES)}
    return x, y, {"unique_pair_rows_before_conflict_exclusion": len(combined),
                  "conflicting_vector_groups_excluded": conflicts, "unique_vectors_after_exclusion": len(kept),
                  "support_unique_vectors": counts, "source_row_multiplicity_by_retained_label": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True, help="Private resumable per-member vectors")
    parser.add_argument("--out", type=Path, required=True, help="New preprocessed E1 directory")
    parser.add_argument("--seed", type=int, default=42, help="Fixed stratified split seed")
    parser.add_argument("--chunk-rows", type=int, default=250_000)
    args = parser.parse_args()
    if args.chunk_rows < 1 or not 0 <= args.seed < 2**32:
        parser.error("Invalid chunk size or split seed")
    if args.out.exists() and any(args.out.iterdir()):
        parser.error("Prepared output must be a new or empty directory")
    audit = json.loads(args.audit.read_text(encoding="utf-8"))
    archive_sha = sha256_file(args.archive)
    if audit.get("provenance", {}).get("archive_sha256") != archive_sha or (
        audit.get("mapping") != LABELS or audit.get("top_features") != TOP_FEATURES
    ):
        parser.error("Archive or schema differs from the completed SIMARGL2021 public-LABEL audit")
    audit_sha = sha256_file(args.audit)
    manifest = source_manifest(archive_sha, audit_sha, audit, args.chunk_rows)
    x, y, prep_audit = read_archive(args.archive, audit, args.cache, manifest, args.chunk_rows)

    args.out.mkdir(parents=True, exist_ok=True)
    from prep_utils import split_scale_save

    meta = split_scale_save(
        x, y, list(CLASSES), args.out, categorical_cols=CATEGORICAL,
        test_size=0.3, val_size=0.1, scaler="maxabs", oversample="none", seed=args.seed,
        normal_class="Normal",
        meta_extra={
            "dataset": "RoEduNet-SIMARGL2021", "source_identity": manifest,
            "source_schema": "public-LABEL", "split_policy": "stratified-unique-vector-after-conflict-exclusion",
            "split_seed": args.seed, "top_feature_names": TOP_FEATURES,
            "preprocessing_audit": prep_audit,
        },
    )
    report = {"manifest": manifest, "preprocessing": prep_audit,
              "split": {key: meta[f"n_{key}"] for key in ("train", "val", "test")},
              "class_names": list(CLASSES), "feature_names": meta["feature_names"]}
    (args.out / "source-audit.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["preprocessing"], allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
