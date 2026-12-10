import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e3_native_replay import metrics, single_predictions, verify


def test_native_argmax_is_not_mass_threshold_even_with_ties():
    # normal is class 1, attack IDs 0 and 2. The first row has 60% attack
    # mass, but Normal is the largest single class. Argmax breaks ties by ID.
    p = np.array([[.32,.40,.28],[.50,.50,0],[.01,.49,.50],[.25,.50,.25]])
    native, gated = single_predictions(p, 1, 0.5)
    assert native.tolist() == [1,0,2,1]
    assert gated.tolist() == [0,0,2,0]


def test_counts_separate_wrong_family_from_gate_miss():
    y, pred = np.array([1,1,0,0,2,2]), np.array([1,2,1,0,0,2])
    m, c = metrics(y,pred,["a","normal","b"],1)
    assert (m["tn"],m["fp"],m["fn"],m["tp"],m["wrong_attack_type"]) == (1,1,1,3,1)
    assert (m["fpr"],m["fnr"],m["macro_f1"]) == (.5,.25,.5)
    assert c == [[1,1,0],[0,1,1],[1,0,1]]
    with pytest.raises(ValueError,match="Labels out"):
        metrics(y,pred[:-1],["a","normal","b"],1)


def test_changed_inputs_rejected_before_checkpoint_read(tmp_path):
    (tmp_path/"marker").write_text("changed")
    with pytest.raises(ValueError,match="Fingerprint mismatch"):
        verify(tmp_path,{"marker":"0"*64})
