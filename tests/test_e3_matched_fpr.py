import sys
from pathlib import Path
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e3_matched_fpr import decisions, measure


def test_stage2_consumes_only_alerted_rows_and_maps_class_ids():
    p=[0.4,0.5,0.9]
    y=decisions(p,0.5,[[0.2,0.8],[0.9,0.1]],[0,2],1)
    assert y.tolist()==[1,2,0]
    r=measure([1,0,0],p,0.5,y,['a','normal','b'],1)
    assert r['gate']['fn']==0 and r['wrong_attack_type']==1


def test_no_alerts_needs_no_stage2_rows():
    assert decisions([1.0,0.9],2.0,np.empty((0,2)),[0,2],1).tolist()==[1,1]


def test_rejects_unaligned_and_invalid_scores():
    with pytest.raises(ValueError):
        decisions([0.7,0.2],0.5,[[1.2,-0.2]],[0,2],1)
    with pytest.raises(ValueError):
        decisions([0.7,0.2],0.5,[[0.7,0.3],[0.5,0.5]],[0,2],1)


def test_single_stage_attack_scores_drop_normal_and_renormalize():
    from e3_matched_fpr import conditional_attack_scores
    p=np.array([[0.65,0.10,0.25],[1.0,0.0,0.0]])
    q=conditional_attack_scores(p,np.array([True,True]),[1,2])
    np.testing.assert_allclose(q,[[2/7,5/7],[0.5,0.5]])
    assert decisions([0.35,0.0],0.0,q,[1,2],0).tolist()==[2,1]
