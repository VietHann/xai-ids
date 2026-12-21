"""E8 (optional, P7): UNSW-NB15 10-class multiclass with LightGBM, 5 seeds.

SOURCE CAVEAT (must be read with the results):
- Data is the Hugging Face mirror wwydmanski/UNSW-NB15 (a derivative of the Kaggle dhoogla/unswnb15 upload),
  converted once from parquet to CSV.
  It is NOT verified against the official UNSW-NB15 files; no official checksum could be fetched on 21/12/2026
  (research.unsw.edu.au returned 503).
- In the mirror, train.parquet has 82,332 rows and test.parquet has 175,341 rows. The official sizes are
  training-set 175,341 and testing-set 82,332, so the mirror file names are swapped relative to the official split.
  This script uses the official sizes: test.parquet is the training set, train.parquet is the test set.

Protocol (fixed before running):
- Labels: attack_cat, 10 classes; "Normal" is the normal class.
- Features: all 34 non-label columns. proto/service/state are one-hot encoded (fit on training rows only).
  Numeric columns are MaxAbs-scaled, fit on training rows only.
- Training set: test.parquet (175,341 rows). Validation: 10% of it, stratified, seeded. Test: train.parquet (82,332 rows), scored once.
- No deduplication and no oversampling.
- Model: LightGBM multiclass, same settings as the E7 / E1 baseline (class_weight=balanced, n_estimators=1000,
  early stopping on validation multi_logloss, patience 50), seeds 42-46.
- Reports per-class support, recall, FNR, precision, F1 on test and macro-F1, per seed and as mean ± SD.

Usage (inside the Docker core image plus pyarrow):
  python Framework/e8_unsw_nb15.py --data-dir /data/unsw-nb15-wwydmanski --work-dir /work/e8-unsw-nb15-v1
  (requires the two CSVs; the parquet-to-CSV conversion is a separate one-off step with network access.)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

from prep_utils import split_scale_save  # noqa: E402
from e7_fine_cicids import per_class_metrics  # noqa: E402

LABEL = "attack_cat"
CLASS_NAMES = ["Normal", "Analysis", "Backdoor", "DoS", "Exploits", "Fuzzers",
               "Generic", "Reconnaissance", "Shellcode", "Worms"]
NORMAL_CLASS = "Normal"
CATEGORICAL = ["proto", "service", "state"]
SEEDS_DEFAULT = (42, 43, 44, 45, 46)
PROTOCOL = "e8-unsw-nb15-v1"


def load_split(data_dir: Path):
    """Return (X_train, y_train, X_test, y_test) with the official sizes; see module docstring."""
    # CSV copies made from the parquet mirror (see docs/e8-unsw-nb15.md for the one-off conversion command).
    train_df = pd.read_csv(data_dir / "train_official_175341.csv", keep_default_na=False)  # official training-set size
    test_df = pd.read_csv(data_dir / "test_official_82332.csv", keep_default_na=False)  # official testing-set size
    assert len(train_df) == 175341 and len(test_df) == 82332, (len(train_df), len(test_df))
    feats = [c for c in train_df.columns if c not in (LABEL, "label")]
    unknown = set(train_df[LABEL].astype(str).unique()) - set(CLASS_NAMES)
    if unknown:
        raise ValueError(f"Unexpected attack_cat values: {sorted(unknown)}")
    y_train = train_df[LABEL].astype(str).map({c: i for i, c in enumerate(CLASS_NAMES)}).to_numpy()
    y_test = test_df[LABEL].astype(str).map({c: i for i, c in enumerate(CLASS_NAMES)}).to_numpy()
    X_train = train_df[feats].copy()
    X_test = test_df[feats].copy()
    for c in CATEGORICAL:
        X_train[c] = X_train[c].astype(str)
        X_test[c] = X_test[c].astype(str)
    return X_train, y_train, X_test, y_test, feats


def run_seed(X_train, y_train, X_test, y_test, seed: int, out_dir: Path):
    import pickle
    import lightgbm
    from lightgbm import LGBMClassifier
    from sklearn.model_selection import train_test_split

    # Stratified validation carved from the training set only; test is untouched until the final score.
    Xtr, Xva, ytr, yva = train_test_split(X_train, y_train, test_size=0.1, stratify=y_train, random_state=seed)
    raw_split = {"train": (Xtr, ytr), "val": (Xva, yva), "test": (X_test, y_test)}
    prepared = out_dir / "prepared"
    meta = split_scale_save(
        X_train, y_train, CLASS_NAMES, str(prepared), categorical_cols=CATEGORICAL, scaler="maxabs",
        oversample="none", seed=seed, normal_class=NORMAL_CLASS, raw_split=raw_split,
        meta_extra={"dataset": "UNSW-NB15 (wwydmanski mirror, unverified)", "label": LABEL,
                    "protocol": PROTOCOL},
    )
    # Pickles are written by split_scale_save in this same run from the local mirror; they are not untrusted input.
    arts = {}
    for name in ("X_train", "Y_train", "X_val", "Y_val", "X_test", "Y_test"):
        with open(prepared / f"{name}.pkl", "rb") as fp:
            arts[name] = pickle.load(fp)

    model = LGBMClassifier(n_estimators=1000, class_weight="balanced", random_state=seed, n_jobs=-1, verbose=-1)
    model.fit(
        arts["X_train"], arts["Y_train"],
        eval_set=[(arts["X_val"], arts["Y_val"])],
        eval_metric="multi_logloss",
        callbacks=[lightgbm.early_stopping(stopping_rounds=50, verbose=False)],
    )
    best_iter = int(model.best_iteration_)
    y_pred = model.predict(arts["X_test"])
    rows, macro_f1 = per_class_metrics(arts["Y_test"], y_pred, CLASS_NAMES)
    result = {
        "seed": seed,
        "protocol": PROTOCOL,
        "model": "lgbm_multiclass_unsw10",
        "best_iteration": best_iter,
        "n_train": int(len(arts["Y_train"])),
        "n_val": int(len(arts["Y_val"])),
        "n_test": int(len(arts["Y_test"])),
        "macro_f1_test": macro_f1,
        "per_class": rows,
        "n_features_after_encoding": int(len(meta["feature_names"])),
        "lightgbm_version": lightgbm.__version__,
    }
    (out_dir / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"[E8] seed {seed}: macro-F1 test {macro_f1:.4f}, best_iter {best_iter}")
    return result


def summarize(results, out_dir: Path, source_note: str):
    rows = []
    for name in CLASS_NAMES:
        per = [next(c for c in res["per_class"] if c["class"] == name) for res in results]
        fnrs = [c["fnr"] for c in per if c["fnr"] is not None]
        f1s = [c["f1"] for c in per]
        rows.append({
            "class": name,
            "support_test_per_seed": per[0]["support_test"],
            "fnr_mean": float(np.mean(fnrs)) if fnrs else None,
            "fnr_sd": float(np.std(fnrs, ddof=1)) if len(fnrs) > 1 else None,
            "f1_mean": float(np.mean(f1s)),
            "f1_sd": float(np.std(f1s, ddof=1)) if len(f1s) > 1 else None,
        })
    macro = [res["macro_f1_test"] for res in results]
    summary = {
        "protocol": PROTOCOL,
        "source": source_note,
        "seeds": [res["seed"] for res in results],
        "macro_f1_mean": float(np.mean(macro)),
        "macro_f1_sd": float(np.std(macro, ddof=1)) if len(macro) > 1 else None,
        "per_class": rows,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    pd.DataFrame(rows).to_csv(out_dir / "per_class_summary.csv", index=False)
    return summary


def main():
    p = argparse.ArgumentParser(description="E8: UNSW-NB15 10-class LightGBM (unverified mirror).")
    p.add_argument("--data-dir", required=True)
    p.add_argument("--work-dir", required=True)
    p.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS_DEFAULT))
    args = p.parse_args()
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    X_train, y_train, X_test, y_test, _feats = load_split(Path(args.data_dir))
    counts_train = {CLASS_NAMES[i]: int(c) for i, c in enumerate(np.bincount(y_train, minlength=10))}
    counts_test = {CLASS_NAMES[i]: int(c) for i, c in enumerate(np.bincount(y_test, minlength=10))}
    print("Train counts:", counts_train)
    print("Test counts:", counts_test)
    results = []
    for seed in args.seeds:
        out = work / f"seed{seed}"
        out.mkdir(parents=True, exist_ok=True)
        results.append(run_seed(X_train, y_train, X_test, y_test, seed, out))
    summary = summarize(results, work, "wwydmanski/UNSW-NB15 (HF mirror; not verified against official files)")
    summary["train_counts"] = counts_train
    summary["test_counts"] = counts_test
    (work / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[E8] macro-F1 mean {summary['macro_f1_mean']:.4f} over {len(results)} seeds")


if __name__ == "__main__":
    main()
