"""Check the committed benchmark tables and generate local summary tables and figures."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd


SEEDS = {42, 43, 44, 45, 46}
DATASETS = {"nsl-kdd", "cicids-2017"}
MODELS = {"ada", "knn", "mlp", "rf", "dnn", "lgbm", "svm"}
SYSTEMS = {"two_tabnet", "two_lgbm", "single_tabnet", "single_lgbm"}


def verify_seed_matrix(frame, group, count):
    groups = frame.groupby(group, sort=True)["seed"]
    if len(groups) != count or any(len(seeds) != len(SEEDS) or set(seeds) != SEEDS for _, seeds in groups):
        raise ValueError(f"Incomplete or duplicate seed matrix for {group}")


def export_summary(frame, keys, fields, output):
    frame.groupby(keys, sort=True)[fields].agg(["mean", "std"]).to_csv(output)


def benchmark_tables(root, out):
    nsl = pd.read_csv(root / "e1-nsl-full/nsl-full-runs.csv").assign(dataset="nsl-kdd")
    cic = json.loads((root / "e1-cic-uncapped/runs.json").read_text())["runs"]
    rows = [{**{"dataset": "cicids-2017", "model": run["model"], "seed": run["seed"]},
             **{f"{split}_{field}": run[split][field] for split in ("validation", "test")
                for field in ("fpr", "fnr", "f1", "roc_auc", "average_precision")}}
            for run in cic if run["splits"]["test"]["evaluated_rows"] == 277776]
    e1 = pd.concat([nsl, pd.DataFrame(rows)], ignore_index=True)
    verify_seed_matrix(e1, ["dataset", "model"], 14)
    if any(set(group.model) != MODELS for _, group in e1.groupby("dataset")):
        raise ValueError("E1 model inventory differs from the protocol")
    export_summary(e1, ["dataset", "model"],
                   [f"test_{k}" for k in ("fpr", "fnr", "f1", "roc_auc", "average_precision")],
                   out / "e1-test-summary.csv")

    e2 = pd.read_csv(root / "e2-matched/e2-matched-classes.csv")
    e2["fnr"] = 1 - e2["recall"]
    if not np.allclose(e2["support"] * e2["fnr"], e2["missed"]):
        raise ValueError("E2 support and missed counts do not match recall")
    verify_seed_matrix(pd.read_csv(root / "e2-matched/e2-matched-runs.csv"),
                       ["dataset", "model", "resampling"], 8)
    export_summary(e2, ["dataset", "model", "resampling", "class"], ["support", "recall", "f1", "fnr"],
                   out / "e2-test-by-class.csv")

    e3 = pd.read_csv(root / "e3-matched/metrics.csv").query("split == 'test'")
    verify_seed_matrix(e3, ["dataset", "system"], 8)
    if set(e3.dataset) != DATASETS or any(set(group.system) != SYSTEMS for _, group in e3.groupby("dataset")):
        raise ValueError("E3 system inventory differs from the protocol")
    if not np.allclose(e3.fp / (e3.fp + e3.tn), e3.fpr) or not np.allclose(
        e3.fn / (e3.fn + e3.tp), e3.fnr
    ):
        raise ValueError("E3 confusion counts do not match FPR and FNR")
    classes = pd.read_csv(root / "e3-matched/classes.csv")
    classes["gate_fnr"] = classes.missed_at_gate / classes.test_support
    rows = []
    for run in json.loads((root / "e3-matched/audit.json").read_text())["runs"]:
        keys = ["dataset", "seed", "system"]
        fields = {key: run[key] for key in keys}
        support = classes
        for key in keys:
            support = support[support[key] == run[key]]
        labels = support.name.to_list()
        cm = np.asarray(run["test_confusion"])
        if cm.shape != (len(labels), len(labels)) or not np.array_equal(cm.sum(axis=1), support.test_support) or (
            not np.array_equal(cm.diagonal(), support.test_correct)
        ):
            raise ValueError(f"E3 per-class counts do not match confusion matrix: {fields}")
        rows.extend({**fields, "true": truth, "predicted": predicted, "count": int(cm[i, j])}
                    for i, truth in enumerate(labels) for j, predicted in enumerate(labels))
    confusion = pd.DataFrame(rows)
    confusion.to_csv(out / "e3-test-confusions.csv", index=False)
    export_summary(e3, ["dataset", "system"], ["fpr", "fnr", "macro_f1", "mcc"], out / "e3-test-summary.csv")
    export_summary(classes, ["dataset", "system", "name"],
                   ["test_support", "test_recall", "test_f1", "gate_fnr"], out / "e3-test-by-class.csv")
    return confusion


def draw_e4(root, out):
    sweep = pd.read_csv(root / "e4-review/rare-gate-sweep.csv").query("split == 'test'")
    if not np.allclose(sweep.missed / sweep.support, sweep.fnr):
        raise ValueError("E4 support, misses and FNR do not reconcile")
    rows = sweep.groupby(["dataset", "class", "max_validation_fpr"], as_index=False).agg(
        test_fpr=("fpr", "mean"), class_fnr=("fnr", "mean"), fnr_sd=("fnr", "std"), support=("support", "first"),
    )
    rows.to_csv(out / "e4-test-gate-sweep.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    for ax, (dataset, data) in zip(axes, rows.groupby("dataset")):
        for label, group in data.groupby("class"):
            group = group.sort_values("max_validation_fpr")
            ax.plot(group.test_fpr, group.class_fnr, marker="o", label=f"{label} (n={group.support.iloc[0]})")
        ax.set(title=dataset, xlabel="Observed test false positive rate", ylabel="Test gate false negative rate")
        ax.xaxis.set_major_formatter(PercentFormatter(1))
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.legend(fontsize=8)
    fig.suptitle("Stage 1 trade-off across validation-selected thresholds · mean of five seeds")
    fig.savefig(out / "e4-gate-tradeoff.png", dpi=170)
    plt.close(fig)


def draw_confusions(confusion, out):
    for dataset, data in confusion.groupby("dataset"):
        fig, axes = plt.subplots(2, 2, figsize=(11, 9), layout="constrained")
        labels = data["true"].drop_duplicates().to_list()
        for ax, (system, system_data) in zip(axes.flat, data.groupby("system")):
            support = system_data.groupby(["seed", "true"])["count"].transform("sum")
            matrix = (system_data.assign(rate=system_data["count"] / support)
                      .groupby(["true", "predicted"])["rate"].mean().unstack().reindex(index=labels, columns=labels))
            heatmap = ax.imshow(matrix, vmin=0, vmax=1, cmap="Blues")
            ax.set_xticks(range(len(labels)), labels, rotation=40, ha="right", fontsize=8)
            ax.set_yticks(range(len(labels)), labels, fontsize=8)
            ax.set(title=system, xlabel="Predicted class", ylabel="True class")
            for (i, j), value in np.ndenumerate(matrix.to_numpy()):
                ax.text(j, i, format(value, ".0%"), ha="center", va="center", fontsize=8,
                        color="white" if value > .55 else "black")
        fig.colorbar(heatmap, ax=axes, format=PercentFormatter(1), label="Share of true class")
        fig.suptitle(f"{dataset} · E3 test confusion by true class · mean of five seeds")
        fig.savefig(out / f"e3-confusion-{dataset}.png", dpi=170)
        plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, default=Path(__file__).resolve().parents[1] / "docs/results")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.out.resolve().is_relative_to(a.archive.resolve()):
        p.error("Use a separate output directory for generated reports")
    a.out.mkdir(parents=True, exist_ok=False)
    confusion = benchmark_tables(a.archive, a.out)
    draw_confusions(confusion, a.out)
    draw_e4(a.archive, a.out)


if __name__ == "__main__":
    main()
