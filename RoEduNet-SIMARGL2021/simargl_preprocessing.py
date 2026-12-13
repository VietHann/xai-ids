#!/usr/bin/env python
"""
RoEduNet-SIMARGL2021 leak-free preprocessing.

Replaces the copy-pasted preprocessing of the legacy scripts (now in legacy/), fixing:
- The TEST set was oversampled (8 scripts), inflating every reported metric.
  -> oversampling is optional and applies to the training split only.
- PROTOCOL_MAP one-hot columns were joined to the shuffled DataFrame by index, so they were attached to the
  wrong rows, and were named from pd.factorize order (appearance) while OneHotEncoder orders categories
  alphabetically. -> OneHotEncoder fit on the training split, applied row-aligned, named from its categories.
- Max-scaling was fit on the full dataset before the split. -> MaxAbsScaler fit on the training split only.
- Unstratified, unseeded split with no validation set. -> seeded, stratified train / val / test split.
- The all-feature scripts used identifier / time columns (FLOW_ID, TOTAL_FLOWS_EXP == FLOW_ID, FIRST_SWITCHED,
  LAST_SWITCHED, L4_SRC_PORT, L4_DST_PORT). Each capture file contains a single class recorded at a different
  time, so these columns identify the file (and therefore the class). -> excluded.

Classes: Normal (ALERT empty), Denial of Service, Port Scanning. The 571-row malware capture is excluded by
default, as in the legacy scripts (--include-malware adds it as a 4th class).

Usage:
    python RoEduNet-SIMARGL2021/simargl_preprocessing.py --features top
    python RoEduNet-SIMARGL2021/simargl_preprocessing.py --features all
    python Framework/All_models.py --data-dir RoEduNet-SIMARGL2021/data/top --model all --seeds 42 43 44
"""

import argparse
import glob
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd

SUITE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SUITE_DIR)
sys.path.insert(0, os.path.join(REPO_DIR, "Framework"))
from experiment_identity import SIMARGL2022_CAPTURE_DAYS, simargl2022_inventory  # noqa: E402
from prep_utils import split_scale_save, stratified_cap  # noqa: E402
from threshold_audit import file_sha256  # noqa: E402

CATEGORICAL = ["PROTOCOL_MAP"]

# Feature subsets of the legacy *_final.py (top) and *_all_final.py (all) scripts
TOP_FEATURES = [
    "PROTOCOL_MAP", "FLOW_DURATION_MILLISECONDS", "TCP_FLAGS", "TCP_WIN_MAX_IN", "TCP_WIN_MAX_OUT",
    "TCP_WIN_MIN_IN", "TCP_WIN_MIN_OUT", "TCP_WIN_MSS_IN", "TCP_WIN_SCALE_IN", "TCP_WIN_SCALE_OUT",
    "SRC_TOS", "DST_TOS",
]
LEAKY_ID_COLUMNS = ["FLOW_ID", "TOTAL_FLOWS_EXP", "FIRST_SWITCHED", "LAST_SWITCHED", "L4_SRC_PORT", "L4_DST_PORT"]
ALL_FEATURES = [
    "FLOW_DURATION_MILLISECONDS", "TCP_WIN_MSS_IN", "TCP_WIN_MAX_IN", "TCP_WIN_MIN_IN", "TCP_WIN_MIN_OUT",
    "PROTOCOL", "PROTOCOL_MAP", "TCP_WIN_MAX_OUT", "TCP_FLAGS", "TCP_WIN_SCALE_OUT", "TCP_WIN_SCALE_IN",
    "SRC_TOS", "DST_TOS", "MIN_IP_PKT_LEN", "MAX_IP_PKT_LEN", "TOTAL_PKTS_EXP", "TOTAL_BYTES_EXP",
    "IN_BYTES", "IN_PKTS", "OUT_BYTES", "OUT_PKTS",
]  # legacy all-feature list minus LEAKY_ID_COLUMNS

FILE_CLASS = {"normal": "Normal", "dos": "Denial of Service", "portscanning": "Port Scanning", "malware": "Malware"}
ALERT_TO_CLASS = {"Denial of Service": "Denial of Service", "Port Scanning": "Port Scanning", "Malware": "Malware"}
CAPTURE_DAY = "_capture_day"

RAW_DIR_CANDIDATES = [
    os.path.join(REPO_DIR, "sensor_db"),
    os.path.join(SUITE_DIR, "sensor_db"),
    os.path.join(REPO_DIR, "Framework", "sigma"),
]


def find_raw_dir(explicit):
    for d in ([explicit] if explicit else RAW_DIR_CANDIDATES):
        if d and glob.glob(os.path.join(d, "normal-*.csv")):
            return d
    raise FileNotFoundError(
        "SIMARGL2021 sensor CSVs (normal-*.csv, dos-*.csv, portscanning-*.csv) not found. Pass --raw-dir or "
        "place them in one of: " + ", ".join(RAW_DIR_CANDIDATES)
    )


