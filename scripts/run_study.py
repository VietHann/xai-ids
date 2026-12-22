"""Run the offline E1–E6 research commands in dependency order, then verify outputs and build tables and charts."""
import argparse
from dataclasses import dataclass
import fcntl
from functools import lru_cache
import hashlib
from importlib import metadata
from importlib.util import find_spec
import json
import os
import platform
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

CODE = Path(__file__).resolve().parents[1] / "Framework"
PHASES = ("e1", "e2", "e3", "e4", "e5", "e6", "report")
SEEDS = range(42, 47)


@dataclass(frozen=True)
class Job:
    argv: tuple[str, ...]
    report: Path | None = None
    input_roots: tuple[Path, ...] = ()


def command(script, *args, report=None, input_roots=()):
    return Job((sys.executable, str(CODE / script), *map(str, args)), report,
               tuple(Path(path).absolute() for path in input_roots))


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def input_fingerprint(path):
    """Hash a declared file/tree, rejecting links and special files."""
    root = Path(path).absolute()
    if root.is_symlink() or not root.exists():
        raise ValueError(f"Missing or linked report input: {root}")
    files = [root] if root.is_file() else sorted(root.rglob("*"))
    digest = hashlib.sha256()
    count = 0
    for item in files:
        if item.is_symlink():
            raise ValueError(f"Linked report input: {item}")
        if item.is_dir():
            continue
        if not item.is_file() or item.stat().st_nlink != 1:
            raise ValueError(f"Unsafe report input: {item}")
        relative = item.name if root.is_file() else item.relative_to(root).as_posix()
        content_hash = file_sha256(item)
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(str(item.stat().st_size).encode("ascii"))
        digest.update(b"\0")
        digest.update(content_hash.encode("ascii"))
        digest.update(b"\n")
        count += 1
    if count == 0:
        raise ValueError(f"Empty report input: {root}")
    return {"path": str(root), "files": count, "sha256": digest.hexdigest()}


def refuse_linked_inputs(jobs):
    """Fail before the first job, not hours later, when an input that already exists contains links."""
    for root in sorted({Path(root).absolute() for job in jobs for root in job.input_roots}):
        if root.is_symlink():
            raise ValueError(f"Linked study input: {root}")
        for item in ([root] if root.is_file() else root.rglob("*")):
            if item.is_symlink() or (item.is_file() and item.stat().st_nlink != 1):
                raise ValueError(f"Linked study input: {item}. Use a real copy (cp -R) instead of links")


def report_receipt_path(report):
    report = Path(report)
    return report.with_name(report.name + ".receipt.json")


