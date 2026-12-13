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


def test_stage1_real_neighbor_receipts_reconcile_and_export(tmp_path):
    overall, classes = report_research.e6_stage1_tables(ROOT, {
        "nsl-kdd": ROOT / "e6-stage1-real-neighbors-nsl.json",
        "cicids-2017": ROOT / "e6-stage1-real-neighbors-cicids.json",
    }, tmp_path)
    assert len(read_csv(tmp_path / "e6-stage1-real-neighbor-per-seed.csv")) == 10
    assert len(read_csv(tmp_path / "e6-stage1-real-neighbor-by-class.csv")) > 50
    for artifact in (ROOT / "e6-stage1-real-neighbors-nsl.json", ROOT / "e6-stage1-real-neighbors-cicids.json"):
        import json
        receipt = json.loads(artifact.read_text())
        assert set(receipt["model_artifacts"]) == {"42", "43", "44", "45", "46"}
        assert all(len(digest) == 64 for seed in receipt["model_artifacts"].values() for digest in seed.values())
    row = overall[(overall.dataset == "nsl-kdd") & (overall.metric == "advantage")].iloc[0]
    assert row.mean_across_model_seeds == pytest.approx(0.15662, abs=0.00001)
    row = overall[(overall.dataset == "cicids-2017") & (overall.metric == "advantage")].iloc[0]
    assert row.mean_across_model_seeds == pytest.approx(-0.418135, abs=0.00001)
    row = overall[(overall.dataset == "cicids-2017") &
                   (overall.metric == "cross_model_seed_topk_jaccard")].iloc[0]
    assert row.model_seed_count == 4
    assert row.mean_across_model_seeds == pytest.approx(0.673623, abs=0.00001)
    infiltration = classes.query(
        "dataset == 'cicids-2017' and true_class == 'Infiltration' and metric == 'advantage'"
    )
    assert infiltration.anchors.unique().tolist() == [11]


def test_stage1_real_neighbor_source_hash_mismatch_fails_closed(tmp_path):
    import json
    source = ROOT / "e6-stage1-real-neighbors-nsl.json"
    altered = json.loads(source.read_text())
    altered["runner_sha256"] = "0" * 64
    path = tmp_path / "altered.json"
    path.write_text(json.dumps(altered))
    output = tmp_path / "out"
    output.mkdir()
    with pytest.raises(ValueError, match="runner fingerprint"):
        report_research.e6_stage1_tables(ROOT, {
            "nsl-kdd": path,
            "cicids-2017": ROOT / "e6-stage1-real-neighbors-cicids.json",
        }, output)
