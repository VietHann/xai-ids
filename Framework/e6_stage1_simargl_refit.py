"""Rebuild and E1-verify SIMARGL public-LABEL Stage 1 models outside the XAI process."""
import os

# Keep LightGBM/sklearn in a short-lived CPU-only process before the parent loads Torch.
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "LOKY_MAX_CPU_COUNT"):
    os.environ[key] = "1"

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from datetime import datetime, timezone
import uuid

import joblib
import numpy as np
from importlib.metadata import version
from threadpoolctl import threadpool_limits

from e6_stage1_real_neighbors import (SIMARGL_SEEDS, reconstruct_simargl_seed,
                                     verify_simargl_inputs)
from threshold_audit import file_sha256


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temp, path)


def atomic_npy(path, values):
    path = Path(path)
    temp = path.with_name(path.name + ".tmp")
    with temp.open("wb") as stream:
        np.save(stream, np.asarray(values, dtype="<f8"), allow_pickle=False)
    os.replace(temp, path)


def _regular_file(path):
    path = Path(path)
    return path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1


def seed_receipt_matches(seed_dir, seed, manifest):
    """Reuse only a complete refit seed bound to the exact E1/input identity."""
    seed_dir = Path(seed_dir)
    receipt_path = seed_dir / "receipt.json"
    model_path, val_path, test_path = (seed_dir / name for name in (
        "model.joblib", "p_attack_val.npy", "p_attack_test.npy"))
    if (seed_dir.is_symlink() or not seed_dir.is_dir()
            or not all(_regular_file(path) for path in (receipt_path, model_path, val_path, test_path))):
        return False
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        return (
            receipt.get("dataset") == "RoEduNet-SIMARGL2021"
            and receipt.get("source_schema") == "public-LABEL"
            and receipt.get("seed") == seed
            and receipt.get("input_sha256") == manifest["input_sha256"]
            and receipt.get("e1_manifest_sha256") == manifest["e1_manifest_sha256"]
            and receipt.get("e1_receipt_sha256") == manifest["e1_receipt_sha256"][str(seed)]
            and receipt.get("model_sha256") == file_sha256(model_path)
            and receipt.get("p_attack_val_sha256") == file_sha256(val_path)
            and receipt.get("p_attack_test_sha256") == file_sha256(test_path)
        )
    except (OSError, ValueError, KeyError, json.JSONDecodeError):
        return False


def prepare_output(out, manifest):
    """Create or validate a resumable directory; reject a different run identity."""
    out = Path(out)
    if out.is_symlink():
        raise ValueError("Rebuild output must not be a symlink")
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    if manifest_path.exists():
        if not _regular_file(manifest_path):
            raise ValueError("Rebuild manifest must be a regular, unlinked file")
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("Existing rebuild manifest is invalid; preserve it and choose a new output") from exc
        if existing != manifest:
            raise ValueError("Rebuild identity differs; preserve existing output and choose a new path")
    elif any(out.iterdir()):
        raise ValueError("Nonempty rebuild output has no manifest; preserve it and choose a new path")
    else:
        atomic_json(manifest_path, manifest)
    return out


def preserve_incomplete_seed(seed_dir):
    seed_dir = Path(seed_dir)
    recovery = seed_dir.parent / ".recovery"
    recovery.mkdir(exist_ok=True)
    if recovery.is_symlink() or not recovery.is_dir():
        raise ValueError("Rebuild recovery path must be a real directory")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    target = recovery / f"{seed_dir.name}-{stamp}-{uuid.uuid4().hex[:8]}"
    os.replace(seed_dir, target)
    print(f"Preserved incomplete refit seed at {target}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared-dir", type=Path, required=True)
    parser.add_argument("--e1-results", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model-seeds", type=int, nargs="+", default=SIMARGL_SEEDS)
    args = parser.parse_args()
    if args.model_seeds != SIMARGL_SEEDS:
        parser.error("SIMARGL E6 requires the locked E1 model seed list 42–46")

    meta, data_hashes, e1_manifest_hash, e1_receipts, e1_receipt_hashes = verify_simargl_inputs(
        args.prepared_dir, args.e1_results, args.model_seeds)
    script_dir = Path(__file__).resolve().parent
    source_hashes = {name: file_sha256(script_dir / name) for name in (
        "e6_stage1_real_neighbors.py", "e6_stage1_simargl_refit.py", "e1_stage1_bench.py",
        "All_models.py", "threshold_audit.py", "e6_explanation_audit.py", "e6_real_neighbors.py")}
    manifest = {
        "dataset": "RoEduNet-SIMARGL2021", "source_schema": "public-LABEL",
        "split_policy": meta["split_policy"], "split_seed": meta["split_seed"],
        "class_names": meta["class_names"], "normal_class": meta["normal_class"],
        "model": "lgbm", "model_seeds": args.model_seeds,
        "input_sha256": data_hashes, "e1_manifest_sha256": e1_manifest_hash,
        "e1_receipt_sha256": e1_receipt_hashes, "source_files_sha256": source_hashes,
        "versions": {name: version(name) for name in ("numpy", "pandas", "scikit-learn", "lightgbm")},
    }
    out = args.out.resolve()
    try:
        prepare_output(out, manifest)
    except ValueError as error:
        parser.error(str(error))
    from All_models import load_artifacts
    arrays = load_artifacts(args.prepared_dir)
    for seed in args.model_seeds:
        seed_dir = out / f"seed{seed}"
        if seed_receipt_matches(seed_dir, seed, manifest):
            print(f"Reusing verified E1 refit seed {seed}", flush=True)
            continue
        if seed_dir.exists() or seed_dir.is_symlink():
            if seed_dir.is_symlink() or not seed_dir.is_dir():
                parser.error(f"Unsafe existing refit seed path: {seed_dir}")
            preserve_incomplete_seed(seed_dir)
        print(f"Rebuilding E1-verified LightGBM seed {seed}", flush=True)
        with threadpool_limits(limits=1):
            model, p_val, p_test, threshold, parity = reconstruct_simargl_seed(
                seed, arrays, e1_receipts[seed])
        seed_dir.mkdir(parents=True, exist_ok=True)
        model_path, val_path, test_path = (seed_dir / name for name in (
            "model.joblib", "p_attack_val.npy", "p_attack_test.npy"))
        with tempfile.NamedTemporaryFile(dir=seed_dir, prefix="model-", suffix=".tmp", delete=False) as f:
            temp_model = Path(f.name)
        try:
            joblib.dump(model, temp_model)
            os.replace(temp_model, model_path)
        finally:
            temp_model.unlink(missing_ok=True)
        atomic_npy(val_path, p_val)
        atomic_npy(test_path, p_test)
        receipt = {
            "dataset": "RoEduNet-SIMARGL2021", "source_schema": "public-LABEL", "seed": seed,
            "input_sha256": data_hashes, "e1_manifest_sha256": e1_manifest_hash,
            "e1_receipt_sha256": e1_receipt_hashes[str(seed)], "e1_parity": parity,
            "model_sha256": file_sha256(model_path), "p_attack_val_sha256": file_sha256(val_path),
            "p_attack_test_sha256": file_sha256(test_path),
            "threshold": threshold, "training_info": parity["training_info"],
        }
        atomic_json(seed_dir / "receipt.json", receipt)
    print(json.dumps({"rebuilt_seeds": args.model_seeds, "manifest": str(out / "manifest.json")},
                     allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