def load_simargl(raw_dir, features, include_malware, sensor_members=None, *, keep_capture_day=False):
    numeric = [c for c in features if c not in CATEGORICAL]
    dtypes = {c: np.float32 for c in numeric}
    dtypes.update({c: "category" for c in CATEGORICAL if c in features})
    dtypes["ALERT"] = "category"

    paths = sorted(Path(raw_dir).glob("*.csv"))
    if sensor_members is not None:
        downloaded = {path.name for path in paths
                      if include_malware or not path.name.startswith("malware-")}
        if downloaded != set(sensor_members):
            raise ValueError("SIMARGL2022 CSV inventory differs from audited v1")
        del dtypes["ALERT"]

    frames = []
    for path in paths:
        kind = path.name.split("-")[0]
        if kind not in FILE_CLASS or (kind == "malware" and not include_malware):
            print(f"Skipping {path.name}")
            continue
        expected = sensor_members[path.name] if sensor_members is not None else None
        read_options = {}
        if expected is not None:
            original = path.stat()
            if original.st_size != expected["bytes"] or file_sha256(path) != expected["sha256"]:
                raise ValueError(f"SIMARGL2022 CSV differs from audited v1: {path.name}")
            # Read the literal label. pandas normally treats the string "None" as missing.
            read_options = {"converters": {"ALERT": str}}
        n_rows, kept = 0, []
        chunk_rows = 500_000 if expected is not None else 2_000_000
        for chunk in pd.read_csv(path, usecols=features + ["ALERT"], dtype=dtypes,
                                 chunksize=chunk_rows, **read_options):
            n_rows += len(chunk)
            if expected is not None and not chunk["ALERT"].eq(expected["alert"]).all():
                raise ValueError(f"Unexpected ALERT value in audited capture: {path.name}")
            kept.append(chunk.drop_duplicates())
        df = pd.concat(kept, ignore_index=True).drop_duplicates()

        if expected is not None:
            current = path.stat()
            if n_rows != expected["rows"] or (original.st_size, original.st_mtime_ns) != (current.st_size, current.st_mtime_ns):
                raise ValueError(f"SIMARGL2022 capture changed while reading or has wrong row count: {path.name}")
            df = df.drop(columns="ALERT").assign(Label=FILE_CLASS[kind])
            if keep_capture_day:
                df[CAPTURE_DAY] = expected["capture_day"]
        else:
            # Preserve the old loader's mapping for existing legacy directories.
            label = df["ALERT"].astype(object).map(ALERT_TO_CLASS).fillna("Normal")
            mismatched = int((label != FILE_CLASS[kind]).sum())
            if mismatched:
                print(f"[WARN] {path.name}: {mismatched:,} rows whose ALERT disagrees with the file name")
            df = df.drop(columns="ALERT").assign(Label=label.to_numpy())
        print(f"Loaded {path.name}: {n_rows:,} rows -> {len(df):,} unique")
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    for c in CATEGORICAL:
        if c in df:
            df[c] = df[c].astype(str)
    return df


def strict_capture_split(frame, features, class_names):
    """Deduplicate within each split and remove vectors from earlier captures."""
    if set(frame[CAPTURE_DAY]) != {day for dates in SIMARGL2022_CAPTURE_DAYS.values() for day in dates}:
        raise ValueError("SIMARGL2022 capture split needs all six audited capture days")
    class_ids = {name: idx for idx, name in enumerate(class_names)}
    numeric = [col for col in features if col not in CATEGORICAL]
    seen = pd.Index([], dtype="uint64")
    split, audit = {}, {}
    for name, dates in SIMARGL2022_CAPTURE_DAYS.items():
        part = frame.loc[frame[CAPTURE_DAY].isin(dates), [*features, "Label"]].drop_duplicates(ignore_index=True)
        x = part[features].copy()
        x[numeric] = x[numeric].mask(x[numeric] == 0, np.float32(0))
        hashes = pd.Index(pd.util.hash_pandas_object(x, index=False).to_numpy())
        unique = ~hashes.isin(seen)
        labels = part["Label"]
        audit[name] = {
            "distinct_pairs": len(part),
            "seen_in_earlier_splits": int((~unique).sum()),
            "conflicting_label_vectors": int(hashes[hashes.duplicated(keep=False)].nunique()),
            "support": {label: int(labels.eq(label).sum()) for label in class_names},
            "support_strict": {label: int((labels.eq(label) & unique).sum()) for label in class_names},
        }
        seen = seen.union(hashes.unique(), sort=False)
        split[name] = (x.loc[unique].reset_index(drop=True), labels.loc[unique].map(class_ids).to_numpy())
    return split, audit


