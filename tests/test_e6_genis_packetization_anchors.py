from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from explain_e6_genis_packetization_anchors import _explanation  # noqa: E402


class _Model:
    def __init__(self, raw_margin):
        self.raw_margin = raw_margin

    def predict(self, values, raw_score=False):
        assert raw_score is True
        assert values.shape == (1, 15)
        return np.asarray([self.raw_margin])


class _Explainer:
    expected_value = np.asarray([1.5])

    def __init__(self, values):
        self.values = values

    def shap_values(self, values):
        assert values.shape == (1, 15)
        return self.values.reshape(1, -1)


def test_packetization_diagnostic_explains_original_anchor_with_additive_tree_shap():
    contributions = np.arange(1, 16, dtype=float) / 100
    result_values = np.zeros((1, 15), dtype=float)
    result_values[0] = contributions
    explanation = _Explainer(contributions)
    model = _Model(float(explanation.expected_value[0] + contributions.sum()))

    actual, details = _explanation(model, explanation, result_values)

    assert np.array_equal(actual, contributions)
    assert details["additivity_error"] == 0
    assert list(details["top5_signed_contributions"]) == [
        "Max Packet Length",
        "Packet Length Mean",
        "Average Packet Size",
        "Init_Win_bytes_forward",
        "Subflow Fwd Bytes",
    ]
