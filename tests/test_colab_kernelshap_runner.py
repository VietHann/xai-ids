from pathlib import Path
import sys
import tarfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from colab_kernelshap_run import aggregate_seed_reports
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
