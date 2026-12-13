from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e6_stage1_real_neighbors import model_path_for, summarize


def test_stage1_bundle_paths_are_dataset_specific(tmp_path):
    bundle, run = model_path_for(tmp_path, "nsl-kdd", 44)
    assert bundle == tmp_path / "nsl-seed44"
    assert run == bundle / "experiment/nsl-kdd/stage1/seed44"
    bundle, run = model_path_for(tmp_path, "cicids-2017", 46)
    assert bundle == tmp_path / "cic-seed46"
    assert run == bundle / "experiment/cicids-2017/stage1/seed46"


def test_metric_summary_keeps_raw_values_and_empty_sets():
    result = summarize([{"mae": 0.2, "advantage": 0.1}, {"mae": 0.4, "advantage": -0.1}])
    assert result["mae"]["n"] == 2
    assert result["mae"]["mean"] == pytest.approx(0.3)
    assert result["mae"]["median"] == pytest.approx(0.3)
    assert result["mae"]["p95"] == pytest.approx(0.39)
    assert result["advantage"]["mean"] == pytest.approx(0.0)
    assert summarize([]) == {}
