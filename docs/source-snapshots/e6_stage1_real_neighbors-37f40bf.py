"""Audit Stage 1 LIME against genuine validation vectors routed by a fixed gate."""
import argparse
from collections import defaultdict
from itertools import combinations
import json
import warnings
from pathlib import Path
from time import perf_counter
from importlib.metadata import version

import numpy as np
import pandas as pd

from All_models import load_dataset_meta
from e3_matched_fpr import validated_probs
from e5_explain_alerts import atomic_write, shap_margin_parts, validate_stage1_schema
from e6_explanation_audit import (compact_rows, dataset_groups, expand_rows, group_magnitudes,
                                  jaccard, lime_weight, sample_routed, top_groups)
from e6_real_neighbors import (gate_ids, in_training, nearest, score_surrogate, source_fingerprints,
                               train_scale, unique_pool, surrogate_values)
from threshold_audit import file_sha256, verify_score_manifest


def model_path_for(root, dataset, seed):
    prefix = {"nsl-kdd": "nsl-seed", "cicids-2017": "cic-seed"}[dataset]
    bundle = root / f"{prefix}{seed}"
    return bundle, bundle / "experiment" / dataset / "stage1" / f"seed{seed}"


def summarize(records):
    keys = sorted({key for record in records for key in record})
    return {key: {"n": len(values), "mean": float(np.mean(values)),
                  "median": float(np.median(values)), "p95": float(np.percentile(values, 95))}
            for key in keys if (values := [record[key] for record in records if record.get(key) is not None])}


