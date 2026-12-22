"""Verify the outputs of run_study.py and turn them into tables, charts and one Markdown report.

Every number is read from a file whose integrity is checked first: E2 runs against their file hashes, E3-E6 reports
against the receipt written by run_study.py. A missing seed, a changed file or a report without a receipt stops the
build. Verification covers integrity of this work directory; it does not re-run any model.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

SEEDS = (42, 43, 44, 45, 46)
STAGES = ("e1", "e2", "e3", "e4", "e5", "e6")
RECEIPT = ".receipt.json"
# First two slots of the validated categorical palette, in fixed order, and the text inks.
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def regular(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or linked study output: {path}")
    return path


class Sources:
    """Verified inputs, recorded with their hashes for the output manifest."""

    def __init__(self):
        self.files = {}

    def add(self, path, digest=None):
        path = regular(path)
        self.files[str(path)] = digest or sha256(path)
        return path

    def receipted(self, path):
        path = regular(path)
        receipt = json.loads(regular(path.with_name(path.name + RECEIPT)).read_text(encoding="utf-8"))
        digest = sha256(path)
        if receipt.get("report_sha256") != digest or receipt.get("report_bytes") != path.stat().st_size:
            raise ValueError(f"Report does not match its receipt: {path}")
        self.add(path, digest)
        return json.loads(path.read_text(encoding="utf-8"))


def datasets_in(folder):
    names = sorted(p.name for p in folder.iterdir() if p.is_dir() and not p.name.startswith(".")) \
        if folder.is_dir() else []
    if not names:
        raise ValueError(f"No study output found in {folder}")
    return names


def mean_sd(frame, keys):
    """Mean and sample SD over exactly the five study seeds."""
    for group, data in frame.groupby(keys, sort=False):
        if sorted(data["seed"]) != list(SEEDS):
            raise ValueError(f"Expected seeds {SEEDS} once each for {group}, found {sorted(data['seed'])}")
    result = frame.drop(columns="seed").groupby(keys, sort=False).agg(["mean", "std"])
    result.columns = [f"{name}_{'sd' if stat == 'std' else stat}" for name, stat in result.columns]
    return result.reset_index()


def collect_e1(work, sources):
    planned = set(json.loads(sources.add(work / "e1/manifest.json").read_text(encoding="utf-8"))["models"])
    summary = pd.read_csv(sources.add(work / "e1/summary.csv"))
    if summary.empty or not (summary["seed_count"] == len(SEEDS)).all():
        raise ValueError("E1 summary does not cover five seeds for every model")
    for dataset, rows in summary.groupby("dataset"):
        if set(rows["model"]) != planned:
            raise ValueError(f"E1 summary for {dataset} lacks planned models: {sorted(planned - set(rows['model']))}")
        for model in planned:
            for seed in SEEDS:
                sources.add(work / "e1" / dataset / model / f"seed{seed}.json")
    fields = ["validation_fpr", "test_fpr", "test_fnr", "test_f1", "test_roc_auc"]
    return summary[["dataset", "model", *(f"{f}_{s}" for f in fields for s in ("mean", "sd"))]]


def collect_e2(e2_root, sources):
    sources.add(e2_root / "manifest.json")
    summary = json.loads(sources.add(e2_root / "summary.json").read_text(encoding="utf-8"))
    if summary["failures"] or len(summary["runs"]) != summary["planned_runs"]:
        raise ValueError("E2 matrix is incomplete or has failed runs")
    rows = []
    for run in summary["runs"]:
        name = f"{run['model']}_{run['resampling_method']}"
        job = e2_root / run["dataset"] / name / f"seed{run['seed']}"
        if json.loads(regular(job / "complete.json").read_text(encoding="utf-8")) != run:
            raise ValueError(f"E2 summary disagrees with the run receipt: {job}")
        for file, digest in run["files_sha256"].items():
            path = regular(job / "runs" / name / f"seed{run['seed']}" / file)
            if sha256(path) != digest:
                raise ValueError(f"E2 artifact changed after its receipt: {path}")
        sources.add(job / "complete.json")
        test = run["metrics"]["test"]
        rows.append({"dataset": run["dataset"], "model": run["model"], "sampler": run["resampling_method"],
                     "seed": run["seed"], "test_macro_f1": test["macro_f1"], "test_mcc": test["mcc"]})
    return mean_sd(pd.DataFrame(rows), ["dataset", "model", "sampler"])


def collect_e3(work, sources):
    rows = []
    for dataset in datasets_in(work / "reports/e3"):
        for kind in ("single", "two-lgbm", "two-tabnet"):
            for seed in SEEDS:
                report = sources.receipted(work / "reports/e3" / dataset / f"seed{seed}-{kind}.json")
                for system, result in report["results"].items():
                    test = result["test"]
                    rows.append({"dataset": dataset, "system": system, "seed": seed,
                                 "test_fpr": test["gate"]["fpr"], "test_fnr": test["gate"]["fnr"],
                                 "test_macro_f1": test["multiclass_macro_f1"], "test_mcc": test["multiclass_mcc"],
                                 "wrong_attack_type": test["wrong_attack_type"]})
    return mean_sd(pd.DataFrame(rows), ["dataset", "system"])


def collect_e4(work, sources):
    rows = []
    for dataset in datasets_in(work / "reports/e4"):
        for seed in SEEDS:
            report = sources.receipted(work / "reports/e4" / dataset / f"seed{seed}.json")
            for item in report["review_flag"]:
                test = item["test"]
                rows.append({"dataset": dataset, "review_target": item["review_fraction_target_validation"],
                             "seed": seed, "fraction_reviewed": test["fraction_reviewed"],
                             "flag_precision": test["precision"], "false_alarm_recall": test["recall"],
                             "baseline_false_alarm_rate": test["baseline_false_alarm_rate"]})
    return mean_sd(pd.DataFrame(rows), ["dataset", "review_target"])


def collect_e5(work, sources):
    rows = []
    for dataset in datasets_in(work / "e5"):
        if dataset == "simargl2021-public-LABEL":
            report = sources.receipted(work / "e5" / dataset / "summary.json")
            if sorted(report["seeds"]) != list(SEEDS):
                raise ValueError("SIMARGL E5 does not cover five seeds")
            lime = report["stage1_lime"]
            rows.append({"dataset": dataset, "explained_stage": "Stage 1", "routed_mean": np.nan,
                         "explained_mean": sum(v["mean"] for v in report["explained_alerts"].values()),
                         "lime_r2_mean": lime["r2_mean_by_seed"]["mean"], "lime_r2_sd": lime["r2_mean_by_seed"]["sd"],
                         "lime_ms_per_alert_mean": lime["latency_ms_mean_by_seed"]["mean"],
                         "lime_ms_per_alert_sd": lime["latency_ms_mean_by_seed"]["sd"],
                         "max_treeshap_additivity_error": report["max_additivity_error"]})
            continue
        values = []
        for seed in SEEDS:
            report = sources.receipted(work / "e5" / dataset / f"seed{seed}" / "full-summary.json")
            if report["model_seed"] != seed or report["explained"] != report["routed"]:
                raise ValueError(f"E5 {dataset} seed {seed} did not explain every routed alert")
            saved = report.get("per_alert_explanations")
            if saved is not None:
                for item in saved:
                    if sha256(regular(work / "e5" / dataset / f"seed{seed}" / item["file"])) != item["sha256"]:
                        raise ValueError(f"E5 alert explanations changed after the summary: {item['file']}")
                if sum(item["alerts"] for item in saved) != report["routed"]:
                    raise ValueError(f"E5 {dataset} seed {seed} did not save every alert explanation")
            values.append((report["routed"], report["explained"], report["lime_r2"]["mean"],
                           report["lime_per_alert_ms"]["mean"], report["max_treeshap_additivity_error"]))
        routed, explained, r2, ms, error = map(np.array, zip(*values))
        rows.append({"dataset": dataset, "explained_stage": "Stage 1 + Stage 2", "routed_mean": routed.mean(),
                     "explained_mean": explained.mean(), "lime_r2_mean": r2.mean(), "lime_r2_sd": r2.std(ddof=1),
                     "lime_ms_per_alert_mean": ms.mean(), "lime_ms_per_alert_sd": ms.std(ddof=1),
                     "max_treeshap_additivity_error": error.max()})
    return pd.DataFrame(rows)


def collect_e6(work, sources):
    rows = []
    paths = [(stage, path) for stage, folder in (("Stage 1", "e6-stage1"), ("Stage 2", "e6"))
             for path in sorted((work / "reports" / folder).glob("*.json")) if not path.name.endswith(RECEIPT)]
    if not paths:
        raise ValueError(f"No E6 report found in {work / 'reports'}")
    for stage, path in paths:
        report = sources.receipted(path)
        for seed, model in report["models"].items():
            methods = {"grouped": model} if stage == "Stage 1" else model["methods"]
            for method, result in methods.items():
                overall = result["overall"]
                rows.append({"dataset": report["dataset"], "stage": stage, "lime": method, "seed": int(seed),
                             "lime_mae": overall["mae"]["mean"], "constant_mae": overall["constant_mae"]["mean"]})
    frame = pd.DataFrame(rows)
    frame["advantage"] = frame["constant_mae"] - frame["lime_mae"]
    return mean_sd(frame, ["dataset", "stage", "lime"])


# title, reading note, chart: (label columns, metrics, axis title)
SPEC = {
    "e1": ("E1: Stage 1 detectors", "Threshold selected on validation (FPR at most 1%), then applied to test.",
           (["model"], [("test_fpr", "Test FPR"), ("test_fnr", "Test FNR")], "Rate")),
    "e2": ("E2: attack-type models under one budget", "Attack rows only; macro-F1 over attack classes.",
           (["model", "sampler"], [("test_macro_f1", "Test macro-F1")], "Test macro-F1")),
    "e3": ("E3: one-stage and two-stage systems", "Every system uses a validation-selected 1% FPR operating point.",
           (["system"], [("test_macro_f1", "Test macro-F1")], "Test macro-F1")),
    "e4": ("E4: review flag for uncertain alerts",
           "Cutoffs are fitted on validation; the reviewed share on test can differ from the target.",
           (["review_target"], [("flag_precision", "False-alarm share in flagged alerts"),
                                ("baseline_false_alarm_rate", "False-alarm share in all alerts")], "Share")),
    "e5": ("E5: explanation of every routed alert",
           "LIME R2 is the fit on synthetic neighbours, not evidence of faithfulness on real traffic.",
           (["explained_stage"], [("lime_r2", "LIME R2")], "Mean LIME R2")),
    "e6": ("E6: LIME error on real neighbours",
           "Positive advantage means LIME beats a constant prediction at the anchor; negative means it is worse.",
           (["stage", "lime"], [("lime_mae", "LIME"), ("constant_mae", "Constant at the anchor")],
            "Mean absolute probability error")),
}


def draw(table, spec, title, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels, metrics, axis_title = spec
    groups = list(table.groupby("dataset", sort=True))
    tallest = max(len(data) for _, data in groups)
    fig, axes = plt.subplots(1, len(groups), figsize=(1.5 + 4.6 * len(groups), 1.9 + .42 * tallest * len(metrics)),
                             layout="constrained", squeeze=False, sharex=True)
    height = .72 / len(metrics)
    # One scale for all panels, with room for the value labels.
    right = 1.2 * max((table[f"{metric}_mean"] + table[f"{metric}_sd"]).max() for metric, _ in metrics)
    for ax, (dataset, data) in zip(axes[0], groups):
        y = np.arange(len(data))
        for i, (metric, name) in enumerate(metrics):
            mean, sd = data[f"{metric}_mean"].to_numpy(), data[f"{metric}_sd"].to_numpy()
            position = y + (i - (len(metrics) - 1) / 2) * height
            ax.barh(position, mean, height * .86, xerr=sd, color=(BLUE, ORANGE)[i], label=name,
                    error_kw={"ecolor": MUTED, "elinewidth": 1, "capsize": 2})
            for value, spread, at in zip(mean, sd, position):
                ax.annotate(f"{value:.3f}" if value >= .001 else f"{value:.1g}", (value + spread, at), xytext=(4, 0), textcoords="offset points",
                            va="center", fontsize=8, color=INK)
        ax.set_yticks(y, [" / ".join(map(str, row)) for row in data[labels].to_numpy()], fontsize=8, color=INK)
        ax.set_ylim(tallest - .5, -.5)
        ax.set_title(dataset, fontsize=10, color=INK, loc="left")
        ax.set_xlabel(axis_title, fontsize=9, color=MUTED)
        ax.set_xlim(0, right)
        ax.grid(axis="x", color=GRID, linewidth=.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, labelcolor=MUTED, axis="x", labelsize=8)
        ax.tick_params(length=0, axis="y")
        ax.spines[["top", "right", "bottom"]].set_visible(False)
        ax.spines["left"].set_color(MUTED)
    if len(metrics) > 1:
        fig.legend(*axes[0][0].get_legend_handles_labels(), loc="outside lower center", ncols=len(metrics),
                   frameon=False, fontsize=9)
    fig.suptitle(f"{title} (mean and SD over five seeds)", fontsize=11, color=INK, x=.01, ha="left")
    fig.savefig(out, dpi=150, facecolor="white")
    plt.close(fig)


def markdown_table(table):
    """One row per group; `x_mean` and `x_sd` are printed together."""
    columns = [c for c in table if not (c.endswith("_sd") and f"{c[:-3]}_mean" in table)]

    def cell(row, column):
        value = row[column]
        if isinstance(value, str):
            return value
        if pd.isna(value):
            return "n/a"
        spread = f"{column[:-5]}_sd" if column.endswith("_mean") else None
        text = f"{value:,.1f}" if abs(value) >= 1000 else f"{value:.4g}"
        return f"{text} ± {row[spread]:.2g}" if spread in table else text

    lines = ["| " + " | ".join(c[:-5] if c.endswith("_mean") else c for c in columns) + " |",
             "|" + " --- |" * len(columns)]
    lines += ["| " + " | ".join(cell(row, c) for c in columns) + " |" for _, row in table.iterrows()]
    return "\n".join(lines)


def coverage_of(tables):
    """Datasets found per stage, with E6 split because its two parts cover different datasets."""
    found = {}
    for stage, table in tables.items():
        parts = {"e6-stage1": "Stage 1", "e6-stage2": "Stage 2"} if stage == "e6" else {stage: None}
        for name, part in parts.items():
            rows = table if part is None else table[table["stage"] == part]
            found[name] = sorted({value.removesuffix("-public-LABEL") for value in rows["dataset"]})
    return found


def coverage_gaps(coverage, expected=None):
    """Missing datasets per stage: against the study plan, or against the other stages when no plan is given."""
    if expected is None:
        expected = {}
        for group in (("e1", "e5", "e6-stage1"), ("e2", "e3", "e4", "e6-stage2")):
            present = [stage for stage in group if stage in coverage]
            union = set().union(*(coverage[stage] for stage in present))
            expected.update({stage: union for stage in present})
    return {stage: missing for stage, names in expected.items()
            if (missing := sorted(set(names) - set(coverage.get(stage, []))))}


def tuned_settings(e2_root, stages, sources):
    """Datasets whose E2 runs used validation-tuned settings; E3/E4 and E6 Stage 2 build on E2."""
    path = e2_root / "manifest.json"
    if not set(stages) & {"e2", "e3", "e4", "e6"} or not path.exists():
        return {}
    suites = json.loads(sources.add(path).read_text(encoding="utf-8")).get("datasets", {})
    return {name: used for name, suite in sorted(suites.items())
            if (used := [key for key in ("tabnet_config", "kmeans_config") if suite.get(key) is not None])}


def build(work, e2_root, stages, out, expected=None, allow_partial=False):
    if not stages or set(stages) - set(STAGES):
        raise ValueError("Select stages from E1 to E6")
    sources = Sources()
    collect = {"e1": lambda: collect_e1(work, sources), "e2": lambda: collect_e2(e2_root, sources),
               "e3": lambda: collect_e3(work, sources), "e4": lambda: collect_e4(work, sources),
               "e5": lambda: collect_e5(work, sources), "e6": lambda: collect_e6(work, sources)}
    # Verify and read everything before writing any output.
    tables = {stage: collect[stage]() for stage in STAGES if stage in stages}
    coverage = coverage_of(tables)
    gaps = coverage_gaps(coverage, expected)
    listed = "; ".join(f"{stage.upper()}: {', '.join(names)}" for stage, names in gaps.items())
    if gaps and not allow_partial:
        raise ValueError(f"Study outputs do not cover every expected dataset. Missing {listed}")
    tuned = tuned_settings(e2_root, stages, sources)
    out.mkdir(parents=True, exist_ok=True)
    text = ["# Study report", "",
            "Generated from verified study outputs. Values are mean ± sample SD over seeds 42-46.", "",
            "Datasets covered: " + "; ".join(f"{s.upper()} {', '.join(names)}" for s, names in coverage.items()) + ".", "",
            *([f"**Incomplete study.** Missing {listed}.", ""] if gaps else []),
            *(["**Tuned E2 settings** (" + "; ".join(f"{name}: {', '.join(used)}" for name, used in tuned.items())
               + "). E3 and E4 use these E2 models. E5, and E6 when run from Core bundles, use the settings stored in "
               "those bundles, so do not read the stages as one configuration.", ""] if tuned else [])]
    outputs = []
    for stage, table in tables.items():
        title, note, chart = SPEC[stage]
        table.to_csv(out / f"{stage}.csv", index=False)
        draw(table, chart, title, out / f"{stage}.png")
        outputs += [f"{stage}.csv", f"{stage}.png"]
        text += [f"## {title}", "", note, "", markdown_table(table), "", f"![{title}]({stage}.png)", ""]
    (out / "report.md").write_text("\n".join(text), encoding="utf-8")
    outputs.append("report.md")
    manifest = {"schema_version": 1, "stages": list(tables), "datasets": coverage, "missing": gaps, "tuned_e2_settings": tuned, "seeds": list(SEEDS),
                "generator_sha256": sha256(__file__), "verified_inputs_sha256": dict(sorted(sources.files.items())),
                "outputs_sha256": {name: sha256(out / name) for name in outputs}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--e2-root", type=Path, help="Default: WORK/e2")
    parser.add_argument("--stages", nargs="+", choices=STAGES, default=STAGES)
    parser.add_argument("--out", type=Path, required=True, help="Path of manifest.json; other files go next to it")
    parser.add_argument("--expect", action="append", metavar="STAGE=DATASET[,DATASET]",
                        help="Datasets the study plan requires for a stage; repeat per stage")
    parser.add_argument("--allow-partial", action="store_true",
                        help="Write a report that names the missing datasets instead of refusing")
    args = parser.parse_args()
    expected = None
    if args.expect:
        pairs = [item.partition("=") for item in args.expect]
        if any(not names or stage not in (*STAGES[:-1], "e6-stage1", "e6-stage2") for stage, _, names in pairs):
            parser.error("--expect needs STAGE=DATASET[,DATASET]")
        expected = {stage: names.split(",") for stage, _, names in pairs}
    if args.out.name != "manifest.json":
        parser.error("--out must end in manifest.json")
    try:
        manifest = build(args.work, args.e2_root or args.work / "e2", args.stages, args.out.parent,
                         expected, args.allow_partial)
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"Study report refused: {exc}\n")
    print(f"Verified {len(manifest['verified_inputs_sha256'])} files; wrote {args.out.parent / 'report.md'}")


if __name__ == "__main__":
    main()
