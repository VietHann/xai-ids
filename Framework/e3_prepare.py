"""Train missing E3 models with immutable prepared inputs and resumable TabNet checkpoints."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

from experiment_identity import controlled


def file_sha256(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def atomic_json(path, payload):
    path = Path(path)
    if path.is_symlink():
        raise ValueError(f"Refusing symlink output: {path}")
    if path.exists() and not path.is_file():
        raise ValueError(f"Expected a regular output file: {path}")
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def verify_done(run, marker, artifacts):
    """Validate a completed E3 job against its exact artifact inventory and bytes."""
    run, marker = Path(run), Path(marker)
    controlled(marker.parent, run)
    controlled(marker.parent, marker)
    if marker.is_symlink():
        raise ValueError(f"E3 completion marker must not be a symlink: {marker}")
    if not marker.exists():
        return False
    if not marker.is_file():
        raise ValueError(f"E3 completion marker must be a regular file: {marker}")
    try:
        payload = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"E3 completion marker is invalid; preserve the output and choose a new path: {marker}") from exc
    if not isinstance(payload, dict) or set(payload) != set(artifacts):
        raise ValueError(f"E3 completion marker inventory mismatch; preserve the output: {marker}")
    for relative in artifacts:
        artifact = run / relative
        if artifact.is_symlink() or not artifact.is_file():
            raise ValueError(f"E3 completed artifact is missing or linked: {artifact}")
        if payload[relative] != file_sha256(artifact):
            raise ValueError(f"E3 completed artifact checksum mismatch; preserve the output: {artifact}")
    return True


def _reject_links(path):
    path = Path(path)
    if path.is_symlink():
        raise ValueError(f"Refusing linked incomplete E3 output: {path}")
    for root, directories, files in os.walk(path, followlinks=False):
        for name in directories + files:
            candidate = Path(root) / name
            if candidate.is_symlink():
                raise ValueError(f"Refusing linked incomplete E3 output: {candidate}")


def archive_incomplete(folder):
    """Preserve incomplete output while retaining identity-bound TabNet epoch checkpoints."""
    folder = Path(folder)
    controlled(folder.parent, folder)
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError(f"E3 job output must be a real directory: {folder}")
    checkpoint_dir = folder / ".checkpoints"
    if checkpoint_dir.is_symlink():
        raise ValueError(f"Refusing linked E3 checkpoint directory: {checkpoint_dir}")
    recovery = folder.parent / ".incomplete"
    if recovery.is_symlink():
        raise ValueError(f"Refusing linked E3 recovery directory: {recovery}")
    recovery.mkdir(exist_ok=True)
    if not recovery.is_dir():
        raise ValueError(f"E3 recovery path must be a directory: {recovery}")
    saved = Path(tempfile.mkdtemp(prefix=f"{folder.name}-", dir=recovery)) / "files"
    saved.mkdir()
    for entry in list(folder.iterdir()):
        if entry.name == ".checkpoints":
            continue
        _reject_links(entry)
        entry.rename(saved / entry.name)
    return saved


def write_manifest(out, manifest):
    out = Path(out)
    if out.is_symlink():
        raise ValueError(f"E3 output root must not be a symlink: {out}")
    out.mkdir(parents=True, exist_ok=True)
    path = out / "manifest.json"
    controlled(out, path)
    if path.is_symlink():
        raise ValueError(f"E3 manifest must not be a symlink: {path}")
    if path.exists():
        if not path.is_file():
            raise ValueError(f"E3 manifest must be a regular file: {path}")
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid E3 manifest; preserve the output and choose a new path: {path}") from exc
        if existing != manifest:
            raise ValueError("E3 configuration, source, or split changed; preserve output and choose a new path")
        return path
    if any(out.iterdir()):
        raise ValueError("Refusing a nonempty E3 output root without its manifest.")
    atomic_json(path, manifest)
    return path


def build_manifest(code, e2, sources, seeds, threads_per_worker):
    source_files = ("e3_prepare.py", "two_stage.py", "stage2.py", "All_models.py",
                    "tabnet_model.py", "threshold_audit.py")
    manifest = {
        "schema_version": 2,
        "datasets": {},
        "mode": "raw-row-split (CICIDS), official test (NSL)",
        "policy": "single TabNet no resampling, update-cap-matched approximation; LightGBM native",
        "tabnet_checkpoint_policy": "identity-bound atomic epoch checkpoints; preserve across interrupted jobs",
        "cpu_threads_per_worker": threads_per_worker,
        "code_sha256": {name: file_sha256(code / name) for name in source_files},
    }
    for dataset, (data_dir, epochs, patience) in sources.items():
        expected_hashes = e2["datasets"][dataset]["data_sha256"]
        hashes = {name: file_sha256(data_dir / name) for name in expected_hashes}
        if hashes != expected_hashes:
            raise ValueError(f"E2 prepared data identity differs for {dataset}")
        manifest["datasets"][dataset] = {
            "data_sha256": hashes,
            "seeds": list(seeds),
            "single_tabnet_max_epochs": epochs,
            "single_tabnet_patience": patience,
        }
    return manifest


def run_job(job, *, threads_per_worker=2):
    dataset, kind, seed, folder, run, artifacts, argv = job
    folder, run = Path(folder), Path(run)
    controlled(folder.parents[2], folder)
    controlled(folder, run)
    if folder.is_symlink():
        raise ValueError(f"E3 job directory must not be a symlink: {folder}")
    if folder.exists() and not folder.is_dir():
        raise ValueError(f"E3 job path must be a directory: {folder}")
    marker = folder / "done.json"
    if verify_done(run, marker, artifacts):
        print(dataset, kind, seed, "verified", flush=True)
        return

    if folder.exists() and any(folder.iterdir()):
        saved = archive_incomplete(folder)
        print(f"Preserved incomplete E3 output at {saved}; valid TabNet checkpoints remain available.", flush=True)
    folder.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "LOKY_MAX_CPU_COUNT"):
        env[name] = str(threads_per_worker)
    with (folder / "run.log").open("x", encoding="utf-8") as log:
        subprocess.run([sys.executable, *argv], stdout=log, stderr=subprocess.STDOUT,
                       env=env, check=True)
    for relative in artifacts:
        artifact = run / relative
        if artifact.is_symlink() or not artifact.is_file():
            raise ValueError(f"E3 run did not produce a regular required artifact: {artifact}")
    payload = {relative: file_sha256(run / relative) for relative in artifacts}
    atomic_json(marker, payload)
    if not verify_done(run, marker, artifacts):
        raise RuntimeError(f"E3 completion marker did not verify: {marker}")
    print(dataset, kind, seed, "ready", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nsl-kdd", type=Path, required=True)
    parser.add_argument("--cicids-2017", type=Path, required=True)
    parser.add_argument("--e2-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1,
                        help="Concurrent model subprocesses (default 1 for the 2-vCPU local profile).")
    parser.add_argument("--threads-per-worker", type=int, default=2)
    args = parser.parse_args()
    if args.workers < 1 or args.threads_per_worker < 1:
        parser.error("Workers and threads per worker must be positive")

    code = Path(__file__).resolve().parent
    out = args.out.resolve()
    e2 = json.loads((args.e2_root / "manifest.json").read_text(encoding="utf-8"))
    seeds = (42, 43, 44, 45, 46)
    sources = {
        "nsl-kdd": (args.nsl_kdd.resolve(), 13, 6),
        "cicids-2017": (args.cicids_2017.resolve(), 3, 2),
    }
    manifest = build_manifest(code, e2, sources, seeds, args.threads_per_worker)
    write_manifest(out, manifest)

    jobs = []
    for dataset, (data_dir, epochs, patience) in sources.items():
        for seed in seeds:
            for kind in ("stage1", "lgbm", "tabnet"):
                folder = out / dataset / kind / f"seed{seed}"
                if kind == "stage1":
                    argv = [str(code / "two_stage.py"), "stage1", "--data-dir", str(data_dir),
                            "--out", str(folder), "--seed", str(seed), "--max-fpr", "0.01"]
                    artifacts = ("threshold.json", "score_manifest.json", "p_attack_val.npy", "p_attack_test.npy")
                    run = folder
                else:
                    argv = [str(code / "stage2.py"), "--data-dir", str(data_dir), "--model", kind,
                            "--resample", "none", "--output-dir", str(folder), "--seeds", str(seed),
                            "--all-classes", "--save-all-proba", "--quiet", "--device", "cpu"]
                    if kind == "tabnet":
                        argv += ["--max-epochs", str(epochs), "--patience", str(patience),
                                 "--checkpoint-dir", str(folder / ".checkpoints")]
                    artifacts = ("label_map.json", "proba_val_all.npy", "proba_test_all.npy", "metrics.json")
                    run = folder / "runs" / f"{kind}_none_all" / f"seed{seed}"
                jobs.append((dataset, kind, seed, folder, run, artifacts, argv))

    def launch(job):
        return run_job(job, threads_per_worker=args.threads_per_worker)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(launch, jobs))


if __name__ == "__main__":
    main()
