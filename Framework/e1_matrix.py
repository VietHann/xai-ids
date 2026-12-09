"""Run the E1 matrix with restartable, immutable experiment directories."""
import argparse
import csv
import json
from pathlib import Path
import statistics
import subprocess
import sys

from All_models import PAPER_MODELS
from threshold_audit import file_sha256

FIELDS = ("fpr", "fnr", "f1", "roc_auc", "average_precision")
NAMES = ("nsl-kdd", "cicids-2017", "simargl2021")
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
    config = {"models": list(args.models), "seeds": args.seeds, "options": options,
              "input_sha256": {n: {f: file_sha256(d / f) for f in ARTIFACTS} for n, d in suites.items()},
              "code_sha256": {file: file_sha256(source / file) for file in
                              ("e1_stage1_bench.py", "e1_matrix.py", "All_models.py", "threshold_audit.py")}}
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = args.out / "manifest.json"
    if manifest.exists() and json.loads(manifest.read_text()) != config:
        p.error("Resume refused: dataset, code, or options changed. Select a new --out.")
    manifest.write_text(json.dumps(config, indent=2, allow_nan=False) + "\n")
    data, failed = {}, []
    for ds, path in suites.items():
        for model in args.models:
            for seed in args.seeds:
                target = args.out / ds / model / f"seed{seed}.json"
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    argv = [sys.executable, str(source / "e1_stage1_bench.py"), "--data-dir", str(path.resolve()),
                            "--out", str(target.resolve()), "--model", model, "--seed", str(seed)]
                    for k, v in options.items():
                        if v is not None:
                            argv.extend(("--" + k.replace("_", "-"), str(v)))
                    with target.with_suffix(".log").open("w") as log:
                        status = subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT).returncode
                    if status != 0:
                        failed.append(f"{ds}/{model}/{seed}")
                        print(f"Failed: {ds}/{model}/{seed}", flush=True)
                        continue
                result = json.loads(target.read_text())
                if result["data_sha256"] != config["input_sha256"][ds] or result["seed"] != seed or result["model"] != model:
                    raise ValueError(f"Mismatched run artifact: {target.name}")
                data.setdefault((ds, model), []).append(result)
                print(f"Ready: {ds}/{model}/{seed}", flush=True)
    summaries = list(summary_rows(data))
    if summaries:
        with (args.out / "summary.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=summaries[0].keys())
            writer.writeheader()
            writer.writerows(summaries)
    if failed:
        raise SystemExit(f"{len(failed)} run(s) failed: {', '.join(failed)}. See the per-run logs.")


if __name__ == "__main__":
    main()
