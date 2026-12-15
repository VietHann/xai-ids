from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e5_stage1_lime import Stage1LimeExplainer, select_execution_seeds  # noqa: E402
from e5_stage1_multiseed import distribution  # noqa: E402


class ProbabilityModel:
    def predict_proba(self, frame):
        score = 1 / (1 + np.exp(-(
            frame["duration"].to_numpy() / 3
            + frame["PROTOCOL_MAP_tcp"].to_numpy() * 0.7
            - frame["PROTOCOL_MAP_udp"].to_numpy() * 0.2
        )))
        return np.column_stack((1 - score, score))


def simargl_fixture():
    protocols = np.tile(np.eye(4), (8, 1))
    values = np.arange(32, dtype=float).reshape(32, 1) / 4
    frame = pd.DataFrame(np.column_stack((values, protocols)), columns=[
        "duration", "PROTOCOL_MAP_gre", "PROTOCOL_MAP_icmp", "PROTOCOL_MAP_tcp", "PROTOCOL_MAP_udp",
    ])
    meta = {
        "dataset": "RoEduNet-SIMARGL2021", "oversample": "none",
        "feature_names": list(frame.columns), "source_schema": "public-LABEL",
        "source_identity": {
            "source_schema": "public-LABEL",
            "source": "h2020simargl/simargl2021-network-intrusion-detection-dataset",
        },
        "normal_class": "Normal",
        "class_names": ["Normal", "Denial of Service", "Port Scanning"],
        "categorical_columns": ["PROTOCOL_MAP"],
    }
    return frame, meta


def test_stage1_lime_groups_protocol_and_checks_anchor_score():
    train, meta = simargl_fixture()
    model = ProbabilityModel()
    row = train.iloc[3].to_numpy(dtype=float)
    expected = float(model.predict_proba(train.iloc[[3]])[0, 1])
    runner = Stage1LimeExplainer(
        "simargl2021-public-LABEL", meta, train, model, 42, background_rows=16,
    )
    result = runner.explain(row, expected, top_k=2, samples=100)
    assert result["target"] == "P(Attack)"
    assert result["target_space"] == "probability"
    assert result["attack_probability"] == pytest.approx(expected)
    assert len(result["top_groups"]) <= 2
    assert {item["group"] for item in result["observed_values"]} <= {
        "duration", "PROTOCOL_MAP",
    }
    assert np.isfinite(result["surrogate_r2"])
    assert result["samples"] == 100


def test_stage1_lime_rejects_prediction_mismatch():
    train, meta = simargl_fixture()
    runner = Stage1LimeExplainer(
        "simargl2021-public-LABEL", meta, train, ProbabilityModel(), 42, background_rows=16,
    )
    with pytest.raises(ValueError, match="disagrees"):
        runner.explain(train.iloc[3].to_numpy(dtype=float), 0.1, top_k=2, samples=100)


def test_distribution_handles_no_routed_alerts_and_valid_values():
    assert distribution([]) == {"count": 0, "mean": None, "p50": None, "p95": None}
    assert distribution([1.0, 2.0, 3.0])["p50"] == 2.0


def test_seed_subset_preserves_full_manifest_scope():
    assert select_execution_seeds([42, 43, 44, 45, 46], [43]) == [43]
    assert select_execution_seeds([42, 43]) == [42, 43]
    with pytest.raises(ValueError, match="subset"):
        select_execution_seeds([42, 43], [44])
    with pytest.raises(ValueError, match="subset"):
        select_execution_seeds([42, 43], [42, 42])
