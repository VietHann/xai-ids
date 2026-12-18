#!/usr/bin/env python3
"""Run the repository's exact sklearn KNN on SIMARGL strict-forward vectors."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             f1_score, roc_auc_score, roc_curve)
from sklearn.neighbors import KNeighborsClassifier
from threadpoolctl import threadpool_limits


PREPARED = Path("/content/prepared")
OUT = Path("/content/knn-sklearn-result.json")
EXPECTED = {
    "X_train.pkl": "f9c8589ed0b8fe90895d3d7a072ad1b6850a339f68fbc54a2cfa480e0aa30775",
    "Y_train.pkl": "6421265b7f26d837eee625aec606931e49bdff350ef5927aa79271a620b054f5",
    "X_val.pkl": "5436c80042c6d6dfd54f8823bdc8f63521c0c69b55b4211ad9a78e43b0251d21",
    "Y_val.pkl": "e03440a3569a4d691818209424e7173ffd77f41e6c72aadab7fc505fbf9d31a2",
    "X_test.pkl": "a7da6efed265bc440f5d1c1991dace5b49fecf58572408c774e57e6a1e954b45",
    "Y_test.pkl": "418008fdc17e1d30d825a9a9713e729ac4f2436740fb8934b02bff907757d3bf",
}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load(name):
    with (PREPARED / name).open("rb") as f:
        return pickle.load(f)


def select_threshold(y, p, budget=0.01):
    fpr, tpr, thresholds = roc_curve(y, p, drop_intermediate=False)
    ids = np.flatnonzero((fpr <= budget) & np.isfinite(thresholds))
    if not len(ids):
        return {"threshold": 2.0, "rule": "no_alert_within_budget", "max_fpr": budget,
                "val_fpr": 0.0, "val_fnr": 1.0}
    i = ids[np.argmin(thresholds[ids])]
    return {"threshold": float(thresholds[i]), "rule": "min_threshold_within_max_fpr",
            "max_fpr": float(budget), "val_fpr": float(fpr[i]), "val_fnr": float(1-tpr[i])}


def evaluate(y, p, t):
    alert = p >= t
    tn, fp, fn, tp = confusion_matrix(y, alert, labels=[0, 1]).ravel()
    return {
        "n_normal": int((y == 0).sum()), "n_attack": int((y == 1).sum()),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "alerts": int(tp + fp), "fpr": float(fp / (fp + tn)),
        "fnr": float(fn / (fn + tp)), "recall": float(tp / (tp + fn)),
        "precision": float(tp / (tp + fp)) if tp + fp else None,
        "f1": float(f1_score(y, alert, zero_division=0)),
        "roc_auc": float(roc_auc_score(y, p)),
        "average_precision": float(average_precision_score(y, p)),
    }


def score_batched(model, X, batch_size=512, name="split"):
    out = np.empty(len(X), dtype=np.float64)
    start = time.perf_counter()
    for i in range(0, len(X), batch_size):
        stop = min(i + batch_size, len(X))
        out[i:stop] = 1.0 - model.predict_proba(X[i:stop])[:, 0]
        if stop == len(X) or stop % 8192 == 0:
            print(f"{name}: exact sklearn scored {stop:,}/{len(X):,}", flush=True)
    return out, time.perf_counter() - start


def main():
    hashes = {n: digest(PREPARED / n) for n in EXPECTED}
    for name, expected in EXPECTED.items():
        if hashes[name] != expected:
            raise ValueError(f"Input fingerprint mismatch: {name}")
    x_train = np.asarray(load("X_train.pkl"), dtype=np.float32)
    y_train = np.asarray(load("Y_train.pkl"), dtype=np.int64).reshape(-1)
    x_val = np.asarray(load("X_val.pkl"), dtype=np.float32)
    y_val_raw = np.asarray(load("Y_val.pkl"), dtype=np.int64).reshape(-1)
    x_test = np.asarray(load("X_test.pkl"), dtype=np.float32)
    y_test_raw = np.asarray(load("Y_test.pkl"), dtype=np.int64).reshape(-1)
    if x_train.shape != (923449, 16) or x_val.shape != (172861, 16) or x_test.shape != (173489, 16):
        raise ValueError("Unexpected strict-forward dimensions")
    y_val = (y_val_raw != 0).astype(np.int8)
    y_test = (y_test_raw != 0).astype(np.int8)

    print("Fit sklearn KNeighborsClassifier; n_neighbors=5, weights=distance, n_jobs=2", flush=True)
    fit_start = time.perf_counter()
    model = KNeighborsClassifier(n_neighbors=5, weights="distance", n_jobs=2)
    with threadpool_limits(limits=2):
        model.fit(x_train, y_train)
        fit_s = time.perf_counter() - fit_start
        p_val, val_s = score_batched(model, x_val, name="validation")
        p_test, test_s = score_batched(model, x_test, name="test")
    threshold = select_threshold(y_val, p_val, 0.01)
    result = {
        "status": "complete", "dataset": "RoEduNet-SIMARGL2021 public v1 LABEL",
        "protocol": "parts 1-2 train; strict-new part 3 validation; strict-new part 4 test",
        "model": "sklearn.neighbors.KNeighborsClassifier(n_neighbors=5, weights=distance, algorithm=auto)",
        "seed": None, "seed_policy": "deterministic estimator; one exact run, no duplicated seed rows",
        "score_backend": "scikit-learn brute-force Euclidean; all train vectors; exact package implementation",
        "threshold": threshold, "validation": evaluate(y_val, p_val, threshold["threshold"]),
        "test": evaluate(y_test, p_test, threshold["threshold"]),
        "class_support_test": {"Normal": int((y_test_raw == 0).sum()),
                               "Denial of Service": int((y_test_raw == 1).sum()),
                               "Port Scanning": int((y_test_raw == 2).sum())},
        "support": {"train": len(y_train), "validation": len(y_val), "test": len(y_test)},
        "timing_seconds": {"fit": fit_s, "validation_score": val_s, "test_score": test_s,
                           "total": fit_s + val_s + test_s},
        "batch_size": 512, "n_jobs": 2,
        "input_sha256": {**hashes, "meta.json": digest(PREPARED / "meta.json"),
                         "strict-preparation.json": digest(PREPARED / "strict-preparation.json")},
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
                    "cpu_count": os.cpu_count(), "machine": platform.machine()},
    }
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
