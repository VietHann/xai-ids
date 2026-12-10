"""Verified MaxAbs replay and unscaled top-feature CSV for CICIDS-2017."""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.preprocessing import MaxAbsScaler

from prep_utils import split_raw_rows
from threshold_audit import file_sha256

CIC_DIR = Path(__file__).resolve().parents[1] / "CICIDS-2017"
sys.path.insert(0, str(CIC_DIR))
from cicids_preprocessing import CLASS_NAMES, TOP_FEATURES, clean_cicids_rows  # noqa: E402

BOUND_FILES = ("meta.json", "X_train.pkl", "Y_train.pkl")
DATASET = "CICIDS-2017"


def check_meta(meta):
    if (meta.get("dataset") != DATASET or meta.get("feature_set") != "top"
        or meta.get("feature_names") != TOP_FEATURES or meta.get("scaler") != "maxabs"
        or meta.get("categorical_columns") != [] or meta.get("oversample") != "none"
        or meta.get("normal_class") != "BENIGN" or meta.get("class_names") != CLASS_NAMES
        or "max_rows" not in meta or meta["max_rows"] is not None):
        raise ValueError("Expected full, unresampled CICIDS-2017 top-feature MaxAbs artifacts")


def scale_parameters(spec):
    if (type(spec.get("schema_version")) is not int or spec["schema_version"] != 1
        or spec.get("dataset") != DATASET or spec.get("kind") != "maxabs_float32"
        or spec.get("feature_names") != TOP_FEATURES):
        raise ValueError("Unsupported CICIDS-2017 transform")
    scale = np.asarray(spec["scale"], dtype=np.float64)
    if scale.shape != (len(TOP_FEATURES),) or not np.isfinite(scale).all() or (scale <= 0).any():
        raise ValueError("Invalid CICIDS-2017 scale coefficients")
    return scale


def apply_transform(raw, spec):
    scale = scale_parameters(spec)
    if not raw.columns.is_unique or set(raw.columns) != set(TOP_FEATURES):
        raise ValueError("Expected exactly the 15 named CICIDS-2017 top features")
    values = raw.loc[:, TOP_FEATURES].to_numpy(dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError("CICIDS-2017 input values must be finite")
    with np.errstate(over="ignore", invalid="ignore"):
        data = (values / scale).astype(np.float32)
    if not np.isfinite(data).all():
        raise ValueError("CICIDS-2017 transformed values overflow float32")
    return pd.DataFrame(data, columns=TOP_FEATURES)


def read_raw_cic_csv(path, spec, id_column=None):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        if not header or len(header) != len(set(header)):
            raise ValueError("CSV needs unique named columns")
        if id_column is not None and (id_column != "alert_id" or id_column not in header):
            raise ValueError("The optional ID column is alert_id")
        if set(header) - {id_column} != set(TOP_FEATURES):
            raise ValueError("Expected exactly the 15 named CICIDS-2017 top features")
        idxs = [header.index(col) for col in TOP_FEATURES]
        id_idx = header.index(id_column) if id_column else None
        ids, data = [], []
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError("CSV record length does not match its header")
            try:
                data.append([float(row[j]) for j in idxs])
            except ValueError as e:
                raise ValueError("CICIDS-2017 inputs must be numeric") from e
            ids.append(row[id_idx] if id_idx is not None else f"row-{len(ids)}")
    if not data:
        raise ValueError("Input CSV has no feature rows")
    if any(not i.strip() for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("Input row IDs must be nonempty and unique")
    return apply_transform(pd.DataFrame(data, columns=TOP_FEATURES), spec), ids


def load_cic_bound_spec(path, data_hashes, meta):
    check_meta(meta)
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    scale_parameters(spec)
    expected = {name: data_hashes.get(name) for name in BOUND_FILES}
    if not all(expected.values()) or spec.get("prepared_sha256") != expected:
        raise ValueError("CICIDS-2017 transform differs from the verified training artifacts")
    return spec


def replay_spec(raw_dir, prepared):
    """Replay documented source and fit only train; fail on any saved split mismatch."""
    meta = json.loads((prepared / "meta.json").read_text(encoding="utf-8"))
    check_meta(meta)
    if len(list(Path(raw_dir).glob("*.pcap_ISCX.csv"))) != 8:
        raise ValueError("Replay needs all eight CICIDS-2017 flow CSVs")
    X, y = clean_cicids_rows(str(raw_dir), TOP_FEATURES)
    split = split_raw_rows(X, y, meta["test_size"], meta["val_size"], meta["seed"])
    scaler = MaxAbsScaler().fit(split["train"][0].to_numpy(dtype=np.float64))
    spec = {"schema_version": 1, "kind": "maxabs_float32", "dataset": DATASET,
            "feature_names": TOP_FEATURES, "scale": scaler.scale_.tolist(),
            "prepared_sha256": {name: file_sha256(prepared / name) for name in BOUND_FILES}}
    for name, (raw, labels) in split.items():
        x = apply_transform(raw, spec)
        # Only trusted benchmark artifacts generated locally by project preprocessing.
        stored = pd.read_pickle(prepared / f"X_{name}.pkl")
        ys = pd.read_pickle(prepared / f"Y_{name}.pkl")
        if (list(stored.columns) != TOP_FEATURES or x.dtypes.tolist() != stored.dtypes.tolist()
            or not np.array_equal(x.to_numpy(), stored.to_numpy()) or not np.array_equal(labels, ys)):
            raise ValueError(f"Replay does not exactly reproduce the prepared CICIDS-2017 {name} split")
    return spec, split


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw-dir", type=Path, required=True)
    p.add_argument("--prepared-dir", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    spec, split = replay_spec(a.raw_dir, a.prepared_dir)
    with a.out.open("x", encoding="utf-8") as f:
        json.dump(spec, f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({name: len(rows) for name, (rows, _) in split.items()}))


if __name__ == "__main__":
    main()
