"""Verify capture boundaries and input inventory without external data."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "CICIDS-2017"))
from capture_audit import BASELINES, DAYS, EXPECTED, capture_manifest, holdout_folds  # noqa: E402
from All_models import PAPER_MODELS  # noqa: E402


def test_holdouts_cover_mixed_days_and_never_cross_split():
    folds = list(holdout_folds())
    assert [f["test"] for f in folds] == list(DAYS[1:])
    assert set(f["validation"] for f in folds) == set(DAYS[1:])
    for f in folds:
        assert f["validation"] != f["test"]
        assert set(f["train"]) == set(DAYS) - {f["validation"], f["test"]}
        assert "monday" in f["train"]


def test_capture_matrix_exposes_all_primary_e1_models():
    assert list(BASELINES) == PAPER_MODELS


def test_capture_manifest_rejects_incomplete_or_unexpected_files(tmp_path):
    for day, count in EXPECTED.items():
        for i in range(count):
            (tmp_path / f"{day.title()}-WorkingHours-{i}.pcap_ISCX.csv").touch()
    assert {d: len(files) for d, files in capture_manifest(tmp_path).items()} == EXPECTED
    next(tmp_path.glob("Monday*.csv")).unlink()
    with pytest.raises(ValueError, match="Expected 8 files"):
        capture_manifest(tmp_path)
    (tmp_path / "Saturday-WorkingHours.pcap_ISCX.csv").touch()
    with pytest.raises(ValueError, match="Unexpected capture name"):
        capture_manifest(tmp_path)


def test_attack_breakdown_excludes_benign_and_counts_threshold_tie():
    import numpy as np
    from capture_audit import attack_breakdown

    labels = ["BENIGN", "A", "A", "B", "B"]
    scores = [.01, .50, .49, .1, .9]
    kinds = {"A"}
    details, grouped = attack_breakdown(labels, scores, .5, kinds)
    assert details == {"A": {"n": 2, "missed": 1, "present_in_train": True},
                       "B": {"n": 2, "missed": 1, "present_in_train": False}}
    assert grouped == {"label_seen_in_train": {"n": 2, "missed": 1, "fnr": .5},
                       "label_absent_from_train": {"n": 2, "missed": 1, "fnr": .5}}
    details, grouped = attack_breakdown(labels, scores, .5, kinds, np.array([True, True, False, False, False]))
    assert set(details) == {"A"}
    assert grouped["label_seen_in_train"] == {"n": 1, "missed": 0, "fnr": 0.}
    assert grouped["label_absent_from_train"] == {"n": 0, "missed": 0, "fnr": None}


def test_attack_breakdown_checks_alignment():
    from capture_audit import attack_breakdown

    with pytest.raises(ValueError, match="not aligned"):
        attack_breakdown(["A"], [], .5, {"A"})
    with pytest.raises(ValueError, match="Boolean mask"):
        attack_breakdown(["A"], [.4], .5, {"A"}, [1])


def test_checkpoint_replays_completed_folds_and_checks_provenance(monkeypatch, tmp_path):
    import json
    import capture_audit as module

    monkeypatch.setattr(module, "capture_manifest", lambda path: {"monday": []})
    monkeypatch.setattr(module, "load_day", lambda files, features: (None, None, {"usable_rows": 1}))
    fold = next(module.holdout_folds())
    monkeypatch.setattr(module, "holdout_folds", lambda: iter([fold]))
    trained = []
    def fit(frames, hashes, picked, seed, fpr, kind, **kwargs):
        trained.append((kind, seed, kwargs))
        return {"model": kind, "seed": seed, "days": picked,
                "max_epochs": kwargs["max_epochs"], "patience": kwargs["patience"],
                "test": {"n_normal": 1, "n_attack": 1, "fpr": .0, "fnr": .2,
                         "recall": .8},
                "test_roc_auc": .9, "test_average_precision": .7}
    monkeypatch.setattr(module, "fold_audit", fit)
    args = ["capture_audit.py", "--raw-dir", str(tmp_path), "--out", str(tmp_path/"out.json"),
            "--seeds", "42", "43", "--model", "ada", "--checkpoint-dir",
            str(tmp_path/"checkpoints")]
    monkeypatch.setattr(sys, "argv", args + ["--run-seeds", "42"])
    module.main()
    module.main()
    assert trained == [("ada", 42, {"max_epochs": 200, "patience": 10})]
    first = json.loads((tmp_path/"out.json").read_text())
    assert first["seeds"] == [42, 43]
    assert [row["seed"] for row in first["folds"]] == [42]

    # Per-seed export batches preserve one manifest and resume independently.
    monkeypatch.setattr(sys, "argv", args + ["--run-seeds", "43"])
    module.main()
    assert trained[-1] == ("ada", 43, {"max_epochs": 200, "patience": 10})
    monkeypatch.setattr(sys, "argv", args)
    module.main()
    complete = json.loads((tmp_path/"out.json").read_text())
    assert [row["seed"] for row in complete["folds"]] == [42, 43]
    assert [row["model"] for row in complete["folds"]] == ["ada", "ada"]

    # A seed outside the manifest cannot be trained into this checkpoint set.
    monkeypatch.setattr(sys, "argv", args + ["--run-seeds", "44"])
    with pytest.raises(SystemExit):
        module.main()


def test_summary_reports_seed_mean_and_sample_sd():
    from capture_audit import summarize_runs

    fold = {"model": "lgbm", "days": {"test": "tuesday"}}
    rows = [
        {**fold, "seed": 42, "test": {"n_normal": 100, "n_attack": 10,
                                         "fpr": .01, "fnr": .2, "recall": .8},
         "test_roc_auc": .9, "test_average_precision": .7},
        {**fold, "seed": 43, "test": {"n_normal": 100, "n_attack": 10,
                                         "fpr": .03, "fnr": .4, "recall": .6},
         "test_roc_auc": .8, "test_average_precision": .5},
    ]

    result = summarize_runs(rows)

    assert result[0]["support"] == {"normal": 100, "attack": 10}
    assert result[0]["metrics"]["fpr"] == {"mean": .02, "sd_sample": pytest.approx(.0141421356)}
    assert result[0]["metrics"]["average_precision"] == {"mean": .6, "sd_sample": pytest.approx(.1414213562)}


def test_positive_probability_reads_tensorflow_dnn_output_without_classes_attribute():
    import numpy as np
    from capture_audit import positive_probability

    class FakeDNN:
        def predict(self, values, verbose=0):
            assert values.dtype == np.float32
            assert verbose == 0
            return np.array([[.8, .2], [.1, .9]], dtype=np.float32)

    result = positive_probability(FakeDNN(), "dnn", __import__("pandas").DataFrame({"x": [1, 2]}))

    assert result.tolist() == pytest.approx([.2, .9])


def test_positive_probability_rejects_invalid_dnn_class_order_shape():
    import numpy as np
    from capture_audit import positive_probability

    class FakeDNN:
        def predict(self, values, verbose=0):
            return np.ones((len(values), 1), dtype=np.float32)

    with pytest.raises(ValueError, match="two-column"):
        positive_probability(FakeDNN(), "dnn", __import__("pandas").DataFrame({"x": [1]}))
