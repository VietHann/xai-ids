import numpy as np
import pytest

from scripts.explain_e6_iot23_packetization import _decision_diagnostics, _paired_metrics


def test_identical_tree_shap_vectors_are_stable():
    values = np.linspace(-1.0, 1.0, 15)
    result = _paired_metrics(values, values.copy())

    assert result["top5_jaccard"] == 1.0
    assert result["top5_overlap_count"] == 5
    assert result["signed_contribution_cosine"] == pytest.approx(1.0)
    assert result["normalized_l1_change"] == 0.0
    assert result["mean_absolute_contribution_change"] == 0.0


def test_paired_metrics_measure_direction_and_rank_changes():
    original = np.arange(1.0, 16.0)
    variant = original[::-1].copy()
    result = _paired_metrics(original, variant)

    assert result["top5_jaccard"] == 0.0
    assert result["spearman_abs_attribution_rank"] == pytest.approx(-1.0)
    assert result["signed_contribution_cosine"] == pytest.approx(
        float(np.dot(original, variant) / (np.linalg.norm(original) * np.linalg.norm(variant)))
    )
    assert result["normalized_l1_change"] > 0.0


@pytest.mark.parametrize(
    "original,variant",
    [
        (np.zeros(15), np.zeros(14)),
        (np.r_[np.zeros(14), np.nan], np.zeros(15)),
        (np.zeros((1, 15)), np.zeros((1, 15))),
    ],
)
def test_paired_metrics_reject_invalid_vectors(original, variant):
    with pytest.raises(ValueError):
        _paired_metrics(original, variant)


def test_decision_diagnostics_separate_flips_and_threshold_margins():
    metrics = _paired_metrics(np.arange(1.0, 16.0), np.arange(1.0, 16.0))
    rows = [
        {"case_id": "n1", "binary_label": "Normal", "seed": 42,
         "decision_changed": True, "original_alert": False, "variant_alert": True,
         "minimum_probability_distance_to_threshold": 0.0002,
         "original_additivity_error": 0.0, "variant_additivity_error": 0.0,
         "paired_tree_shap_stability": metrics},
        {"case_id": "n2", "binary_label": "Normal", "seed": 42,
         "decision_changed": False, "original_alert": False, "variant_alert": False,
         "minimum_probability_distance_to_threshold": 0.2,
         "original_additivity_error": 0.0, "variant_additivity_error": 0.0,
         "paired_tree_shap_stability": metrics},
        {"case_id": "a1", "binary_label": "Attack", "seed": 42,
         "decision_changed": True, "original_alert": True, "variant_alert": False,
         "minimum_probability_distance_to_threshold": 0.0004,
         "original_additivity_error": 0.0, "variant_additivity_error": 0.0,
         "paired_tree_shap_stability": metrics},
    ]

    result = _decision_diagnostics(rows)

    assert result["by_decision_change"]["decision_changed"]["paired_model_flow_explanations"] == 2
    assert result["by_decision_change"]["decision_changed"]["median_minimum_probability_distance_to_threshold"] == pytest.approx(0.0003)
    assert result["decision_transitions_by_label"]["Normal"]["Normal_to_Alert"] == 1
    assert result["decision_transitions_by_label"]["Attack"]["Alert_to_Normal"] == 1
