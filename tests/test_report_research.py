import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
import report_research


ROOT = Path(__file__).resolve().parents[1] / "docs" / "results"


def read_csv(path):
    with path.open(newline="") as source:
        return list(csv.DictReader(source))


def test_benchmark_report_includes_all_three_e1_sources(tmp_path):
    confusion, e1 = report_research.benchmark_tables(ROOT, tmp_path)
    assert e1.groupby("dataset").size().to_dict() == {
        "cicids-2017": 35,
        "nsl-kdd": 35,
        "simargl2021-public-LABEL": 35,
    }
    assert set(e1.seed) == {42, 43, 44, 45, 46}
    assert not confusion.empty
    rows = read_csv(tmp_path / "e1-test-runs.csv")
    assert len(rows) == 105
    assert {row["dataset"] for row in rows} == set(e1.dataset)


def test_xai_report_exports_verified_e5_and_e6_tables(tmp_path):
    e5_classes, e6_overall = report_research.xai_tables(ROOT, tmp_path)
    assert len(read_csv(tmp_path / "e5-full-per-seed.csv")) == 10
    assert len(e5_classes) == len(read_csv(tmp_path / "e5-full-per-class.csv")) == 12
    assert len(read_csv(tmp_path / "e5-stage1-summary.csv")) == 3
    assert len(read_csv(tmp_path / "e5-stage1-global-top-features.csv")) > 100
    assert {row["dataset"] for row in read_csv(tmp_path / "e6-real-neighbor-overall.csv")} == {
        "nsl-kdd", "cicids-2017"
    }
    assert len(read_csv(tmp_path / "e6-real-neighbor-by-class.csv")) > 30
    row = e6_overall[(e6_overall.dataset == "nsl-kdd") &
                     (e6_overall.method == "standard") & (e6_overall.metric == "mae")].iloc[0]
    assert row.mean_across_model_seeds == pytest.approx(0.3763, abs=0.0001)
    row = e6_overall[(e6_overall.dataset == "cicids-2017") &
                     (e6_overall.method == "standard") & (e6_overall.metric == "constant_mae")].iloc[0]
    assert row.mean_across_model_seeds == pytest.approx(0.1320, abs=0.0001)
