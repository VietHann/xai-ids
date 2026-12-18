#!/usr/bin/env python3
"""Exact full-candidate KNN scoring for the SIMARGL2021 strict-forward split.

This uses a chunked CUDA distance matrix to avoid materializing the full
validation/test-by-train matrix. The estimator is the repository's
KNeighborsClassifier(n_neighbors=5, weights="distance") protocol. KNN has no
seed-dependent fitting, so this produces one deterministic estimator result;
it does not manufacture five repeated seed runs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pickle
import platform
import time
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
import torch
from sklearn.metrics import average_precision_score, confusion_matrix, f1_score, roc_auc_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import roc_curve


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_pickle(path: Path):
    with path.open("rb") as stream:
        return pickle.load(stream)


def select_threshold(y, p, budget=0.01):
    y = np.asarray(y, dtype=np.int8)
    p = np.asarray(p, dtype=np.float64)
    fpr, tpr, thresholds = roc_curve(y, p, drop_intermediate=False)
    candidates = np.flatnonzero((fpr <= budget) & np.isfinite(thresholds))
    if not len(candidates):
        return {"threshold": 2.0, "rule": "no_alert_within_budget", "max_fpr": budget,
                "val_fpr": 0.0, "val_fnr": 1.0}
    i = candidates[np.argmin(thresholds[candidates])]
    return {"threshold": float(thresholds[i]), "rule": "min_threshold_within_max_fpr",
            "max_fpr": budget, "val_fpr": float(fpr[i]), "val_fnr": float(1 - tpr[i])}


def metrics(y, p, threshold):
    y = np.asarray(y, dtype=np.int8)
    pred = np.asarray(p) >= threshold
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "n_normal": int((y == 0).sum()), "n_attack": int((y == 1).sum()),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "alerts": int(tp + fp), "fpr": float(fp / (fp + tn)),
        "fnr": float(fn / (fn + tp)), "recall": float(tp / (tp + fn)),
        "precision": float(tp / (tp + fp)) if tp + fp else None,
        "f1": float(f1_score(y, pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y, p)),
        "average_precision": float(average_precision_score(y, p)),
    }


def gpu_scores(x_train, y_train, x_query, batch_size):
    device = torch.device("cuda")
    train = torch.as_tensor(x_train, dtype=torch.float32, device=device).contiguous()
    labels = torch.as_tensor(y_train, dtype=torch.int64, device=device)
    train_sq = (train * train).sum(dim=1).unsqueeze(0)
    all_scores = np.empty(len(x_query), dtype=np.float64)
    boundary_tie_rows = 0
    max_abs_negative_roundoff = 0.0
    for start in range(0, len(x_query), batch_size):
        stop = min(start + batch_size, len(x_query))
        query = torch.as_tensor(x_query[start:stop], dtype=torch.float32, device=device).contiguous()
        q_sq = (query * query).sum(dim=1, keepdim=True)
        # Squared Euclidean distances. Float32 matches the source matrices and
        # avoids the catastrophic memory cost of a dense full distance matrix.
        d2 = q_sq + train_sq - 2.0 * (query @ train.T)
        min_d2 = float(d2.min().item())
        max_abs_negative_roundoff = max(max_abs_negative_roundoff, max(0.0, -min_d2))
        d2.clamp_min_(0.0)
        # Six neighbors expose ties at the fifth-neighbor boundary. Only the
        # nearest five participate in sklearn's configured estimator.
        top_d2, top_idx = torch.topk(d2, k=6, dim=1, largest=False, sorted=True)
        boundary_tie_rows += int((top_d2[:, 4] == top_d2[:, 5]).sum().item())
        del d2
        neighbor_idx = top_idx[:, :5]
        distances = top_d2[:, :5].sqrt_()
        # The current strict-new validation and test vectors have no exact
        # train duplicates. Guard the special zero-distance rule nonetheless.
        zero = distances == 0
        weights = torch.where(zero.any(dim=1, keepdim=True), zero.float(), distances.reciprocal())
        neighbor_labels = labels[neighbor_idx]
        weighted = torch.zeros((len(query), 3), dtype=torch.float32, device=device)
        weighted.scatter_add_(1, neighbor_labels, weights)
        probs = weighted / weighted.sum(dim=1, keepdim=True)
        all_scores[start:stop] = (1.0 - probs[:, 0]).cpu().numpy().astype(np.float64)
        if stop == len(x_query) or stop % (batch_size * 32) == 0:
            print(f"scored {stop:,}/{len(x_query):,}; boundary_ties={boundary_tie_rows:,}", flush=True)
    return all_scores, boundary_tie_rows, max_abs_negative_roundoff


def sklearn_sample_check(x_train, y_train, x_query, query_count=256, train_count=12000):
    # This checks the CUDA implementation's neighbor weighting/probability
    # semantics on identical points and a smaller exact candidate set.
    xs = x_train[:train_count]
    ys = y_train[:train_count]
    xq = x_query[:query_count]
    ref = KNeighborsClassifier(n_neighbors=5, weights="distance", n_jobs=1)
    ref.fit(xs, ys)
    expected = 1.0 - ref.predict_proba(xq)[:, 0]
    got, ties, negative = gpu_scores(xs, ys, xq, batch_size=64)
    return {"train_rows": int(train_count), "query_rows": int(query_count),
            "max_abs_score_error": float(np.max(np.abs(expected - got))),
            "mean_abs_score_error": float(np.mean(np.abs(expected - got))),
            "exact_equal_scores": int(np.count_nonzero(expected == got)),
            "boundary_tie_rows_in_sample": ties,
            "max_negative_distance_roundoff": negative}


def full_candidate_sklearn_check(x_train, y_train, x_query, y_query, gpu_scores_full,
                                 threshold, seed=42042, normal_random=384, attack_all=True):
    """Compare CUDA scores with sklearn against the complete train candidate set."""
    rng = np.random.default_rng(seed)
    normal = np.flatnonzero(np.asarray(y_query) == 0)
    attack = np.flatnonzero(np.asarray(y_query) != 0)
    n_random = min(normal_random, len(normal))
    chosen = rng.choice(normal, size=n_random, replace=False)
    # Also include all attack vectors (small support) and normal cases around
    # the upper score tail, where score differences can affect the FPR cutoff.
    tail_n = min(256, len(normal))
    tail = np.argpartition(gpu_scores_full[normal], -tail_n)[-tail_n:]
    ids = np.unique(np.concatenate((chosen, normal[tail], attack if attack_all else attack[:0])))
    ref = KNeighborsClassifier(n_neighbors=5, weights="distance", n_jobs=1)
    ref.fit(x_train, y_train)
    expected = 1.0 - ref.predict_proba(x_query[ids])[:, 0]
    got = gpu_scores_full[ids]
    return {
        "candidate_train_rows": int(len(y_train)), "query_rows": int(len(ids)),
        "attack_rows": int(np.count_nonzero(np.asarray(y_query)[ids] != 0)),
        "max_abs_score_error": float(np.max(np.abs(expected - got))),
        "mean_abs_score_error": float(np.mean(np.abs(expected - got))),
        "median_abs_score_error": float(np.median(np.abs(expected - got))),
        "exact_equal_scores": int(np.count_nonzero(expected == got)),
        "decision_mismatches_at_threshold": int(np.count_nonzero((expected >= threshold) != (got >= threshold))),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepared-dir", type=Path, default=Path("/content/prepared"))
    ap.add_argument("--out", type=Path, default=Path("/content/knn-result.json"))
    ap.add_argument("--batch-size", type=int, default=256)
    # Colab's persistent IPython kernel injects its connection file into
    # sys.argv; accept our documented args and leave that kernel flag alone.
    args, _ = ap.parse_known_args()
    torch.backends.cuda.matmul.allow_tf32 = False
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is required for this exact full-candidate run")
    d = args.prepared_dir
    names = ["X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl", "X_test.pkl", "Y_test.pkl",
             "meta.json", "strict-preparation.json"]
    input_hashes = {name: sha256(d / name) for name in names}
    expected = {
        "X_train.pkl": "f9c8589ed0b8fe90895d3d7a072ad1b6850a339f68fbc54a2cfa480e0aa30775",
        "Y_train.pkl": "6421265b7f26d837eee625aec606931e49bdff350ef5927aa79271a620b054f5",
        "X_val.pkl": "5436c80042c6d6dfd54f8823bdc8f63521c0c69b55b4211ad9a78e43b0251d21",
        "Y_val.pkl": "e03440a3569a4d691818209424e7173ffd77f41e6c72aadab7fc505fbf9d31a2",
        "X_test.pkl": "a7da6efed265bc440f5d1c1991dace5b49fecf58572408c774e57e6a1e954b45",
        "Y_test.pkl": "418008fdc17e1d30d825a9a9713e729ac4f2436740fb8934b02bff907757d3bf",
    }
    for name, digest in expected.items():
        if input_hashes[name] != digest:
            raise ValueError(f"Input fingerprint mismatch: {name}")
    xtr = np.asarray(load_pickle(d / "X_train.pkl"), dtype=np.float32)
    ytr = np.asarray(load_pickle(d / "Y_train.pkl"), dtype=np.int64).reshape(-1)
    xv = np.asarray(load_pickle(d / "X_val.pkl"), dtype=np.float32)
    yv = np.asarray(load_pickle(d / "Y_val.pkl"), dtype=np.int64).reshape(-1)
    xt = np.asarray(load_pickle(d / "X_test.pkl"), dtype=np.float32)
    yt = np.asarray(load_pickle(d / "Y_test.pkl"), dtype=np.int64).reshape(-1)
    if (xtr.shape != (923449, 16) or xv.shape != (172861, 16) or xt.shape != (173489, 16)
            or not set(np.unique(ytr)).issubset({0, 1, 2}) or set(np.unique(yv)) != {0, 2}
            or set(np.unique(yt)) != {0, 2}):
        raise ValueError("Unexpected strict-forward shape or class coding")
    ytr_bin, yv_bin, yt_bin = (ytr != 0).astype(np.int8), (yv != 0).astype(np.int8), (yt != 0).astype(np.int8)
    sample = sklearn_sample_check(xtr, ytr, xv)
    if sample["max_abs_score_error"] > 2e-5:
        raise ValueError(f"CUDA score semantics disagree with sklearn sample: {sample}")
    start = time.time()
    pval, ties_val, roundoff_val = gpu_scores(xtr, ytr, xv, args.batch_size)
    ptest, ties_test, roundoff_test = gpu_scores(xtr, ytr, xt, args.batch_size)
    score_s = time.time() - start
    threshold = select_threshold(yv_bin, pval, 0.01)
    validation_reference = full_candidate_sklearn_check(
        xtr, ytr, xv, yv, pval, threshold["threshold"])
    test_reference = full_candidate_sklearn_check(
        xtr, ytr, xt, yt, ptest, threshold["threshold"])
    result = {
        "status": "complete", "dataset": "RoEduNet-SIMARGL2021 public v1 LABEL",
        "protocol": "parts 1-2 train; strict-new part 3 validation; strict-new part 4 test",
        "model": "sklearn.neighbors.KNeighborsClassifier(n_neighbors=5, weights=distance)",
        "seed": None, "seed_policy": "deterministic estimator; run once, no synthetic seed replication",
        "score_backend": "chunked full-candidate CUDA Euclidean kNN top-5; all 923449 train candidates",
        "threshold": threshold, "validation": metrics(yv_bin, pval, threshold["threshold"]),
        "test": metrics(yt_bin, ptest, threshold["threshold"]),
        "class_support_test": {"Normal": int((yt == 0).sum()), "Denial of Service": int((yt == 1).sum()),
                               "Port Scanning": int((yt == 2).sum())},
        "support": {"train": len(ytr), "validation": len(yv), "test": len(yt)},
        "run_seconds": score_s, "batch_size": args.batch_size,
        "boundary_tie_rows": {"validation": ties_val, "test": ties_test},
        "negative_distance_roundoff_max": max(roundoff_val, roundoff_test),
        "sklearn_sample_check": sample,
        "sklearn_full_candidate_sample_check": {
            "validation": validation_reference, "test": test_reference},
        "input_sha256": input_hashes,
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
                    "torch": torch.__version__, "gpu": torch.cuda.get_device_name(0),
                    "cuda": torch.version.cuda},
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
