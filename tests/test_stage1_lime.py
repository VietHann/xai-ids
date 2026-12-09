from pathlib import Path
from types import SimpleNamespace
import sys

import numpy as np
import pandas as pd
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from stage1_lime import Stage1Lime, add_stage1_lime


class Stage1:
    feature_name_ = ["Protocol_type_tcp", "Protocol_type_udp", "service_a", "service_b", "flag_S", "flag_R", "count"]
    classes_ = [0, 1]
    def predict_proba(self, frame):
        assert list(frame.columns) == self.feature_name_
        for j in (0, 2, 4):
            assert np.isin(frame.iloc[:, j:j+2], (0, 1)).all()
            assert (frame.iloc[:, j:j+2].sum(axis=1) <= 1).all()
        p = np.full(len(frame), .8)
        return np.column_stack([1-p,p])


def test_lime_targets_attack_column_and_preserves_onehot():
    model = Stage1()
    train = pd.DataFrame([[1,0,1,0,1,0,2],[0,1,0,1,0,1,3]], columns=model.feature_name_)
    explainer = Stage1Lime(model, train, 42)
    class FakeLime:
        def explain_instance(self, row, score, labels, num_features, num_samples):
            assert labels == (1,)
            prob = score(np.array([row, [2, 1, 0, 5]]))
            assert prob[0, 1] == .8
            return SimpleNamespace(predict_proba=prob[0],score=.5,local_exp={1:[(0, .75)]})
    explainer.engine = FakeLime()
    payload, top = explainer.explain(train.iloc[0], .8, 2, 10)
    assert top == [0]
    assert payload["target_class"] == "Attack"
    assert payload["top_groups"] == [{"group":"Protocol_type","weight":.75}]
    with pytest.raises(ValueError, match="disagrees"):
        explainer.explain(train.iloc[0], .7, 2, 10)


def test_no_alert_never_creates_lime_explainer(monkeypatch):
    import stage1_lime
    def bad(*args):
        pytest.fail("Did not expect an optional explainer with no alerts")
    monkeypatch.setattr(stage1_lime,"Stage1Lime",bad)
    assert add_stage1_lime([], None, None, None, 0, 5, 10, 42) == 0
