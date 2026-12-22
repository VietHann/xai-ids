"""TabNet hyperparameter tuning for Stage 2 (attack-only), selected on VALIDATION only.

Protocol (fixed before running; see docs/tabnet-tuning-protocol.md):
- Input: the prepared dataset directory (meta.json, X_*.pkl, Y_*.pkl) of one seed. Stage 2 takes attack rows only,
  using the same label mapping as Framework/stage2.py. No resampling (resample=none).
- Grid (24 configs): n_d = n_a in {8, 16, 32}; n_steps in {3, 5}; lambda_sparse in {1e-3, 1e-4};
  learning_rate in {2e-2, 1e-2}. gamma stays at the default 1.3 and batch sizes stay at the defaults.
- Each config trains on train, early-stops on validation log-loss (as in TabNetModel), then is scored on validation.
- Selection: highest validation macro-F1. The test split is never loaded by this script.
- Output: trials.json (every config and its validation metrics) and best.json (the selected config).

Usage:
  python Framework/tabnet_tuning.py --data-dir DIR --out-dir DIR --seed 42 --device cuda|cpu
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

GRID = {
    "n_d": [8, 16, 32],
    "n_steps": [3, 5],
    "lambda_sparse": [1e-3, 1e-4],
    "learning_rate": [2e-2, 1e-2],
}


def grid_configs():
    keys = list(GRID)
    for values in itertools.product(*(GRID[k] for k in keys)):
        cfg = dict(zip(keys, values))
        cfg["n_a"] = cfg["n_d"]  # n_a tied to n_d, as in the search space above
        yield cfg


def macro_f1(y_true, y_pred, n_classes):
    from sklearn.metrics import f1_score
    return float(f1_score(y_true, y_pred, labels=list(range(n_classes)), average="macro", zero_division=0))


def main():
    from stage2 import attack_subset, stage2_labels
    from All_models import load_dataset_meta
    from tabnet_model import TabNetModel

    p = argparse.ArgumentParser(description="TabNet Stage 2 tuning on validation only.")
    p.add_argument("--data-dir", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    p.add_argument("--resume", action="store_true",
                   help="Continue from an existing trials.json in --out-dir; finished configs are not retrained.")
    args = p.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    class_names, normal_index = load_dataset_meta(args.data_dir)
    original_ids, attack_names, _ = stage2_labels(class_names, normal_index, False)
    # Only train and validation are read. The test pickles are never opened by this script.
    import pickle

    def load(name):  # same deserialization as All_models.load_artifacts
        with open(Path(args.data_dir) / name, "rb") as f:
            return pickle.load(f)

    def labels(name):
        y = np.asarray(load(name))
        return np.argmax(y, axis=1) if y.ndim == 2 else y

    X_train, y_train = load("X_train.pkl"), labels("Y_train.pkl")
    X_val_all, y_val = load("X_val.pkl"), labels("Y_val.pkl")
    X_train, y_train = attack_subset(X_train, y_train, normal_index, original_ids)
    X_val, y_val = attack_subset(X_val_all, y_val, normal_index, original_ids)
    n_classes = len(attack_names)
    print(f"Stage 2 classes: {attack_names}; train={len(y_train)}, val={len(y_val)}")

    from tuning_identity import refuse_changed, tuning_identity
    identity = tuning_identity(__file__, args.data_dir, args.seed, args.device, GRID)
    if (out / "trials.json").is_file() and not args.resume:
        raise SystemExit("--out-dir already has trials.json; pass --resume or use a new directory")
    trials = []
    done = {}
    if args.resume and (out / "trials.json").is_file():
        previous = json.loads((out / "trials.json").read_text(encoding="utf-8"))
        refuse_changed(previous.get("identity"), identity)
        trials = previous["trials"]
        done = {json.dumps(t["config"], sort_keys=True): t for t in trials}
        print(f"Resuming: {len(done)} finished configs will be kept as recorded")
    for i, cfg in enumerate(grid_configs(), 1):
        if json.dumps(cfg, sort_keys=True) in done:
            continue
        t0 = time.time()
        model = TabNetModel(seed=args.seed, device=args.device, **cfg)
        model.fit(X_train, y_train, X_val, y_val)
        proba = model.predict_proba(X_val)
        pred = np.asarray(proba).argmax(axis=1)
        score = macro_f1(y_val, pred, n_classes)
        trial = {"trial": i, "config": cfg, "val_macro_f1": score,
                 "best_epoch": model.training_info_.get("best_epoch"),
                 "seconds": round(time.time() - t0, 2)}
        trials.append(trial)
        print(f"[{i:02d}/24] {cfg} -> val macro-F1 {score:.4f} ({trial['seconds']}s)")
        (out / "trials.json").write_text(json.dumps({"seed": args.seed, "data_dir": args.data_dir,
                                                     "identity": identity, "trials": trials}, indent=2), encoding="utf-8")

    # Ties on validation macro-F1 go to the smaller n_d, as stated in docs/tabnet-tuning-protocol.md.
    best = max(trials, key=lambda t: (t["val_macro_f1"], -t["config"]["n_d"]))
    (out / "best.json").write_text(json.dumps({"seed": args.seed, "selected_on": "validation macro-F1",
                                               "identity": identity,
                                               "best": best}, indent=2), encoding="utf-8")
    print(f"Selected: {best['config']} with val macro-F1 {best['val_macro_f1']:.4f}")


if __name__ == "__main__":
    main()
