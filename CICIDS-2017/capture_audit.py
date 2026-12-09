"""Offline Stage 1 evaluation with disjoint CICIDS-2017 capture days."""
import argparse
from collections import Counter
import json
from importlib.metadata import version
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.preprocessing import MaxAbsScaler

from cicids_preprocessing import TOP_FEATURES, map_label

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from All_models import build_and_train_model  # noqa: E402
from threshold_audit import file_sha256, operating_point, select_threshold  # noqa: E402

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday")
EXPECTED = dict(zip(DAYS, (1, 1, 1, 2, 3)))
BASELINES = ("lgbm", "ada", "svm")


def capture_manifest(raw_dir):
    paths = sorted(Path(raw_dir).glob("*.pcap_ISCX.csv"))
    manifest = {d: [] for d in DAYS}
    for p in paths:
        day = p.name.split("-", 1)[0].lower()
        if day not in manifest:
            raise ValueError(f"Unexpected capture name: {p.name}")
        manifest[day].append(p)
    actual = {day: len(files) for day, files in manifest.items()}
    if actual != EXPECTED:
        raise ValueError(f"Expected 8 files over 5 days as {EXPECTED}; found {actual}")
    return manifest


def holdout_folds():
    # Predeclared cyclic pairing: each mixed day is held out once as test,
    # with the next mixed day as validation. Monday alone has no attack support.
    mixed = DAYS[1:]
    for i, test_day in enumerate(mixed):
        validation = mixed[(i + 1) % len(mixed)]
        yield {"train": [d for d in DAYS if d not in (test_day, validation)],
               "validation": validation, "test": test_day}


def load_day(files, features):
    wanted = set(features) | {"Label"}
    parts, raw_rows, nonfinite = [], 0, 0
    for path in files:
        part = pd.read_csv(path, encoding="latin-1", low_memory=False, usecols=lambda x: x.strip() in wanted)
        part.columns = part.columns.str.strip()
        if part.columns.duplicated().any() or set(part.columns) != wanted:
            raise ValueError(f"Schema mismatch in {path.name}")
        labels = part["Label"].map(map_label)
        if labels.isna().any():
            raise ValueError(f"Unknown or empty labels in {path.name}: {int(labels.isna().sum())}")
        X = part[features].apply(pd.to_numeric, errors="coerce").astype(np.float64)
        keep = np.isfinite(X.to_numpy()).all(axis=1)
        raw_rows += len(X)
        nonfinite += int((~keep).sum())
        parts.append(X.loc[keep].assign(Label=labels.loc[keep].to_numpy()))
    frame = pd.concat(parts, ignore_index=True).drop_duplicates().reset_index(drop=True)
    hashes = pd.util.hash_pandas_object(frame[features], index=False).to_numpy()
    return frame, hashes, {"raw_rows": raw_rows, "nonfinite": nonfinite, "usable_rows": len(frame),
                          "labels": dict(Counter(frame["Label"]))}


def attack_breakdown(labels, scores, cutoff, train_kinds, subset=None):
    """Summarize misses by coarse label availability; never mix benign rows in FNR."""
    labels = np.asarray(labels)
    scores = np.asarray(scores)
    if labels.ndim != 1 or scores.shape != labels.shape:
        raise ValueError("Attack labels and scores are not aligned")
    if subset is None:
        subset = np.ones(len(labels), dtype=bool)
    else:
        subset = np.asarray(subset)
        if subset.shape != labels.shape or subset.dtype != bool:
            raise ValueError("Attack subset must be an aligned Boolean mask")
    kinds = set(labels[subset]) - {"BENIGN"}
    grouped = {"label_seen_in_train": {"n": 0, "missed": 0},
               "label_absent_from_train": {"n": 0, "missed": 0}}
    per_type = {}
    for name in sorted(kinds):
        mask = (labels == name) & subset
        present = name in train_kinds
        n, missed = int(mask.sum()), int((mask & (scores < cutoff)).sum())
        per_type[name] = {"n": n, "missed": missed, "present_in_train": present}
        row = grouped["label_seen_in_train" if present else "label_absent_from_train"]
        row["n"] += n
        row["missed"] += missed
    for row in grouped.values():
        row["fnr"] = row["missed"] / row["n"] if row["n"] else None
    return per_type, grouped


