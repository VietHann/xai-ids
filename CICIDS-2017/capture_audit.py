"""Offline Stage 1 evaluation with disjoint CICIDS-2017 capture days."""
import argparse
from collections import Counter
import json
from importlib.metadata import version
from pathlib import Path
import random
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import MaxAbsScaler

from cicids_preprocessing import TOP_FEATURES, map_label

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from All_models import PAPER_MODELS, build_and_train_model, set_seed  # noqa: E402
from threshold_audit import file_sha256, operating_point, select_threshold  # noqa: E402

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday")
EXPECTED = dict(zip(DAYS, (1, 1, 1, 2, 3)))
BASELINES = tuple(PAPER_MODELS)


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


def fold_audit(frames, hashes, fold, seed, max_fpr, kind="lgbm", max_epochs=200, patience=10):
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
    random.seed(seed)
    np.random.seed(seed)
    if kind == "dnn":
        set_seed(seed)
    model, actual_kind, info, train_time = build_and_train_model(
        kind, X_tr, y_tr, X_va, y_va, n_classes=2, seed=seed,
        max_epochs=max_epochs, patience=patience,
    )
    if actual_kind != kind:
        raise ValueError(f"Unexpected estimator type: requested {kind}, received {actual_kind}")
    p_val = positive_probability(model, actual_kind, X_va)
    threshold = select_threshold(y_va, p_val, max_fpr)
    p_test = positive_probability(model, actual_kind, X_te)
    t = threshold["threshold"]
    unseen = ~seen_test
    attack_rows = test["Label"].ne("BENIGN").to_numpy()
    seen_kinds = set(train["Label"]) - {"BENIGN"}
    per_type, by_seen_label = attack_breakdown(test["Label"], p_test, t, seen_kinds)
    _, new_vector_by_seen_label = attack_breakdown(test["Label"], p_test, t, seen_kinds, unseen)
    return {
        "model": kind, "days": fold, "training": info, "train_time_s": train_time,
        "seed": seed, "max_epochs": max_epochs, "patience": patience,
        "n_train": len(train), "threshold": threshold,
        "validation": operating_point(y_va, p_val, t), "test": operating_point(y_te, p_test, t),
        "validation_roc_auc": float(roc_auc_score(y_va, p_val)),
        "validation_average_precision": float(average_precision_score(y_va, p_val)),
        "test_roc_auc": float(roc_auc_score(y_te, p_test)),
        "test_average_precision": float(average_precision_score(y_te, p_test)),
        "validation_rows_with_train_feature_hash": int(seen_val.sum()),
        "test_rows_with_train_or_validation_feature_hash": int(seen_test.sum()),
        "unseen_feature_test_label_counts": {"normal": int((unseen & ~attack_rows).sum()),
                                            "attack": int((unseen & attack_rows).sum())},
        "unseen_feature_test": operating_point(y_te[unseen], p_test[unseen], t)
        if len(np.unique(y_te[unseen])) == 2 else None,
        "test_attack_types": per_type, "test_attacks_by_train_label_availability": by_seen_label,
        "unseen_feature_test_attacks_by_train_label_availability": new_vector_by_seen_label,
    }


def positive_probability(model, kind, features):
    """Return binary Attack probabilities for sklearn models and the Keras DNN."""
    if kind == "dnn":
        probabilities = np.asarray(model.predict(features.to_numpy(dtype=np.float32), verbose=0),
                                    dtype=np.float64)
        if probabilities.shape != (len(features), 2):
            raise ValueError("DNN must return a two-column probability matrix in [Normal, Attack] order")
        if (not np.isfinite(probabilities).all() or np.any(probabilities < 0)
                or not np.allclose(probabilities.sum(axis=1), 1.0, atol=1e-5, rtol=0)):
            raise ValueError("DNN output is not a valid two-class probability matrix")
        return probabilities[:, 1]
    if list(model.classes_) != [0, 1]:
        raise ValueError("Unexpected estimator class order")
    probabilities = np.asarray(model.predict_proba(features), dtype=np.float64)
    if probabilities.shape != (len(features), 2) or not np.isfinite(probabilities).all():
        raise ValueError("Estimator returned invalid binary probabilities")
    return probabilities[:, 1]


