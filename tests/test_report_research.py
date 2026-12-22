import csv
import statistics
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
import report_research


ROOT = Path(__file__).resolve().parents[1] / "docs" / "results"


def read_csv(path):
    with path.open(newline="") as source:
        return list(csv.DictReader(source))


def mean_sd(values):
    return statistics.mean(values), statistics.stdev(values)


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


def test_cicids_cross_source_transfer_receipt_reconciles_by_day(tmp_path):
    frame = report_research.cicids_improved_transfer_tables(ROOT, tmp_path)
    output = read_csv(tmp_path / "cicids-improved-transfer-daily-and-summary.csv")
    assert len(output) == len(frame) == 11
    daily = frame.query("cohort == 'daily'")
    summary = frame.query("cohort == 'all_days'").iloc[0]
    assert len(daily) == 10
    assert daily.rows.sum() == 63_195_145
    assert daily.fp.sum() == 20_564
    assert daily.fn.sum() == 3_432_520
    assert summary.fpr == pytest.approx(0.0003446881575363667)
    assert summary.fnr == pytest.approx(0.9708939979442341)
    assert set(daily.loc[daily.tp == 0, "member"]) == {
        "Tuesday-20-02-2018.csv", "Wednesday-21-02-2018.csv", "Friday-02-03-2018.csv",
    }


def test_cicids_cross_source_transfer_crc_mismatch_fails_closed(tmp_path):
    import json
    source = ROOT / "cicids-improved-transfer-full.json"
    receipt = json.loads(source.read_text())
    receipt["days"][0]["crc32"] = "00000000"
    (tmp_path / source.name).write_text(json.dumps(receipt))
    output = tmp_path / "out"
    output.mkdir()
    with pytest.raises(ValueError, match="CRC differs from source manifest"):
        report_research.cicids_improved_transfer_tables(tmp_path, output)


def test_xai_report_exports_verified_e5_and_e6_tables(tmp_path):
    e5_classes, e6_overall = report_research.xai_tables(ROOT, tmp_path)
    assert len(read_csv(tmp_path / "e5-full-per-seed.csv")) == 10
    assert len(e5_classes) == len(read_csv(tmp_path / "e5-full-per-class.csv")) == 12
    assert len(read_csv(tmp_path / "e5-stage1-summary.csv")) == 3
    assert len(read_csv(tmp_path / "e5-stage1-global-top-features.csv")) > 100
    assert {row["dataset"] for row in read_csv(tmp_path / "e6-real-neighbor-overall.csv")} == {
        "nsl-kdd", "cicids-2017"
    }
    exported_overall = read_csv(tmp_path / "e6-real-neighbor-overall.csv")
    assert [(row["dataset"], row["method"], row["metric"]) for row in exported_overall] == sorted(
        ((row["dataset"], row["method"], row["metric"]) for row in exported_overall),
        key=lambda row: (*report_research.e6_dataset_method_key(row[0], row[1]), row[2]),
    )
    exported_classes = read_csv(tmp_path / "e6-real-neighbor-by-class.csv")
    assert [(row["dataset"], row["method"], row["true_class"], row["metric"]) for row in exported_classes] == sorted(
        ((row["dataset"], row["method"], row["true_class"], row["metric"])
         for row in exported_classes),
        key=lambda row: (*report_research.e6_dataset_method_key(row[0], row[1]), row[2], row[3]),
    )
    assert len(read_csv(tmp_path / "e6-real-neighbor-by-class.csv")) > 30
    row = e6_overall[(e6_overall.dataset == "nsl-kdd") &
                     (e6_overall.method == "standard") & (e6_overall.metric == "mae")].iloc[0]
    assert row.mean_across_model_seeds == pytest.approx(0.3763, abs=0.0001)
    row = e6_overall[(e6_overall.dataset == "cicids-2017") &
                     (e6_overall.method == "standard") & (e6_overall.metric == "constant_mae")].iloc[0]
    assert row.mean_across_model_seeds == pytest.approx(0.1320, abs=0.0001)


def test_e6_plot_group_order_is_stable_for_unordered_rows():
    import pandas as pd
    frame = pd.DataFrame([
        {"dataset": "nsl-kdd", "method": "standard"},
        {"dataset": "cicids-2017", "method": "standard"},
        {"dataset": "nsl-kdd", "method": "grouped"},
    ])
    assert report_research.ordered_dataset_method_pairs(frame) == [
        ("nsl-kdd", "grouped"), ("nsl-kdd", "standard"), ("cicids-2017", "standard"),
    ]


