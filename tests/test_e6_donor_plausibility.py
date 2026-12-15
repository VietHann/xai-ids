from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

from e6_donor_plausibility import (correlation_groups, distances, grouped_distances,
                                  grouped_local_reference_cutoff, local_reference_cutoff,
                                  nearest_grouped, stats, supported_effects)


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


def test_correlation_groups_use_training_only_spearman_components():
    x = np.arange(20, dtype=float)
    c = np.random.default_rng(1).permutation(20)
    frame = pd.DataFrame({"a": x, "b": -2 * x, "c": c, "constant": np.ones_like(x)})
    assert correlation_groups(frame, 0.98) == [(0, 1), (2,), (3,)]


def test_grouped_distances_average_clipped_feature_distance_within_blocks():
    points = np.array([[0.0, 0.0, 1.0]])
    reference = np.array([[1.0, 0.5, 0.0], [0.5, 1.0, 1.0]])
    got = grouped_distances(points, reference, [(0, 1), (2,)], np.array([1.0, 2.0, 1.0]))
    np.testing.assert_allclose(got, [[0.8125, 0.25]])


def test_nearest_grouped_excludes_exact_anchor_and_cutoff_uses_real_rows():
    rows = np.array([[0.0, 0.0], [0.1, 0.2], [0.5, 0.3], [0.8, 0.9]])
    ids, _ = nearest_grouped(rows, rows[0], [(0, 1)], np.ones(2), 2)
    assert 0 not in ids
    cutoff, nearest = grouped_local_reference_cutoff(rows, [(0, 1)], np.ones(2))
    assert len(nearest) == len(rows)
    assert cutoff == pytest.approx(np.percentile(nearest, 95))


def test_supported_effects_only_scores_paired_in_support_perturbations():
    got = supported_effects(
        0.8, [0.6, 0.2, 0.9], [0.7, 0.4, 0.3],
        [True, False, True], [True, True, False])
    np.testing.assert_allclose(got["top_supported_abs_change"], [0.2, 0.1])
    np.testing.assert_allclose(got["random_supported_abs_change"], [0.1, 0.4])
    np.testing.assert_allclose(got["paired_supported_abs_delta"], [0.1])
    assert got["paired_supported_n"] == 1


def test_supported_effects_retains_unpaired_support_counts():
    got = supported_effects(0.5, [0.2, 0.3], [0.7, 0.8], [True, True], [False, False])
    np.testing.assert_allclose(got["top_supported_abs_change"], [0.3, 0.2])
    assert got["random_supported_n"] == 0
    assert got["paired_supported_n"] == 0
    assert got["paired_supported_abs_delta"].size == 0
