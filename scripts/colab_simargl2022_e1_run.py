"""Prepare audited SIMARGL2022 v1 capture-day splits and run its separate E1 matrix on Colab."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import sys
import tarfile
import zipfile

for _key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
             "TF_NUM_INTRAOP_THREADS", "TF_NUM_INTEROP_THREADS", "LOKY_MAX_CPU_COUNT"):
    os.environ.setdefault(_key, "2")

INPUT = Path("/content/xaiids-simargl2022-e1-input.tar.gz")
ROOT = Path("/content/xaiids-simargl2022-e1")
RAW_ARCHIVE_SHA256 = "de5be9bf4f830472b829fc506769c14acc669c3d8a3e320e07f0363e5fc33a1a"
RAW_ARCHIVE = Path("/content/simargl2022-v1.zip")
RESULTS = ROOT / "e1-results"
PREPARED = ROOT / "prepared"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def extract_checked(archive_path, destination):
    destination.mkdir(parents=True, exist_ok=True)
    base = destination.resolve()
    with tarfile.open(archive_path, "r:gz") as archive:
        for member in archive.getmembers():
            target = (destination / member.name).resolve()
            if target != base and base not in target.parents:
                raise ValueError(f"Unsafe tar member: {member.name}")
            if member.issym() or member.islnk() or not (member.isfile() or member.isdir()):
                raise ValueError(f"Unsupported tar member: {member.name}")
        archive.extractall(destination)


def runtime_info():
    packages = {}
    for name in ("numpy", "pandas", "scikit-learn", "scipy", "lightgbm", "tensorflow"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    import tensorflow as tf
    devices = [device.name for device in tf.config.list_physical_devices("GPU")]
    if not devices:
        raise RuntimeError("TensorFlow cannot see the allocated Colab GPU")
    return {"python": sys.version, "platform": platform.platform(), "packages": packages,
            "tensorflow_gpu_devices": devices, "thread_limits": {
                key: os.environ.get(key) for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                                                     "MKL_NUM_THREADS", "TF_NUM_INTRAOP_THREADS",
                                                     "TF_NUM_INTEROP_THREADS")}}


def main():
    if not INPUT.is_file() or not RAW_ARCHIVE.is_file():
        raise SystemExit("Upload both the code/input tarball and audited raw SIMARGL2022 v1 ZIP first")
    if sha256(RAW_ARCHIVE) != RAW_ARCHIVE_SHA256:
        raise ValueError("Uploaded SIMARGL2022 archive SHA-256 differs from audited v1")
    if not ROOT.exists():
        extract_checked(INPUT, ROOT)
    elif not PREPARED.is_dir():
        raise FileExistsError(f"Refusing to reuse an incomplete run directory: {ROOT}")
    info = runtime_info()
    print(json.dumps({"runtime": info, "raw_archive_sha256": RAW_ARCHIVE_SHA256}, indent=2), flush=True)

    repo = ROOT / "repo"
    if not PREPARED.exists():
        raw_dir = ROOT / "raw"
        raw_dir.mkdir()
        with zipfile.ZipFile(RAW_ARCHIVE) as archive:
            base = raw_dir.resolve()
            for member in archive.infolist():
                target = (raw_dir / member.filename).resolve()
                if target != base and base not in target.parents:
                    raise ValueError(f"Unsafe raw ZIP member: {member.filename}")
            archive.extractall(raw_dir)
        prep = repo / "RoEduNet-SIMARGL2021" / "simargl_preprocessing.py"
        subprocess.run([sys.executable, str(prep), "--source", "simargl2022-v1", "--features", "top",
                        "--raw-dir", str(raw_dir), "--output-dir", str(PREPARED), "--split-mode", "capture-day",
                        "--oversample", "none"], check=True, env=os.environ.copy())
    sys.path.insert(0, str(repo / "Framework"))
    matrix = repo / "Framework" / "e1_matrix.py"
    args = [str(matrix), "--simargl2022", str(PREPARED), "--out", str(RESULTS),
            "--seeds", "42", "43", "44", "45", "46", "--max-epochs", "30", "--patience", "5"]
    sys.argv = args
    runpy.run_path(str(matrix), run_name="__main__")

    (RESULTS / "colab-runtime.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    bundle = ROOT / "simargl2022-e1-results.tar.gz"
    with tarfile.open(bundle, "w:gz") as archive:
        archive.add(RESULTS, arcname="e1-results")
        archive.add(PREPARED, arcname="prepared")
    print(json.dumps({"result_bundle": str(bundle), "bytes": bundle.stat().st_size,
                      "run_count": 35, "dataset": "SIMARGL2022 v1 ALERT, capture-day-strict",
                      "result_sha256": sha256(bundle)}, indent=2), flush=True)


if __name__ == "__main__":
    main()