def test_stage1_lime_receipts_reconcile_and_export_all_three_sources(tmp_path):
    import json

    summary, seeds, classes = report_research.e5_stage1_lime_tables(ROOT, tmp_path)
    assert len(read_csv(tmp_path / "e5-stage1-lime-summary.csv")) == 3
    assert len(read_csv(tmp_path / "e5-stage1-lime-per-seed.csv")) == 15
    assert len(read_csv(tmp_path / "e5-stage1-lime-by-class-per-seed.csv")) == 75
    assert len(read_csv(tmp_path / "e5-stage1-lime-by-class.csv")) == len(classes) == 15
    expected_alerts = 0
    for directory in ("nsl-kdd", "cicids-2017", "simargl2021-grouped-vector"):
        receipt = json.loads((ROOT / "e5-stage1-lime" / directory / "seed-receipts.json").read_text())
        expected_alerts += sum(row["alerts"] for row in receipt["seeds"])
    assert summary.alerts_total.sum() == expected_alerts
    assert set(seeds.seed) == {42, 43, 44, 45, 46}
    assert seeds.selection_split.eq("validation").all()
    assert seeds.max_validation_fpr.eq(0.01).all()
    assert seeds.threshold.between(0, 1).all()
    assert seeds.groupby("dataset").size().to_dict() == {
        "cicids-2017": 5, "nsl-kdd": 5, "simargl2021-public-LABEL": 5,
    }
    assert summary.set_index("dataset").loc["nsl-kdd", "r2_mean_across_seeds"] == pytest.approx(0.2589689335)
    assert summary.set_index("dataset").loc["cicids-2017", "r2_mean_across_seeds"] == pytest.approx(0.1188064093)
    grouped_e5 = json.loads((ROOT / "e5-stage1-lime" / "simargl2021-grouped-vector" / "summary.json").read_text())
    simargl_summary = summary.set_index("dataset").loc["simargl2021-public-LABEL"]
    assert simargl_summary["input_rows_per_seed"] == grouped_e5["input_rows"] == 380959
    assert simargl_summary["alerts_total"] == 196207
    assert simargl_summary["r2_mean_across_seeds"] == pytest.approx(
        grouped_e5["stage1_lime"]["r2_mean_by_seed"]["mean"])
    assert classes.query("dataset == 'cicids-2017' and true_class == 'Infiltration'").test_support.unique().tolist() == [11]
    infiltration = classes.query("dataset == 'cicids-2017' and true_class == 'Infiltration'").iloc[0]
    assert infiltration.seed_count == 5
    per_seed_class = [
        float(row["r2_mean"])
        for row in read_csv(tmp_path / "e5-stage1-lime-by-class-per-seed.csv")
        if row["dataset"] == "cicids-2017" and row["true_class"] == "Infiltration"
    ]
    assert infiltration.r2_mean_mean_across_seeds == pytest.approx(statistics.mean(per_seed_class))
    assert infiltration.r2_mean_sd_across_seeds == pytest.approx(statistics.stdev(per_seed_class))


def test_stage1_lime_published_tables_match_current_grouped_receipts(tmp_path):
    import pandas as pd

    report_research.e5_stage1_lime_tables(ROOT, tmp_path)
    for filename in (
        "e5-stage1-lime-summary.csv",
        "e5-stage1-lime-per-seed.csv",
        "e5-stage1-lime-by-class.csv",
        "e5-stage1-lime-by-class-per-seed.csv",
    ):
        pd.testing.assert_frame_equal(
            pd.read_csv(ROOT / "e5-stage1-lime" / filename),
            pd.read_csv(tmp_path / filename),
            check_dtype=False,
            check_exact=False,
            rtol=1e-12,
            atol=1e-14,
        )


