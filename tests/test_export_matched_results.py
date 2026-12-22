import csv
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import export_matched_results as export  # noqa: E402


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def e2_run(recall_a=2 / 3):
    test = {"confusion_matrix": [[2, 1], [0, 4]], "a_recall": recall_a, "b_recall": 1.0,
            "macro_f1": 0.8, "mcc": 0.7, "macro_auc": 0.9}
    return {
        "dataset": "nsl-kdd", "model": "lightgbm", "resampling_method": "none", "seed": 42,
        "binding": {"budget": None},
        "metrics": {"val": {"macro_f1": 0.75}, "test": test, "train_time_s": 1.0,
                    "test_pred_time_s": 0.1, "n_train_original": 7, "n_train_synthetic": 0},
        "resampling": {"classes": [{"class_name": "a", "method_used": "none"},
                                   {"class_name": "b", "method_used": "none"}]},
    }


def write_e2(root, record, planned=1):
    dump(root / "summary.json", {"failures": [], "planned_runs": planned, "runs": [record]})
    dump(root / "manifest.json", {})


def test_class_rows_are_exact_ratios_of_the_confusion_matrix(tmp_path):
    write_e2(tmp_path / "e2", e2_run())

    export.export_e2(tmp_path / "e2", tmp_path / "out")

    first = rows(tmp_path / "out" / "e2-matched-classes.csv")[0]
    assert (first["class"], first["support"], first["missed"]) == ("a", "3", "1")
    assert float(first["recall"]) == 2 / 3
    assert float(first["f1"]) == 0.8


@pytest.mark.parametrize("record, planned, message", [
    (e2_run(recall_a=0.5), 1, "recall differs"),
    (e2_run(), 2, "incomplete"),
])
def test_a_run_that_does_not_add_up_is_not_exported(tmp_path, record, planned, message):
    write_e2(tmp_path / "e2", record, planned)

    with pytest.raises(ValueError, match=message):
        export.export_e2(tmp_path / "e2", tmp_path / "out")

    assert not (tmp_path / "out").exists()


def test_main_writes_the_three_dated_folders(tmp_path, monkeypatch):
    run = tmp_path / "run"
    write_e2(run / "e2", e2_run())
    dump(run / "e3" / "manifest.json", {})
    gate = {"fp": 1, "fn": 2, "tn": 3, "tp": 4, "fpr": 0.25, "fnr": 0.33, "roc_auc": 0.9}
    split = {"gate": gate, "multiclass_macro_f1": 0.5, "multiclass_mcc": 0.4, "wrong_attack_type": 0}
    system = {"threshold": {"threshold": 0.5, "rule": "val"}, "validation": split,
              "test": {**split, "confusion": [[1]],
                       "classes": {"a": {"support": 3, "correct": 2, "recall": 2 / 3, "f1": 0.8,
                                         "missed_at_gate": None}}}}
    counts = dict.fromkeys(("alerts", "false_alarms", "flagged", "flagged_false_alarms", "fraction_reviewed",
                            "precision", "recall", "baseline_false_alarm_rate", "precision_enrichment"), 1)
    for dataset in export.DATASETS:
        for seed in export.SEEDS:
            for name in ("single", "two-lgbm", "two-tabnet"):
                dump(run / "study/reports/e3" / dataset / f"seed{seed}-{name}.json", {"results": {name: system}})
            dump(run / "study/reports/e4" / dataset / f"seed{seed}.json", {
                "stage2": "tabnet",
                "review_flag": [{"review_fraction_target_validation": 0.1, "cutoff": 0.2,
                                 "validation": counts, "test": counts}],
                "gate_sweep": [{"gate": {"max_fpr": 0.01, "threshold": 0.5, "val_fpr": 0.009},
                                "test": {"fpr": 0.012},
                                "classes": {name: {"a": {"support": 3, "missed": 1}}
                                            for name in ("validation", "test")}}],
            })
    monkeypatch.setattr(sys, "argv", ["export", "--run", str(run), "--results",
                                      str(tmp_path / "results"), "--date", "20260101"])

    export.main()

    results = tmp_path / "results"
    assert len(rows(results / "e3-matched-20260101" / "metrics.csv")) == 2 * 5 * 3 * 2
    assert rows(results / "e3-matched-20260101" / "classes.csv")[0]["missed_at_gate"] == ""
    assert len(rows(results / "e4-review-20260101" / "review-flag.csv")) == 2 * 5 * 2
    assert {row["split"]: row["fpr"] for row in rows(results / "e4-review-20260101" / "rare-gate-sweep.csv")} == {
        "validation": "0.009", "test": "0.012"}
