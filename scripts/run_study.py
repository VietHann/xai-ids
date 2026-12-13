"""Run the offline E1–E6 research commands in dependency order."""
import argparse
from dataclasses import dataclass
import fcntl
from importlib.util import find_spec
import os
from pathlib import Path
import shlex
import subprocess
import sys

CODE = Path(__file__).resolve().parents[1] / "Framework"
PHASES = ("e1", "e2", "e3", "e4", "e5", "e6")
SEEDS = range(42, 47)


@dataclass(frozen=True)
class Job:
    argv: tuple[str, ...]
    report: Path | None = None


def command(script, *args, report=None):
    return Job((sys.executable, str(CODE / script), *map(str, args)), report)


def study_plan(args):
    prepared = {name: directory for name, directory in (
        ("nsl-kdd", args.nsl_kdd), ("cicids-2017", args.cicids_2017),
    ) if directory is not None}
    census = {
        "nsl-kdd": (args.nsl_bundle, args.nsl_test, "e5_full_nsl.py", "--official-test"),
        "cicids-2017": (args.cic_bundle, args.cic_raw, "e5_full_cic.py", "--raw-dir"),
    }
    e5_inputs = {dataset: values for dataset, values in census.items() if any(values[:2])}
    selected = set(args.stages)
    if len(selected) != len(args.stages) or args.threads < 1:
        raise ValueError("Provide unique stages and a positive thread count")
    if selected & {"e2", "e3"} and len(prepared) != 2:
        raise ValueError("E2 and E3 require both --nsl-kdd and --cicids-2017 prepared directories")
    if selected & {"e4", "e6"} and not prepared:
        raise ValueError("E4 and E6 require a prepared NSL or CICIDS split")
    if "e1" in selected and not (prepared or args.simargl2021):
        raise ValueError("E1 requires at least one prepared dataset")
    if "e5" in selected and (not e5_inputs or any(not all(values[:2]) for values in e5_inputs.values())):
        raise ValueError("For each E5 dataset, supply a Core bundle and its original test file or raw directory")

    e2 = args.e2_root or args.work / "e2"
    e3 = args.e3_root or args.work / "e3"
    if len({args.work, e2, e3}) != 3:
        raise ValueError("Use separate study, E2 and E3 output roots")
    splits = [part for name, directory in prepared.items() for part in (f"--{name}", directory)]
    jobs = []
    if "e1" in selected:
        simargl = ("--simargl2021", args.simargl2021) if args.simargl2021 else ()
        jobs.append(command("e1_matrix.py", *splits, *simargl, "--out", args.work / "e1",
                            "--max-fpr", 0.01, "--max-epochs", 30, "--patience", 5))
    if "e2" in selected:
        jobs.append(command("e2_budget_matrix.py", *splits, "--out", e2, "--workers", 1,
                            "--threads-per-worker", args.threads))
    if "e3" in selected:
        jobs.append(command("e3_prepare.py", *splits, "--e2-root", e2, "--out", e3, "--workers", 1))
        for dataset, directory in prepared.items():
            for seed in SEEDS:
                for kind in ("single", "two-lgbm", "two-tabnet"):
                    out = args.work / "reports/e3" / dataset / f"seed{seed}-{kind}.json"
                    jobs.append(command("e3_matched_fpr.py", "--data-dir", directory, "--e2-root", e2,
                                        "--run-root", e3, "--dataset", dataset, "--kind", kind,
                                        "--seed", seed, "--out", out, report=out))
    if "e4" in selected:
        for dataset, directory in prepared.items():
            for seed in SEEDS:
                stage1 = e3 / dataset / "stage1" / f"seed{seed}"
                out = args.work / "reports/e4" / dataset / f"seed{seed}.json"
                jobs.append(command("e4_alert_review.py", "--data-dir", directory, "--e2-root", e2,
                                    "--stage1-dir", stage1, "--dataset", dataset, "--seed", seed,
                                    "--out", out, report=out))
    if "e5" in selected:
        for dataset, (bundle, source, script, source_flag) in e5_inputs.items():
            work = args.work / "e5" / dataset
            jobs.append(command(script, "--bundle", bundle, source_flag, source, "--work", work,
                                "--threads", args.threads, report=work / "full-summary.json"))
    if "e6" in selected:
        for dataset, directory in prepared.items():
            stage1 = e3 / dataset / "stage1/seed42"
            out = args.work / "reports/e6" / f"{dataset}.json"
            jobs.append(command("e6_real_neighbors.py", "--prepared-dir", directory, "--e2-root", e2,
                                "--stage1-dir", stage1, "--dataset", dataset, "--out", out, report=out))
            if args.core_bundles_root is not None:
                prefix = {"nsl-kdd": "nsl-seed", "cicids-2017": "cic-seed"}[dataset]
                core_gate = (args.core_bundles_root / f"{prefix}42" / "experiment" / dataset /
                             "stage1" / "seed42")
                stage1_out = args.work / "reports/e6-stage1" / f"{dataset}.json"
                jobs.append(command("e6_stage1_real_neighbors.py", "--prepared-dir", directory,
                                    "--stage1-dir", core_gate, "--core-bundles-root", args.core_bundles_root,
                                    "--dataset", dataset, "--out", stage1_out, report=stage1_out))

    inputs = []
    if selected - {"e5"}:
        inputs.extend(directory / "meta.json" for directory in prepared.values())
    if "e1" in selected and args.simargl2021:
        inputs.append(args.simargl2021 / "meta.json")
    if "e2" not in selected and selected & {"e3", "e4", "e6"}:
        inputs.append(e2 / "manifest.json")
    if "e3" not in selected and selected & {"e4", "e6"}:
        seeds = SEEDS if "e4" in selected else (42,)
        inputs.extend(e3 / dataset / "stage1" / f"seed{seed}/score_manifest.json"
                      for dataset in prepared for seed in seeds)
    if "e6" in selected and args.core_bundles_root is not None:
        for dataset in prepared:
            prefix = {"nsl-kdd": "nsl-seed", "cicids-2017": "cic-seed"}[dataset]
            for seed in SEEDS:
                bundle = args.core_bundles_root / f"{prefix}{seed}"
                stage1 = bundle / "experiment" / dataset / "stage1" / f"seed{seed}"
                inputs.extend((bundle / "bundle.json", stage1 / "score_manifest.json"))
    if "e5" in selected:
        for bundle, source, *_ in e5_inputs.values():
            inputs.extend((bundle / "bundle.json", source))
    return jobs, inputs