def fold_audit(frames, hashes, fold, seed, max_fpr, kind="lgbm"):
    if kind not in BASELINES:
        raise ValueError(f"Unsupported capture baseline: {kind}")
    features = TOP_FEATURES
    train = pd.concat([frames[d] for d in fold["train"]], ignore_index=True).drop_duplicates()
    val, test = (frames[fold[k]] for k in ("validation", "test"))
    seen_train = np.unique(np.concatenate([hashes[d] for d in fold["train"]]))
    seen_val = np.isin(hashes[fold["validation"]], seen_train)
    seen_test = np.isin(hashes[fold["test"]], np.union1d(seen_train, hashes[fold["validation"]]))
    # Main run keeps all rows after within-split dedup; sensitivity uses the same
    # fixed validation threshold on the previously unseen test feature vectors.
    X = [df[features].to_numpy() for df in (train, val, test)]
    scaler = MaxAbsScaler().fit(X[0])
    X_tr, X_va, X_te = (pd.DataFrame(scaler.transform(rows).astype(np.float32), columns=features) for rows in X)
    y_tr, y_va, y_te = (df["Label"].ne("BENIGN").to_numpy(dtype=np.int8) for df in (train, val, test))
    model, actual_kind, info, train_time = build_and_train_model(
        kind, X_tr, y_tr, X_va, y_va, n_classes=2, seed=seed,
    )
    if actual_kind != kind or list(model.classes_) != [0, 1]:
        raise ValueError("Unexpected estimator or binary class order")
    p_val = model.predict_proba(X_va)[:, 1]
    threshold = select_threshold(y_va, p_val, max_fpr)
    p_test = model.predict_proba(X_te)[:, 1]
    t = threshold["threshold"]
    unseen = ~seen_test
    attack_rows = test["Label"].ne("BENIGN").to_numpy()
    seen_kinds = set(train["Label"]) - {"BENIGN"}
    per_type, by_seen_label = attack_breakdown(test["Label"], p_test, t, seen_kinds)
    _, new_vector_by_seen_label = attack_breakdown(test["Label"], p_test, t, seen_kinds, unseen)
    return {
        "model": kind, "days": fold, "training": info, "train_time_s": train_time,
        "n_train": len(train), "threshold": threshold,
        "validation": operating_point(y_va, p_val, t), "test": operating_point(y_te, p_test, t),
        "validation_rows_with_train_feature_hash": int(seen_val.sum()),
        "test_rows_with_train_or_validation_feature_hash": int(seen_test.sum()),
        "unseen_feature_test_label_counts": {"normal": int((unseen & ~attack_rows).sum()),
                                            "attack": int((unseen & attack_rows).sum())},
        "unseen_feature_test": operating_point(y_te[unseen], p_test[unseen], t)
        if len(np.unique(y_te[unseen])) == 2 else None,
        "test_attack_types": per_type, "test_attacks_by_train_label_availability": by_seen_label,
        "unseen_feature_test_attacks_by_train_label_availability": new_vector_by_seen_label,
    }


def write_json(path, value):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw-dir", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--max-fpr", type=float, default=0.01)
    p.add_argument("--model", choices=BASELINES, action="append",
                   help="Repeat for multiple baselines (default: lgbm)")
    p.add_argument("--checkpoint-dir", type=Path, help="Optional directory of completed model/day results")
    args = p.parse_args()
    models = args.model or ["lgbm"]
    if len(set(models)) != len(models):
        p.error("Each model may be requested only once")
    if not 0 <= args.max_fpr <= 1:
        p.error("--max-fpr must be in [0, 1]")
    manifest = capture_manifest(args.raw_dir)
    frames, hashes, days = {}, {}, {}
    for day, files in manifest.items():
        frames[day], hashes[day], days[day] = load_day(files, TOP_FEATURES)
        days[day]["files_sha256"] = {f.name: file_sha256(f) for f in files}
    result = {"seed": args.seed, "selection_split": "validation_day", "features": TOP_FEATURES,
              "models": models, "validation_max_fpr": args.max_fpr,
              "versions": {name: version(name) for name in
                           ("numpy", "pandas", "scikit-learn", "lightgbm")},
              "captures": days, "folds": []}
    if args.checkpoint_dir:
        args.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        here = Path(__file__).resolve()
        src = here.parent.parent
        provenance = {
            **{k: v for k, v in result.items() if k not in ("folds", "models")},
            "code_sha256": {file.relative_to(src).as_posix(): file_sha256(file) for file in
                            (here, here.parent / "cicids_preprocessing.py", src / "Framework" / "All_models.py",
                             src / "Framework" / "threshold_audit.py")},
        }
        manifest = args.checkpoint_dir / "manifest.json"
        if manifest.exists():
            if json.loads(manifest.read_text(encoding="utf-8")) != provenance:
                p.error("Cannot resume: input or runtime provenance differs")
        else:
            write_json(manifest, provenance)
    for fold in holdout_folds():
        for kind in models:
            key = f"{fold['test']}-{kind}.json"
            checkpoint = args.checkpoint_dir / key if args.checkpoint_dir else None
            if checkpoint and checkpoint.exists():
                row = json.loads(checkpoint.read_text(encoding="utf-8"))
                if row["model"] != kind or row["days"] != fold:
                    raise ValueError(f"Mismatched fold checkpoint: {key}")
            else:
                row = fold_audit(frames, hashes, fold, args.seed, args.max_fpr, kind)
                if checkpoint:
                    write_json(checkpoint, row)
            result["folds"].append(row)
            print(f"model={kind} test={fold['test']} validation={fold['validation']} "
                  f"FPR={row['test']['fpr']:.4%} FNR={row['test']['fnr']:.4%}", flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, result)


if __name__ == "__main__":
    main()
