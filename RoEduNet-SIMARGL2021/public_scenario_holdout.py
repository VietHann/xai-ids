"""Supplemental SIMARGL2021 attack-scenario holdout for binary Stage 1.

Train uses part 1 plus the R-U-Dead-Yet window in part 2. Validation uses
part 3, and test uses the later Slowloris window in part 2. Feature vectors
seen in an earlier split are removed without consulting labels. This is a
within-archive scenario holdout, not an independent capture holdout.
"""
import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import random
import sys
import time
import zipfile

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import MaxAbsScaler, OneHotEncoder

from public_archive_audit import CLASSES, LABELS, NUMERIC, TOP_FEATURES
sys.path.insert(0, str(Path(__file__).parents[1] / "Framework"))
from public_forward_stage1 import collapse, normalize, weighted_metrics
from All_models import build_and_train_model
from threshold_audit import select_threshold

PROTO, HASH, LABEL, COUNT = "PROTOCOL_MAP", "_vector_hash", "_label", "_count"
RUDY = (1618223404, 1618233285)
SLOWLORIS = (1618236901, 1618247699)
PROTOCOL = "simargl2021-public-capture-scenario-supplement-v1"


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_part(zf, member, selection):
    cols = [*TOP_FEATURES, "LABEL", "FLOW_START_SEC"]
    blocks, raw_labels = [], Counter()
    with zf.open(member) as raw:
        for chunk in pd.read_csv(raw, usecols=cols, chunksize=250_000,
                                 dtype={"LABEL": "string", PROTO: "string"}, low_memory=False):
            label = chunk["LABEL"].fillna("").str.strip()
            ts = pd.to_numeric(chunk["FLOW_START_SEC"], errors="coerce").to_numpy(dtype=np.float64)
            if selection == "all":
                mask = np.ones(len(chunk), dtype=bool)
            elif selection == "rudy":
                mask = ((ts >= RUDY[0]) & (ts <= RUDY[1])
                        & label.isin(["Normal flow", "Denial of Service R-U-Dead-Yet"]).to_numpy())
            elif selection == "slowloris":
                mask = ((ts >= SLOWLORIS[0]) & (ts <= SLOWLORIS[1])
                        & label.isin(["Normal flow", "Denial of Service Slowloris"]).to_numpy())
            else:
                raise ValueError(selection)
            selected = chunk.loc[mask]
            raw_labels.update(selected["LABEL"].fillna("").str.strip().value_counts().to_dict())
            if len(selected):
                blocks.append(collapse(normalize(selected)))
    if not blocks:
        raise ValueError(f"No selected rows for {member}/{selection}")
    return collapse(pd.concat(blocks, ignore_index=True)), dict(raw_labels)


def support(frame):
    binary = frame.assign(_binary=frame[LABEL].ne(0).astype(np.int8))
    conflicts = int((binary.groupby(HASH)["_binary"].nunique() > 1).sum())
    classes = {}
    for i, name in enumerate(CLASSES):
        q = frame[frame[LABEL] == i]
        classes[name] = {"unique_pairs": int(len(q)), "unique_vectors": int(q[HASH].nunique()),
                         "source_rows": int(q[COUNT].sum())}
    return {"unique_pairs": int(len(frame)), "unique_vectors": int(frame[HASH].nunique()),
            "source_rows": int(frame[COUNT].sum()), "binary_conflict_vectors": conflicts,
            "classes": classes}


def transform(train, *others):
    scaler = MaxAbsScaler().fit(train[NUMERIC])
    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=np.float32).fit(train[[PROTO]])
    names = [*NUMERIC, *encoder.get_feature_names_out([PROTO])]
    frames = []
    for frame in (train, *others):
        x = np.column_stack([scaler.transform(frame[NUMERIC]), encoder.transform(frame[[PROTO]])])
        frames.append(pd.DataFrame(x, columns=names))
    return frames