def _safe_regular(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(f"Expected a non-linked, single-link regular file: {path}")
    return path


def _preserve(path):
    """Move a stale/unchecked report aside without destroying earlier evidence."""
    path = _safe_regular(path)
    digest = file_sha256(path)
    recovery = path.parent / ".recovery"
    recovery.mkdir(parents=True, exist_ok=True)
    saved = recovery / f"{path.name}.{digest[:16]}.bak"
    if saved.exists():
        if _safe_regular(saved).stat().st_size != path.stat().st_size or file_sha256(saved) != digest:
            raise ValueError(f"Recovery filename collision: {saved}")
        path.unlink()
    else:
        os.replace(path, saved)
    return saved


def _write_receipt(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(payload, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _receipt_payload(job, fingerprints):
    script = _safe_regular(job.argv[1])
    return {
        "schema_version": 2,
        "argv": list(job.argv),
        "runner_sha256": file_sha256(Path(__file__)),
        "script_sha256": file_sha256(script),
        "source_sha256": _python_source_fingerprint(),
        "runtime": _runtime_environment(),
        "input_fingerprints": fingerprints,
    }


@lru_cache(maxsize=1)
def _runtime_environment():
    """Capture OS, ABI, and installed distribution versions for report reuse."""
    distributions = []
    for distribution in metadata.distributions():
        name = distribution.metadata.get("Name")
        if name:
            distributions.append({"name": name, "version": distribution.version})
    distributions.sort(key=lambda item: (item["name"].casefold(), item["version"]))
    uname = os.uname()
    return {
        "python": sys.version,
        "os": {"system": uname.sysname, "release": uname.release,
               "version": uname.version, "machine": uname.machine},
        "libc": list(platform.libc_ver()),
        "distributions": distributions,
    }


@lru_cache(maxsize=1)
def _python_source_fingerprint():
    roots = (CODE, Path(__file__).resolve().parent)
    files = sorted({path for root in roots for path in root.rglob("*.py")})
    digest = hashlib.sha256()
    for path in files:
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError(f"Unsafe Python source: {path}")
        digest.update(str(path.relative_to(CODE.parent)).encode("utf-8"))
        digest.update(b"\0")
        digest.update(file_sha256(path).encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def _verified_existing_report(job, fingerprints):
    report = Path(job.report)
    receipt = report_receipt_path(report)
    if not report.exists() and not receipt.exists():
        return False
    if report.is_symlink() or receipt.is_symlink():
        raise ValueError(f"Linked report or receipt path: {report}")
    if report.is_file() and receipt.is_file():
        try:
            report = _safe_regular(report)
            receipt = _safe_regular(receipt)
            recorded = json.loads(receipt.read_text(encoding="utf-8"))
            expected = _receipt_payload(job, fingerprints)
            if (all(recorded.get(key) == value for key, value in expected.items())
                    and recorded.get("report_sha256") == file_sha256(report)
                    and recorded.get("report_bytes") == report.stat().st_size):
                return True
        except (OSError, ValueError, json.JSONDecodeError):
            pass
    if report.exists():
        _preserve(report)
    if receipt.exists():
        _preserve(receipt)
    return False


def study_plan(args):
    prepared = {name: directory for name, directory in (
        ("nsl-kdd", args.nsl_kdd), ("cicids-2017", args.cicids_2017),
    ) if directory is not None}
    census = {
        "nsl-kdd": (args.nsl_bundle, args.nsl_test, "e5_full_nsl.py", "--official-test"),
        "cicids-2017": (args.cic_bundle, args.cic_raw, "e5_full_cic.py", "--raw-dir"),
    }
    if args.simargl2021 is not None:
        census["simargl2021-public-LABEL"] = (
            args.simargl2021, args.simargl2021, "e5_simargl_public.py", "--data-dir")
    e5_inputs = {dataset: values for dataset, values in census.items() if any(values[:2])}
    selected = set(args.stages)
    if len(selected) != len(args.stages) or args.threads < 1:
        raise ValueError("Provide unique stages and a positive thread count")
    if selected & {"e2", "e3"} and len(prepared) != 2:
        raise ValueError("E2 and E3 require both --nsl-kdd and --cicids-2017 prepared directories")
    if "e4" in selected and not prepared:
        raise ValueError("E4 requires a prepared NSL or CICIDS split")
    if "e6" in selected and not prepared and args.simargl2021 is None:
        raise ValueError("E6 requires a prepared NSL, CICIDS or SIMARGL split")
    if "e1" in selected and not (prepared or args.simargl2021):
        raise ValueError("E1 requires at least one prepared dataset")
    if "e5" in selected and not e5_inputs:
        raise ValueError("E5 requires at least one prepared dataset or original source")
    if "e5" in selected:
        # A prepared dataset without its original source would silently drop out of the census.
        for dataset in prepared:
            if census[dataset][1] is None:
                raise ValueError(f"E5 {dataset} requires its original test file or raw directory")
    for dataset, values in e5_inputs.items():
        if dataset == "simargl2021-public-LABEL":
            if not all(values[:2]):
                raise ValueError("SIMARGL E5 requires its prepared split and E1 results")
        elif values[1] is None:
            raise ValueError(f"E5 {dataset} requires its original test file or raw directory")
    e5_bundles_root = (getattr(args, "e5_bundles_root", None)
                       or args.core_bundles_root
                       or (args.nsl_bundle.parent if args.nsl_bundle is not None else None))
    if "e5" in selected and any(name != "simargl2021-public-LABEL" for name in e5_inputs):
        if e5_bundles_root is None:
            raise ValueError("Five-seed NSL/CICIDS E5 requires --e5-bundles-root or --core-bundles-root")

    e2 = args.e2_root or args.work / "e2"
    e3 = args.e3_root or args.work / "e3"
    if len({args.work, e2, e3}) != 3:
        raise ValueError("Use separate study, E2 and E3 output roots")
    splits = [part for name, directory in prepared.items() for part in (f"--{name}", directory)]
    jobs = []
    if "e1" in selected:
        simargl = ("--simargl2021", args.simargl2021) if args.simargl2021 else ()
        jobs.append(command("e1_matrix.py", *splits, *simargl, "--out", args.work / "e1",
                            "--max-fpr", 0.01, "--max-epochs", 30, "--patience", 5,
                            input_roots=(*prepared.values(), *((args.simargl2021,) if args.simargl2021 else ()))))
    if "e2" in selected:
        # Validation-tuned settings (optional). Without them E2 keeps DEFAULT_PARAMS and 100 clusters / k=2.
        tuned = []
        for attr, flag in (("nsl_tabnet_config", "--nsl-tabnet-config"),
                           ("cicids_tabnet_config", "--cicids-tabnet-config"),
                           ("nsl_kmeans_config", "--nsl-kmeans-config"),
                           ("cicids_kmeans_config", "--cicids-kmeans-config")):
            value = getattr(args, attr, None)
            if value is not None:
                tuned += [flag, value]
        jobs.append(command("e2_budget_matrix.py", *splits, "--out", e2, "--workers", 1,
                            "--threads-per-worker", args.threads, *tuned))
    if "e3" in selected:
        jobs.append(command("e3_prepare.py", *splits, "--e2-root", e2, "--out", e3, "--workers", 1))
        for dataset, directory in prepared.items():
            for seed in SEEDS:
                for kind in ("single", "two-lgbm", "two-tabnet"):
                    out = args.work / "reports/e3" / dataset / f"seed{seed}-{kind}.json"
                    jobs.append(command("e3_matched_fpr.py", "--data-dir", directory, "--e2-root", e2,
                                        "--run-root", e3, "--dataset", dataset, "--kind", kind,
                                        "--seed", seed, "--out", out, report=out,
                                        input_roots=(directory, e2, e3)))
    if "e4" in selected:
        for dataset, directory in prepared.items():
            for seed in SEEDS:
                stage1 = e3 / dataset / "stage1" / f"seed{seed}"
                out = args.work / "reports/e4" / dataset / f"seed{seed}.json"
                jobs.append(command("e4_alert_review.py", "--data-dir", directory, "--e2-root", e2,
                                    "--stage1-dir", stage1, "--dataset", dataset, "--seed", seed,
                                    "--out", out, report=out,
                                    input_roots=(directory, e2, stage1)))
    if "e5" in selected:
        for dataset, (bundle, source, script, source_flag) in e5_inputs.items():
            if dataset == "simargl2021-public-LABEL":
                work = args.work / "e5" / dataset
                report = work / "summary.json"
                jobs.append(command(
                    script, "--data-dir", args.simargl2021, "--e1-results", args.work / "e1",
                    "--out", work, "--threads", args.threads, report=report,
                    input_roots=(args.simargl2021, args.work / "e1")))
            else:
                prefix = {"nsl-kdd": "nsl-seed", "cicids-2017": "cic-seed"}[dataset]
                for seed in SEEDS:
                    seed_bundle = e5_bundles_root / f"{prefix}{seed}"
                    work = args.work / "e5" / dataset / f"seed{seed}"
                    jobs.append(command(
                        script, "--bundle", seed_bundle, source_flag, source, "--work", work,
                        "--threads", args.threads, "--save-alerts", report=work / "full-summary.json",
                        input_roots=(seed_bundle, source)))
    if "e6" in selected:
        for dataset, directory in prepared.items():
            out = args.work / "reports/e6" / f"{dataset}.json"
            prefix = {"nsl-kdd": "nsl-seed", "cicids-2017": "cic-seed"}[dataset]
            if args.core_bundles_root is not None:
                # Published E6 configuration: 30 anchors per class, with both the models (seeds 42-46) and the
                # seed-42 reference gate taken from the Core bundles. Every bundle is a declared input.
                bundles = tuple(args.core_bundles_root / f"{prefix}{seed}" for seed in SEEDS)
                stage1 = bundles[0] / "experiment" / dataset / "stage1" / "seed42"
                e6_extra = ["--per-class", "30", "--core-bundles-root", args.core_bundles_root]
                e6_roots = (directory, e2, *bundles)
            else:
                stage1 = e3 / dataset / "stage1/seed42"
                e6_extra = []
                e6_roots = (directory, e2, stage1)
            jobs.append(command("e6_real_neighbors.py", "--prepared-dir", directory, "--e2-root", e2,
                                "--stage1-dir", stage1, "--dataset", dataset, "--out", out, *e6_extra,
                                report=out, input_roots=e6_roots))
            if args.core_bundles_root is not None:
                stage1_out = args.work / "reports/e6-stage1" / f"{dataset}.json"
                jobs.append(command("e6_stage1_real_neighbors.py", "--prepared-dir", directory,
                                    "--stage1-dir", stage1, "--core-bundles-root", args.core_bundles_root,
                                    "--dataset", dataset, "--out", stage1_out, report=stage1_out,
                                    input_roots=(directory, *bundles)))
        if args.simargl2021 is not None:
            out = args.work / "reports/e6-stage1/simargl2021-public-LABEL.json"
            rebuild = args.work / "e6-stage1/simargl2021-public-LABEL-rebuild"
            jobs.append(command(
                "e6_stage1_real_neighbors.py", "--dataset", "simargl2021-public-LABEL",
                "--prepared-dir", args.simargl2021, "--e1-results", args.work / "e1",
                "--stage1-rebuild-dir", rebuild, "--out", out,
                report=out, input_roots=(args.simargl2021, args.work / "e1")))

    if "report" in selected:
        # Covers the experiments of this command, or all six when only the report is requested.
        covered = [phase for phase in PHASES[:-1] if phase in selected] or list(PHASES[:-1])
        out = args.work / "report/manifest.json"
        folders = {"e1": ("e1",), "e2": (), "e3": ("reports/e3",), "e4": ("reports/e4",), "e5": ("e5",)}
        roots = [args.work / folder for phase in covered for folder in folders.get(phase, ())]
        if "e6" in covered:
            # The report reads every E6 file, including those of earlier commands, so declare both folders.
            stage2, stage1 = args.work / "reports/e6", args.work / "reports/e6-stage1"
            if prepared or stage2.exists():
                roots.append(stage2)
            if args.core_bundles_root is not None or args.simargl2021 is not None or stage1.exists():
                roots.append(stage1)
        if "e2" in covered:
            roots.append(e2)
        # Name the datasets this command must have produced. A report on its own compares the stages instead.
        expected = []
        if selected != {"report"}:
            both, simargl = list(prepared), ["simargl2021"] if args.simargl2021 is not None else []
            planned = {"e1": both + simargl, "e2": both, "e3": both, "e4": both,
                       "e5": [name.removesuffix("-public-LABEL") for name in e5_inputs]}
            planned = {phase: names for phase, names in planned.items() if phase in covered}
            if "e6" in covered:
                planned["e6-stage1"] = (both if args.core_bundles_root is not None else []) + simargl
                planned["e6-stage2"] = both
            for phase, names in planned.items():
                if names:
                    expected += ["--expect", f"{phase}={','.join(names)}"]
        jobs.append(command("study_report.py", "--work", args.work, "--e2-root", e2, "--stages", *covered,
                            *expected, "--out", out, report=out, input_roots=tuple(roots)))

    inputs = []
    if selected - {"e5", "report"}:
        inputs.extend(directory / "meta.json" for directory in prepared.values())
    if "e1" in selected and args.simargl2021:
        inputs.append(args.simargl2021 / "meta.json")
    if args.simargl2021 is not None and selected & {"e5", "e6"}:
        inputs.append(args.simargl2021 / "meta.json")
    # Stage 1 E6 on SIMARGL consumes the prepared split and E1 score receipts.
    # E2 is only a prerequisite for the NSL/CICIDS Stage 2 E6 path.
    if "e2" not in selected and (selected & {"e3", "e4"} or (prepared and "e6" in selected)):
        inputs.append(e2 / "manifest.json")
    e6_uses_e3_gate = "e6" in selected and args.core_bundles_root is None
    if "e3" not in selected and ("e4" in selected or e6_uses_e3_gate):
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
        for dataset, (bundle, source, *_rest) in e5_inputs.items():
            if dataset == "simargl2021-public-LABEL":
                if "e1" not in selected:
                    inputs.append(args.work / "e1" / "manifest.json")
                    inputs.extend(args.work / "e1" / "simargl2021" / "lgbm" / f"seed{seed}.json"
                                  for seed in SEEDS)
            else:
                prefix = {"nsl-kdd": "nsl-seed", "cicids-2017": "cic-seed"}[dataset]
                for seed in SEEDS:
                    inputs.extend((e5_bundles_root / f"{prefix}{seed}" / "bundle.json", source))
    if "e6" in selected and args.simargl2021 is not None and "e1" not in selected:
        inputs.append(args.work / "e1" / "manifest.json")
        inputs.extend(args.work / "e1" / "simargl2021" / "lgbm" / f"seed{seed}.json"
                      for seed in SEEDS)
    return jobs, inputs


def run_study(jobs, inputs, work, threads):
    missing = [str(path) for path in inputs if not path.exists()]
    if missing:
        raise ValueError("Missing required input: " + ", ".join(missing))
    refuse_linked_inputs(jobs)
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
        fingerprint_cache = {}
        for job in jobs:
            fingerprints = []
            for root in job.input_roots:
                key = str(root)
                if key not in fingerprint_cache:
                    fingerprint_cache[key] = input_fingerprint(root)
                fingerprints.append(fingerprint_cache[key])
            receipt_payload = _receipt_payload(job, fingerprints) if job.report is not None else None
            if job.report is not None and _verified_existing_report(job, fingerprints):
                print(f"Reused verified report: {job.report}", flush=True)
                retained += 1
                continue
            print(shlex.join(job.argv), flush=True)
            subprocess.run(job.argv, env=env, check=True)
            if job.report is not None and (not job.report.is_file() or not job.report.stat().st_size):
                raise ValueError(f"Early exit or missing report: {job.report}")
            if job.report is not None:
                report = _safe_regular(job.report)
                receipt = dict(receipt_payload)
                receipt["report_sha256"] = file_sha256(report)
                receipt["report_bytes"] = report.stat().st_size
                _write_receipt(report_receipt_path(report), receipt)
            executed += 1
        print(f"{executed} commands finished, {retained} verified reports reused.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stages", nargs="+", choices=PHASES, default=PHASES)
    parser.add_argument("--work", type=Path, required=True)
    for flag in ("nsl-kdd", "cicids-2017", "simargl2021", "nsl-bundle", "nsl-test", "cic-bundle",
                 "cic-raw", "e2-root", "e3-root", "core-bundles-root", "e5-bundles-root",
                 "nsl-tabnet-config", "cicids-tabnet-config", "nsl-kmeans-config", "cicids-kmeans-config"):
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
