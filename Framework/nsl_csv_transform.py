"""Export and apply a train-only NSL-KDD transform for offline CSV inference."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd

from NSL_preprossing import CATEGORICAL_COLUMNS, FEATURE_NAMES
from threshold_audit import file_sha256

RAW_COLUMNS = tuple(c for c in FEATURE_NAMES if c not in {"label", "difficulty"})
NUMERIC_COLUMNS = tuple(c for c in RAW_COLUMNS if c not in CATEGORICAL_COLUMNS)
BOUND_FILES = ("meta.json", "X_train.pkl", "Y_train.pkl")


def output_columns(vocab):
    return list(NUMERIC_COLUMNS) + [
        ("Protocol_type_" if col == "protocol_type" else f"{col}_") + value
        for col in CATEGORICAL_COLUMNS for value in vocab[col]
    ]


def _parameters(spec):
    if type(spec.get("schema_version")) is not int or spec["schema_version"] != 1 or (
        spec.get("dataset") != "NSL-KDD" or spec.get("raw_columns") != list(RAW_COLUMNS)
    ):
        raise ValueError("Not a supported NSL-KDD transform spec")
    vocab = spec["vocab"]
    if not isinstance(vocab, dict) or set(vocab) != set(CATEGORICAL_COLUMNS):
        raise ValueError("Invalid NSL-KDD categorical vocabulary")
    for values in vocab.values():
        if not isinstance(values, list) or not values or any(
            not isinstance(item, str) or not item.strip() for item in values
        ) or len(set(values)) != len(values):
            raise ValueError("Invalid NSL-KDD category list")
    center = np.asarray(spec["mean"], dtype=np.float64)
    scale = np.asarray(spec["scale"], dtype=np.float64)
    if (center.shape != (len(NUMERIC_COLUMNS),) or scale.shape != center.shape
        or not np.isfinite(center).all() or not np.isfinite(scale).all() or (scale <= 0).any()):
        raise ValueError("Invalid NSL-KDD scaling parameters")
    if spec.get("feature_names") != output_columns(vocab):
        raise ValueError("Invalid NSL-KDD output feature order")
    return vocab, center, scale


def apply_transform(raw, spec):
    """Require the exact raw feature set; align by name and retain row order."""
    vocab, center, scale = _parameters(spec)
    if not raw.columns.is_unique or set(raw.columns) != set(RAW_COLUMNS):
        raise ValueError("CSV must contain exactly the 41 named NSL-KDD features")
    raw = raw.loc[:, list(RAW_COLUMNS)]
    numeric = raw.loc[:, list(NUMERIC_COLUMNS)].apply(pd.to_numeric, errors="raise").to_numpy(dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        numeric = (numeric - center) / scale
    if not np.isfinite(numeric).all():
        raise ValueError("NSL-KDD numeric features and transformed values must be finite")
    blocks = [numeric]
    unknown = {}
    for col in CATEGORICAL_COLUMNS:
        values = raw[col]
        if not values.map(lambda item: isinstance(item, str) and bool(item.strip())).all():
            raise ValueError(f"Missing or non-string categorical feature: {col}")
        pos = pd.Index(vocab[col]).get_indexer(values)
        keep = pos >= 0
        hot = np.zeros((len(raw), len(vocab[col])), dtype=np.float64)
        hot[np.flatnonzero(keep), pos[keep]] = 1.0
        blocks.append(hot)
        unknown[col] = int((~keep).sum())
    return pd.DataFrame(np.hstack(blocks), columns=spec["feature_names"]), unknown


def read_raw_csv(path, spec, id_column=None):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        if not header or len(header) != len(set(header)):
            raise ValueError("CSV needs a header with unique column names")
        if id_column is not None and (id_column != "alert_id" or id_column not in header):
            raise ValueError("For raw NSL-KDD the optional ID column must be alert_id")
        if set(header) - {id_column} != set(RAW_COLUMNS):
            raise ValueError("CSV must contain exactly the 41 named NSL-KDD features")
        rows = []
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError("CSV has a row with the wrong number of fields")
            rows.append(row)
    if not rows:
        raise ValueError("Input CSV has no feature rows")
    raw = pd.DataFrame(rows, columns=header)
    ids = raw.pop(id_column).tolist() if id_column else [f"row-{i}" for i in range(len(raw))]
    if any(not i.strip() for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("Input row IDs must be nonempty and unique")
    x, unknown = apply_transform(raw, spec)
    return x, ids, unknown


def load_bound_spec(path, data_hashes, meta):
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    _parameters(spec)
    if (meta.get("dataset") != "NSL-KDD" or meta.get("oversample") != "none"
        or spec["feature_names"] != meta["feature_names"]
        or spec.get("prepared_sha256") != {name: data_hashes[name] for name in BOUND_FILES}):
        raise ValueError("NSL-KDD transform does not match the verified prepared training artifacts")
    return spec


def export_spec(train_file, prepared_dir):
    """Replay the original split, and prove the transform against trusted train artifacts."""
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import StandardScaler
    from NSL_preprossing import ATTACK_MAP, CLASS_NAMES

    prepared_dir = Path(prepared_dir)
    meta = json.loads((prepared_dir / "meta.json").read_text(encoding="utf-8"))
    if (meta.get("dataset") != "NSL-KDD" or meta.get("oversample") != "none"
        or meta.get("class_names") != CLASS_NAMES or meta.get("normal_class") != "Normal"):
        raise ValueError("Expected original non-resampled NSL-KDD prepared training artifacts")
    raw = pd.read_csv(train_file, names=FEATURE_NAMES, index_col=False, on_bad_lines="error")
    labels = raw["label"].map(ATTACK_MAP)
    if labels.isna().any():
        raise ValueError("Unmapped attack labels in NSL-KDD training source")
    fit, _, y_fit, _ = train_test_split(
        raw.loc[:, list(RAW_COLUMNS)], labels.to_numpy(dtype=np.int64),
        test_size=meta["val_size"], stratify=labels, random_state=meta["seed"],
    )
    scale = StandardScaler().fit(fit.loc[:, list(NUMERIC_COLUMNS)].astype(np.float64))
    vocab = {col: sorted(fit[col].unique().tolist()) for col in CATEGORICAL_COLUMNS}
    spec = {
        "schema_version": 1, "dataset": "NSL-KDD", "raw_columns": list(RAW_COLUMNS),
        "vocab": vocab, "mean": scale.mean_.tolist(), "scale": scale.scale_.tolist(),
        "feature_names": output_columns(vocab),
        "prepared_sha256": {name: file_sha256(prepared_dir / name) for name in BOUND_FILES},
    }
    transformed, _ = apply_transform(fit, spec)
    # Local trusted pickle inputs only. Export the inference transform as plain JSON.
    x_recorded = pd.read_pickle(prepared_dir / "X_train.pkl")
    y_recorded = pd.read_pickle(prepared_dir / "Y_train.pkl")
    if (spec["feature_names"] != meta["feature_names"]
        or list(x_recorded.columns) != spec["feature_names"]
        or not np.array_equal(y_fit, y_recorded)
        or not np.array_equal(transformed.to_numpy(), x_recorded.to_numpy())):
        raise ValueError("Replayed transform does not reproduce the prepared NSL-KDD training split")
    return spec


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--train-file", type=Path, required=True)
    p.add_argument("--prepared-dir", type=Path, required=True, help="Trusted, non-resampled prepared artifact directory")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    spec = export_spec(a.train_file, a.prepared_dir)
    # Refuse to clobber an existing input or previously generated spec.
    with a.out.open("x", encoding="utf-8") as f:
        json.dump(spec, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
