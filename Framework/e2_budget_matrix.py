"""E2 Stage 2 oracle: matched upper limits on TabNet optimizer updates."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from All_models import load_dataset_meta
from tabnet_model import DEFAULT_PARAMS
from threshold_audit import file_sha256

TASKS = (("tabnet", "none"), ("tabnet", "smote"), ("tabnet", "kmeans_smote"), ("lgbm", "none"))
BATCH = DEFAULT_PARAMS["batch_size"]
ARTIFACTS = ["meta.json", *(f"{kind}_{part}.pkl" for part in ("train", "val", "test") for kind in ("X", "Y"))]


def epoch_plan(plain_rows, balanced_rows, limit, tolerance=0.02, patience_updates=600):
    """Maximize the smaller matched budget, under a relative mismatch cap."""
    steps = {"none": plain_rows // BATCH, "balanced": balanced_rows // BATCH}
    plain, balanced = steps.values()
    if not plain or not balanced or not 0 < tolerance < 1:
        raise ValueError("Invalid update tolerance or not enough rows for a full batch")
    options = []
    for n in range(1, limit // plain + 1):
        target = n * plain
        for b in {target // balanced, (target + balanced - 1) // balanced}:
            a_steps, b_steps = target, b * balanced
            upper = max(a_steps, b_steps)
            if b >= 1 and upper <= limit and abs(a_steps - b_steps) <= upper * tolerance:
                options.append((min(a_steps, b_steps), -abs(a_steps - b_steps), n, b))
    if not options:
        raise ValueError("No comparable positive epoch pair within update cap and tolerance")
    _, _, n, b = max(options)
    return {
        key: {"epochs": e, "batches_per_epoch": steps[key], "max_updates": e * steps[key],
              "patience_epochs": max(1, math.ceil(patience_updates / steps[key]))}
        for key, e in (("none", n), ("balanced", b))
    }


def jsonify(p, value):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(p)


def launch_run(code, out, ds, folder, model, sample, seed, plan, expected_rows, threads):
    run_name = f"{model}_{sample}"
    job = out / ds / run_name / f"seed{seed}"
    job.mkdir(parents=True, exist_ok=True)
    marker = job / "complete.json"
    if marker.exists():
        return json.loads(marker.read_text())
    argv = [sys.executable, str(code / "stage2.py"), "--data-dir", str(folder.resolve()), "--output-dir",
            str(job.resolve()), "--model", model, "--resample", sample, "--seeds", str(seed), "--quiet", "--device", "cpu"]
    budget = None
    if model == "tabnet":
        budget = plan["none" if sample=="none" else "balanced"]
        argv += ["--max-epochs", str(budget["epochs"]), "--patience", str(budget["patience_epochs"])]
    env = dict(os.environ, OMP_NUM_THREADS=str(threads), OPENBLAS_NUM_THREADS=str(threads),
               MKL_NUM_THREADS=str(threads), LOKY_MAX_CPU_COUNT=str(threads))
    with (job / "run.log").open("w") as log:
        subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT, env=env, check=True)
    raw = job / "runs" / run_name / f"seed{seed}"
    metrics = json.loads((raw / "metrics.json").read_text())
    resampling = json.loads((raw / "resampling_log.json").read_text())
    metrics.pop("model_path", None)
    assert metrics["seed"] == seed and metrics["resample"] == sample
    record = {"dataset": ds, "model": model, "resampling_method": sample, "seed": seed,
              "budget": budget, "metrics": metrics, "resampling": resampling}
    observed = metrics["n_train_original"] + metrics["n_train_synthetic"]
    if observed != expected_rows:
        raise ValueError(f"Unexpected train size: {observed} != {expected_rows}")
    if budget:
        actual = metrics["training_info"]["epochs_run"] * (observed // BATCH)
        if actual > budget["max_updates"]:
            raise ValueError("TabNet exceeded the planned update cap")
        record["estimated_updates_executed"] = actual
    jsonify(marker, record)
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--nsl-kdd", type=Path, required=True)
    p.add_argument("--cicids-2017", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    p.add_argument("--step-cap", type=int, default=1600)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--threads-per-worker", type=int, default=2)
    args = p.parse_args()
    if args.workers < 1 or args.threads_per_worker < 1 or len(set(args.seeds)) != len(args.seeds):
        p.error("Workers/threads must be positive and seeds must be unique")
    src = Path(__file__).resolve().parent
    out = args.out.resolve()
    datasets = {"nsl-kdd":args.nsl_kdd,"cicids-2017":args.cicids_2017}
    manifest = {"step_cap":args.step_cap,"seeds":args.seeds,"batch_size":BATCH,
                "cpu_threads_per_worker":args.threads_per_worker,"datasets":{},
                "code_sha256": {f: file_sha256(src/f) for f in
                                ("e2_budget_matrix.py","stage2.py","All_models.py","prep_utils.py","tabnet_model.py")}}
    queue = []
    for ds, folder in datasets.items():
        meta=json.loads((folder/"meta.json").read_text())
        if meta.get("oversample") != "none":
            p.error("E2 requires untouched train rows before the experiment sampler")
        names, normal = load_dataset_meta(folder)
        # Stage 2 consumes these trusted split artifacts from the same experiment.
        import pickle
        with (folder/"Y_train.pkl").open("rb") as f:
            y=np.asarray(pickle.load(f))
        if y.ndim != 1 or not np.issubdtype(y.dtype,np.integer) or set(np.unique(y)) != set(range(len(names))):
            p.error(f"Training labels disagree with metadata for {ds}")
        counts=np.array([(y == i).sum() for i in range(len(names)) if i != normal])
        before, after=int(counts.sum()), int(len(counts)*counts.max())
        plan=epoch_plan(before,after,args.step_cap)
        manifest["datasets"][ds]={"attack_rows":before,"balanced_rows":after,"tabnet_budget":plan,
                                   "data_sha256":{f:file_sha256(folder/f) for f in ARTIFACTS}}
        for seed in args.seeds:
            for model, sample in TASKS:
                queue.append((src, out, ds, folder, model, sample, seed, plan,
                              before if sample=="none" else after, args.threads_per_worker))
    manifest["planned_runs"]=len(queue)
    out.mkdir(parents=True,exist_ok=True)
    target=out/"manifest.json"
    if target.exists() and json.loads(target.read_text())!=manifest:
        p.error("Resume refused: data, code or experiment settings differ")
    jsonify(target,manifest)
    print(json.dumps({d:x["tabnet_budget"] for d,x in manifest["datasets"].items()}),flush=True)
    result, failures=[],[]
    with ThreadPoolExecutor(max_workers=args.workers) as jobs:
        pending={jobs.submit(launch_run,*q):q for q in queue}
        for j in as_completed(pending):
            q=pending[j]
            try:
                result.append(j.result())
                print(f"Ready {q[2]}/{q[4]}/{q[5]}/{q[6]}",flush=True)
            except (OSError, ValueError, AssertionError, subprocess.SubprocessError) as e:
                failures.append({"dataset":q[2],"model":q[4],"resample":q[5],"seed":q[6],"error":type(e).__name__})
                print(f"Failed {q[2]}/{q[4]}/{q[5]}/{q[6]}: {type(e).__name__}",flush=True)
    sorted_result=sorted(result,key=lambda x:(x["dataset"],x["model"],x["resampling_method"],x["seed"]))
    jsonify(out/"summary.json",{"runs":sorted_result,"failures":failures,"planned_runs":len(queue)})
    if failures or len(result)!=len(queue):
        raise SystemExit("E2 matrix incomplete; inspect local per-run logs")


if __name__ == "__main__":
    main()
