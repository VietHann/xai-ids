import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"Framework"))
import core_review_policy as rp
from nsl_core import paths, bundle_files, verify_bundle, RECIPE
from threshold_audit import file_sha256
from e5_explain_alerts import detect_rows, review_count


class Second:
    def predict_proba(self,x):
        c = x["q"].to_numpy()
        return np.column_stack([c,1-c])


def test_validation_capacity_includes_all_routed_ties_never_split():
    x = pd.DataFrame({"q":[1,.6,.7,.7,.9]})
    p = rp.calibrate([.49,.5,.7,.8,.9], x, Second(), 2, .5, .5)
    assert (p["validation_rows"],p["validation_routed"],p["validation_flagged"],p["cutoff"]) == (5,4,1,.6)
    assert p["status"] == "fitted"


def test_empty_capacity_and_unrouted_have_no_cutoff():
    x = pd.DataFrame({"q":[.7,.7]})
    for scores, model, n in (([0.,0.],None,0),([1.,1.],Second(),2)):
        p = rp.calibrate(scores,x,model,2,.5,.5)
        assert (p["status"],p["cutoff"],p["validation_flagged"],p["validation_routed"]) == (
            "no_eligible_cutoff",None,0,n)
    with pytest.raises(ValueError,match="Invalid review"):
        rp.calibrate([1.,0.,1.],x,Second(),2,.5,.1)


def test_validation_only_policy_bound_without_test_labels(tmp_path,monkeypatch):
    # Construct only the allowed source inputs. Neither Y_val nor any test/inference row exists.
    p = paths(tmp_path,42)
    for d in ("prepared","stage1","stage2","experiment"):
        p[d].mkdir(parents=True,exist_ok=True)
    meta={"class_names":["Normal","A","B"],"normal_class":"Normal","feature_names":["q"]}
    (p["prepared"]/"meta.json").write_text(json.dumps(meta))
    pd.DataFrame({"q":[.51,.71,.81,.91]}).to_pickle(p["prepared"]/"X_val.pkl")
    np.save(p["stage1"]/"p_attack_val.npy",[1.,1.,1.,1.])
    (p["stage1"]/"threshold.json").write_text('{"threshold": 0.5}')
    for f in [p["transform"],p["stage1"]/"model.joblib",*(p["stage2"]/s for s in ["model.zip","model.json","label_map.json"])]:
        f.write_text("placeholder")
    b = rp.bindings(p["prepared"],p["stage1"],p["stage2"],p["transform"])
    sm={"data_sha256":{"X_val.pkl":b["x_val"]},"scores_sha256":{"p_attack_val.npy":b["val_gate_scores"]}}
    (p["stage1"]/"score_manifest.json").write_text(json.dumps(sm))
    (p["experiment"]/"manifest.json").write_text(json.dumps({"datasets":{"nsl-kdd":{"data_sha256":sm["data_sha256"]}}}))
    monkeypatch.setattr(rp,"load_second",lambda *args:(Second(),{}))
    a = rp.fit(p,"nsl-kdd",42,.25)
    (p["prepared"]/"X_test.pkl").write_text("must not deserialize")
    (p["prepared"]/"Y_test.pkl").write_text("must not deserialize")
    assert rp.fit(p,"nsl-kdd",42,.25)==a
    assert a["cutoff"]==.51 and a["validation_flagged"]==1
    with pytest.raises(ValueError,match="stale"):
        rp.validate(a,"nsl-kdd",42,.5,{**b,"stage2_model":"other"})
    for bad in ({"fit_split":"test"}, {"cutoff":0}, {"schema_version":True},
                {"seed":42.0}, {"unrecognized":"never copied"}):
        with pytest.raises(ValueError,match="stale"):
            rp.validate({**a,**bad},"nsl-kdd",42,.5,b)


def test_policy_does_not_change_decision_or_alert_id():
    class Gate:
        classes_=[0,1]
        def predict_proba(self,x):
            return np.array([[.9,.1],[.2,.8],[.4,.6],[.2,.8]])
    x = pd.DataFrame({"q":[.9,.51,.75,.99]})
    args=(x,["bypass","low","equals","high"],Gate(),Second,["A","B"],.5)
    before=detect_rows(*args)[0]
    after=detect_rows(*args,review_cutoff=.75)[0]
    assert [(a["alert_id"],a["predicted_attack_class"]) for a in before] == [(a["alert_id"],a["predicted_attack_class"]) for a in after]
    assert [a["low_stage2_confidence"] for a in before]==[None]*3
    assert [a["low_stage2_confidence"] for a in after]==[True,True,False]


def test_bundle_v1_legacy_v2_required_policy_and_tamper(tmp_path):
    files={}
    for f in bundle_files(tmp_path,42):
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_text(f.name);files[f.relative_to(tmp_path).as_posix()]=file_sha256(f)
    manifest=tmp_path/"bundle.json"
    def emit(v):manifest.write_text(json.dumps(dict(schema_version=v,recipe=RECIPE,seed=42,files=files)))
    emit(1);assert verify_bundle(tmp_path)==42
    emit(2)
    with pytest.raises(ValueError,match="inventory"):verify_bundle(tmp_path)
    pol=tmp_path/rp.FILENAME
    pol.write_text("placeholder");emit(1)
    with pytest.raises(ValueError,match="legacy"):verify_bundle(tmp_path)
    files[rp.FILENAME]=file_sha256(pol);emit(2)
    assert verify_bundle(tmp_path)==42
    pol.write_text("stale")
    with pytest.raises(ValueError,match="hash mismatch"):verify_bundle(tmp_path)

def test_disabled_and_no_eligible_policy_not_conflated():
    alerts=[{"low_stage2_confidence":None}]
    assert review_count(alerts,"not_configured") is None
    assert alerts[0]["low_stage2_confidence"] is None
    assert review_count(alerts,"no_eligible_cutoff") == 0
    assert alerts[0]["low_stage2_confidence"] is False
    assert review_count([],"fitted")==0