def write_json(path, value):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw-dir", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--seeds", type=int, nargs="+", help="Run several model seeds (42–46 for the full E1 sensitivity)")
    p.add_argument("--run-seeds", type=int, nargs="+",
                   help="Run only a subset of --seeds now; useful for seed-level checkpoint exports")
    p.add_argument("--max-fpr", type=float, default=0.01)
    p.add_argument("--max-epochs", type=int, default=200)
    p.add_argument("--patience", type=int, default=10)
    p.add_argument("--model", choices=BASELINES, action="append",
                   help="Repeat for multiple E1 models (default: lgbm)")
    p.add_argument("--checkpoint-dir", type=Path, help="Optional directory of completed model/day results")
    args = p.parse_args()
    models = args.model or ["lgbm"]
    seeds = args.seeds or [args.seed]
    run_seeds = args.run_seeds or seeds
    if (len(set(models)) != len(models) or not seeds or len(set(seeds)) != len(seeds)
            or not run_seeds or len(set(run_seeds)) != len(run_seeds)
            or not set(run_seeds).issubset(seeds)):
        p.error("Models and seeds must be unique; --run-seeds must be a nonempty subset of --seeds")
    if not 0 <= args.max_fpr <= 1 or args.max_epochs < 1 or args.patience < 1:
        p.error("FPR, epoch, or patience value is invalid")
    manifest = capture_manifest(args.raw_dir)
    frames, hashes, days = {}, {}, {}
    for day, files in manifest.items():
        frames[day], hashes[day], days[day] = load_day(files, TOP_FEATURES)
        days[day]["files_sha256"] = {f.name: file_sha256(f) for f in files}
    result = {"seed": args.seed if len(seeds) == 1 else None, "seeds": seeds,
              "selection_split": "validation_day", "features": TOP_FEATURES,
              "models": models, "validation_max_fpr": args.max_fpr,
              "max_epochs": args.max_epochs, "patience": args.patience,
              "versions": {name: version(name) for name in
                           ("numpy", "pandas", "scikit-learn", "lightgbm")},
              "captures": days, "folds": []}
    if "dnn" in models:
        result["versions"]["tensorflow"] = version("tensorflow")
    if args.checkpoint_dir:
        args.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        here = Path(__file__).resolve()
        src = here.parent.parent
        provenance = {
            **{k: v for k, v in result.items() if k != "folds"},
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
    for seed in run_seeds:
        for fold in holdout_folds():
            for kind in models:
                key = f"seed{seed}-{fold['test']}-{kind}.json"
                checkpoint = args.checkpoint_dir / key if args.checkpoint_dir else None
                if checkpoint and checkpoint.exists():
                    row = json.loads(checkpoint.read_text(encoding="utf-8"))
                    if (row["model"] != kind or row["seed"] != seed or row["days"] != fold
                            or row.get("max_epochs") != args.max_epochs or row.get("patience") != args.patience):
                        raise ValueError(f"Mismatched fold checkpoint: {key}")
                else:
                    row = fold_audit(frames, hashes, fold, seed, args.max_fpr, kind,
                                     max_epochs=args.max_epochs, patience=args.patience)
                    if checkpoint:
                        write_json(checkpoint, row)
                result["folds"].append(row)
                print(f"seed={seed} model={kind} test={fold['test']} validation={fold['validation']} "
                      f"FPR={row['test']['fpr']:.4%} FNR={row['test']['fnr']:.4%}", flush=True)
    result["summary"] = summarize_runs(result["folds"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, result)


def summarize_runs(rows):
    """Summarize seed-level test metrics without pooling dependent folds."""
    groups = {}
    for row in rows:
        key = (row["model"], row["days"]["test"])
        groups.setdefault(key, []).append(row)
    metrics = ("fpr", "fnr", "recall", "roc_auc", "average_precision")
    summary = []
    for (model, test_day), group in sorted(groups.items()):
        entry = {"model": model, "test_day": test_day, "seeds": [row["seed"] for row in group],
                 "support": {"normal": group[0]["test"]["n_normal"],
                             "attack": group[0]["test"]["n_attack"]},
                 "metrics": {}}
        for metric in metrics:
            values = [row["test"][metric] if metric in row["test"] else row[f"test_{metric}"]
                      for row in group]
            entry["metrics"][metric] = {
                "mean": float(np.mean(values)),
                "sd_sample": float(np.std(values, ddof=1)) if len(values) > 1 else None,
            }
        summary.append(entry)
    return summary


if __name__ == "__main__":
    main()
