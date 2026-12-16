from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

from e6_deletion_faithfulness import deletion_faithfulness, training_reference


def test_training_reference_uses_median_for_numeric_and_mode_for_grouped_category():
    compact = np.array([[1.0, 1.0, 0.0], [3.0, 2.0, 1.0], [9.0, 2.0, 0.0]])
    # The second compact column represents a multi-column categorical group.
    got = training_reference(compact, [(0,), (1, 2), (3,)])
    np.testing.assert_allclose(got, [3.0, 2.0, 0.0])


def test_deletion_compares_same_k_top_features_with_deterministic_random_controls():
    reference = np.zeros(3)
    anchor = np.array([1.0, 0.5, 0.25])

    def score(rows):
        return np.asarray(rows)[:, 0] * 0.8 + np.asarray(rows)[:, 1] * 0.1

    first = deletion_faithfulness(anchor, [0, 1, 2], reference, score, seed=7,
                                  ks=(1, 2), random_repeats=20)
    second = deletion_faithfulness(anchor, [0, 1, 2], reference, score, seed=7,
                                   ks=(1, 2), random_repeats=20)
    assert first == second
    assert first["k1_top_directed_drop"] == pytest.approx(0.8)
    assert first["k1_top_minus_random_directed_drop"] > 0
    assert first["k2_effective_k"] == 2


@pytest.mark.parametrize("bad", [np.array([1.0]), np.array([[1.0, np.nan]])])
def test_deletion_rejects_bad_anchor(bad):
    with pytest.raises(ValueError):
        deletion_faithfulness(bad, [0], np.zeros(2), lambda x: np.zeros(len(x)), seed=1)


def test_deletion_rejects_invalid_ranking_and_score_shape():
    with pytest.raises(ValueError):
        deletion_faithfulness(np.ones(2), [1, 1], np.zeros(2), lambda x: np.zeros(len(x)), seed=1)
    with pytest.raises(ValueError):
        deletion_faithfulness(np.ones(2), [0], np.zeros(2), lambda x: np.zeros((len(x), 1)), seed=1)
