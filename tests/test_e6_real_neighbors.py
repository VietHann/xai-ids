import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"Framework"))
from e6_real_neighbors import (nearest, score_surrogate, summary, surrogate_values,
                               train_scale, unique_pool, stage2_bundle_paths)


def test_neighbor_rows_are_real_distinct_and_not_anchor():
    pool=np.array([[1.,5.,0.],[1,5,0],[1,5,1],[2,5,0],[1,5,-8],[1,5,2]])
    pool=pool[unique_pool(pool)]
    anchor=np.array([1,5,0])
    ids,dist=nearest(pool,anchor,[0],np.array([1,1,5]),3)
    np.testing.assert_array_equal(pool[ids],[[1,5,1],[1,5,2],[2,5,0]])
    np.testing.assert_allclose(dist,[.2/3,.4/3,1/3])
    with pytest.raises(ValueError,match="Too few"):
        nearest(pool,anchor,[0],np.ones(3),20)


def test_scale_ties_and_fail_closed():
    a=np.zeros((5,2)); a[0,1]=9
    np.testing.assert_array_equal(train_scale(a),[1,9])
    with pytest.raises(ValueError):
        nearest(a,[0,1],[],[0,1],1)
    with pytest.raises(ValueError):
        summary([float("nan")])


def test_raw_surrogate_mae_and_anchor_baseline():
    r=score_surrogate([-0.5,1.25],[.1,.7],1.2,.4)
    assert r["out_of_bounds_rate"]==1.
    assert r["mae"]==pytest.approx(.575) # raw values, not clipped
    assert r["constant_mae"]==pytest.approx(.3)
    assert r["advantage"]<0 and r["anchor_abs_err"]==pytest.approx(.8)
    with pytest.raises(ValueError):
        score_surrogate([float("inf")],[0.4],.4,.4)


def test_surrogate_replays_lime_native_linear_model():
    from lime.lime_tabular import LimeTabularExplainer
    rng=np.random.default_rng(7)
    x=np.column_stack((rng.integers(0,3,180),rng.normal(size=(180,2))))
    expl=LimeTabularExplainer(x,categorical_features=[0],random_state=13)
    def probs(z):
        p=1/(1+np.exp(-(z[:,1]+.5*z[:,2]-z[:,0])))
        return np.column_stack([1-p,p])
    x0=x[3]
    e=expl.explain_instance(x0,probs,labels=(1,),num_features=2,num_samples=160)
    q,p0,w=surrogate_values(expl,e,1,x0,x[:23])
    np.testing.assert_allclose(p0,e.local_pred.item())
    np.testing.assert_allclose(q[3],p0)
    for j in range(23):
        b=expl.discretizer.discretize(x[j])
        design=(b==expl.discretizer.discretize(x0))
        expected=e.intercept[1]+sum(float(design[idx])*coef for idx,coef in e.local_exp[1])
        assert q[j]==pytest.approx(expected)
    e.local_pred+=1
    with pytest.raises(ValueError,match="reconstruction"):
        surrogate_values(expl,e,1,x0,x[:3])


def test_exact_overlap_with_training_signed_zero_duplicates_and_categories():
    import pandas as pd
    from e6_real_neighbors import in_training, compact_rows
    allrows=pd.DataFrame([[0.,1.,-0.],[1.,0.,2.],[1.,0.,2.]])
    groups=[(0,1),(2,)]
    query=compact_rows(np.array([[0,1,0.],[1,0,2.],[1,0,np.nextafter(2.,3.)],[0,0,2.]]),groups)
    assert in_training(query,allrows,groups).tolist()==[True,True,False,False]


def test_core_bundle_resolver_uses_dataset_specific_seed_path(tmp_path):
    nsl_bundle, nsl_e2, nsl_run = stage2_bundle_paths(tmp_path, "nsl-kdd", 44)
    assert nsl_bundle == tmp_path / "nsl-seed44"
    assert nsl_e2 == nsl_bundle / "experiment" / "nsl-kdd"
    assert nsl_run == nsl_e2 / "tabnet_kmeans_smote/seed44/runs/tabnet_kmeans_smote/seed44"
    cic_bundle, cic_e2, _ = stage2_bundle_paths(tmp_path, "cicids-2017", 46)
    assert cic_bundle == tmp_path / "cic-seed46"
    assert cic_e2 == cic_bundle / "experiment" / "cicids-2017"
    with pytest.raises(ValueError, match="Unsupported dataset"):
        stage2_bundle_paths(tmp_path, "simargl2021", 42)