def audit(a):
    from lime.lime_tabular import LimeTabularExplainer
    import joblib
    import shap
    import torch

    torch.set_num_threads(1)
    names, normal = load_dataset_meta(a.prepared_dir)
    xt, xv, xe = (pd.read_pickle(a.prepared_dir / f"X_{part}.pkl") for part in ("train", "val", "test"))
    yv, ye = (np.asarray(pd.read_pickle(a.prepared_dir / f"Y_{part}.pkl")) for part in ("val", "test"))
    cols = list(xt.columns)
    if any(list(frame.columns) != cols for frame in (xv, xe)):
        raise ValueError("Prepared frame column mismatch")
    if any(y.shape != (len(frame),) or y.dtype.kind not in "iu" or not ((y >= 0) & (y < len(names))).all()
           for y, frame in ((yv, xv), (ye, xe))):
        raise ValueError("Prepared labels are not aligned integer class IDs")
    meta = json.loads((a.prepared_dir / "meta.json").read_text())
    if meta.get("oversample") != "none":
        raise ValueError("Stage 1 LIME background and neighbors must come from genuine, non-resampled data")
    groups = dataset_groups(a.dataset, meta, xt)
    cat = [i for i, group in enumerate(groups) if len(group) > 1]
    group_names = [f"group_{i}" for i in range(len(groups))]

    # The seed-42 gate alone chooses which test alerts enter this descriptive audit.
    routed_val, routed_test, threshold, gate_provenance = gate_ids(a, yv, ye, normal)
    rng = np.random.default_rng(a.sample_seed)
    anchor_ids, strata = sample_routed(ye, routed_test, names, a.per_class, rng)
    if not anchor_ids:
        raise ValueError("No routed test anchors")

    pool_ids = np.flatnonzero(routed_val)
    pool = xv.iloc[pool_ids].to_numpy(dtype=float)
    compact_pool = compact_rows(pool, groups)
    keep = unique_pool(compact_pool)
    pool, compact_pool = pool[keep], compact_pool[keep]
    rng = np.random.default_rng(a.sample_seed + 1)
    order = rng.permutation(len(pool))[:a.pool_cap]
    pool, compact_pool = pool[order], compact_pool[order]

    anchors = xe.iloc[anchor_ids].to_numpy(dtype=float)
    compact_anchors = compact_rows(anchors, groups)
    background = xt.iloc[np.random.default_rng(a.sample_seed + 2).choice(
        len(xt), min(a.background, len(xt)), replace=False)].to_numpy(dtype=float)
    compact_background = compact_rows(background, groups)
    scales = train_scale(compact_background)
    knn = [nearest(compact_pool, row, cat, scales, a.neighbors) for row in compact_anchors]
    neighbor_idx = np.stack([row[0] for row in knn])
    neighbors = pool[neighbor_idx]
    true_names = [names[ye[i]] for i in anchor_ids]

    reference_flags = np.asarray(in_training(
        np.vstack([compact_anchors, compact_pool[np.unique(neighbor_idx)]]), xt, groups), dtype=bool)
    unique_neighbors, inv = np.unique(neighbor_idx.ravel(), return_inverse=True)
    neighbor_seen = reference_flags[len(anchors):][inv].reshape(neighbor_idx.shape)
    anchor_seen = reference_flags[:len(anchors)]
    vector_overlap = {
        "anchors_seen_in_train": int(anchor_seen.sum()), "anchors": len(anchors),
        "unique_neighbors_seen_in_train": int(reference_flags[len(anchors):].sum()),
        "unique_neighbors": len(unique_neighbors),
        "neighbor_assignments": int(neighbor_idx.size),
        "novel_sensitivity_anchors": int(((~anchor_seen[:, None]) & (~neighbor_seen)).any(axis=1).sum()),
    }

    seeds = {}
    model_artifacts = {}
    rankings_by_seed = []
    expected_source_hashes = source_fingerprints()
    for seed in a.model_seeds:
        bundle, stage1_dir = model_path_for(a.core_bundles_root, a.dataset, seed)
        # CIC Core is a thin entrypoint; the shared verifier lives in nsl_core.
        from nsl_core import verify_bundle
        if verify_bundle(bundle, a.dataset) != seed:
            raise ValueError(f"Core bundle does not verify as {a.dataset} seed {seed}")
        verify_score_manifest(a.prepared_dir, stage1_dir)
        model_artifacts[str(seed)] = {
            "bundle_json_sha256": file_sha256(bundle / "bundle.json"),
            "stage1_score_manifest_sha256": file_sha256(stage1_dir / "score_manifest.json"),
            "stage1_model_sha256": file_sha256(stage1_dir / "model.joblib"),
            "stage1_threshold_sha256": file_sha256(stage1_dir / "threshold.json"),
            "stage1_test_scores_sha256": file_sha256(stage1_dir / "p_attack_test.npy"),
        }
        model = joblib.load(stage1_dir / "model.joblib")
        probs_test = np.load(stage1_dir / "p_attack_test.npy", mmap_mode="r", allow_pickle=False)
        if probs_test.shape != (len(xe),) or not np.isfinite(probs_test).all() or not ((0 <= probs_test) & (probs_test <= 1)).all():
            raise ValueError("Invalid Stage 1 test probabilities")
        validate_stage1_schema(model, cols)

        def predict(values):
            full = expand_rows(values, groups) if cat else np.asarray(values)
            p = validated_probs(model.predict_proba(pd.DataFrame(full, columns=cols)), len(full), 2)
            return p

        anchor_probs = predict(compact_anchors)[:, 1]
        if not np.allclose(anchor_probs, probs_test[anchor_ids], rtol=1e-7, atol=1e-9):
            raise ValueError("Reloaded Stage 1 model scores disagree with recorded test scores")
        neighbor_probs = predict(compact_pool[neighbor_idx.reshape(-1)]).reshape(len(anchors), a.neighbors, 2)[:, :, 1]

        shap_started = perf_counter()
        with warnings.catch_warnings(record=True) as shap_caught:
            warnings.simplefilter("always")
            tree = shap.TreeExplainer(model.booster_, model_output="raw", feature_perturbation="tree_path_dependent")
            shap_values = tree.shap_values(pd.DataFrame(anchors, columns=cols), check_additivity=True)
            shap_weights, _, _, shap_error = shap_margin_parts(
                shap_values, tree.expected_value,
                model.booster_.predict(pd.DataFrame(anchors, columns=cols), raw_score=True), len(cols))
        shap_warning_counts = defaultdict(int)
        for warning in shap_caught:
            shap_warning_counts[type(warning.message).__name__] += 1
        shap_elapsed_ms = (perf_counter() - shap_started) * 1000
        shap_rankings = [top_groups(group_magnitudes(row, groups), a.top_k) for row in shap_weights]

        variant = "grouped" if cat else "standard"
        explainers = {ls: LimeTabularExplainer(
            compact_background, feature_names=group_names if cat else cols,
            categorical_features=cat or None, class_names=["Normal", "Attack"],
            mode="classification", random_state=ls,
        ) for ls in a.lime_seeds}
        records, stability, ranks_by_anchor, warnings_by_type = [], [], [], defaultdict(int)
        per_class = defaultdict(list)
        for i, row in enumerate(compact_anchors):
            vals, ranks = [], []
            for lime_seed, explainer in explainers.items():
                begin = perf_counter()
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    explanation = explainer.explain_instance(
                        row, predict, labels=(1,), num_features=min(a.top_k, len(groups)),
                        num_samples=a.lime_samples,
                    )
                latency = (perf_counter() - begin) * 1000
                for warning in caught:
                    warnings_by_type[type(warning.message).__name__] += 1
                raw_neighbors = compact_pool[neighbor_idx[i]] if cat else neighbors[i]
                local_fit, anchor_fit, weights = surrogate_values(
                    explainer, explanation, 1, row, raw_neighbors)
                contributions = np.abs(weights) if cat else group_magnitudes(weights, groups)
                ranking = top_groups(contributions, a.top_k)
                ranks.append(ranking)
                measured = score_surrogate(local_fit, neighbor_probs[i], anchor_fit, anchor_probs[i])
                measured.update(synthetic_fit_r2=float(explanation.score), latency_ms=latency,
                                tree_shap_agreement_jaccard=jaccard(ranking, shap_rankings[i]))
                vals.append(measured)
            rec = {key: float(np.mean([v[key] for v in vals])) for key in vals[0]}
            records.append(rec)
            per_class[true_names[i]].append(rec)
            stability.append(float(np.mean([jaccard(x, y) for x, y in combinations(ranks, 2)])))
            ranks_by_anchor.append(ranks[0])
        rankings_by_seed.append(ranks_by_anchor)
        cross_seed = []
        if len(rankings_by_seed) > 1:
            cross_seed = [jaccard(x, y) for old in rankings_by_seed[:-1]
                          for x, y in zip(old, ranks_by_anchor)]
        seeds[seed] = {
            "method": f"stage1_lime_{variant}",
            "overall": summarize(records),
            "by_true_class": {name: summarize(items) for name, items in per_class.items()},
            "tree_shap_ms_per_anchor": shap_elapsed_ms / len(anchors),
            "max_treeshap_additivity_error": float(shap_error.max()),
            "treeshap_warning_counts": dict(shap_warning_counts),
            "within_model_lime_seed_topk_jaccard": {"n": len(stability), "mean": float(np.mean(stability))},
            "cross_model_seed_topk_jaccard": {"n": len(cross_seed), "mean": float(np.mean(cross_seed)) if cross_seed else None},
            "warning_counts": dict(warnings_by_type),
        }
        print(f"{a.dataset}: completed Stage 1 model seed {seed} on {len(anchor_ids)} test alerts", flush=True)

    if expected_source_hashes != source_fingerprints():
        raise RuntimeError("E6 source changed during execution")
    return {
        "dataset": a.dataset, "schema_version": 1,
        "scope": "Stage 1 LIME on routed test alerts; fidelity evaluated on genuine validation vectors",
        "test_scope": "official KDDTest+" if a.dataset == "nsl-kdd" else "CICIDS2017 randomized row split, not day holdout",
        "reference_gate_seed": 42, "reference_gate_threshold": threshold,
        "reference_gate_provenance": gate_provenance,
        "anchor_strata": strata, "anchors": len(anchor_ids),
        "validation_routed": int(routed_val.sum()), "validation_pool_distinct": len(compact_pool),
        "neighbors_per_anchor": a.neighbors, "per_anchor_furthest_neighbor_distance": {
            "n": len(knn), "mean": float(np.mean([np.max(dist) for _, dist in knn]))},
        "vector_overlap": vector_overlap, "background_rows": len(background),
        "sample_seed": a.sample_seed, "model_seeds": a.model_seeds,
        "model_artifacts": model_artifacts,
        "lime_seeds": a.lime_seeds, "lime_samples": a.lime_samples,
        "top_k": a.top_k, "models": seeds,
        "prepared_metadata_sha256": file_sha256(a.prepared_dir / "meta.json"),
        "runner_sha256": file_sha256(Path(__file__)),
        "source_files_sha256": {**expected_source_hashes,
                                 "e6_stage1_real_neighbors.py": file_sha256(Path(__file__))},
        "versions": {p: version(p) for p in ("lime", "pytorch-tabnet", "torch", "numpy", "pandas", "scikit-learn")},
        "limitations": [
            "Stage 1 explains P(Attack); it does not explain the Stage 2 attack subtype.",
            "The same seed-42 gate selects anchors and validation neighbors; this is not an independent capture.",
            "Validation participated in model selection; neighbor results are descriptive, not untouched-holdout evidence.",
            "LIME fits on synthetic perturbations; fidelity is scored on genuine validation vectors.",
            "No causal interpretation, SOC review, or operational SLA is established.",
        ],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset", "prepared-dir", "stage1-dir", "core-bundles-root", "out"):
        p.add_argument("--" + name, required=True, type=Path if name != "dataset" else str,
                       choices=("nsl-kdd", "cicids-2017") if name == "dataset" else None)
    for name, value in (("per-class", 30), ("neighbors", 24), ("pool-cap", 8192),
                        ("background", 512), ("lime-samples", 500), ("top-k", 5),
                        ("sample-seed", 101)):
        p.add_argument("--" + name, type=int, default=value)
    p.add_argument("--model-seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    p.add_argument("--lime-seeds", type=int, nargs="+", default=[42, 43, 44])
    a = p.parse_args()
    if a.out.exists():
        p.error("Output exists; choose a new path")
    if min(a.per_class, a.neighbors, a.pool_cap, a.background, a.lime_samples, a.top_k) < 1:
        p.error("Sizes must be positive")
    if any(len(set(values)) != len(values) or len(values) < 2 for values in (a.model_seeds, a.lime_seeds)):
        p.error("Need at least two distinct model and LIME seeds")
    result = audit(a)
    atomic_write(a.out, json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"dataset": result["dataset"], "anchors": result["anchors"],
                      "model_seeds": result["model_seeds"], "out": str(a.out)}, sort_keys=True))


if __name__ == "__main__":
    main()
