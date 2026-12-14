"""Run a P0 multiclass matrix (or pilot) in an already provisioned Colab VM."""
import hashlib
import json
import os
import sys
import tarfile
from pathlib import Path

INPUT = Path("/content/xaiids-p0-input.tar.gz")
ROOT = Path("/content/xaiids-p0")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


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


def verify_inputs(root):
    manifest = json.loads((root / "input-manifest.json").read_text(encoding="utf-8"))
    for dataset, files in manifest["datasets"].items():
        for name, expected in files.items():
            path = root / "prepared" / dataset / name
            actual = digest(path)
            if actual != expected:
                raise ValueError(f"Uploaded dataset hash mismatch: {dataset}/{name}")
    for name, expected in manifest["code_sha256"].items():
        actual = digest(root / name)
        if actual != expected:
            raise ValueError(f"Uploaded code hash mismatch: {name}")
    print(f"Verified packed data/code digests for {len(manifest['datasets'])} datasets", flush=True)


def main():
    if not INPUT.is_file():
        raise SystemExit(f"Missing input archive: {INPUT}")
    extract_checked(INPUT, ROOT)
    verify_inputs(ROOT)
    import lightgbm
    import numpy as np
    import pandas as pd
    import sklearn
    import tensorflow as tf
    gpus = [d.name for d in tf.config.list_physical_devices("GPU")]
    if not gpus:
        raise RuntimeError("This P0 job requested a Colab GPU but TensorFlow cannot see one")
    print(json.dumps({"python": sys.version, "numpy": np.__version__, "pandas": pd.__version__,
                      "scikit_learn": sklearn.__version__, "lightgbm": lightgbm.__version__,
                      "tensorflow": tf.__version__, "gpu_devices": gpus}, sort_keys=True),
          flush=True)
    framework = ROOT / "Framework"
    script = framework / "p0_multiclass_matrix.py"
    prepared = ROOT / "prepared"
    output = ROOT / os.environ.get("XAI_P0_OUT", "matrix")
    supported = ("nsl-kdd", "cicids-2017", "simargl2021")
    selected = os.environ.get("XAI_P0_DATASETS", " ".join(supported)).split()
    if not selected or set(selected) - set(supported):
        raise ValueError(f"XAI_P0_DATASETS must be chosen from {supported}")
    args = [sys.executable, str(script)]
    for dataset in supported:
        if dataset in selected:
            args.extend(("--" + dataset, str(prepared / dataset)))
    args.extend(["--out", str(output),
            "--max-epochs", os.environ.get("XAI_P0_MAX_EPOCHS", "30"),
            "--patience", os.environ.get("XAI_P0_PATIENCE", "5")])
    if os.environ.get("XAI_P0_MODELS"):
        args.extend(("--models", *os.environ["XAI_P0_MODELS"].split()))
    if os.environ.get("XAI_P0_SEEDS"):
        args.extend(("--seeds", *os.environ["XAI_P0_SEEDS"].split()))
    import runpy
    sys.argv = args[1:]
    runpy.run_path(str(script), run_name="__main__")
    result_archive = ROOT / "p0-results.tar.gz"
    with tarfile.open(result_archive, "w:gz") as tar:
        tar.add(output, arcname="p0-results")
    print(f"P0 result bundle: {result_archive} ({result_archive.stat().st_size} bytes)", flush=True)


if __name__ == "__main__":
    main()
