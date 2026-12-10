import csv
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from cic_csv_transform import BOUND_FILES, CLASS_NAMES, TOP_FEATURES, apply_transform, load_cic_bound_spec, read_raw_cic_csv


@pytest.fixture
def inputs():
    data = pd.DataFrame(np.arange(30, dtype=float).reshape(2, 15) - 3, columns=TOP_FEATURES)
    spec = {"schema_version": 1, "dataset": "CICIDS-2017", "kind": "maxabs_float32",
            "feature_names": TOP_FEATURES, "scale": [4] * 15,
            "prepared_sha256": {f: str(i) * 64 for i, f in enumerate(BOUND_FILES)}}
    return data, spec


def test_raw_numeric_conversion_and_name_alignment(tmp_path, inputs):
    data, spec = inputs
    raw = data.assign(alert_id=["009", "010"])
    f = tmp_path / "flow.csv"
    raw.loc[:, list(reversed(raw.columns))].to_csv(f, index=False)
    x, ids = read_raw_cic_csv(f, spec, "alert_id")
    pd.testing.assert_frame_equal(x, (data / 4).astype(np.float32))
    assert ids == ["009", "010"]


@pytest.mark.parametrize(("case", "err"), [
    ("missing", "15 named"), ("extra", "15 named"), ("duplicate", "unique"),
    ("cic2018", "15 named"), ("ragged", "record length"), ("nan", "finite"),
    ("overflow", "overflow"), ("blank", "numeric"), ("duplicate-id", "unique"),
])
def test_raw_rejects_invalid_input(tmp_path, inputs, case, err):
    data, spec = inputs
    header = list(data.columns)
    rows = data.to_numpy().tolist()
    if case == "missing":
        header.pop()
    elif case == "extra":
        header.append("Label")
    elif case == "duplicate":
        header[-1] = header[0]
    elif case == "cic2018":
        header[header.index("Destination Port")] = "Dst Port"
    elif case == "ragged":
        rows[0].pop()
    elif case == "nan":
        rows[0][0] = "NaN"
    elif case == "overflow":
        rows[0][0] = "1e300"
    elif case == "blank":
        rows[0][0] = ""
    elif case == "duplicate-id":
        header.append("alert_id")
        for row in rows:
            row.append("same")
    path = tmp_path / "bad.csv"
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    with pytest.raises(ValueError, match=err):
        read_raw_cic_csv(path, spec, "alert_id" if case == "duplicate-id" else None)


def test_binding_only_accepts_matching_artifact_fingerprints(tmp_path, inputs):
    data, spec = inputs
    meta = {"dataset":"CICIDS-2017", "feature_set":"top", "feature_names":TOP_FEATURES,
            "scaler":"maxabs", "categorical_columns":[], "oversample":"none",
            "normal_class":"BENIGN", "class_names":CLASS_NAMES, "max_rows":None}
    p = tmp_path / "spec.json"
    p.write_text(json.dumps(spec))
    assert load_cic_bound_spec(p, spec["prepared_sha256"], meta) == spec
    with pytest.raises(ValueError, match="verified"):
        load_cic_bound_spec(p, {"meta.json":"changed"}, meta)
    with pytest.raises(ValueError, match="unresampled"):
        load_cic_bound_spec(p, spec["prepared_sha256"], {**meta, "max_rows":50})
    spec["scale"][0] = 0
    with pytest.raises(ValueError, match="scale"):
        apply_transform(data, spec)
