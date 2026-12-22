"""Export the E2, E3 and E4 tables of one run_study output in the docs/results layout.

The raw outputs hold models and per-row arrays; this writes only the aggregate files that
report_research.py and the result pages read. Every number is copied or counted from the
run; E2 class rows are counted from the confusion matrix and checked against its recall.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

DATASETS = ("nsl-kdd", "cicids-2017")
SEEDS = (42, 43, 44, 45, 46)


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def export_e2(e2_root: Path, out: Path) -> None:
    summary = read(e2_root / "summary.json")
    if summary["failures"] or len(summary["runs"]) != summary["planned_runs"]:
        raise ValueError("E2 run is incomplete")
    runs, classes, audit = [], [], []
    for record in sorted(summary["runs"], key=lambda r: (r["dataset"], r["model"], r["resampling_method"], r["seed"])):
        key = {"dataset": record["dataset"], "model": record["model"],
               "resampling": record["resampling_method"], "seed": record["seed"]}
        metrics, budget = record["metrics"], record["binding"]["budget"]
        test, trained = metrics["test"], metrics.get("training_info") or {}
        runs.append({
            **key, "val_macro_f1": metrics["val"]["macro_f1"], "test_macro_f1": test["macro_f1"],
            "test_mcc": test["mcc"], "test_macro_auc": test["macro_auc"],
            "train_seconds": metrics["train_time_s"], "test_prediction_seconds": metrics["test_pred_time_s"],
            "updates_executed": trained["epochs_run"] * budget["batches_per_epoch"] if budget else "",
            "updates_cap": budget["max_updates"] if budget else "",
            "train_real": metrics["n_train_original"], "train_synthetic": metrics["n_train_synthetic"],
        })
        matrix, per_class = test["confusion_matrix"], record["resampling"]["classes"]
        for index, entry in enumerate(per_class):
            name, support, hits = entry["class_name"], sum(matrix[index]), matrix[index][index]
            if abs(hits / support - test[f"{name}_recall"]) > 1e-6:
                raise ValueError(f"E2 recall differs from the confusion matrix: {key} {name}")
            predicted = sum(row[index] for row in matrix)
            # The run's per-class metrics carry a smoothing epsilon; publish the exact ratios of the counts.
            classes.append({**key, "class": name, "support": support, "recall": hits / support,
                            "f1": 2 * hits / (support + predicted), "missed": support - hits})
        audit.append({**key, "test_confusion_matrix": matrix,
                      "fallbacks": [{"class": entry["class_name"], "used": entry["method_used"]}
                                    for entry in per_class if entry.get("fallback_reason")]})
    out.mkdir(parents=True)
    write_csv(out / "e2-matched-runs.csv", runs)
    write_csv(out / "e2-matched-classes.csv", classes)
    write_json(out / "e2-matched-audit.json", {"manifest": read(e2_root / "manifest.json"), "runs": audit})


def export_e3(e3_reports: Path, e3_root: Path, out: Path) -> None:
    metrics, classes, audit = [], [], []
    for dataset in DATASETS:
        for seed in SEEDS:
            for report_name in ("single", "two-lgbm", "two-tabnet"):
                report = read(e3_reports / dataset / f"seed{seed}-{report_name}.json")
                for system, result in report["results"].items():
                    key = {"dataset": dataset, "seed": seed, "system": system}
                    for split in ("validation", "test"):
                        part, gate = result[split], result[split]["gate"]
                        metrics.append({
                            **key, "threshold": result["threshold"]["threshold"], "rule": result["threshold"]["rule"],
                            "split": split, **{name: gate[name] for name in ("fp", "fn", "tn", "tp", "fpr", "fnr")},
                            "binary_auc": gate["roc_auc"], "macro_f1": part["multiclass_macro_f1"],
                            "mcc": part["multiclass_mcc"], "wrong_attack_type": part["wrong_attack_type"],
                        })
                    for name, row in result["test"]["classes"].items():
                        missed = row["missed_at_gate"]
                        classes.append({**key, "name": name, "test_support": row["support"],
                                        "test_correct": row["correct"], "test_recall": row["recall"],
                                        "test_f1": row["f1"], "missed_at_gate": "" if missed is None else missed})
                    audit.append({**key, **{name: result[name] for name in ("stage1", "stage2", "artifacts") if name in result},
                                  "test_confusion": result["test"]["confusion"]})
    out.mkdir(parents=True)
    write_csv(out / "metrics.csv", metrics)
    write_csv(out / "classes.csv", classes)
    write_json(out / "audit.json", {"manifest": read(e3_root / "manifest.json"), "runs": audit})


def export_e4(e4_reports: Path, out: Path) -> None:
    flags, sweep, by_type = [], [], {}
    for dataset in DATASETS:
        by_type[dataset] = []
        for seed in SEEDS:
            report = read(e4_reports / dataset / f"seed{seed}.json")
            by_type[dataset].append({"seed": seed, "stage2": report["stage2"], "results": report["review_flag"]})
            key = {"dataset": dataset, "seed": seed}
            for flag in report["review_flag"]:
                for split in ("validation", "test"):
                    flags.append({**key,
                                  "target_validation_review_fraction": flag["review_fraction_target_validation"],
                                  "cutoff": flag["cutoff"], "split": split,
                                  **{name: flag[split][name] for name in (
                                      "alerts", "false_alarms", "flagged", "flagged_false_alarms",
                                      "fraction_reviewed", "precision", "recall", "baseline_false_alarm_rate",
                                      "precision_enrichment")}})
            for point in report["gate_sweep"]:
                gate = point["gate"]
                for split in ("validation", "test"):
                    fpr = gate["val_fpr"] if split == "validation" else point["test"]["fpr"]
                    for name, row in point["classes"][split].items():
                        sweep.append({**key, "max_validation_fpr": gate["max_fpr"], "threshold": gate["threshold"],
                                      "split": split, "fpr": fpr, "class": name, **row})
    out.mkdir(parents=True)
    write_csv(out / "review-flag.csv", flags)
    write_csv(out / "rare-gate-sweep.csv", sweep)
    write_json(out / "false-alarms-by-type.json", by_type)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="run_study output holding e2, e3 and study/reports")
    parser.add_argument("--results", type=Path, required=True, help="docs/results folder to write into")
    parser.add_argument("--date", required=True, help="suffix for the new folders, e.g. 20261222")
    args = parser.parse_args()
    reports = args.run / "study/reports"
    export_e2(args.run / "e2", args.results / f"e2-matched-{args.date}")
    export_e3(reports / "e3", args.run / "e3", args.results / f"e3-matched-{args.date}")
    export_e4(reports / "e4", args.results / f"e4-review-{args.date}")


if __name__ == "__main__":
    main()