def test_rq1_e3_macro_f1_claims_reconcile_across_five_seeds():
    metrics = read_csv(ROOT / "e3-matched-20261222" / "metrics.csv")
    expected = {
        ("nsl-kdd", "two_tabnet"): (0.6167, 0.0541),
        ("nsl-kdd", "two_lgbm"): (0.6753, 0.0000),
        ("nsl-kdd", "single_tabnet"): (0.5086, 0.0233),
        ("nsl-kdd", "single_lgbm"): (0.7106, 0.0000),
        ("cicids-2017", "two_tabnet"): (0.5406, 0.0356),
        ("cicids-2017", "two_lgbm"): (0.6000, 0.0030),
        ("cicids-2017", "single_tabnet"): (0.3240, 0.0380),
        ("cicids-2017", "single_lgbm"): (0.6447, 0.0093),
    }
    for (dataset, system), (expected_mean, expected_sd) in expected.items():
        values = [
            float(row["macro_f1"]) for row in metrics
            if row["dataset"] == dataset and row["system"] == system and row["split"] == "test"
        ]
        assert len(values) == 5
        actual_mean, actual_sd = mean_sd(values)
        assert actual_mean == pytest.approx(expected_mean, abs=0.00005)
        assert actual_sd == pytest.approx(expected_sd, abs=0.00005)


def test_rq2_e2_macro_f1_and_rare_u2r_claims_reconcile_across_five_seeds():
    runs = read_csv(ROOT / "e2-matched-20261222" / "e2-matched-runs.csv")
    expected = {
        ("nsl-kdd", "tabnet", "none"): (0.6115, 0.0240),
        ("nsl-kdd", "tabnet", "smote"): (0.5732, 0.0515),
        ("nsl-kdd", "tabnet", "kmeans_smote"): (0.5845, 0.0938),
        ("nsl-kdd", "lgbm", "none"): (0.7000, 0.0000),
        ("cicids-2017", "tabnet", "none"): (0.7345, 0.1030),
        ("cicids-2017", "tabnet", "smote"): (0.7532, 0.1225),
        ("cicids-2017", "tabnet", "kmeans_smote"): (0.7124, 0.0668),
        ("cicids-2017", "lgbm", "none"): (0.9815, 0.0000),
    }
    for (dataset, model, resampling), (expected_mean, expected_sd) in expected.items():
        values = [
            float(row["test_macro_f1"]) for row in runs
            if row["dataset"] == dataset and row["model"] == model and row["resampling"] == resampling
        ]
        assert len(values) == 5
        actual_mean, actual_sd = mean_sd(values)
        assert actual_mean == pytest.approx(expected_mean, abs=0.00005)
        assert actual_sd == pytest.approx(expected_sd, abs=0.00005)

    classes = read_csv(ROOT / "e2-matched-20261222" / "e2-matched-classes.csv")
    for resampling, expected_recall in (("none", 0.1373), ("kmeans_smote", 0.5045)):
        rows = [
            row for row in classes
            if row["dataset"] == "nsl-kdd" and row["model"] == "tabnet"
            and row["resampling"] == resampling and row["class"] == "U2R"
        ]
        assert len(rows) == 5
        assert {int(row["support"]) for row in rows} == {67}
        assert statistics.mean(float(row["recall"]) for row in rows) == pytest.approx(
            expected_recall, abs=0.00005)


def test_stage1_lime_manifest_mismatch_fails_closed(tmp_path):
    import json
    import shutil

    source = ROOT / "e5-stage1-lime"
    copied = tmp_path / "e5-stage1-lime"
    shutil.copytree(source, copied)
    summary_path = copied / "simargl2021-grouped-vector" / "summary.json"
    summary = json.loads(summary_path.read_text())
    summary["manifest_sha256"] = "0" * 64
    summary_path.write_text(json.dumps(summary))
    output = tmp_path / "out"
    output.mkdir()
    with pytest.raises(ValueError, match="manifest or seed inventory"):
        report_research.e5_stage1_lime_tables(tmp_path, output)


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


def test_stage1_simargl_grouped_receipt_matches_primary_e1_manifest(tmp_path):
    overall, _ = report_research.e6_stage1_tables(ROOT, {
        "simargl2021-public-LABEL": ROOT / "e6-stage1-simargl-grouped-vector" / "result.json",
    }, tmp_path)
    row = overall[(overall.dataset == "simargl2021-public-LABEL") &
                  (overall.method == "stage1_lime_grouped") &
                  (overall.metric == "mae")].iloc[0]
    assert row.mean_across_model_seeds == pytest.approx(0.6401781661, abs=1e-10)


def test_stage1_simargl_rejects_receipt_from_superseded_split(tmp_path):
    output = tmp_path / "out"
    output.mkdir()
    with pytest.raises(ValueError, match="primary grouped-vector E1 manifest"):
        report_research.e6_stage1_tables(ROOT, {
            "simargl2021-public-LABEL": ROOT / "e6-stage1-real-neighbors-simargl-public.json",
        }, output)
