from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e5_kernelshap_census_report import build_tables, json_sha256, write_csv


def test_census_summary_keeps_per_seed_rows_and_predicted_class_support():
    report = {
        "alerts": 3,
        "max_additivity_error": 1e-12,
        "kernel_ms_by_requested_budget": {"256": {"p50": 80.0, "p95": 120.0}},
        "elapsed_seconds": 12.5,
        "runtime": {"gpu_name": "Tesla T4", "scikit_learn_version": "1.6.1"},
        "by_predicted_attack_class": {"DoS": 2, "Probe": 1},
        "stage2_kernelshap_mean_abs_by_predicted_class": {
            "DoS": {"support": 2, "top_features": [{"feature": "service", "mean_abs": .5}]},
            "Probe": {"support": 1, "top_features": [{"feature": "flag", "mean_abs": .4}]},
        },
    }
    per_seed, per_class = build_tables([("nsl-kdd", 42, report, Path("receipt.json"))])
    assert per_seed[0]["routed_alerts"] == 3
    assert len(per_class) == 2
    assert per_class[0]["support"] == 2
    assert '"service"' in per_class[0]["top5_feature_ranking"]
    assert json_sha256([1, 2]) == json_sha256([1, 2])


def test_census_csv_uses_lf_line_endings(tmp_path):
    output = tmp_path / "summary.csv"
    write_csv(output, [{"a": 1}, {"a": 2}])
    contents = output.read_bytes()
    assert b"\r\n" not in contents
    assert contents.count(b"\n") == 3
