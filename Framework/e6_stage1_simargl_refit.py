"""Rebuild and E1-verify SIMARGL public-LABEL Stage 1 models outside the XAI process."""
import os

# Keep LightGBM/sklearn in a short-lived CPU-only process before the parent loads Torch.
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "LOKY_MAX_CPU_COUNT"):
    os.environ[key] = "1"

import argparse
import json
from pathlib import Path
import sys
import tempfile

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
    if out.exists() and any(out.iterdir()):
        parser.error("Rebuild output must be new or empty; choose an isolated path")
    out.mkdir(parents=True, exist_ok=True)
    atomic_json(out / "manifest.json", manifest)
    from All_models import load_artifacts
    arrays = load_artifacts(args.prepared_dir)
    for seed in args.model_seeds:
        print(f"Rebuilding E1-verified LightGBM seed {seed}", flush=True)
        with threadpool_limits(limits=1):
            model, p_val, p_test, threshold, parity = reconstruct_simargl_seed(
                seed, arrays, e1_receipts[seed])
        seed_dir = out / f"seed{seed}"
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
