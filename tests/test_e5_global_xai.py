import sys
from pathlib import Path

import numpy as np

FW = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FW))

from e5_global_xai import Rankings
from nsl_core import DATASET


def test_global_rankings_aggregate_absolute_signed_values_by_class():
    rankings = Rankings(["Normal", "DoS"], ["f1", "f2"])
    rankings.update(np.array([[1.0, -2.0], [-3.0, 0.5], [2.0, 1.0]]), np.array([0, 0, 1]))

    result = rankings.summary(DATASET, signed=True)

    assert result["Normal"]["support"] == 2
    assert result["Normal"]["ranking"][0] == {
        "feature": "f1", "mean_abs": 2.0, "mean_signed": -1.0,
    }
    assert result["DoS"]["support"] == 1
    assert result["DoS"]["ranking"][0] == {
        "feature": "f1", "mean_abs": 2.0, "mean_signed": 2.0,
    }


def test_global_rankings_keep_zero_support_and_reference_availability():
    rankings = Rankings(["U2R"], ["dst_host_count"])

    result = rankings.summary(DATASET, signed=False)["U2R"]

    assert result["support"] == 0
    assert result["ranking"] == []
    assert result["reference"]["available_reference_features"] == ["dst_host_count"]
    assert result["reference"]["unavailable_reference_features"]
    assert result["reference"]["jaccard_on_available_features"] is None


def test_global_rankings_reject_misaligned_or_nonfinite_attributions():
    rankings = Rankings(["Normal"], ["f1", "f2"])

    with np.testing.assert_raises(ValueError):
        rankings.update(np.ones((1, 1)), np.array([0]))
    with np.testing.assert_raises(ValueError):
        rankings.update(np.array([[np.nan, 0.0]]), np.array([0]))
