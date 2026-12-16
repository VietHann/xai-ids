from pathlib import Path
import sys

import lightgbm as lgb
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

import trustlab_shift_diagnostic as diagnostic


def test_psi_is_small_for_identical_distribution_and_increases_on_shift():
    reference = np.linspace(0.0, 1.0, 1000)
    identical = diagnostic.psi(reference, reference)
    shifted = diagnostic.psi(reference, reference + 4.0)
    assert identical < 1e-12
    assert shifted > identical


def test_feature_shift_reports_reference_tails_and_quantiles():
    reference = np.arange(140, dtype=float).reshape(20, 7)
    target = reference + 10
    report = diagnostic.feature_shift(reference, target)
    assert len(report) == len(diagnostic.FEATURES)
    first = report[diagnostic.FEATURES[0]]
    assert first["source_train_quantiles"]["q50"] < first["target_quantiles"]["q50"]
    assert first["target_outside_source_q01_q99_share"] > 0


def test_score_summary_uses_fixed_threshold_and_counts_attack_misses():
    report = diagnostic.score_summary(np.array([0.1, 0.4, 0.8]), 0.5, positive=True)
    assert report["fn"] == 2
    assert report["tp"] == 1
    assert report["fnr"] == 2 / 3


def test_retrospective_operating_frontier_respects_ties_and_reports_target_only_scope():
    labels = np.array([1, 0, 1, 0], dtype=np.uint8)
    scores = np.array([0.9, 0.8, 0.8, 0.1])
    report = diagnostic.retrospective_operating_frontier(labels, scores, (0.0, 0.5))
    assert report["purpose"].startswith("Retrospective target-label diagnostic")
    strict = report["points_by_target_fpr_cap"]["0.000"]
    assert strict["observed_fpr"] == 0.0
    assert strict["observed_attack_recall"] == 0.5
    capped = report["points_by_target_fpr_cap"]["0.500"]
    assert capped["observed_fpr"] == 0.5
    assert capped["observed_attack_recall"] == 1.0


def test_retrospective_operating_frontier_rejects_missing_class_and_bad_caps():
    with np.testing.assert_raises_regex(ValueError, "both binary classes"):
        diagnostic.retrospective_operating_frontier(np.ones(3), np.array([0.2, 0.3, 0.4]))
    with np.testing.assert_raises_regex(ValueError, "FPR caps"):
        diagnostic.retrospective_operating_frontier(np.array([0, 1]), np.array([0.2, 0.8]), (1.1,))


def test_tree_shap_contributions_reconstruct_raw_margin():
    rng = np.random.default_rng(42)
    X = rng.normal(size=(200, len(diagnostic.FEATURES)))
    y = (X[:, 0] - X[:, 1] > 0).astype(np.uint8)
    model = lgb.train({"objective": "binary", "verbosity": -1, "num_threads": 1,
                       "seed": 42}, lgb.Dataset(X, label=y), num_boost_round=8)
    probabilities = model.predict(X)
    report = diagnostic.top_contributions(model, X, probabilities, 0.5, attack=True)
    assert report["additivity_max_abs_error_raw_margin"] < 1e-10
    assert report["groups"]["missed_attack"]["rows"] + report["groups"]["detected_attack"]["rows"] == len(X)


def test_reservoir_sample_is_deterministic_and_respects_cap():
    X = np.arange(200).reshape(100, 2)
    scores = np.linspace(0, 1, 100)
    first = diagnostic.reservoir_sample(X, scores, 13, np.random.default_rng(42))
    second = diagnostic.reservoir_sample(X, scores, 13, np.random.default_rng(42))
    np.testing.assert_array_equal(first[0], second[0])
    np.testing.assert_array_equal(first[1], second[1])
    assert first[0].shape == (13, 2)
