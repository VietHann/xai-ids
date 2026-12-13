import importlib.util
from pathlib import Path
import sys

import numpy as np


MODULE_PATH = Path(__file__).resolve().parents[1] / "Framework" / "e5_stage1_multiseed.py"
sys.path.insert(0, str(MODULE_PATH.parent))
SPEC = importlib.util.spec_from_file_location("e5_stage1_multiseed", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_class_coverage_keeps_normal_and_attack_misses_separate():
    labels = np.array([0, 0, 1, 1, 2, 2])
    probs = np.array([0.01, 0.8, 0.9, 0.1, 0.7, 0.2])
    result = MODULE.class_coverage(labels, probs, 0.5,
                                  ["Normal", "DoS", "Probe"], normal=0)
    assert result["Normal"] == {"support": 2, "routed": 1, "missed": None, "fnr": None}
    assert result["DoS"] == {"support": 2, "routed": 1, "missed": 1, "fnr": 0.5}
    assert result["Probe"] == {"support": 2, "routed": 1, "missed": 1, "fnr": 0.5}


def test_mean_sd_is_seed_level_sample_standard_deviation():
    assert MODULE.mean_sd([1.0, 2.0, 3.0]) == {"mean": 2.0, "sd": 1.0}


def test_global_ranking_uses_absolute_magnitude_with_signed_mean():
    result = MODULE.global_rows(
        ["DoS"], ["positive", "negative"], {"DoS": 2},
        {"DoS": np.array([1.0, 4.0])},
        {"DoS": np.array([0.5, -4.0])},
    )
    assert result["DoS"]["routed_support"] == 2
    assert [row["feature"] for row in result["DoS"]["ranking"]] == ["negative", "positive"]
    assert result["DoS"]["ranking"][0]["mean_signed_shap"] == -2.0
