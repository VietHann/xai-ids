#!/usr/bin/env python3
"""Verify the five locked CICIDS2017 E1/E2 source models and replay parity."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Framework.cicids2018_two_stage_transfer import (
    CLASS_NAMES,
    SEEDS,
    SOURCE_FEATURES,
    _verified_stage2,
    sha256_file,
)
from Framework.tabnet_model import TabNetModel


def write_exclusive(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                     delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(payload, handle, sort_keys=True, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def run(run_root: Path, out: Path) -> dict:
    run_root, out = Path(run_root), Path(out)
    if out.exists():
        raise FileExistsError(f"Refusing to overwrite source replay receipt: {out}")
    source_meta_path = run_root / "cic-seed42/prepared/meta.json"
    source_meta = json.loads(source_meta_path.read_text(encoding="utf-8"))
    if (source_meta.get("dataset") != "CICIDS-2017"
            or source_meta.get("class_names") != list(CLASS_NAMES)
            or source_meta.get("feature_names") != list(SOURCE_FEATURES)):
        raise ValueError("CICIDS2017 E1/E2 source metadata differs from the transfer protocol")
    seeds = {}
    for seed in SEEDS:
        run_dir = run_root / f"cic-seed{seed}"
        x = pd.read_pickle(run_dir / "prepared/X_test.pkl")
        y = np.asarray(pd.read_pickle(run_dir / "prepared/Y_test.pkl"))
        if list(x.columns) != list(SOURCE_FEATURES) or y.shape != (len(x),):
            raise ValueError(f"Source test input shape/feature order mismatch for seed {seed}")
        stage1_dir = run_dir / f"experiment/cicids-2017/stage1/seed{seed}"
        bundle = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
        for relative, expected in bundle.get("files", {}).items():
            path = run_dir / relative
            if not path.is_file() or sha256_file(path) != expected:
                raise ValueError(f"E1 source artifact hash mismatch, seed {seed}: {relative}")
        stage1 = joblib.load(stage1_dir / "model.joblib")
        saved_p = np.load(stage1_dir / "p_attack_test.npy", allow_pickle=False)
        replay_p = np.asarray(stage1.predict_proba(x)[:, 1], dtype=np.float64)
        if (saved_p.shape != replay_p.shape or not np.isfinite(replay_p).all()
                or not np.array_equal(saved_p, replay_p)):
            raise ValueError(f"E1 seed {seed} source test probabilities do not replay bitwise")

        model_path, complete = _verified_stage2(run_root, seed, source_meta, SOURCE_FEATURES)
        attack = y != 0
        if not attack.any():
            raise ValueError(f"No source attacks available for Stage 2 parity, seed {seed}")
        model = TabNetModel.load(model_path, device="cpu")
        saved_q = np.load(model_path.parent / "test_proba.npy", allow_pickle=False)
        replay_q = np.asarray(model.predict_proba(x.iloc[np.flatnonzero(attack)]), dtype=np.float64)
        if (saved_q.shape != replay_q.shape or not np.isfinite(replay_q).all()
                or not np.allclose(saved_q, replay_q, rtol=1e-5, atol=1e-7)):
            raise ValueError(f"E2 seed {seed} source test probabilities fail replay parity")
        seeds[str(seed)] = {
            "stage1_test_rows": len(x),
            "stage1_model_sha256": sha256_file(stage1_dir / "model.joblib"),
            "stage1_saved_probability_sha256": sha256_file(stage1_dir / "p_attack_test.npy"),
            "stage1_replay_max_abs_delta": float(np.max(np.abs(saved_p - replay_p))),
            "stage2_attack_test_rows": int(attack.sum()),
            "stage2_model_sha256": sha256_file(model_path),
            "stage2_completion_receipt_sha256": sha256_file(
                run_dir / f"experiment/cicids-2017/tabnet_kmeans_smote/seed{seed}/complete.json"),
            "stage2_training_code_commit": (
                "b06994b0f842c01b84e6527c46e807d39353c933" if seed == 42
                else "9509ade4f70dc232106faef7386d80f1871054c7"),
            "stage2_saved_probability_sha256": sha256_file(model_path.parent / "test_proba.npy"),
            "stage2_replay_max_abs_delta": float(np.max(np.abs(saved_q - replay_q))),
            "stage2_source_code_sha256": complete["binding"]["code_sha256"],
        }
        print(f"[SOURCE] seed={seed} E1=bitwise E2=max_abs_delta={seeds[str(seed)]['stage2_replay_max_abs_delta']:.3g}",
              flush=True)
    receipt = {
        "schema_version": 1,
        "audit": "cicids2017-e1-e2-source-model-replay-for-cicids2018-transfer",
        "source_meta_sha256": sha256_file(source_meta_path),
        "seeds": seeds,
        "model_loaded_target_data": False,
        "target_scores_computed": False,
        "note": "E1 probabilities replay bitwise; E2 TabNet probabilities match the saved source test outputs within stated tolerance.",
    }
    receipt["receipt_sha256"] = hashlib.sha256(
        json.dumps(receipt, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()
    write_exclusive(out, receipt)
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.run_root, args.out)
    print(json.dumps({"seeds": len(result["seeds"]), "out": str(args.out),
                      "receipt_sha256": result["receipt_sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()