def metrics(y, probability, threshold, weights):
    y = np.asarray(y, dtype=np.int8)
    p = np.asarray(probability, dtype=np.float64)
    w = np.asarray(weights, dtype=np.int64)
    pred = p >= threshold
    normal, attack = y == 0, y == 1
    fp, fn = int(w[normal & pred].sum()), int(w[attack & ~pred].sum())
    tn, tp = int(w[normal & ~pred].sum()), int(w[attack & pred].sum())
    return {"n_normal_source_rows": tn + fp, "n_attack_source_rows": tp + fn,
            "tn": tn, "fp": fp, "fn": fn, "tp": tp,
            "fpr": fp / (fp + tn), "fnr": fn / (fn + tp),
            "recall": tp / (tp + fn), "precision": tp / (tp + fp) if tp + fp else None,
            "f1": 2 * tp / (2 * tp + fp + fn),
            "roc_auc": float(roc_auc_score(y, p, sample_weight=w)),
            "average_precision": float(average_precision_score(y, p, sample_weight=w)),
            "unique_pair_metrics": weighted_metrics(y, p, threshold, np.ones(len(y), dtype=np.int64))}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--audit", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    a = p.parse_args()
    if len(set(a.seeds)) != len(a.seeds) or not a.seeds:
        p.error("Seeds must be non-empty and unique")
    audit = json.loads(a.audit.read_text())
    archive_hash = sha256(a.archive)
    if (archive_hash != audit["provenance"]["archive_sha256"]
            or audit["mapping"] != LABELS or audit["top_features"] != TOP_FEATURES):
        p.error("Archive hash or schema differs from the audited SIMARGL2021 public-LABEL source")
    with zipfile.ZipFile(a.archive) as zf:
        train_a, raw_part1 = read_part(zf, "dataset-part1.csv", "all")
        train_b, raw_rudy = read_part(zf, "dataset-part2.csv", "rudy")
        validation, raw_val = read_part(zf, "dataset-part3.csv", "all")
        test, raw_slow = read_part(zf, "dataset-part2.csv", "slowloris")
    train = collapse(pd.concat([train_a, train_b], ignore_index=True)).reset_index(drop=True)
    val_novel = ~np.isin(validation[HASH].to_numpy(), train[HASH].to_numpy())
    test_novel = ~np.isin(test[HASH].to_numpy(), np.union1d(train[HASH].to_numpy(), validation[HASH].to_numpy()))
    val = validation.loc[val_novel].reset_index(drop=True)
    test = test.loc[test_novel].reset_index(drop=True)
    hash_sets = [set(frame[HASH].to_numpy()) for frame in (train, val, test)]
    overlaps = {"train_validation": len(hash_sets[0] & hash_sets[1]),
                "train_test": len(hash_sets[0] & hash_sets[2]),
                "validation_test": len(hash_sets[1] & hash_sets[2])}
    if any(overlaps.values()):
        raise ValueError(f"Feature vector overlap remains after novelty filtering: {overlaps}")
    for name, frame in (("train", train), ("validation", val), ("test", test)):
        if set(frame[LABEL].ne(0).astype(int).unique()) != {0, 1}:
            raise ValueError(f"{name} does not contain both Normal and Attack vectors")
    x_train, x_val, x_test = transform(train, val, test)
    y_train = train[LABEL].ne(0).to_numpy(dtype=np.int8)
    y_val = val[LABEL].ne(0).to_numpy(dtype=np.int8)
    y_test = test[LABEL].ne(0).to_numpy(dtype=np.int8)
    out = a.out.resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"Output must be empty: {out}")
    out.mkdir(parents=True, exist_ok=True)
    code_files = [Path(__file__), Path(__file__).with_name("public_forward_stage1.py"),
                  Path(__file__).with_name("public_archive_audit.py"),
                  Path(__file__).parents[1] / "Framework/All_models.py",
                  Path(__file__).parents[1] / "Framework/threshold_audit.py"]
    runtime = {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
               "scikit_learn": version("scikit-learn"), "lightgbm": version("lightgbm"),
               "platform": platform.platform(), "threads": 2}
    manifest = {"protocol": PROTOCOL, "archive_sha256": archive_hash,
                "audit_sha256": sha256(a.audit), "code_sha256": {str(f.name): sha256(f) for f in code_files},
                "seeds": a.seeds, "threshold_policy": "validation max FPR 1%; threshold never uses test labels",
                "split_policy": "part1 + part2 R-U-Dead-Yet window train; part3 validation; part2 later Slowloris window test; label-blind feature novelty against earlier splits",
                "runtime": runtime,
                "windows_utc": {"rudy": ["2021-04-12T10:30:04Z", "2021-04-12T13:14:45Z"],
                                "slowloris": ["2021-04-12T14:15:01Z", "2021-04-12T17:14:59Z"]},
                "raw_label_counts": {"part1": raw_part1, "rudy_window": raw_rudy,
                                     "validation_part3": raw_val, "slowloris_window": raw_slow},
                "feature_hash_overlap": overlaps,
                "novel_feature_vectors_removed": {"validation": int((~val_novel).sum()),
                                                  "test": int((~test_novel).sum())},
                "support": {"train": support(train), "validation": support(val), "test": support(test)}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    start_all = time.perf_counter()
    runs = []
    for seed in a.seeds:
        random.seed(seed)
        np.random.seed(seed)
        model, name, training_info, train_seconds = build_and_train_model(
            "lgbm", x_train, y_train, x_val, y_val, n_classes=2, seed=seed)
        if name != "lgbm" or list(model.classes_) != [0, 1]:
            raise ValueError("Unexpected Stage 1 LightGBM model or probability class order")
        pv = model.predict_proba(x_val)[:, 1]
        threshold = select_threshold(y_val, pv, 0.01)
        pt = model.predict_proba(x_test)[:, 1]
        run = {"seed": seed, "threshold": threshold, "training_info": training_info,
               "train_seconds": train_seconds, "validation": metrics(y_val, pv, threshold["threshold"],
                                                                         val[COUNT].to_numpy()),
               "test": metrics(y_test, pt, threshold["threshold"], test[COUNT].to_numpy())}
        runs.append(run)
        (out / f"seed{seed}.json").write_text(json.dumps(run, indent=2, allow_nan=False) + "\n")
        print(json.dumps({"seed": seed, "threshold": threshold,
                          "test_fpr": run["test"]["fpr"], "test_fnr": run["test"]["fnr"],
                          "train_seconds": train_seconds}, sort_keys=True), flush=True)
    result = {"protocol": PROTOCOL, "manifest_sha256": sha256(out / "manifest.json"),
              "elapsed_seconds": time.perf_counter() - start_all, "runs": runs,
              "summary": {metric: {"mean": float(np.mean([r["test"][metric] for r in runs])),
                                   "sd": float(np.std([r["test"][metric] for r in runs], ddof=1)) if len(runs) > 1 else None}
                         for metric in ("fpr", "fnr", "recall", "precision", "f1", "roc_auc", "average_precision")}}
    (out / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result["summary"], indent=2), flush=True)


if __name__ == "__main__":
    main()
