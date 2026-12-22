"""k-Means SMOTE tuning for Stage 2 (attack-only), selected on VALIDATION only.

Protocol (fixed before running; see docs/tabnet-tuning-protocol.md, section k-Means SMOTE):
- TabNet hyperparameters are FIXED to the configuration chosen by tabnet_tuning.py (best.json), so only the
  resampler changes between trials.
- Grid (6 configs): kmeans_clusters in {50, 100, 200} x k_neighbors in {2, 5}. The default 100 / 2 is included.
- Resampling is applied to the Stage 2 training split only (prep_utils.resample_attacks). Validation is not resampled.
- Selection: highest validation macro-F1; ties go to fewer clusters, then smaller k_neighbors.
- The test split is never loaded by this script.
- Output: trials.json (every config) and best.json (the selected resampler settings).

Usage:
  python Framework/kmeans_smote_tuning.py --data-dir DIR --out-dir DIR --tabnet-config best.json --seed 42 --device cpu
"""
from __future__ import annotations

import argparse
import itertools
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

GRID = {"kmeans_clusters": [50, 100, 200], "k_neighbors": [2, 5]}


def grid_configs():
    keys = list(GRID)
    for values in itertools.product(*(GRID[k] for k in keys)):
        yield dict(zip(keys, values))


def macro_f1(y_true, y_pred, n_classes):
    from sklearn.metrics import f1_score
    return float(f1_score(y_true, y_pred, labels=list(range(n_classes)), average="macro", zero_division=0))


def main():
    from stage2 import attack_subset, stage2_labels
    from All_models import load_dataset_meta
    from prep_utils import resample_attacks
    from tabnet_model import TabNetModel
    from stage2 import load_tabnet_hyperparameters

    p = argparse.ArgumentParser(description="k-Means SMOTE tuning for Stage 2 on validation only.")
    p.add_argument("--data-dir", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--tabnet-config", required=True, help="best.json from tabnet_tuning.py (fixed TabNet settings).")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = p.parse_args()

    tabnet_cfg = load_tabnet_hyperparameters(args.tabnet_config)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    class_names, normal_index = load_dataset_meta(args.data_dir)
    original_ids, attack_names, _ = stage2_labels(class_names, normal_index, False)

    # Only train and validation are read. The test pickles are never opened by this script.
    # Pickle is safe here: these are the project's own preprocessing outputs (trusted local artifacts),
    # loaded exactly as All_models.load_artifacts does.
    def load(name):
        with open(Path(args.data_dir) / name, "rb") as f:
            return pickle.load(f)

    def labels(name):
        y = np.asarray(load(name))
        return np.argmax(y, axis=1) if y.ndim == 2 else y

    X_train, y_train = load("X_train.pkl"), labels("Y_train.pkl")
    X_val, y_val = load("X_val.pkl"), labels("Y_val.pkl")
    X_train, y_train = attack_subset(X_train, y_train, normal_index, original_ids)
    X_val, y_val = attack_subset(X_val, y_val, normal_index, original_ids)
    n_classes = len(attack_names)
    print(f"Stage 2 classes: {attack_names}; train={len(y_train)}, val={len(y_val)}; TabNet fixed: {tabnet_cfg}")

    from tuning_identity import tuning_identity
    identity = tuning_identity(__file__, args.data_dir, args.seed, args.device, GRID, {"tabnet": tabnet_cfg})
    if (out / "trials.json").is_file():
        raise SystemExit("--out-dir already has trials.json; use a new directory")
    trials = []
    for i, cfg in enumerate(grid_configs(), 1):
        t0 = time.time()
        X_res, y_res, _, log = resample_attacks(X_train, y_train, "kmeans_smote", args.seed,
                                                kmeans_clusters=cfg["kmeans_clusters"],
                                                k_neighbors=cfg["k_neighbors"])
        methods = sorted({e["method_used"] for e in log})
        model = TabNetModel(seed=args.seed, device=args.device, **tabnet_cfg)
        model.fit(X_res, y_res, X_val, y_val)
        pred = np.asarray(model.predict_proba(X_val)).argmax(axis=1)
        score = macro_f1(y_val, pred, n_classes)
        trial = {"trial": i, "config": cfg, "val_macro_f1": score, "methods_used": methods,
                 "n_train_after_resampling": int(len(y_res)),
                 "fallback_reasons": [e["fallback_reason"] for e in log if e["fallback_reason"]],
                 "best_epoch": model.training_info_.get("best_epoch"),
                 "seconds": round(time.time() - t0, 2)}
        trials.append(trial)
        print(f"[{i}/{len(list(grid_configs()))}] {cfg} -> val macro-F1 {score:.4f} methods={methods} "
              f"({trial['seconds']}s)", flush=True)
        (out / "trials.json").write_text(json.dumps({"seed": args.seed, "data_dir": args.data_dir,
                                                     "identity": identity, "tabnet": tabnet_cfg, "trials": trials}, indent=2),
                                         encoding="utf-8")

    # Ties: fewer clusters, then smaller k_neighbors (as written in the protocol).
    best = max(trials, key=lambda t: (t["val_macro_f1"], -t["config"]["kmeans_clusters"],
                                      -t["config"]["k_neighbors"]))
    (out / "best.json").write_text(json.dumps({"seed": args.seed, "selected_on": "validation macro-F1",
                                               "identity": identity, "tabnet": tabnet_cfg, "best": best}, indent=2), encoding="utf-8")
    print(f"Selected: {best['config']} with val macro-F1 {best['val_macro_f1']:.4f}")


if __name__ == "__main__":
    main()
