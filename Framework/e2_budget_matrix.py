"""E2 Stage 2 oracle: matched upper limits on TabNet optimizer updates."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from experiment_identity import atomic_text, check_dataset, controlled
from tabnet_model import DEFAULT_PARAMS
from threshold_audit import file_sha256

TASKS = (("tabnet", "none"), ("tabnet", "smote"), ("tabnet", "kmeans_smote"), ("lgbm", "none"))
BATCH = DEFAULT_PARAMS["batch_size"]
ARTIFACTS = ["meta.json", *(f"{kind}_{part}.pkl" for part in ("train", "val", "test") for kind in ("X", "Y"))]


def expected_stage2_label_map(names, normal_index):
    """Attack-only Stage 2 taxonomy, as written by stage2.label_map; normal may sit at any index."""
    ids = [i for i in range(len(names)) if i != normal_index]
    return {"names": [names[i] for i in ids], "original_ids": ids,
            "normal_class": names[normal_index], "all_classes": False}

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


def jsonify(p, value, root=None):
    atomic_text(p,json.dumps(value, indent=2, allow_nan=False) + "\n",root)


SOURCES = ("e2_budget_matrix.py", "experiment_identity.py", "stage2.py", "All_models.py",
           "prep_utils.py", "tabnet_model.py", "threshold_audit.py")
PRIOR_LAUNCHER_SHA256 = "651567ee26b5c8c18588cbdc76c640f0786838a6b63423b3d63dd15f524be12f"


STAGE2_WITHOUT_TUNED_FLAGS_SHA256 = "5fbe3c55526948207d43f9dd70bd1a6e127ef8a2b4756da51dd40dad13f21f80"
# Earlier recipes that train identically to the current one. Each entry is an exact set of file hashes; all other
# recipe files, the data and the configuration must still match. Add an entry only after reviewing the diff.
COMPATIBLE_RECIPES = (
    # Launcher-only recovery change, accepted since then; all other files must be the current ones.
    {"e2_budget_matrix.py": PRIOR_LAUNCHER_SHA256},
    # 24f261a: before the normal_index binding and before the optional tuned-setting flags in stage2.py.
    {"e2_budget_matrix.py": "9b42320c5fdd665896289c211a322bea8e091a045f095f485cbeb54421e339c4",
     "stage2.py": STAGE2_WITHOUT_TUNED_FLAGS_SHA256},
    # c337d06: normal_index binding added, tuned-setting flags not yet present.
    {"e2_budget_matrix.py": "3455f18ac2873ad3f2f00f15957c5a14d63045c17bff2b71631b5bb8db9b4f65",
     "stage2.py": STAGE2_WITHOUT_TUNED_FLAGS_SHA256},
    # 9645165: tuned-setting flags; only the resume rules changed afterwards.
    {"e2_budget_matrix.py": "798c5688d5b2f5b6907742fe7a3e547506b8e4e4c13875cde9aca96d9f475794"},
)


def matching_recipe(recorded, current):
    return recorded == current or any(recorded == {**current, **prior} for prior in COMPATIBLE_RECIPES)


def same_record(stored, record):
    """Compare a stored receipt with a fresh verification; receipts before c337d06 did not record normal_index.

    Those launchers only supported the normal class at index 0, so the key may be absent only in that case.
    """
    binding = stored.get("binding")
    if isinstance(binding, dict) and "normal_index" not in binding and record["binding"].get("normal_index") == 0:
        stored = {**stored, "binding": {**binding, "normal_index": 0}}
    return stored == record


TABNET_TUNABLE = ("n_d", "n_a", "n_steps", "gamma", "lambda_sparse", "learning_rate")


def read_tabnet_config(path):
    """Validation-tuned TabNet overrides from a best.json (tabnet_tuning.py); same keys as stage2."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cfg = data.get("best", {}).get("config")
    if not isinstance(cfg, dict) or set(cfg) - set(TABNET_TUNABLE):
        raise ValueError(f"Invalid tuned TabNet config: {path}")
    return {k: cfg[k] for k in sorted(cfg)}


