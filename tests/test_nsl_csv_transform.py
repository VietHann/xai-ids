import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.preprocessing import OneHotEncoder, StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from nsl_csv_transform import (
    BOUND_FILES, CATEGORICAL_COLUMNS, NUMERIC_COLUMNS, RAW_COLUMNS,
    apply_transform, load_bound_spec, output_columns, read_raw_csv,
)


@pytest.fixture
def reference():
    raw = pd.DataFrame({c: [0., 2.] for c in NUMERIC_COLUMNS})
    for c in CATEGORICAL_COLUMNS:
        raw[c] = ["z", "a"]
    enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False).fit(raw[CATEGORICAL_COLUMNS])
    scaler = StandardScaler().fit(raw.loc[:, list(NUMERIC_COLUMNS)])
    vocab = {c: cats.tolist() for c, cats in zip(CATEGORICAL_COLUMNS, enc.categories_)}
    spec = {
        "schema_version": 1, "dataset": "NSL-KDD", "raw_columns": list(RAW_COLUMNS),
        "vocab": vocab, "mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(),
        "feature_names": output_columns(vocab),
        "prepared_sha256": {f: str(i) * 64 for i, f in enumerate(BOUND_FILES)},
    }
    return raw, enc, scaler, spec


def test_prediction_transform_matches_sklearn_including_unknown(reference):
    raw, enc, scaler, spec = reference
    raw.loc[1, "service"] = "new"
    x, unknown = apply_transform(raw, spec)
    expected = np.hstack([scaler.transform(raw.loc[:, list(NUMERIC_COLUMNS)]),
                          enc.transform(raw[CATEGORICAL_COLUMNS])])
    assert x.columns.tolist() == spec["feature_names"]
    np.testing.assert_array_equal(x.to_numpy(), expected)
    assert unknown == {"protocol_type": 0, "service": 1, "flag": 0}


def test_name_alignment_and_id_preservation(tmp_path, reference):
    raw, _, _, spec = reference
    expected, _ = apply_transform(raw, spec)
    raw = raw.loc[:, list(reversed(RAW_COLUMNS))]
    raw.insert(5, "alert_id", ["009", "x"])
    f = tmp_path / "raw.csv"
    raw.to_csv(f, index=False)
    x, ids, _ = read_raw_csv(f, spec, "alert_id")
    assert ids == ["009", "x"]
    pd.testing.assert_frame_equal(x, expected)
    with pytest.raises(ValueError, match="41 named"):
        read_raw_csv(f, spec)


@pytest.mark.parametrize("bad,match", [
    ("missing", "41 named"), ("extra", "41 named"), ("duplicate", "unique column"),
    ("short", "wrong number"), ("long", "wrong number"), ("empty", "no feature"),
    ("nonfinite", "finite"), ("missing-cat", "categorical"), ("duplicate-id", "IDs"),
])
def test_rejects_invalid_csv(tmp_path, reference, bad, match):
    raw, _, _, spec = reference
    if bad == "missing":
        raw = raw.drop(columns=[RAW_COLUMNS[0]])
    elif bad == "extra":
        raw["label"] = "normal"
    elif bad == "duplicate":
        raw = pd.concat([raw, raw[[RAW_COLUMNS[0]]]], axis=1)
    elif bad == "empty":
        raw = raw.iloc[:0]
    elif bad == "nonfinite":
        raw.loc[0, RAW_COLUMNS[0]] = float("inf")
    elif bad == "missing-cat":
        raw.loc[0, CATEGORICAL_COLUMNS[0]] = ""
    elif bad == "duplicate-id":
        raw["alert_id"] = "same"
    data = raw.to_csv(index=False).splitlines()
    if bad == "short":
        data[1] = data[1].rsplit(",", 1)[0]
    if bad == "long":
        data[1] += ",field"
    path = tmp_path / "bad.csv"
    path.write_text("\n".join(data) + "\n")
    with pytest.raises(ValueError, match=match):
        read_raw_csv(path, spec, "alert_id" if bad == "duplicate-id" else None)


def test_binding_rejects_other_prep_or_invalid_scale(tmp_path, reference):
    _, _, _, spec = reference
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))
    meta = {"dataset": "NSL-KDD", "oversample": "none", "feature_names": spec["feature_names"]}
    assert load_bound_spec(path, spec["prepared_sha256"], meta) == spec
    with pytest.raises(ValueError, match="does not match"):
        load_bound_spec(path, {**spec["prepared_sha256"], "X_train.pkl": "f" * 64}, meta)
    spec["scale"][0] = 0
    path.write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="scaling"):
        load_bound_spec(path, spec["prepared_sha256"], meta)
