from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"Framework"))
from e5_explain_alerts import read_features, detect_rows, shap_margin_parts, render_html


class Stage1:
    classes_=[0,1]
    def predict_proba(self,x):
        p=x["f"].to_numpy()
        return np.column_stack([1-p,p])


class Stage2:
    def predict_proba(self,x):
        assert x["f"].tolist()==[0.8,0.95]
        return [[0.6,0.4],[0.2,0.8]]


def test_gate_calls_stage2_only_on_alerts_and_preserves_ids():
    x=pd.DataFrame({"f":[0.2,0.8,0.1,0.95]})
    a,flagged,model,times=detect_rows(x,["a","b","c","d"],Stage1(),Stage2,["X","Y"],.8,.65)
    assert [q["alert_id"] for q in a]==["b","d"]
    assert [q["predicted_attack_class"] for q in a]==["X","Y"]
    assert [q["low_stage2_confidence"] for q in a]==[True,False]
    assert flagged.index.tolist()==[1,3]


def test_no_alert_does_not_load_second_model():
    def fail():
        raise AssertionError("No alert should load Stage 2")
    a,_,model,times=detect_rows(pd.DataFrame({"f":[0.2]}),["a"],Stage1(),fail,["X","Y"],.8)
    assert a==[] and model is None and times["stage2_ms"]==0


def test_processed_csv_checks_schema_order_and_ids(tmp_path):
    p=tmp_path/"x.csv"
    p.write_text("id,a,b\n007,1,2\n")
    x,ids=read_features(p,["a","b"],"id")
    assert ids==["007"] and x.columns.tolist()==["a","b"]
    p.write_text("id,b,a\n007,1,2\n")
    with pytest.raises(ValueError,match="feature list"):
        read_features(p,["a","b"],"id")
    p.write_text("id,a,b\nx,1,2\nx,2,1\n")
    with pytest.raises(ValueError,match="unique"):
        read_features(p,["a","b"],"id")
    p.write_text("id,a,b\nx,1,inf\n")
    with pytest.raises(ValueError,match="finite"):
        read_features(p,["a","b"],"id")


def test_shap_additivity_validates_raw_not_probability_and_fails_loudly():
    a,base,raw,err=shap_margin_parts([[0.3,-0.1]],0.5,[0.7],2)
    assert err[0]<1e-12
    with pytest.raises(ValueError,match="raw margin"):
        shap_margin_parts([[0.3,-0.1]],0.5,[0.67],2)


def test_html_escapes_alert_ids_labels_and_terms():
    x={"alert_id":"<script>x</script>","predicted_attack_class":"A & B",
       "stage1_attack_score":0.9,"stage1_threshold":0.3,"explanation":{"status":"not_explained_limit"}}
    out=render_html({"counts":{"alerts":1},"alerts":[x]},20)
    assert "<script>" not in out and "&lt;script&gt;" in out and "A &amp; B" in out


def test_csv_rejects_extra_row_fields(tmp_path):
    p=tmp_path/"ragged.csv"
    p.write_text("a,b\n1,2,3\n")
    with pytest.raises(ValueError,match="number of fields"):
        read_features(p,["a","b"])


def test_lightgbm_feature_spaces_are_canonicalized_without_reordering():
    from types import SimpleNamespace
    from e5_explain_alerts import validate_stage1_schema

    expected = ["Packet Length Std", "Destination Port"]
    model = SimpleNamespace(feature_name_=["Packet_Length_Std", "Destination_Port"], classes_=[0, 1])
    validate_stage1_schema(model, expected)
    model.feature_name_ = list(reversed(model.feature_name_))
    with pytest.raises(ValueError, match="feature list"):
        validate_stage1_schema(model, expected)
    with pytest.raises(ValueError, match="feature list"):
        validate_stage1_schema(model, ["Packet Length", "Packet_Length"])
    model.feature_name_ = ["Packet_Length_Std", "Destination_Port"]
    model.classes_ = [1, 0]
    with pytest.raises(ValueError, match="output order"):
        validate_stage1_schema(model, expected)
