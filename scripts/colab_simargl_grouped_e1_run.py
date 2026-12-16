"""Run the supplemental grouped-vector SIMARGL E1 matrix on an existing Colab GPU."""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import time


INPUT = Path("/content/xaiids-simargl-grouped-e1-input-v2.tar.gz")
INPUT_ROOT = Path("/content/xaiids-simargl-grouped-e1-input-v2")
OUTPUT_ROOT = Path("/content/xaiids-simargl-grouped-e1-output")
EXPECTED_PROTOCOL = "simargl2021-grouped-vector-e1-v1"
THREAD_LIMIT = int(os.environ.get("XAI_SIMARGL_GROUPED_THREADS", "8"))
if THREAD_LIMIT < 1:
    raise ValueError("XAI_SIMARGL_GROUPED_THREADS must be a positive integer")


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def extract_checked(archive_path, destination):
    destination.mkdir(parents=True, exist_ok=True)
    base = destination.resolve()
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        for member in members:
            target = (destination / member.name).resolve()
            if (target != base and base not in target.parents) or member.issym() or member.islnk():
                raise ValueError(f"Unsafe input archive member: {member.name}")
            if not (member.isfile() or member.isdir()):
                raise ValueError(f"Unsupported input archive member: {member.name}")
        for member in members:
            archive.extract(member, destination)


def verify_inputs(root):
    manifest = json.loads((root / "input-manifest.json").read_text(encoding="utf-8"))
    if (manifest.get("protocol") != EXPECTED_PROTOCOL
            or manifest.get("split_policy") != "grouped-vector-random-keep-label-conflicts"):
        raise ValueError("Uploaded SIMARGL input has the wrong protocol identity")
    for name, expected in manifest["data_sha256"].items():
        path = root / "prepared" / "simargl2021" / name
        if not path.is_file() or digest(path) != expected:
            raise ValueError(f"Uploaded prepared data hash mismatch: {name}")
    for name, expected in manifest["code_sha256"].items():
        path = root / name
        if not path.is_file() or digest(path) != expected:
            raise ValueError(f"Uploaded E1 source hash mismatch: {name}")
    print(f"Verified grouped SIMARGL data and {len(manifest['code_sha256'])} source files", flush=True)
    return manifest


def runtime_inventory():
    import numpy as np
    import pandas as pd
    import sklearn
    import tensorflow as tf
    import lightgbm

    gpus = [device.name for device in tf.config.list_physical_devices("GPU")]
    if not gpus:
        raise RuntimeError("This job requires a Colab GPU visible to TensorFlow")
    return {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__,
            "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
            "tensorflow": tf.__version__, "lightgbm": lightgbm.__version__, "gpu_devices": gpus,
            "thread_limit": THREAD_LIMIT}


def run_streaming(command, env, log_path):
    with log_path.open("a", encoding="utf-8") as log:
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, bufsize=1, env=env)
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line, end="", flush=True)
            log.write(line)
            log.flush()
        status = proc.wait()
    if status:
        raise subprocess.CalledProcessError(status, command)


def main():
    if not INPUT.is_file():
        raise SystemExit(f"Missing input archive: {INPUT}")
    if (INPUT_ROOT / "input-manifest.json").is_file():
        manifest = verify_inputs(INPUT_ROOT)
    else:
        if any(INPUT_ROOT.iterdir()) if INPUT_ROOT.exists() else False:
            raise ValueError("Refusing to adopt a nonempty input directory without its manifest")
        extract_checked(INPUT, INPUT_ROOT)
        manifest = verify_inputs(INPUT_ROOT)

    runtime = runtime_inventory()
    print(json.dumps(runtime, sort_keys=True), flush=True)
    output_root = Path(os.environ.get("XAI_SIMARGL_GROUPED_OUTPUT_ROOT", str(OUTPUT_ROOT)))
    output = output_root / "e1"
    command = [sys.executable, str(INPUT_ROOT / "Framework/e1_matrix.py"),
               "--simargl2021", str(INPUT_ROOT / "prepared/simargl2021"),
               "--out", str(output), "--models",
               *os.environ.get("XAI_SIMARGL_GROUPED_MODELS", "lgbm rf ada knn mlp dnn svm").split(),
               "--seeds", *os.environ.get("XAI_SIMARGL_GROUPED_SEEDS", "42 43 44 45 46").split(),
               "--max-fpr", os.environ.get("XAI_SIMARGL_GROUPED_MAX_FPR", "0.01"),
               "--max-epochs", os.environ.get("XAI_SIMARGL_GROUPED_MAX_EPOCHS", "30"),
               "--patience", os.environ.get("XAI_SIMARGL_GROUPED_PATIENCE", "5")]
    thread_value = str(THREAD_LIMIT)
    env = dict(os.environ, OMP_NUM_THREADS=thread_value, OPENBLAS_NUM_THREADS=thread_value,
               MKL_NUM_THREADS=thread_value, TF_NUM_INTEROP_THREADS="1",
               TF_NUM_INTRAOP_THREADS=thread_value)
    output_root.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    run_streaming(command, env, output_root / "e1.log")
    manifest_path = output / "manifest.json"
    receipt = {
        "protocol": EXPECTED_PROTOCOL,
        "input_manifest_sha256": digest(INPUT_ROOT / "input-manifest.json"),
        "result_manifest_sha256": digest(manifest_path),
        "runtime": runtime,
        "elapsed_seconds": time.perf_counter() - start,
        "e1_output": str(output),
    }
    (output_root / "run-receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    result_archive = output_root.with_name(f"{output_root.name}-results.tar.gz")
    with tarfile.open(result_archive, "w:gz") as archive:
        archive.add(output_root, arcname=output_root.name)
    print(f"E1 complete: {result_archive} ({result_archive.stat().st_size} bytes)", flush=True)


if __name__ == "__main__":
    main()
