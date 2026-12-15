from pathlib import Path
import sys
import tarfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from colab_kernelshap_run import (aggregate_census_reports, aggregate_seed_reports,
                                  census_receipt_matches)
from package_colab_kernelshap import main as package_kernelshap_input


def report(seed, dos_features, support=4):
    return {
        "dataset": "CICIDS-2017",
        "dataset_id": "cicids-2017",
        "attack_class_names": ["DoS"],
        "model_seed": seed,
        "shared_sample_indices_sha256": "a" * 64,
        "lime_background_row_indices_sha256": "c" * 64,
        "kernel_background_row_indices_sha256": "d" * 64,
        "alerts": 3,
        "by_true_label": {"Normal": {"sampled": 1}},
        "by_predicted_attack_class": {"DoS": support},
        "stage2_kernelshap_mean_abs_by_predicted_class": {
            "DoS": {"support": support,
                    "top_features": [{"feature": name} for name in dos_features]}
        },
        "max_additivity_error": 1e-10,
        "top_k_jaccard_128_vs_256": {"mean": .6},
        "top_k_jaccard_seed_42_vs_43_at_256": {"mean": .7},
    }


def test_aggregator_checks_fixed_rows_and_reports_cross_seed_top5_overlap():
    combined = aggregate_seed_reports([
        report(42, ["a", "b", "c", "d", "e"]),
        report(43, ["a", "b", "c", "x", "y"]),
    ])
    assert combined["shared_sample_indices_sha256"] == "a" * 64
    assert combined["shared_lime_background_row_indices_sha256"] == "c" * 64
    assert combined["cross_seed_top5_stability_by_predicted_class"]["DoS"]["mean_top5_jaccard"] == pytest.approx(3 / 7)
    assert combined["max_additivity_error_by_seed"] == {"42": 1e-10, "43": 1e-10}


def test_aggregator_rejects_different_samples_between_model_seeds():
    first, second = report(42, ["a"] * 5), report(43, ["a"] * 5)
    second["shared_sample_indices_sha256"] = "b" * 64
    with pytest.raises(ValueError, match="same fixed test rows"):
        aggregate_seed_reports([first, second])


def test_aggregator_rejects_different_training_backgrounds():
    first, second = report(42, ["a"] * 5), report(43, ["a"] * 5)
    second["lime_background_row_indices_sha256"] = "e" * 64
    with pytest.raises(ValueError, match="same training background"):
        aggregate_seed_reports([first, second])


def test_aggregator_rejects_different_attack_class_schemas():
    first, second = report(42, ["a"] * 5), report(43, ["a"] * 5)
    second["attack_class_names"] = ["PortScan"]
    with pytest.raises(ValueError, match="attack class names"):
        aggregate_seed_reports([first, second])


def census_report(seed, alerts):
    value = report(seed, ["a", "b", "c", "d", "e"], support=alerts)
    value.update({"sample_selection": "all rows routed by this seed's frozen Stage 1 gate",
                  "alerts": alerts, "runtime": {"gpu_name": "T4"},
                  "census_ranking_only": True, "elapsed_seconds": 10.0,
                  "lime_background_row_indices_sha256": "c" * 64,
                  "kernel_background_row_indices_sha256": "d" * 64})
    return value


def test_full_census_aggregation_keeps_per_seed_routes_separate():
    reports = [census_report(seed, 100 + seed) for seed in range(42, 47)]
    combined = aggregate_census_reports(reports)
    assert combined["alerts_by_seed"]["42"] == 142
    assert combined["alerts_by_seed"]["46"] == 146
    assert "alert sets may differ between gates" in combined["aggregation"]
    assert set(combined["top5_feature_ranking_by_predicted_class_and_seed"]) == {"42", "43", "44", "45", "46"}


def test_full_census_aggregation_rejects_sampled_or_missing_seed_reports():
    reports = [census_report(seed, 100) for seed in range(42, 47)]
    reports[0]["sample_selection"] = "fixed shared test-row indices"
    with pytest.raises(ValueError, match="complete non-empty routed"):
        aggregate_census_reports(reports)
    with pytest.raises(ValueError, match="every model seed"):
        aggregate_census_reports(reports[:-1])


def test_census_resume_receipt_checks_bundle_and_source_fingerprints():
    value = {"model_seed": 42, "alerts": 100,
             "sample_selection": "all rows routed by this seed's frozen Stage 1 gate",
             "census_ranking_only": True,
             "shared_sample_indices_sha256": "d" * 64,
             "bundle_manifest_sha256": "a" * 64,
             "source_artifact_sha256": {"stage2_kernelshap_audit.py": "b" * 64,
                                        "colab_kernelshap_run.py": "c" * 64}}
    assert census_receipt_matches(value, 42, 100, "d" * 64, "a" * 64, "b" * 64, "c" * 64)
    assert not census_receipt_matches(value, 42, 100, "e" * 64, "a" * 64, "b" * 64, "c" * 64)


def test_input_packager_includes_source_and_five_requested_bundles(tmp_path, monkeypatch):
    bundles = tmp_path / "bundles"
    bundles.mkdir()
    for seed in range(42, 47):
        (bundles / f"cic-seed{seed}").mkdir()
    output = tmp_path / "input.tar.gz"
    monkeypatch.setattr(sys, "argv", ["package_colab_kernelshap.py", "--dataset", "cicids-2017",
                                       "--bundles", str(bundles), "--out", str(output)])
    package_kernelshap_input()
    with tarfile.open(output, "r:gz") as archive:
        names = set(archive.getnames())
    assert "Framework/stage2_kernelshap_audit.py" in names
    assert "scripts/colab_kernelshap_run.py" in names
    assert all(f".local/runs/cic-seed{seed}" in names for seed in range(42, 47))
