import hashlib
import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.preprocessing import MaxAbsScaler, OneHotEncoder

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from simargl_core import (  # noqa: E402
    DATASET, TOP_FEATURES, NUMERIC, PROTO, _load_bundle, _read_input, detect,
)


class LowScoreModel:
    classes_ = np.array([0, 1])

    def predict_proba(self, frame):
        return np.tile([0.9, 0.1], (len(frame), 1))


def make_bundle(path):
    path.mkdir()
    train = pd.DataFrame({name: [0.0, 2.0] for name in NUMERIC})
    train[PROTO] = ["tcp", "udp"]
    scaler = MaxAbsScaler().fit(train[NUMERIC])
    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=np.float32).fit(train[[PROTO]])
    model_features = [*NUMERIC, *encoder.get_feature_names_out([PROTO]).tolist()]
    model_file = path / "model.joblib"
    joblib.dump({"model": LowScoreModel(), "scaler": scaler,
                 "encoder": encoder, "model_features": model_features}, model_file)
    digest = hashlib.sha256(model_file.read_bytes()).hexdigest()
    (path / "bundle.json").write_text(json.dumps({
        "schema_version": 1, "dataset": DATASET, "source_schema": "public-LABEL",
        "model_file": model_file.name, "model_sha256": digest,
        "input_features": TOP_FEATURES, "threshold": {"threshold": 0.5},
    }), encoding="utf-8")


def write_input(path):
    row = {name: 0 for name in NUMERIC}
    row[PROTO] = "tcp"
    row["case-id"] = "one"
    pd.DataFrame([row])[ [*TOP_FEATURES, "case-id"] ].to_csv(path, index=False)


def test_input_schema_accepts_exact_features_and_optional_id(tmp_path):
    path = tmp_path / "features.csv"
    write_input(path)
    x, ids = _read_input(path, "case-id")
    assert list(x.columns) == TOP_FEATURES
    assert ids == ["one"]


def test_input_schema_rejects_sensor_label_alias_or_extra_column(tmp_path):
    path = tmp_path / "features.csv"
    row = {name: 0 for name in NUMERIC}
    row[PROTO] = "tcp"
    row["ALERT"] = "Normal"
    pd.DataFrame([row]).to_csv(path, index=False)
    with pytest.raises(ValueError, match="exactly match"):
        _read_input(path, None)


def test_bundle_checksum_is_checked_before_model_load(tmp_path):
    bundle = tmp_path / "bundle"
    make_bundle(bundle)
    with (bundle / "model.joblib").open("ab") as stream:
        stream.write(b"tamper")
    with pytest.raises(ValueError, match="checksum"):
        _load_bundle(bundle)


def test_detect_writes_no_alert_json_and_html(tmp_path):
    bundle = tmp_path / "bundle"
    make_bundle(bundle)
    input_path = tmp_path / "features.csv"
    write_input(input_path)
    out_json, out_html = tmp_path / "out.json", tmp_path / "out.html"
    args = type("Args", (), {
        "bundle": bundle, "input_csv": input_path, "id_column": "case-id",
        "max_explained": 2, "top_k": 5, "out_json": out_json, "out_html": out_html,
    })()
    detect(args)
    result = json.loads(out_json.read_text(encoding="utf-8"))
    assert result["input_rows"] == 1
    assert result["alerts"] == result["explained_alerts"] == 0
    assert result["records"][0]["decision"] == "normal"
    assert "case-id" not in out_html.read_text(encoding="utf-8")