def run_study(jobs, inputs, work, threads):
    missing = [str(path) for path in inputs if not path.exists()]
    if missing:
        raise ValueError("Missing required input: " + ", ".join(missing))
    work.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, TF_NUM_INTEROP_THREADS="1")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "LOKY_MAX_CPU_COUNT", "TF_NUM_INTRAOP_THREADS"):
        env[name] = str(threads)
    with (work / "study.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(f"A study runner is already using {work}") from exc
        executed, retained = 0, 0
        for job in jobs:
            if job.report is not None and (job.report.exists() or job.report.is_symlink()):
                if not job.report.is_file():
                    raise ValueError(f"Expected an existing regular report file at {job.report}")
                print(f"Retained existing report without revalidation: {job.report}", flush=True)
                retained += 1
                continue
            print(shlex.join(job.argv), flush=True)
            subprocess.run(job.argv, env=env, check=True)
            if job.report is not None and (not job.report.is_file() or not job.report.stat().st_size):
                raise ValueError(f"Early exit or missing report: {job.report}")
            executed += 1
        print(f"{executed} commands finished, {retained} existing reports retained.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stages", nargs="+", choices=PHASES, default=PHASES)
    parser.add_argument("--work", type=Path, required=True)
    for flag in ("nsl-kdd", "cicids-2017", "simargl2021", "nsl-bundle", "nsl-test", "cic-bundle",
                 "cic-raw", "e2-root", "e3-root", "core-bundles-root"):
        parser.add_argument(f"--{flag}", type=lambda value: Path(value).resolve())
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--plan-only", action="store_true", help="Print commands without running them or writing outputs")
    args = parser.parse_args()
    args.work = args.work.resolve()
    try:
        jobs, inputs = study_plan(args)
        if args.plan_only:
            for job in jobs:
                print(shlex.join(job.argv))
            return
        if "e1" in args.stages and find_spec("tensorflow") is None:
            raise ValueError("E1 includes MLP and DNN. Use the benchmark image with TensorFlow CPU.")
        run_study(jobs, inputs, args.work, args.threads)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
