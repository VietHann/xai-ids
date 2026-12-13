"""Run one E1 binary baseline on fixed preprocessed train/validation/test splits."""
import argparse
import json
import os
from pathlib import Path
import random
import time

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split

from All_models import PAPER_MODELS, build_and_train_model, load_artifacts, load_dataset_meta, set_seed
from threshold_audit import file_sha256, operating_point, select_threshold


def cap_indices(y, limit, seed):
    """An optional explicit development cap, preserving binary class proportions."""
    ids = np.arange(len(y))
    if limit is None or limit >= len(y):
        return ids
    if limit < 2:
        raise ValueError("A row cap must be at least 2")
    selected, _ = train_test_split(ids, train_size=limit, stratify=y, random_state=seed)
    if np.unique(y[selected]).size != 2:
        raise ValueError("Row cap removed a class")
    return np.sort(selected)


def scores(model, kind, X, batch_size=4096):
    parts = []
    for start in range(0, len(X), batch_size):
        block = X.iloc[start:start + batch_size]
        if kind == "dnn":
            p = np.asarray(model(block.to_numpy(dtype=np.float32), training=False))
        else:
            if list(model.classes_) != [0, 1]:
                raise ValueError(f"Unexpected classifier class order: {model.classes_}")
            p = model.predict_proba(block)
        if p.shape != (len(block), 2):
            raise ValueError(f"Expected binary probabilities, got {p.shape}")
        parts.append(p[:, 1])
    return np.concatenate(parts)


def report_metrics(y, p, threshold):
    m = operating_point(y, p, threshold)
    den = 2 * m["tp"] + m["fp"] + m["fn"]
    m.update({
        "f1": 2 * m["tp"] / den if den else 0.0,
        "roc_auc": float(roc_auc_score(y, p)),
        "average_precision": float(average_precision_score(y, p)),
    })
    return m


def attack_metrics(labels, class_names, normal_id, scores, threshold):
    missed = scores < threshold
    report = {}
    for class_id, class_name in enumerate(class_names):
        if class_id == normal_id:
            continue
        actual = labels == class_id
        support = int(actual.sum())
        fn = int(np.count_nonzero(actual & missed))
        report[class_name] = {"support": support, "fn": fn, "tp": support - fn,
                              "fnr": fn / support if support else None,
                              "recall": (support - fn) / support if support else None}
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--model", choices=PAPER_MODELS, required=True)
    p.add_argument("--seed", type=int, default=42)
    # Keep sampling independent of training seed so trials share the same rows.
    p.add_argument("--sample-seed", type=int, default=42)
    p.add_argument("--max-fpr", type=float, default=0.01)
    p.add_argument("--max-epochs", type=int, default=200)
    p.add_argument("--patience", type=int, default=10)
    p.add_argument("--max-train-rows", type=int)
    p.add_argument("--max-validation-rows", type=int)
    p.add_argument("--max-test-rows", type=int)
    args = p.parse_args()
    if not 0 <= args.max_fpr <= 1 or args.max_epochs < 1 or args.patience < 1:
        p.error("Invalid budget/epoch/patience")
    meta = args.data_dir / "meta.json"
    if not meta.is_file() or json.loads(meta.read_text())["oversample"] != "none":
        p.error("E1 needs meta.json and non-oversampled preprocessed files")
    dataset = json.loads(meta.read_text()).get("dataset")
    class_names, normal_id = load_dataset_meta(args.data_dir)
    X_tr, X_va, X_te, y_tr, y_va, y_te = load_artifacts(args.data_dir)
    Xs, ys, label_splits, picked = [], [], [], []
    for X, y, cap in zip((X_tr, X_va, X_te), (y_tr, y_va, y_te),
                         (args.max_train_rows, args.max_validation_rows, args.max_test_rows)):
        labels = np.asarray(y)
        y_bin = (labels != normal_id).astype(np.int8)
        if (labels.ndim != 1 or len(X) != len(labels) or np.unique(y_bin).size != 2
            or not np.isin(labels, np.arange(len(class_names))).all()):
            p.error("Each split needs aligned features/labels and both binary classes")
        idx = cap_indices(y_bin, cap, args.sample_seed)
        Xs.append(X.iloc[idx])
        ys.append(y_bin[idx])
        label_splits.append(labels[idx])
        picked.append({"original_rows": len(y_bin), "evaluated_rows": len(idx),
                       "sample_seed": args.sample_seed, "limit": cap})
    random.seed(args.seed)
    np.random.seed(args.seed)
    if args.model == "dnn":
        set_seed(args.seed)
    model, name, info, train_time = build_and_train_model(
        args.model, Xs[0], ys[0], Xs[1], ys[1], n_classes=2, seed=args.seed,
        max_epochs=args.max_epochs, patience=args.patience,
    )
    p_val = scores(model, name, Xs[1])
    threshold = select_threshold(ys[1], p_val, args.max_fpr)
    cutoff = threshold["threshold"]
    validation = report_metrics(ys[1], p_val, cutoff)
    validation["attack_classes"] = attack_metrics(label_splits[1], class_names, normal_id, p_val, cutoff)
    start = time.perf_counter()
    p_test = scores(model, name, Xs[2])
    infer_time = time.perf_counter() - start
    test = report_metrics(ys[2], p_test, cutoff)
    test["attack_classes"] = attack_metrics(label_splits[2], class_names, normal_id, p_test, cutoff)
    report = {
        "dataset": dataset, "model": name, "seed": args.seed, "selection_split": "validation",
        "max_epochs": args.max_epochs, "patience": args.patience, "splits": dict(zip(("train", "validation", "test"), picked)),
        "data_sha256": {f: file_sha256(args.data_dir / f) for f in ["meta.json", *(
            f"{k}_{s}.pkl" for s in ("train", "val", "test") for k in ("X", "Y"))]},
        "threshold": threshold, "training_info": info, "train_time_s": train_time,
        "test_inference_time_s": infer_time, "validation": validation,
        "test": test,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.out.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(tmp, args.out)
    print(f"E1 {dataset} {name} seed={args.seed} test FPR={report['test']['fpr']:.4%} FNR={report['test']['fnr']:.4%}")


if __name__ == "__main__":
    main()