def main():
    p = argparse.ArgumentParser(description="Leak-free RoEduNet-SIMARGL2021 preprocessing.")
    p.add_argument("--features", choices=["top", "all"], default="top")
    p.add_argument("--raw-dir", default=None, help="Directory with the sensor CSV files.")
    p.add_argument("--output-dir", default=None, help="Output directory for prepared artifacts.")
    p.add_argument("--source", choices=["legacy", "simargl2022-v1"], default="legacy",
                   help="Verify the official SIMARGL2022 v1 files and record their distinct source identity.")
    p.add_argument("--split-mode", choices=["row", "capture-day"],
                   help="Default for verified 2022: capture-day. Legacy default: row.")
    p.add_argument("--include-malware", action="store_true", help="Add the 571-row malware capture as a 4th class.")
    p.add_argument("--test-size", type=float, help="Row split only. Default: 0.3.")
    p.add_argument("--val-size", type=float, help="Row split only. Default: 0.1.")
    p.add_argument("--oversample", choices=["none", "balance"], default="none",
                   help="Training-split oversampling (default none: models use balanced class weights).")
    p.add_argument("--max-rows", type=int, default=None,
                   help="Stratified subsample of the deduplicated data before splitting (for slow models / quick runs).")
    p.add_argument("--scaler", choices=["maxabs", "minmax", "standard"], default="maxabs",
                   help="Scaler fit on the training split (default maxabs = the legacy divide-by-max scaling).")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    verified = args.source == "simargl2022-v1"
    capture_split = (args.split_mode or ("capture-day" if verified else "row")) == "capture-day"
    if capture_split and (not verified or args.include_malware or any(
        value is not None for value in (args.max_rows, args.val_size, args.test_size)
    )):
        p.error("Capture-day requires the audited SIMARGL2022 v1 three-class source and fixed six dates.")
    features = TOP_FEATURES if args.features == "top" else ALL_FEATURES
    assert not set(features) & set(LEAKY_ID_COLUMNS)
    class_names = ["Normal", "Denial of Service", "Port Scanning"] + (["Malware"] if args.include_malware else [])
    policy = "capture-day-strict" if capture_split else "stratified-row"
    default_output = Path(SUITE_DIR) / "data"
    if verified:
        default_output = default_output / "simargl2022-v1" / policy
    output_dir = Path(args.output_dir) if args.output_dir else default_output / args.features
    raw_dir = find_raw_dir(args.raw_dir)

    source_identity, members = simargl2022_inventory(args.include_malware) if verified else (None, None)
    if verified and output_dir.exists():
        p.error("Verified source output must be a new directory.")
    df = load_simargl(raw_dir, features, args.include_malware, members, keep_capture_day=capture_split)
    n_before = len(df)
    df = df.drop_duplicates()
    n_cross_dupes = n_before - len(df)
    numeric = [c for c in features if c not in CATEGORICAL]
    finite = np.isfinite(df[numeric].to_numpy(copy=False)).all(axis=1)
    n_nonfinite = int((~finite).sum())
    df = df[finite]
    conflicting = int(df.duplicated(subset=features, keep=False).sum())
    print(
        f"Rows after per-file dedup: {n_before:,} | cross-file duplicates dropped: {n_cross_dupes:,} | "
        f"non-finite dropped: {n_nonfinite:,} | remaining: {len(df):,} "
        f"({conflicting:,} rows share a feature vector with a different label)"
    )

    meta = {"dataset": "RoEduNet-SIMARGL2021", "feature_set": args.features, "raw_dir": raw_dir,
            "excluded_id_columns": LEAKY_ID_COLUMNS, "include_malware": args.include_malware,
            "max_rows": args.max_rows}
    if verified:
        meta.update(dataset="SIMARGL2022", source_identity=source_identity, split_policy=policy,
                    nonfinite_rows_after_file_dedup=n_nonfinite)
    val_size = 0.1 if args.val_size is None else args.val_size
    test_size = 0.3 if args.test_size is None else args.test_size
    raw_split = None
    if capture_split:
        raw_split, audit = strict_capture_split(df, features, class_names)
        meta.update(capture_days=SIMARGL2022_CAPTURE_DAYS, capture_audit=audit)
        total_rows = sum(len(pair[1]) for pair in raw_split.values())
        val_size, test_size = len(raw_split["val"][1]) / total_rows, len(raw_split["test"][1]) / total_rows
        X = y = None
    else:
        y = df["Label"].map({c: i for i, c in enumerate(class_names)}).to_numpy()
        X = df[features].reset_index(drop=True)
        X, y = stratified_cap(X, y, args.max_rows, args.seed)

    if verified:
        output_dir.mkdir(parents=True)
    split_scale_save(
        X, y, class_names, output_dir,
        categorical_cols=CATEGORICAL,
        test_size=test_size, val_size=val_size,
        scaler=args.scaler, oversample=args.oversample, seed=args.seed,
        normal_class="Normal", meta_extra=meta, raw_split=raw_split,
    )


if __name__ == "__main__":
    main()
