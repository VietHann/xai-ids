"""Train and use offline two-stage research bundles; NSL-KDD entrypoint by default."""
import argparse
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
from importlib.metadata import version

from core_job import create_job, update_job, utc_now

CODE = Path(__file__).resolve().parent
REPO = CODE.parent
DATASET = "nsl-kdd"
CIC_DATASET = "cicids-2017"
STEP_CAP = 1600
MAX_FPR = 0.01
SPLIT_SEED = 42
VAL_SIZE = 0.1
RECIPE = "nsl-kdd-e2-e3-cpu-v1"
RECIPES = {DATASET: RECIPE, CIC_DATASET: "cicids-2017-e2-e3-cpu-v1"}
CORE_CODE_FILES = (
    "Framework/nsl_core.py", "Framework/core_resume.py", "Framework/NSL_preprossing.py",
    "CICIDS-2017/cicids_preprocessing.py", "Framework/nsl_csv_transform.py",
    "Framework/cic_csv_transform.py", "Framework/prep_utils.py", "Framework/two_stage.py",
    "Framework/All_models.py", "Framework/threshold_audit.py", "Framework/e2_budget_matrix.py",
    "Framework/experiment_identity.py", "Framework/core_job.py", "Framework/stage2.py", "Framework/tabnet_model.py",
    "Framework/e3_matched_fpr.py", "Framework/e2_artifacts.py", "Framework/core_review_policy.py",
)


def run(script, *args):
    subprocess.run([sys.executable, str(CODE / script), *map(str, args)], check=True)


def paths(root, seed, dataset=DATASET):
    experiment = root / "experiment"
    base = experiment / dataset
    stage1 = base / "stage1" / f"seed{seed}"
    job = base / "tabnet_kmeans_smote" / f"seed{seed}"
    return {
        "experiment": experiment, "prepared": root / "prepared", "stage1": stage1,
        "stage2_job": job, "stage2": job / "runs" / "tabnet_kmeans_smote" / f"seed{seed}",
        "transform": root / ("nsl-transform.json" if dataset == DATASET else "cic-transform.json"),
        "evaluation": root / "evaluation.json",
    }


def bundle_files(root, seed, dataset=DATASET, *, with_review=False):
    from e2_budget_matrix import ARTIFACTS

    p = paths(root, seed, dataset)
    return [
        *(p["prepared"] / file for file in ARTIFACTS),
        *(p["stage1"] / file for file in ("model.joblib", "threshold.json", "score_manifest.json",
                                         "p_attack_val.npy", "p_attack_test.npy")),
        *(p["stage2"] / file for file in ("model.zip", "model.json", "label_map.json")),
        p["stage2_job"] / "complete.json", p["experiment"] / "manifest.json",
        p["transform"], p["evaluation"], *([root / "review_policy.json"] if with_review else []),
    ]


def check_sources(train_file, test_file):
    from threshold_audit import file_sha256

    if not train_file.is_file() or not test_file.is_file() or train_file.samefile(test_file):
        raise ValueError("Use separate NSL-KDD training and official test files")
    sources = {"train": file_sha256(train_file), "test": file_sha256(test_file)}
    if sources["train"] == sources["test"]:
        raise ValueError("Training and test file contents must differ")
    return sources


def cic_sources(raw_dir):
    from threshold_audit import file_sha256

    files = sorted(raw_dir.glob("*.pcap_ISCX.csv"))
    if len(files) != 8 or any(not p.is_file() for p in files):
        raise ValueError("Expected exactly eight CICIDS-2017 flow CSVs")
    result = {file.name: file_sha256(file) for file in files}
    if len(set(result.values())) != 8:
        raise ValueError("CICIDS-2017 source CSVs must have distinct contents")
    return result


