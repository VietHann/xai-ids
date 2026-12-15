from pathlib import Path
import json
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

from e6_dependency_block_report import FIELDS, METHODS, create_report


def write_matrix(root, *, model_seeds=range(42, 47), bad_groups=False):
    grouping = {"method": "absolute Spearman connected components fit on train split only",
                "threshold": 0.98, "groups": [["feature"]]}
    for model_seed in model_seeds:
        for lime_seed in range(42, 45):
            metrics = {}
            for method in METHODS:
                metrics[method] = {
                    field: {"n": 1, "mean": (model_seed - 40) / 100}
                    for field in FIELDS
                }
            data = {
                "schema_version": 2,
                "dataset": "cicids-2017",
                "scope": "exploratory train-correlation-block donor plausibility diagnostic",
                "model_seed": model_seed,
                "lime_seed": lime_seed,
                "anchors": 191,
                "neighbors_per_anchor": 24,
                "donors_per_anchor": 8,
                "top_k": 5,
                "feature_grouping": grouping if not (bad_groups and model_seed == 43) else {**grouping, "threshold": 0.95},
                "source_split_sha256": {"X_train.pkl": "train-hash"},
                "source_files_sha256": {"runner.py": "source-hash"},
                "versions": {"numpy": "version"},
                "metrics": metrics,
            }
            (root / f"cicids-model{model_seed}-lime{lime_seed}.json").write_text(json.dumps(data))


def test_report_validates_matrix_and_summarizes_seeds(tmp_path):
    source, output = tmp_path / "source", tmp_path / "summary"
    source.mkdir()
    write_matrix(source)
    result = create_report(source, output)
    assert len(result) == 3
    assert result[0]["model_seed_count"] == 5
    assert result[0]["top_outlier_fraction_mean"] == pytest.approx(0.04)
    assert (output / "summary.csv").is_file()
    assert (output / "per-model-seed.csv").is_file()
    assert json.loads((output / "manifest.json").read_text())["run_count"] == 15


def test_report_rejects_missing_seed_and_mixed_dependency_groups(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    write_matrix(source, model_seeds=range(42, 46))
    with pytest.raises(ValueError, match="Incomplete"):
        create_report(source, tmp_path / "missing-out")

    mixed = tmp_path / "mixed"
    mixed.mkdir()
    write_matrix(mixed, bad_groups=True)
    with pytest.raises(ValueError, match="Split, groups, source or environment mismatch"):
        create_report(mixed, tmp_path / "mixed-out")


def test_report_refuses_to_overwrite_existing_summary(tmp_path):
    source, output = tmp_path / "source", tmp_path / "summary"
    source.mkdir()
    write_matrix(source)
    output.mkdir()
    (output / "previous.csv").write_text("keep")
    with pytest.raises(FileExistsError):
        create_report(source, output)
