from pathlib import Path
import sys

import numpy as np
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from stage2_kernelshap_audit import (choose_rows, group_predictor, is_full_routed_census,
                                     kernel_values, validate_fixed_rows)
from e6_explanation_audit import dataset_groups


def test_sampler_never_reintroduces_gate_rejections():
    y = [0, 0, 1, 1, 2]
    p = [.3, .6, .8, .1, .3]
    picks, status = choose_rows(y, p, .5, ["normal", "A", "B"], 0, np.random.default_rng(101))
    assert picks == [1, 2] and status["B"] == {"routed":0, "sampled":0}
    with pytest.raises(ValueError, match="Invalid routed"):
        choose_rows(y, [1, 0, 1, 0, np.nan], .5, ["normal", "A", "B"], 0, np.random.default_rng(101))


def test_sampler_caps_routed_rows_per_true_class_without_replacement():
    y = [0] * 8 + [1] * 40 + [2] * 40
    p = [.8] * len(y)
    picks, status = choose_rows(y, p, .5, ["normal", "A", "B"], 0,
                                np.random.default_rng(101), attacks_per_true_class=7)
    assert len(picks) == 18
    assert status == {"normal": {"routed": 8, "sampled": 4},
                      "A": {"routed": 40, "sampled": 7},
                      "B": {"routed": 40, "sampled": 7}}
    assert len(set(picks)) == len(picks)


def test_fixed_indices_are_unique_in_range_and_pass_the_gate():
    rows, support, digest = validate_fixed_rows([0, 2, 3], [0, 1, 1, 2], [.9, .1, .8, .7], .5,
                                                ["normal", "A", "B"])
    assert rows == [0, 2, 3]
    assert support["A"] == {"routed": 1, "sampled": 1}
    assert len(digest) == 64
    with pytest.raises(ValueError, match="pass this bundle"):
        validate_fixed_rows([0, 1], [0, 1], [.9, .1], .5, ["normal", "A"])
    with pytest.raises(ValueError, match="unique in-range"):
        validate_fixed_rows([0, 0], [0], [.9], .5, ["normal"])


def test_full_census_requires_exactly_all_gate_routed_rows():
    scores = np.array([.9, .1, .8, .7, .2])
    assert is_full_routed_census([3, 0, 2], scores, .5)
    assert not is_full_routed_census([0, 2], scores, .5)
    assert not is_full_routed_census([0, 2, 4], scores, .5)


def test_predictor_expands_whole_onehot_group_and_fixes_target_column():
    class Model:
        def predict_proba(self, frame):
            assert list(frame.columns) == ["tcp", "udp", "number"]
            assert frame[["tcp","udp"]].to_numpy().tolist() == [[0,0],[1,0],[0,1]]
            return [[.3,.7],[.4,.6],[.2,.8]]
    p = group_predictor(Model(), [(0,1),(2,)], ["tcp","udp","number"], 2, target=1)
    np.testing.assert_array_equal(p(np.array([[0,2],[1,3],[2,4]])), [.7,.6,.8])
    with pytest.raises(ValueError, match="class column"):
        group_predictor(Model(), [(0,1),(2,)], ["tcp","udp","number"], 2, target=2)


def test_kernel_reconstruction_checked_on_selected_probability():
    class Explainer:
        expected_value = .2
        def shap_values(self, row, nsamples, l1_reg, silent):
            assert row.shape == (1, 2)
            assert nsamples == 128 and silent
            return [[.3,.1]]
    values, error, ms = kernel_values(Explainer(), np.array([1,2]), .6, 128, 42)
    np.testing.assert_array_equal(values, [.3,.1])
    assert error < 1e-12 and ms >= 0
    with pytest.raises(ValueError, match="reconstruct"):
        kernel_values(Explainer(), np.array([1,2]), .8, 128, 42)


def test_dataset_groups_keep_cicids_numeric_features_as_singletons():
    import pandas as pd
    columns = [f"feature_{i}" for i in range(15)]
    frame = pd.DataFrame(np.zeros((2, 15)), columns=columns)
    meta = {"dataset": "CICIDS-2017", "oversample": "none", "feature_names": columns,
            "feature_set": "top", "categorical_columns": []}
    assert dataset_groups("cicids-2017", meta, frame) == [(i,) for i in range(15)]
