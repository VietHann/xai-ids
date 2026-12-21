"""E7 (optional, P7): fine-grained CICIDS-2017 multiclass with the 15 raw attack labels.

Protocol (fixed before running):
- Same 8 CICIDS-2017 CSVs, same `top` 15-feature set, same cleaning as the 7-group baseline
  (non-finite and unlabeled rows dropped, exact duplicates dropped).
- Labels: the 15 raw labels, kept separate (Web Attack split into Brute Force / XSS / Sql Injection).
- Same seeded row split (70/10/20 by stratified rows) and MaxAbs scaler fitted on train only, via
  Framework/prep_utils.split_scale_save. No oversampling.
- Model: LightGBM multiclass with the same settings as the E1/P0 LightGBM baseline
  (class_weight=balanced, n_estimators=1000, early stopping on validation multi_logloss, patience 50).
- Thresholds are not tuned. The test split is only scored once per seed.
- Reports per-class support, recall, FNR, precision, F1 on test, and macro-F1, per seed and as mean ± SD.

Usage (inside the Docker core image):
  python Framework/e7_fine_cicids.py --raw-dir /data/cicids-2017 --work-dir /work/e7 --seeds 42 43 44 45 46
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

from prep_utils import split_scale_save  # noqa: E402

TOP_FEATURES = [
    "Packet Length Std", "Total Length of Bwd Packets", "Subflow Bwd Bytes", "Destination Port",
    "Packet Length Variance", "Bwd Packet Length Mean", "Avg Bwd Segment Size", "Bwd Packet Length Max",
    "Init_Win_bytes_backward", "Total Length of Fwd Packets", "Subflow Fwd Bytes", "Init_Win_bytes_forward",
    "Average Packet Size", "Packet Length Mean", "Max Packet Length",
]

CLASS_NAMES = [
    "BENIGN", "DoS Hulk", "DoS GoldenEye", "DoS slowloris", "DoS Slowhttptest", "DDoS", "PortScan",
    "FTP-Patator", "SSH-Patator", "Bot", "Web Attack Brute Force", "Web Attack XSS",
    "Web Attack Sql Injection", "Infiltration", "Heartbleed",
]
NORMAL_CLASS = "BENIGN"
SEEDS_DEFAULT = (42, 43, 44, 45, 46)


def map_fine_label(raw: str):
    """Map a raw CICIDS label to one of the 15 fine classes; None for anything else.

    Raw Web Attack labels contain a mis-encoded dash (e.g. "Web Attack \\x96 XSS"), so match on suffix.
    """
    s = str(raw).strip()
    if s in CLASS_NAMES:
        return s
    if s.startswith("Web Attack"):
        tail = s.replace("\x96", "-").replace("\x97", "-").split("-")[-1].strip().lower()
        if tail.endswith("brute force"):
            return "Web Attack Brute Force"
        if tail.endswith("xss"):
            return "Web Attack XSS"
        if tail.endswith("sql injection"):
            return "Web Attack Sql Injection"
    return None


def load_fine_rows(raw_dir: str, features):
    import glob

    files = sorted(glob.glob(os.path.join(raw_dir, "*.pcap_ISCX.csv")))
    if len(files) != 8:
        print(f"[WARN] Expected 8 CICIDS-2017 CSV files, found {len(files)} in {raw_dir}")
    if not files:
        raise FileNotFoundError(f"No *.pcap_ISCX.csv under {raw_dir}")
    wanted = set(features) | {"Label"}
    frames = []
    for f in files:
        df = pd.read_csv(f, encoding="latin-1", low_memory=False, usecols=lambda c: c.strip() in wanted)
        df.columns = [c.strip() for c in df.columns]
        df = df.loc[:, ~df.columns.duplicated()]
        missing = wanted - set(df.columns)
        if missing:
            raise ValueError(f"{os.path.basename(f)} is missing columns: {sorted(missing)}")
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def clean_fine(raw_dir: str, features):
    df = load_fine_rows(raw_dir, features)
    n0 = len(df)
    df["Label"] = df["Label"].map(map_fine_label)
    n_unlabelled = int(df["Label"].isna().sum())
    df = df.dropna(subset=["Label"])
    X = df[features].apply(pd.to_numeric, errors="coerce").astype(np.float64)
    finite = np.isfinite(X.to_numpy()).all(axis=1)
    n_nonfinite = int((~finite).sum())
    X, labels = X[finite], df["Label"][finite]
    data = X.assign(Label=labels.to_numpy()).drop_duplicates()
    n_dupes = len(X) - len(data)
    print(
        f"Rows: {n0:,} raw | {n_unlabelled:,} outside the 15 labels or blank | {n_nonfinite:,} inf/NaN dropped | "
        f"{n_dupes:,} exact duplicates dropped | {len(data):,} remaining"
    )
    y = data["Label"].map({c: i for i, c in enumerate(CLASS_NAMES)}).to_numpy()
    X = data[features].reset_index(drop=True)
    return X, y, {
        "rows_raw": int(n0),
        "rows_unlabelled_or_outside_15": n_unlabelled,
        "rows_nonfinite_dropped": n_nonfinite,
        "rows_exact_duplicates_dropped": int(n_dupes),
        "rows_remaining": int(len(data)),
    }


def per_class_metrics(y_true, y_pred, class_names=None):
    from sklearn.metrics import f1_score, precision_recall_fscore_support

    class_names = CLASS_NAMES if class_names is None else class_names
    labels = list(range(len(class_names)))
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=labels, zero_division=0)
    rows = []
    for i, name in enumerate(class_names):
        rows.append({
            "class": name,
            "support_test": int(s[i]),
            "precision": float(p[i]),
            "recall": float(r[i]),
            "fnr": float(1.0 - r[i]) if s[i] > 0 else None,
            "f1": float(f[i]),
        })
    macro_f1 = float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    return rows, macro_f1


def run_seed(X, y, seed, out_dir: Path):
    import lightgbm
    from lightgbm import LGBMClassifier
    import pickle

    prepared = out_dir / "prepared"
    meta = split_scale_save(
        X, y, CLASS_NAMES, str(prepared), test_size=0.3, val_size=0.1, scaler="maxabs", oversample="none",
        seed=seed, normal_class=NORMAL_CLASS,
        meta_extra={"dataset": "CICIDS-2017", "label_granularity": "fine15", "feature_set": "top",
                    "protocol": "e7-fine15-v1"},
    )
    arts = {}
    # Pickles are written by split_scale_save in this same run from the local CICIDS CSVs; they are not untrusted input.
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
    rows, macro_f1 = per_class_metrics(arts["Y_test"], y_pred)
    result = {
        "seed": seed,
        "model": "lgbm_multiclass_fine15",
        "best_iteration": best_iter,
        "n_train": int(len(arts["Y_train"])),
        "n_val": int(len(arts["Y_val"])),
        "n_test": int(len(arts["Y_test"])),
        "macro_f1_test": macro_f1,
        "per_class": rows,
        "prepared_meta": {k: meta[k] for k in ("n_train", "n_val", "n_test", "scaler", "oversample")},
        "lightgbm_version": lightgbm.__version__,
    }
    (out_dir / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"[E7] seed {seed}: macro-F1 test {macro_f1:.4f}, best_iter {best_iter}")
    return result


def summarize(results, out_dir: Path, clean_info):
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
        "protocol": "e7-fine15-v1",
        "seeds": [res["seed"] for res in results],
        "macro_f1_mean": float(np.mean(macro)),
        "macro_f1_sd": float(np.std(macro, ddof=1)) if len(macro) > 1 else None,
        "clean_info": clean_info,
        "per_class": rows,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    pd.DataFrame(rows).to_csv(out_dir / "per_class_summary.csv", index=False)
    return summary


def main():
    p = argparse.ArgumentParser(description="E7: fine-grained 15-label CICIDS-2017 LightGBM.")
    p.add_argument("--raw-dir", required=True)
    p.add_argument("--work-dir", required=True)
    p.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS_DEFAULT))
    args = p.parse_args()

    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    X, y, clean_info = clean_fine(args.raw_dir, TOP_FEATURES)
    counts = {CLASS_NAMES[i]: int(c) for i, c in enumerate(np.bincount(y, minlength=len(CLASS_NAMES)))}
    print("Class counts after cleaning:", counts)
    clean_info["class_counts"] = counts

    results = []
    for seed in args.seeds:
        out = work / f"seed{seed}"
        out.mkdir(parents=True, exist_ok=True)
        results.append(run_seed(X, y, seed, out))
    summary = summarize(results, work, clean_info)
    print(f"[E7] macro-F1 mean {summary['macro_f1_mean']:.4f} over {len(results)} seeds")


if __name__ == "__main__":
    main()
