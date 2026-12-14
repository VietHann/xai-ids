"""Plot current P0 test metrics from the checked-in aggregate CSV artifacts."""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["svg.hashsalt"] = "xai-ids-p0-current-v2"


def save_figure(fig, path: Path, dpi: int = 220):
    metadata = None
    if path.suffix == ".svg":
        metadata = {"Date": None}
    elif path.suffix == ".pdf":
        metadata = {"CreationDate": None, "ModDate": None}
    fig.savefig(path, dpi=dpi, bbox_inches="tight", metadata=metadata)
    if path.suffix == ".svg":
        lines = path.read_text(encoding="utf-8").splitlines()
        path.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8")


def rows(path: Path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def plot_macro_f1(results: Path, out: Path):
    data = [r for r in rows(results / "summary.csv") if r["split"] == "test"]
    datasets = ("nsl-kdd", "cicids-2017", "simargl2021")
    models = ("ada", "knn", "mlp", "rf", "dnn", "lgbm", "svm")
    labels = {"nsl-kdd": "NSL-KDD", "cicids-2017": "CICIDS-2017", "simargl2021": "SIMARGL2021 public v1"}
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.2), sharey=True, layout="constrained")
    for ax, dataset in zip(axes, datasets):
        by_model = {r["model"]: r for r in data if r["dataset"] == dataset}
        means = [float(by_model[m]["macro_f1_mean"]) for m in models]
        sd = [float(by_model[m]["macro_f1_sd"] or 0) for m in models]
        ax.errorbar(range(len(models)), means, yerr=sd, fmt="o", capsize=3, linewidth=1.3, color="#1f5a94")
        ax.set_title(labels[dataset])
        ax.set_xticks(range(len(models)), models, rotation=40, ha="right")
        ax.set_ylim(0, 1.03)
        ax.grid(axis="y", color="#d9dee5", linewidth=0.7)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Test macro-F1 (mean ± sample SD, 5 seeds)")
    fig.suptitle("P0 current prepared-v2 baseline")
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "svg", "pdf"):
        save_figure(fig, out / f"macro-f1-test.{ext}")
    plt.close(fig)


def plot_confusions(results: Path, out: Path):
    data = [r for r in rows(results / "confusion-matrices.csv") if r["split"] == "test"]
    datasets = ("nsl-kdd", "cicids-2017", "simargl2021")
    models = ("ada", "knn", "mlp", "rf", "dnn", "lgbm", "svm")
    labels = {"nsl-kdd": "NSL-KDD", "cicids-2017": "CICIDS-2017", "simargl2021": "SIMARGL2021 public v1"}
    for dataset in datasets:
        subset = [r for r in data if r["dataset"] == dataset]
        classes = list(dict.fromkeys(r["true_class"] for r in subset))
        aggregate = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0])))
        for row in subset:
            slot = aggregate[row["model"]][row["true_class"]][row["predicted_class"]]
            slot[0] += int(row["count"])
            slot[1] += 1
        fig, axes = plt.subplots(1, 7, figsize=(22, 5.6), layout="constrained")
        image = None
        for ax, model in zip(axes, models):
            matrix = np.zeros((len(classes), len(classes)), dtype=float)
            for i, true in enumerate(classes):
                counts = [aggregate[model][true][pred][0] / aggregate[model][true][pred][1] for pred in classes]
                total = sum(counts)
                if total:
                    matrix[i] = np.asarray(counts) / total
            image = ax.imshow(matrix, vmin=0, vmax=1, cmap="Blues", aspect="auto")
            ax.set_title(model)
            ax.set_xticks(range(len(classes)), classes, rotation=70, ha="right", fontsize=6)
            ax.set_yticks(range(len(classes)), classes, fontsize=6)
            ax.set_xlabel("Predicted", fontsize=7)
            for i in range(len(classes)):
                for j in range(len(classes)):
                    color = "white" if matrix[i, j] >= 0.55 else "#17202a"
                    ax.text(j, i, f"{matrix[i, j]:.2f}", ha="center", va="center", fontsize=5.5, color=color)
        axes[0].set_ylabel("True class")
        fig.suptitle(f"{labels[dataset]}: row-normalized test confusion matrix, mean over 5 seeds")
        fig.colorbar(image, ax=axes, shrink=0.78, label="Fraction of true class")
        for ext in ("png", "svg", "pdf"):
            save_figure(fig, out / f"confusion-test-{dataset}.{ext}")
        plt.close(fig)


def refresh_artifact_hashes(results: Path):
    manifest = results / "provenance.json"
    if not manifest.is_file():
        return
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    for name in payload.get("combined_artifacts", {}):
        artifact = results / name
        if artifact.is_file() and artifact != manifest:
            payload["combined_artifacts"][name] = hashlib.sha256(artifact.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("docs/results/p0-current-v2"))
    parser.add_argument("--out", type=Path, default=Path("docs/results/p0-current-v2/figures"))
    args = parser.parse_args()
    plot_macro_f1(args.results, args.out)
    plot_confusions(args.results, args.out)
    refresh_artifact_hashes(args.results)
    print(f"Figures written to {args.out}")


if __name__ == "__main__":
    main()
