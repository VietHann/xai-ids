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
        "max_explained": 2, "top_k": 5, "stage1_lime": True, "out_json": out_json, "out_html": out_html,
    })()
    detect(args)
    result = json.loads(out_json.read_text(encoding="utf-8"))
    assert result["input_rows"] == 1
    assert result["alerts"] == result["explained_alerts"] == 0
    assert result["records"][0]["decision"] == "normal"
    assert "case-id" not in out_html.read_text(encoding="utf-8")



def lgbm_bundle(path):
    from lightgbm import LGBMClassifier
    from simargl_core import save_lime_background

    make_bundle(path)
    payload = joblib.load(path / "model.joblib")
    rng = np.random.default_rng(0)
    frame = pd.DataFrame(rng.random((200, len(payload["model_features"]))), columns=payload["model_features"])
    tcp = rng.integers(0, 2, 200)
    frame[f"{PROTO}_tcp"], frame[f"{PROTO}_udp"] = tcp, 1 - tcp
    payload["model"] = LGBMClassifier(n_estimators=5, verbose=-1, random_state=0).fit(
        frame, (frame[NUMERIC[0]] < .5).astype(int))
    joblib.dump(payload, path / "model.joblib")
    manifest = json.loads((path / "bundle.json").read_text(encoding="utf-8"))
    manifest.update(model_sha256=hashlib.sha256((path / "model.joblib").read_bytes()).hexdigest(),
                    threshold={"threshold": 0.0}, **save_lime_background(path, frame, 42))
    (path / "bundle.json").write_text(json.dumps(manifest), encoding="utf-8")
    return manifest


def run_detect(bundle, folder, name, lime=True):
    write_input(folder / "features.csv")
    args = type("Args", (), {
        "bundle": bundle, "input_csv": folder / "features.csv", "id_column": "case-id", "max_explained": None,
        "top_k": 20, "stage1_lime": lime, "out_json": folder / f"{name}.json", "out_html": folder / f"{name}.html"})()
    detect(args)
    return json.loads(args.out_json.read_text(encoding="utf-8")), args.out_html.read_text(encoding="utf-8")


def test_detect_adds_grouped_lime_for_every_alert(tmp_path):
    bundle = tmp_path / "bundle"
    lgbm_bundle(bundle)
    result, page = run_detect(bundle, tmp_path, "with")
    lime = result["records"][0]["tree_shap"]["stage1_lime"]
    assert result["stage1_lime"] == "included" and result["stage1_lime_ms"] > 0
    assert lime["attack_probability"] == pytest.approx(result["records"][0]["stage1_attack_score"])
    groups = [item["group"] for item in lime["top_groups"]]
    assert PROTO in groups and not any(name.startswith(f"{PROTO}_") for name in groups)
    assert "LIME for P(Attack)" in page
    result, page = run_detect(bundle, tmp_path, "without", lime=False)
    assert result["stage1_lime"] == "disabled" and "LIME" not in page


def test_detect_reports_old_bundle_without_background_and_refuses_changed_background(tmp_path):
    bundle = tmp_path / "bundle"
    manifest = lgbm_bundle(bundle)
    with (bundle / "lime-background.npy").open("ab") as stream:
        stream.write(b"x")
    with pytest.raises(ValueError, match="background"):
        run_detect(bundle, tmp_path, "changed")
    old = {key: value for key, value in manifest.items() if not key.startswith("lime_")}
    (bundle / "bundle.json").write_text(json.dumps(old), encoding="utf-8")
    result, _ = run_detect(bundle, tmp_path, "old")
    assert result["stage1_lime"].startswith("unavailable") and result["explained_alerts"] == 1