def read_kmeans_config(path):
    """Validation-tuned k-Means SMOTE settings from kmeans_smote_tuning.py best.json."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cfg = data.get("best", {}).get("config")
    if not isinstance(cfg, dict) or set(cfg) != {"kmeans_clusters", "k_neighbors"}:
        raise ValueError(f"Invalid tuned k-Means SMOTE config: {path}")
    return {k: int(cfg[k]) for k in ("k_neighbors", "kmeans_clusters")}


def bound_inputs(code, out, ds, folder, model, sample, seed, plan, expected_rows, threads):
    if (ds not in ("nsl-kdd","cicids-2017") or (model,sample) not in TASKS or type(seed) is not int
            or not 0 <= seed < 2**32 or type(threads) is not int or threads < 1):
        raise ValueError("Unsupported dataset, model, sampler, seed or thread setting")
    meta = check_dataset(ds, folder)
    manifest = json.loads(controlled(out,out/"manifest.json").read_text(encoding="utf-8"))
    suite = manifest["datasets"][ds]
    hashes = {f:file_sha256(folder/f) for f in ARTIFACTS}
    code_hashes = {f:file_sha256(code/f) for f in SOURCES}
    recorded_code = manifest.get("code_sha256",code_hashes)
    if (suite["data_sha256"] != hashes or suite["tabnet_budget"] != plan
            or suite["attack_rows" if sample=="none" else "balanced_rows"] != expected_rows
            or seed not in manifest.get("seeds", suite.get("seeds", []))
            or manifest.get("cpu_threads_per_worker",threads) != threads
            or not matching_recipe(recorded_code,code_hashes)):
        raise ValueError("E2 inputs or requested job do not match the trusted experiment manifest")
    bound = {"manifest_sha256":file_sha256(out/"manifest.json"), "data_sha256":hashes, "code_sha256":recorded_code,
            "dataset":ds,"canonical_dataset":meta["dataset"],"classes":meta["class_names"],
            "normal_index":meta["class_names"].index(meta["normal_class"]),
            "model":model,"sampler":sample,"seed":seed,"threads":threads,"device":"cpu","all_classes":False,
            "expected_rows":expected_rows,"original_rows":suite["attack_rows"],
            "budget":plan["none" if sample=="none" else "balanced"] if model=="tabnet" else None}
    if suite.get("tabnet_config") is not None and model == "tabnet":
        # Only tuned runs carry these keys, so untuned bindings keep their original shape.
        bound["tabnet_config"] = suite["tabnet_config"]
    if suite.get("kmeans_config") is not None and sample == "kmeans_smote":
        bound["kmeans_config"] = suite["kmeans_config"]
    return bound


def verified_record(raw, bound, root):
    model, sample, seed = (bound[k] for k in ("model","sampler","seed"))
    files = ("metrics.json","resampling_log.json","label_map.json","test_proba.npy",
             *(("model.zip","model.json") if model=="tabnet" else ("model.joblib",)))
    for f in files:
        controlled(root,raw/f)
    if any(not (raw/f).is_file() or (raw/f).stat().st_size == 0 for f in files):
        raise ValueError("Missing or empty E2 checkpoint or required run artifact")
    hashes = {f:file_sha256(raw/f) for f in files}
    metrics = json.loads((raw/"metrics.json").read_text())
    sampler = json.loads((raw/"resampling_log.json").read_text())
    lm = json.loads((raw/"label_map.json").read_text())
    metrics.pop("model_path",None)
    names = bound["classes"]
    expected_map = expected_stage2_label_map(names, bound["normal_index"])
    if (lm != expected_map or metrics.get("dataset") != bound["canonical_dataset"]
            or metrics.get("seed") != seed or metrics.get("estimator") != model
            or metrics.get("model") != f"{model}_{sample}" or metrics.get("resample") != sample
            or metrics.get("all_classes") is not False or sampler.get("method") != sample
            or sampler.get("seed") != seed):
        raise ValueError("E2 returned dataset/model/seed/taxonomy mismatch")
    original, synthetic = (metrics[k] for k in ("n_train_original","n_train_synthetic"))
    if any(type(v) is not int or v < 0 for v in (original,synthetic)):
        raise ValueError("Invalid E2 train counts")
    observed = original + synthetic
    entries = sampler.get("classes",[])
    if (original != bound["original_rows"] or observed != bound["expected_rows"]
            or [e["class"] for e in entries] != list(range(len(names)-1))
            or [e["class_name"] for e in entries] != expected_map["names"]
            or any(type(e[k]) is not int or e[k] < 0 for e in entries for k in ("n_before","n_after"))
            or sum(e["n_before"] for e in entries) != original or sum(e["n_after"] for e in entries) != observed):
        raise ValueError("E2 sampler/metric counts do not match bound experiment")
    proba = np.load(raw/"test_proba.npy",allow_pickle=False,mmap_mode="r")
    if (proba.shape != (metrics["n_test"],len(names)-1) or not len(proba)
            or not np.isfinite(proba).all() or not ((0 <= proba) & (proba <= 1)).all()
            or not np.allclose(proba.sum(axis=1),1.,atol=1e-5,rtol=1e-5)):
        raise ValueError("Invalid dimensions or probabilities in E2 archive")
    budget = bound["budget"]
    record = {"marker_version":2,"binding":bound,"files_sha256":hashes,"dataset":bound["dataset"],
              "model":model,"resampling_method":sample,"seed":seed,"budget":budget,"metrics":metrics,
              "resampling":sampler}
    if budget:
        config = json.loads((raw/"model.json").read_text())
        epochs = metrics["training_info"]["epochs_run"]
        tuned = bound.get("tabnet_config") or {}
        if (config.get("seed") != seed or config.get("n_classes") != len(names)-1
                or type(epochs) is not int or not 1 <= epochs <= budget["epochs"]
                or config["params"]["max_epochs"] != budget["epochs"]
                or config["params"]["patience"] != budget["patience_epochs"]
                or config["params"]["batch_size"] != BATCH
                or any(config["params"].get(k) != v for k, v in tuned.items())):
            raise ValueError("Wrong TabNet checkpoint configuration or epochs")
        actual = epochs * (observed // BATCH)
        if actual > budget["max_updates"]:
            raise ValueError("TabNet exceeded the planned update cap")
        record["estimated_updates_executed"] = actual
    return record


@contextmanager
def launcher_lock(out):
    """Hold one lock for the matrix and any surviving training subprocesses."""
    fd = os.open(controlled(out,out), os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("E2 output already has an active launcher or training worker") from exc
        yield fd
    finally:
        os.close(fd)


def archive_incomplete(out,job):
    archive=controlled(out,job.parent/".incomplete")
    archive.mkdir(exist_ok=True)
    attempt=Path(tempfile.mkdtemp(prefix=f"{job.name}-",dir=archive))
    saved=attempt/"files"
    saved.mkdir()
    for child in list(job.iterdir()):
        if child.name == ".checkpoints":
            continue
        if child.is_symlink():
            raise ValueError(f"Refusing linked incomplete E2 artifact: {child}")
        child.rename(saved/child.name)
    print(f"Preserved incomplete outputs at {saved}; validated TabNet epoch checkpoints remain available.",flush=True)


def launch_run(code, out, ds, folder, model, sample, seed, plan, expected_rows, threads,
               *, retry_incomplete=False, lock_fd=None):
    bound = bound_inputs(code,out,ds,folder,model,sample,seed,plan,expected_rows,threads)
    run_name = f"{model}_{sample}"
    job = out / ds / run_name / f"seed{seed}"
    marker = controlled(out,job / "complete.json")
    raw = job / "runs" / run_name / f"seed{seed}"
    if marker.exists():
        stored = json.loads(marker.read_text())
        if stored.get("marker_version") != 2:
            raise ValueError("Unverifiable legacy E2 marker: preserve as historical, select a new output")
        if not same_record(stored, verified_record(raw,bound,out)):
            raise ValueError("Resume refused: E2 marker, inputs, settings or run artifacts differ")
        return stored
    if retry_incomplete and job.exists():
        if lock_fd is None:
            raise ValueError("Retrying an incomplete E2 job requires the exclusive launcher lock")
        archive_incomplete(out,job)
    else:
        job.mkdir(parents=True, exist_ok=False)
    argv = [sys.executable, str(code / "stage2.py"), "--data-dir", str(folder.resolve()), "--output-dir",
            str(job.resolve()), "--model", model, "--resample", sample, "--seeds", str(seed), "--quiet", "--device", "cpu"]
    budget = bound["budget"]
    if budget:
        argv += ["--max-epochs", str(budget["epochs"]), "--patience", str(budget["patience_epochs"])]
        if model == "tabnet":
            argv += ["--checkpoint-dir", str((job/".checkpoints").resolve())]
            if bound.get("tabnet_config"):
                cfg_path = job / "tabnet_config.json"
                atomic_text(cfg_path, json.dumps(bound["tabnet_config"], indent=2, sort_keys=True) + "\n", out)
                argv += ["--tabnet-config", str(cfg_path.resolve())]
        if bound.get("kmeans_config"):
            argv += ["--kmeans-clusters", str(bound["kmeans_config"]["kmeans_clusters"]),
                     "--k-neighbors", str(bound["kmeans_config"]["k_neighbors"])]
    executed = {f: file_sha256(code/f) for f in SOURCES}
    if executed != bound.get("code_sha256", executed):
        # The receipt keeps the matrix recipe; state separately which files trained this job.
        jsonify(job / "executed_code.json", {"matrix_recipe_sha256": bound["code_sha256"],
                                             "executed_sha256": executed}, out)
    env = dict(os.environ, OMP_NUM_THREADS=str(threads), OPENBLAS_NUM_THREADS=str(threads),
               MKL_NUM_THREADS=str(threads), LOKY_MAX_CPU_COUNT=str(threads))
    with (job / "run.log").open("x") as log:
        inherited = (lock_fd,) if lock_fd is not None else ()
        subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT, env=env, check=True, pass_fds=inherited)
    if bound_inputs(code,out,ds,folder,model,sample,seed,plan,expected_rows,threads) != bound:
        raise ValueError("Experiment inputs changed during execution; no completion marker")
    record = verified_record(raw,bound,out)
    jsonify(marker, record,out)
    return record


def matrix_plan(args,out):
    src = Path(__file__).resolve().parent
    datasets = {"nsl-kdd":args.nsl_kdd,"cicids-2017":args.cicids_2017}
    manifest = {"step_cap":args.step_cap,"seeds":args.seeds,"batch_size":BATCH,
                "cpu_threads_per_worker":args.threads_per_worker,"datasets":{},
                "code_sha256": {f: file_sha256(src/f) for f in
                                SOURCES}}
    queue = []
    for ds, folder in datasets.items():
        meta=check_dataset(ds,folder)
        names=meta["class_names"]; normal=names.index(meta["normal_class"])
        # Stage 2 consumes these trusted split artifacts from the same experiment.
        import pickle
        with (folder/"Y_train.pkl").open("rb") as f:
            y=np.asarray(pickle.load(f))
        if y.ndim != 1 or not np.issubdtype(y.dtype,np.integer) or set(np.unique(y)) != set(range(len(names))):
            raise ValueError(f"Training labels disagree with metadata for {ds}")
        counts=np.array([(y == i).sum() for i in range(len(names)) if i != normal])
        before, after=int(counts.sum()), int(len(counts)*counts.max())
        plan=epoch_plan(before,after,args.step_cap)
        manifest["datasets"][ds]={"canonical_dataset":meta["dataset"],"attack_rows":before,"balanced_rows":after,"tabnet_budget":plan,
                                   "data_sha256":{f:file_sha256(folder/f) for f in ARTIFACTS}}
        tuned = getattr(args, "tabnet_configs", {}).get(ds)
        if tuned is not None:
            manifest["datasets"][ds]["tabnet_config"] = tuned
        kmeans = getattr(args, "kmeans_configs", {}).get(ds)
        if kmeans is not None:
            manifest["datasets"][ds]["kmeans_config"] = kmeans
        for seed in args.seeds:
            for model, sample in TASKS:
                queue.append((src, out, ds, folder, model, sample, seed, plan,
                              before if sample=="none" else after, args.threads_per_worker))
    manifest["planned_runs"]=len(queue)
    return manifest,queue


def run_matrix(args,out,manifest,queue,lock_fd):
    target=controlled(out,out/"manifest.json")
    if target.exists():
        recorded=json.loads(target.read_text(encoding="utf-8"))
        code=recorded.get("code_sha256")
        if not matching_recipe(code,manifest["code_sha256"]) or recorded!={**manifest,"code_sha256":code}:
            raise ValueError("Resume refused: data, code or experiment settings differ")
    else:
        if any(out.iterdir()):
            raise ValueError("Refusing a nonempty output without its experiment manifest.")
        jsonify(target,manifest,out)
    print(json.dumps({d:x["tabnet_budget"] for d,x in manifest["datasets"].items()}),flush=True)
    result, failures=[],[]
    with ThreadPoolExecutor(max_workers=args.workers) as jobs:
        pending={jobs.submit(launch_run,*q,retry_incomplete=args.retry_incomplete,lock_fd=lock_fd):q for q in queue}
        for j in as_completed(pending):
            q=pending[j]
            try:
                record=j.result()
                if record.get("dataset")!=q[2] or record.get("metrics",{}).get("dataset")!=manifest["datasets"][q[2]]["canonical_dataset"]:
                    raise ValueError("Mismatched returned E2 dataset")
                result.append(record)
                print(f"Ready {q[2]}/{q[4]}/{q[5]}/{q[6]}",flush=True)
            except (OSError, ValueError, AssertionError, subprocess.SubprocessError) as e:
                failures.append({"dataset":q[2],"model":q[4],"resample":q[5],"seed":q[6],"error":type(e).__name__})
                print(f"Failed {q[2]}/{q[4]}/{q[5]}/{q[6]}: {type(e).__name__}",flush=True)
    sorted_result=sorted(result,key=lambda x:(x["dataset"],x["model"],x["resampling_method"],x["seed"]))
    if failures or len(result)!=len(queue):
        raise SystemExit(f"E2 matrix incomplete: {len(failures)} failed. No summary written or replaced.")
    jsonify(out/"summary.json",{"runs":sorted_result,"failures":failures,"planned_runs":len(queue)},out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--nsl-kdd", type=Path, required=True)
    p.add_argument("--cicids-2017", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    p.add_argument("--step-cap", type=int, default=1600)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--threads-per-worker", type=int, default=2)
    p.add_argument("--retry-incomplete", action="store_true",
                   help="Preserve unfinished job directories and restart only those jobs in a validated matrix")
    p.add_argument("--nsl-tabnet-config", type=Path, default=None,
                   help="best.json from tabnet_tuning.py for NSL-KDD TabNet runs (default: DEFAULT_PARAMS)")
    p.add_argument("--cicids-tabnet-config", type=Path, default=None,
                   help="best.json from tabnet_tuning.py for CICIDS-2017 TabNet runs (default: DEFAULT_PARAMS)")
    p.add_argument("--nsl-kmeans-config", type=Path, default=None,
                   help="best.json from kmeans_smote_tuning.py for NSL-KDD k-Means SMOTE runs (default: 100/2)")
    p.add_argument("--cicids-kmeans-config", type=Path, default=None,
                   help="best.json from kmeans_smote_tuning.py for CICIDS-2017 k-Means SMOTE runs (default: 100/2)")
    args = p.parse_args()
    args.tabnet_configs, args.kmeans_configs = {}, {}
    if args.nsl_tabnet_config:
        args.tabnet_configs["nsl-kdd"] = read_tabnet_config(args.nsl_tabnet_config)
    if args.cicids_tabnet_config:
        args.tabnet_configs["cicids-2017"] = read_tabnet_config(args.cicids_tabnet_config)
    if args.nsl_kmeans_config:
        args.kmeans_configs["nsl-kdd"] = read_kmeans_config(args.nsl_kmeans_config)
    if args.cicids_kmeans_config:
        args.kmeans_configs["cicids-2017"] = read_kmeans_config(args.cicids_kmeans_config)
    if args.workers < 1 or args.threads_per_worker < 1 or len(set(args.seeds)) != len(args.seeds):
        p.error("Workers/threads must be positive and seeds must be unique")
    out = args.out.absolute()
    try:
        manifest,queue=matrix_plan(args,out)
        controlled(out,out).mkdir(parents=True,exist_ok=True)
        with launcher_lock(out) as lock_fd:
            run_matrix(args,out,manifest,queue,lock_fd)
    except (OSError, ValueError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