def training_identity(dataset, sources, args):
    """Bind resumable stages to exact data, protocol, code, and runtime versions."""
    from core_resume import STATE_VERSION
    from threshold_audit import file_sha256

    packages = ("numpy", "pandas", "scikit-learn", "scipy", "imbalanced-learn", "joblib",
                "lightgbm", "torch", "pytorch-tabnet", "shap", "lime")
    return {
        "schema_version": STATE_VERSION,
        "dataset": dataset,
        "source_sha256": sources,
        "config": {
            "seed": args.seed, "split_seed": SPLIT_SEED, "val_size": VAL_SIZE,
            "max_fpr": MAX_FPR, "step_cap": STEP_CAP, "threads": args.threads,
            "review_fraction": getattr(args, "review_fraction", None),
            "stage1": "lightgbm-binary-v1", "stage2": "tabnet-kmeans-smote-v1",
        },
        "code_sha256": {name: file_sha256(REPO / name) for name in CORE_CODE_FILES},
        "runtime": {
            "python": sys.version.split()[0], "implementation": platform.python_implementation(),
            "platform": platform.platform(), "machine": platform.machine(),
            "processor": platform.processor(),
            "packages": {name: version(name) for name in packages},
        },
    }


def prepare(args, p, dataset):
    if dataset == DATASET:
        run("NSL_preprossing.py", "--train-file", args.train_file, "--test-file", args.test_file,
            "--output-dir", p["prepared"], "--oversample", "none", "--seed", SPLIT_SEED, "--val-size", VAL_SIZE)
        run("nsl_csv_transform.py", "--train-file", args.train_file, "--prepared-dir", p["prepared"],
            "--out", p["transform"])
    else:
        run("../CICIDS-2017/cicids_preprocessing.py", "--raw-dir", args.raw_dir,
            "--output-dir", p["prepared"], "--features", "top", "--oversample", "none",
            "--scaler", "maxabs", "--seed", SPLIT_SEED, "--val-size", VAL_SIZE, "--test-size", 0.3)
        run("cic_csv_transform.py", "--raw-dir", args.raw_dir, "--prepared-dir", p["prepared"],
            "--out", p["transform"])


def create_output(root):
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("Output directory must be empty; existing training runs are never overwritten")
    # Exclusive marker avoids two runs writing the same previously empty directory.
    with (root / "TRAINING_STARTED").open("x") as marker:
        marker.write("Incomplete unless bundle.json exists. Do not resume in this directory.\n")


def train(args, dataset=DATASET):
    from core_resume import output_lock

    with output_lock(args.out):
        _train_locked(args, dataset)


