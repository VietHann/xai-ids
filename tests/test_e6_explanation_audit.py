from pathlib import Path
import sys
import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"Framework"))
from e6_explanation_audit import compact_rows, expand_rows, donor_replace, jaccard, effects, sample_routed


def test_group_encoding_round_trips_and_rejects_invalid_one_hot():
    groups=[(0,2),(1,)]
    x=np.array([[0,12,0],[1,4,0],[0,-3,1]],dtype=float)
    compact=compact_rows(x,groups)
    np.testing.assert_array_equal(compact,[[0,12],[1,4],[2,-3]])
    np.testing.assert_array_equal(expand_rows(compact,groups),x)
    with pytest.raises(ValueError): compact_rows([[1,3,1]],groups)
    with pytest.raises(ValueError): expand_rows([[2.3,1]],groups)


def test_donor_replaces_group_as_unit_and_paired_random_is_equal_size():
    groups=[(0,1),(2,)]
    row=np.array([1,0,1.]); donor=np.array([0,1,2.])
    np.testing.assert_array_equal(donor_replace(row,donor,groups,[0]),[0,1,1])
    r=effects(3,row,[donor],groups,[0],[[1,0]],lambda a: a[:,0]*3)
    assert r["top_abs_change"]==3 and r["random_abs_change"]==0 and r["paired_abs_delta"]==3


def test_seeded_sampling_never_includes_rows_rejected_at_gate():
    y=np.array([0,0,1,1]); gate=np.array([True,False,True,False])
    a,s=sample_routed(y,gate,["normal","attack"],2,np.random.default_rng(42))
    assert a==[0,2] and s["normal"]=={"sampled":1,"routed":1}
    assert jaccard([1,2],[2,3])==pytest.approx(1/3)
    assert jaccard([],[]) is None


def test_cic_audit_uses_numeric_singletons_and_checks_metadata():
    import pandas as pd
    from e6_explanation_audit import dataset_groups

    frame = pd.DataFrame({f"f {j}": [1.] for j in range(15)})
    meta = {"dataset": "CICIDS-2017", "oversample": "none", "feature_set": "top",
            "categorical_columns": [], "feature_names": list(frame.columns)}
    assert dataset_groups("cicids-2017", meta, frame) == [(j,) for j in range(15)]
    with pytest.raises(ValueError, match="matching metadata"):
        dataset_groups("cicids-2017", {**meta, "oversample": "yes"}, frame)
    with pytest.raises(ValueError, match="numeric"):
        dataset_groups("cicids-2017", meta, frame.astype(str))
