import numpy as np
import pytest

from e6_donor_plausibility import distances, local_reference_cutoff, stats


def test_group_distance_uses_scaled_numeric_and_exact_categorical_mismatch():
    reference = np.array([[0.0, 1.0], [1.0, 2.0]])
    query = np.array([[0.5, 2.0]])
    got = distances(query, reference, categorical=[1], scale=np.array([1.0, 100.0]))
    np.testing.assert_allclose(got, [[0.75, 0.25]])


def test_local_reference_cutoff_excludes_self_pairs():
    rows = np.array([[0.0], [1.0], [4.0], [10.0]])
    cutoff, nearest = local_reference_cutoff(rows, [], np.array([10.0]))
    np.testing.assert_allclose(nearest, [0.1, 0.1, 0.3, 0.6])
    assert cutoff == pytest.approx(np.percentile(nearest, 95))


def test_distances_reject_nonfinite_or_mismatched_inputs():
    with pytest.raises(ValueError):
        distances(np.array([[np.nan]]), np.array([[0.0]]), [], np.array([1.0]))
    with pytest.raises(ValueError):
        distances(np.array([[0.0, 1.0]]), np.array([[0.0]]), [], np.array([1.0, 1.0]))


def test_stats_returns_descriptive_distribution():
    assert stats([0, 1, 1]) == {"n": 3, "mean": pytest.approx(2/3), "median": 1.0, "p95": 1.0}