def _train_locked(args, dataset=DATASET):
    import numpy as np
    from All_models import load_dataset_meta
    from e2_budget_matrix import ARTIFACTS, epoch_plan, jsonify, launch_run, launcher_lock
    from threshold_audit import file_sha256
    from core_resume import (
        has_resumable_tabnet_checkpoint, run_stage,
        save as save_resume_state, start as start_resume,
    )

    root = args.out.resolve()
    p = paths(root, args.seed, dataset)
    inputs = (lambda: check_sources(args.train_file, args.test_file)) if dataset == DATASET else (
        lambda: cic_sources(args.raw_dir)
    )
    sources = inputs()
    identity = training_identity(dataset, sources, args)
    state = start_resume(root, identity, resume=args.resume)

    run_stage(root, state, "prepare", ["prepared", p["transform"].relative_to(root).as_posix()],
              lambda: prepare(args, p, dataset))
    p["experiment"].mkdir(parents=True, exist_ok=True)

    def validate_stage1():
        try:
            from threshold_audit import verify_score_manifest
            verify_score_manifest(p["prepared"], p["stage1"])
            threshold = json.loads((p["stage1"] / "threshold.json").read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError):
            return False
        return threshold.get("max_fpr") == MAX_FPR and threshold.get("threshold") is not None

    run_stage(root, state, "stage1", [p["stage1"].relative_to(root).as_posix()],
              lambda: run("two_stage.py", "stage1", "--data-dir", p["prepared"], "--out", p["stage1"],
                          "--seed", args.seed, "--max-fpr", MAX_FPR), validator=validate_stage1)

    names, normal = load_dataset_meta(p["prepared"])
    # Trusted pickle generated by preprocessing in this same fresh output directory.
    import pickle
    with (p["prepared"] / "Y_train.pkl").open("rb") as f:
        y = np.asarray(pickle.load(f))
    if y.ndim != 1 or set(np.unique(y)) != set(range(len(names))):
        raise ValueError("Training split is missing expected classes")
    counts = [int((y == i).sum()) for i in range(len(names)) if i != normal]
    before, after = sum(counts), len(counts) * max(counts)
    plan = epoch_plan(before, after, STEP_CAP)
    manifest = {"dataset": dataset, "scope": "one two-stage configuration; not an E2/E3 matrix",
                "datasets": {dataset: {"seeds": [args.seed], "attack_rows": before, "balanced_rows": after,
                                        "tabnet_budget": plan,
                                        "data_sha256": {f: file_sha256(p["prepared"] / f) for f in ARTIFACTS}}}}
    manifest_file = p["experiment"] / "manifest.json"
    run_stage(root, state, "stage2_manifest", [manifest_file.relative_to(root).as_posix()],
              lambda: jsonify(manifest_file, manifest))
    print("Training attack-only TabNet; see per-run log inside the output directory.", flush=True)

    def validate_stage2():
        from e2_budget_matrix import bound_inputs, verified_record

        job = p["stage2_job"]
        marker = job / "complete.json"
        if not marker.is_file():
            return False
        bound = bound_inputs(CODE, p["experiment"], dataset, p["prepared"], "tabnet", "kmeans_smote",
                             args.seed, plan, after, args.threads)
        stored = json.loads(marker.read_text(encoding="utf-8"))
        return stored.get("binding") == bound and verified_record(
            job / "runs" / "tabnet_kmeans_smote" / f"seed{args.seed}", bound, root
        ) == stored

    result_box = {}
    def run_stage2():
        result_box["result"] = launch_run(CODE, p["experiment"], dataset, p["prepared"],
                                           "tabnet", "kmeans_smote", args.seed, plan, after, args.threads,
                                           retry_incomplete=args.resume, lock_fd=stage2_lock_fd)
        return result_box["result"]

    stage2_job_relative = p["stage2_job"].relative_to(root).as_posix()
    with launcher_lock(p["experiment"]) as stage2_lock_fd:
        _, reused_s2 = run_stage(
            root, state, "stage2", [stage2_job_relative], run_stage2,
            validator=validate_stage2,
            preserve_incomplete=lambda: args.resume and has_resumable_tabnet_checkpoint(
                root, p["stage2_job"]),
        )
    if reused_s2:
        result_box["result"] = json.loads((p["stage2_job"] / "complete.json").read_text(encoding="utf-8"))
    result = result_box["result"]

    def run_e3():
        run("e3_matched_fpr.py", "--data-dir", p["prepared"], "--e2-root", p["experiment"],
            "--run-root", p["experiment"], "--dataset", dataset, "--kind", "two-tabnet", "--seed", args.seed,
            "--out", p["evaluation"])

    def validate_e3():
        try:
            report = json.loads(p["evaluation"].read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        return (report.get("dataset") == dataset and report.get("seed") == args.seed
                and "two_tabnet" in report.get("results", {}))

    run_stage(root, state, "e3", [p["evaluation"].relative_to(root).as_posix()], run_e3,
              validator=validate_e3)
    if inputs() != sources or training_identity(dataset, sources, args) != identity:
        raise ValueError("Source files, code, or runtime changed during training; no final bundle was written")
    review = getattr(args, "review_fraction", None)
    if review is not None:
        def run_review_policy():
            from core_review_policy import fit
            jsonify(root / "review_policy.json", fit(p, dataset, args.seed, review))

        def validate_review_policy():
            try:
                from core_review_policy import bindings, read, validate
                doc = read(root / "review_policy.json")
                bound = bindings(p["prepared"], p["stage1"], p["stage2"], p["transform"])
                gate = float(json.loads((p["stage1"] / "threshold.json").read_text(encoding="utf-8"))["threshold"])
                validate(doc, dataset, args.seed, gate, bound)
            except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
                return False
            return doc["target_fraction"] == review

        run_stage(root, state, "review_policy", ["review_policy.json"], run_review_policy,
                  validator=validate_review_policy)
    elif (root / "review_policy.json").exists():
        raise ValueError("Unexpected review_policy.json for a run without review calibration")
    bundle = {
        "schema_version": 2 if review is not None else 1, "recipe": RECIPES[dataset], "seed": args.seed, "split_seed": SPLIT_SEED,
        "val_size": VAL_SIZE, "validation_max_fpr": MAX_FPR, "step_cap": STEP_CAP, "source_sha256": sources,
        "tabnet_budget": result["budget"], "estimated_tabnet_updates": result["estimated_updates_executed"],
        "python": sys.version.split()[0],
        "versions": {d: version(d) for d in ("numpy", "pandas", "scikit-learn", "scipy", "imbalanced-learn",
                                             "joblib", "lightgbm", "torch", "pytorch-tabnet", "shap", "lime")},
        "files": {file.relative_to(root).as_posix(): file_sha256(file) for file in bundle_files(root, args.seed, dataset, with_review=review is not None)},
    }
    jsonify(root / "bundle.json", bundle)
    state["completed"] = True
    state["bundle_sha256"] = file_sha256(root / "bundle.json")
    save_resume_state(root, state)
    (root / "TRAINING_STARTED").unlink()
    print("Complete: bundle.json and evaluation.json", flush=True)


def _verified_bundle(root, dataset=DATASET):
    from threshold_audit import file_sha256

    data = json.loads((root / "bundle.json").read_text(encoding="utf-8"))
    seed = data.get("seed")
    schema = data.get("schema_version")
    if type(schema) is not int or schema not in (1, 2) or data.get("recipe") != RECIPES[dataset] or type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Invalid two-stage bundle metadata for the requested dataset")
    if schema == 1 and (root / "review_policy.json").exists():
        raise ValueError("Unexpected review policy in legacy bundle")
    names = {file.relative_to(root).as_posix(): file for file in bundle_files(root, seed, dataset, with_review=schema == 2)}
    if not isinstance(data.get("files"), dict) or set(data["files"]) != set(names):
        raise ValueError("Incomplete or unexpected two-stage bundle inventory")
    # Compare hashes before any model deserialization. This isn't authentication of external files.
    for key, file in names.items():
        if not file.resolve().is_relative_to(root) or data["files"][key] != file_sha256(file):
            raise ValueError(f"Two-stage bundle hash mismatch: {key}")
    return seed, schema


def verify_bundle(root, dataset=DATASET):
    return _verified_bundle(root, dataset)[0]


def detect(args, dataset=DATASET):
    root = args.bundle.resolve()
    detections = getattr(args, "detections_json", None)
    async_xai = bool(getattr(args, "async_xai", False))
    job_status = getattr(args, "job_status_json", None)
    outputs = [args.out_json, args.out_html, detections, job_status]
    if any(out.resolve().is_relative_to(root) for out in outputs if out):
        raise ValueError("Report outputs must be outside the model bundle")
    if async_xai:
        if not detections or not job_status:
            raise ValueError("--async-xai requires --detections-json and --job-status-json")
        if not os.environ.get("XAI_ASYNC_CONTAINER"):
            raise ValueError("Run --async-xai through scripts/local.sh run so its Docker worker outlives the CLI")
        if any(path.exists() for path in outputs if path is not None):
            raise ValueError("Async XAI outputs must use new paths; keep existing job receipts unchanged")
    elif job_status is not None:
        raise ValueError("--job-status-json is only valid with --async-xai")
    seed, schema = _verified_bundle(root, dataset)
    p = paths(root, seed, dataset)
    extra = ["--id-column", "alert_id"] if args.use_alert_id else []
    extra.extend(["--portable-bundle", root])
    if getattr(args, "stage1_lime", False):
        extra.append("--stage1-lime")
    if args.max_explained is not None:
        extra.extend(["--max-explained", args.max_explained])
    if schema == 2:
        extra.extend(["--review-policy", root / "review_policy.json"])
    if detections:
        extra.extend(["--detections-json", detections])
    if async_xai:
        from threshold_audit import file_sha256

        create_job(job_status, dataset=dataset, seed=seed, container=os.environ["XAI_ASYNC_CONTAINER"],
                   bundle=str(root), bundle_sha256=file_sha256(root / "bundle.json"),
                   input_csv=str(args.input_csv.resolve()), input_sha256=file_sha256(args.input_csv),
                   detections_json=str(detections.resolve()), out_json=str(args.out_json.resolve()),
                   out_html=str(args.out_html.resolve()), started_at=utc_now())
        extra.extend(["--job-status-json", job_status])
    flag = "--nsl-transform-spec" if dataset == DATASET else "--cic-transform-spec"
    try:
        run("e5_explain_alerts.py", "--input-csv", args.input_csv, flag, p["transform"],
            "--prepared-dir", p["prepared"], "--stage1-dir", p["stage1"], "--e2-root", p["experiment"],
            "--dataset", dataset, "--seed", seed, "--out-json", args.out_json, "--out-html", args.out_html,
            *extra)
    except (OSError, subprocess.CalledProcessError) as exc:
        if async_xai:
            update_job(job_status, state="failed", phase="failed", error=str(exc),
                       finished_at=utc_now())
        raise


def main(dataset=DATASET):
    p = argparse.ArgumentParser(description=f"Train and use the offline two-stage {dataset} baseline")
    sub = p.add_subparsers(dest="command", required=True)
    t = sub.add_parser("train", help="Build a fresh local bundle from labeled benchmark files")
    if dataset == DATASET:
        t.add_argument("--train-file", type=Path, required=True)
        t.add_argument("--test-file", type=Path, required=True)
    else:
        t.add_argument("--raw-dir", type=Path, required=True, help="Directory containing eight CICIDS-2017 flow CSVs")
    t.add_argument("--review-fraction", type=float, choices=(0.10, 0.25, 0.50),
                   help="Optional fraction of routed validation rows to prioritize; alerts are never suppressed")
    t.add_argument("--out", type=Path, required=True)
    t.add_argument("--resume", action="store_true",
                   help="Reuse verified stages and matching TabNet epoch checkpoints; other incomplete stages restart")
    t.add_argument("--seed", type=int, default=42, help="Model seed; prepared-data split seed stays 42")
    d = sub.add_parser("detect-and-explain", help=f"Score a CSV with {41 if dataset == DATASET else 15} named raw features, no labels")
    d.add_argument("--bundle", type=Path, required=True, help="Trusted local directory produced by train")
    d.add_argument("--input-csv", type=Path, required=True)
    d.add_argument("--out-json", type=Path, required=True)
    d.add_argument("--out-html", type=Path, required=True)
    d.add_argument("--detections-json", type=Path, help="Publish decisions before generating XAI")
    d.add_argument("--async-xai", action="store_true",
                   help="Run explanation work in a detached local Docker job; requires detections and job status paths")
    d.add_argument("--job-status-json", type=Path, help="Durable status receipt for --async-xai")
    d.add_argument("--stage1-lime", action=argparse.BooleanOptionalAction, default=True,
                   help="Include LIME for the Stage 1 Attack probability in every explained alert")
    d.add_argument("--use-alert-id", action="store_true")
    d.add_argument("--max-explained", type=int, help="Default: explain every alert")
    for cmd in (t, d):
        cmd.add_argument("--threads", type=int, default=2, help="CPU thread budget")
    a = p.parse_args()
    if a.threads < 1 or (a.command == "train" and not 0 <= a.seed < 2**32) or (
        a.command == "detect-and-explain" and a.max_explained is not None and a.max_explained < 0
    ):
        p.error("Invalid CPU budget, seed or explanation limit")
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "LOKY_MAX_CPU_COUNT"):
        os.environ[var] = str(a.threads)
    try:
        (train if a.command == "train" else detect)(a, dataset)
    except (ValueError, OSError, subprocess.CalledProcessError) as e:
        p.exit(1, f"{e}\n")


if __name__ == "__main__":
    main()
