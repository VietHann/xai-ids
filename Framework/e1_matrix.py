"""Run the E1 matrix with restartable, immutable experiment directories."""
import argparse
import csv
import io
import json
from pathlib import Path
import statistics
import subprocess
import sys

from All_models import PAPER_MODELS
from experiment_identity import DATASETS, atomic_text, check_dataset, controlled
from threshold_audit import file_sha256

FIELDS = ("fpr", "fnr", "f1", "roc_auc", "average_precision")
NAMES = tuple(DATASETS)
ARTIFACTS = ("meta.json", *(f"{kind}_{part}.pkl" for part in ("train", "val", "test") for kind in ("X", "Y")))


def summary_rows(data):
    for (ds, model), rows in sorted(data.items()):
        result = {"dataset": ds, "model": model, "seed_count": len(rows),
                  "seeds": " ".join(str(r["seed"]) for r in rows)}
        for split in ("validation", "test"):
            for name in FIELDS:
                values = [r[split][name] for r in rows]
                result[f"{split}_{name}_mean"] = statistics.mean(values)
                result[f"{split}_{name}_sd"] = statistics.stdev(values) if len(values) > 1 else None
        for name in ("train_time_s", "test_inference_time_s"):
            values = [r[name] for r in rows]
            result[f"{name}_mean"] = statistics.mean(values)
            result[f"{name}_sd"] = statistics.stdev(values) if len(values) > 1 else None
        yield result


def class_summary_rows(data):
    for (dataset, model), runs in sorted(data.items()):
        for split in ("validation", "test"):
            for attack in runs[0][split]["attack_classes"]:
                stats = [run[split]["attack_classes"][attack] for run in runs]
                support = stats[0]["support"]
                if any(row["support"] != support for row in stats):
                    raise ValueError(f"Class support varies across seeds: {dataset}/{model}/{split}/{attack}")
                row = {"dataset": dataset, "model": model, "split": split, "attack_class": attack,
                       "support": support, "seed_count": len(runs), "seeds": " ".join(str(run["seed"]) for run in runs)}
                for metric in ("fn", "fnr", "recall"):
                    values = [item[metric] for item in stats if item[metric] is not None]
                    row[f"{metric}_mean"] = statistics.mean(values) if values else None
                    row[f"{metric}_sd"] = statistics.stdev(values) if len(values) > 1 else None
                yield row


def write_rows(destination, rows, root):
    if rows:
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
        atomic_text(destination, stream.getvalue(), root)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in NAMES:
        p.add_argument("--" + name, type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--models", choices=PAPER_MODELS, nargs="+", default=PAPER_MODELS)
    p.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    p.add_argument("--sample-seed", type=int, default=42)
    p.add_argument("--max-fpr", type=float, default=0.01)
    p.add_argument("--max-epochs", type=int, default=200)
    p.add_argument("--patience", type=int, default=10)
    for split in ("train", "validation", "test"):
        p.add_argument(f"--max-{split}-rows", type=int)
    args = p.parse_args()
    suites = {n: getattr(args, n.replace("-", "_")) for n in NAMES}
    suites = {n: path for n, path in suites.items() if path}
    if not suites or len(set(args.seeds)) != len(args.seeds) or len(set(args.models)) != len(args.models):
        p.error("Provide at least one dataset and do not duplicate seeds or models")
    opts = ("max_fpr", "max_epochs", "patience", "sample_seed", *(f"max_{s}_rows" for s in ("train", "validation", "test")))
    options = {k: getattr(args, k) for k in opts}
    source = Path(__file__).resolve().parent
    identities = {ds: check_dataset(ds, folder)["dataset"] for ds, folder in suites.items()}
    config = {"models": list(args.models), "seeds": args.seeds, "options": options,
              "input_sha256": {n: {f: file_sha256(d / f) for f in ARTIFACTS} for n, d in suites.items()},
              "code_sha256": {file: file_sha256(source / file) for file in
                              ("e1_stage1_bench.py", "e1_matrix.py", "experiment_identity.py", "All_models.py", "threshold_audit.py")}}
    controlled(args.out,args.out)
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = controlled(args.out,args.out / "manifest.json")
    if manifest.exists() and json.loads(manifest.read_text()) != config:
        p.error("Resume refused: dataset, code, or options changed. Select a new --out.")
    if not manifest.exists():
        if any(args.out.iterdir()):
            p.error("Refusing to adopt a nonempty directory without its experiment manifest.")
        atomic_text(manifest,json.dumps(config, indent=2, allow_nan=False) + "\n",args.out)
    data, failed = {}, []
    for ds, path in suites.items():
        for model in args.models:
            for seed in args.seeds:
                target = controlled(args.out,args.out / ds / model / f"seed{seed}.json")
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    argv = [sys.executable, str(source / "e1_stage1_bench.py"), "--data-dir", str(path.resolve()),
                            "--out", str(target.resolve()), "--model", model, "--seed", str(seed)]
                    for k, v in options.items():
                        if v is not None:
                            argv.extend(("--" + k.replace("_", "-"), str(v)))
                    controlled(args.out,target.with_suffix(".tmp"))  # child runner writes here
                    with controlled(args.out,target.with_suffix(".log")).open("w") as log:
                        status = subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT).returncode
                    if status != 0:
                        failed.append(f"{ds}/{model}/{seed}")
                        print(f"Failed: {ds}/{model}/{seed}", flush=True)
                        continue
                result = json.loads(target.read_text())
                if (result.get("dataset") != identities[ds] or result.get("data_sha256") != config["input_sha256"][ds]
                        or result.get("seed") != seed or result.get("model") != model
                        or result.get("selection_split") != "validation"
                        or result.get("max_epochs") != args.max_epochs or result.get("patience") != args.patience
                        or result.get("threshold",{}).get("max_fpr") != args.max_fpr
                        or any(result["splits"][s]["limit"] != options[f"max_{s}_rows"]
                               or result["splits"][s]["sample_seed"] != args.sample_seed
                               for s in ("train","validation","test"))):
                    raise ValueError(f"Mismatched run artifact: {target.name}")
                data.setdefault((ds, model), []).append(result)
                print(f"Ready: {ds}/{model}/{seed}", flush=True)
    if failed:
        raise SystemExit(f"{len(failed)} run(s) failed: {', '.join(failed)}. No summary written or replaced.")
    summaries = list(summary_rows(data))
    classes = list(class_summary_rows(data))
    write_rows(args.out / "classes.csv", classes, args.out)
    write_rows(args.out / "summary.csv", summaries, args.out)


if __name__ == "__main__":
    main()
