"""Check whether donor hybrids stay near genuine local validation records."""
import argparse
import json
from collections import defaultdict
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from All_models import load_dataset_meta
from e2_artifacts import verify_e2_split
from e3_matched_fpr import load_second, validated_probs
from e5_explain_alerts import atomic_write
from e6_explanation_audit import (compact_rows, dataset_groups, donor_replace, expand_rows,
                                  group_magnitudes, lime_weight, sample_routed, top_groups)
from e6_real_neighbors import nearest, train_scale, unique_pool
from threshold_audit import file_sha256, select_threshold, verify_score_manifest


def distances(points, reference, categorical, scale):
    """Groupwise clipped L1 for compact finite rows; no generated reference points."""
    q, r, scale = np.asarray(points, dtype=float), np.asarray(reference, dtype=float), np.asarray(scale, dtype=float)
    if (q.ndim != 2 or r.ndim != 2 or q.shape[1] != r.shape[1] or scale.shape != (q.shape[1],)
            or not len(q) or not len(r) or not np.isfinite(q).all() or not np.isfinite(r).all()
            or not np.isfinite(scale).all() or not (scale > 0).all()):
        raise ValueError("Invalid compact distance arrays")
    d = np.minimum(np.abs(q[:, None, :] - r[None, :, :]) / scale, 1.)
    for index in categorical:
        d[:, :, index] = q[:, None, index] != r[None, :, index]
    return d.mean(axis=2)


def local_reference_cutoff(local_rows, categorical, scale, quantile=95.):
    """P95 leave-one-out nearest distance among real neighbors around one anchor."""
    local_rows = np.asarray(local_rows, dtype=float)
    if local_rows.ndim != 2 or len(local_rows) < 3 or not 0 < quantile < 100:
        raise ValueError("Need at least three genuine rows and an interior quantile")
    d = distances(local_rows, local_rows, categorical, scale)
    np.fill_diagonal(d, np.inf)
    nearest_real = d.min(axis=1)
    return float(np.percentile(nearest_real, quantile)), nearest_real


def stats(values):
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or not len(x) or not np.isfinite(x).all():
        raise ValueError("Expected finite one-dimensional measurements")
    return {"n": int(len(x)), "mean": float(x.mean()), "median": float(np.median(x)),
            "p95": float(np.percentile(x, 95))}


def run(a):
    from lime.lime_tabular import LimeTabularExplainer
    import joblib
    import shap

    expected = verify_e2_split(a.e2_root, a.dataset, a.prepared_dir)
    verify_score_manifest(a.prepared_dir, a.stage1_dir)
    names, normal = load_dataset_meta(a.prepared_dir)
    meta = json.loads((a.prepared_dir / "meta.json").read_text())
    xtr, xv, xte = (pd.read_pickle(a.prepared_dir / f"X_{part}.pkl") for part in ("train", "val", "test"))
    yv, ye = (np.asarray(pd.read_pickle(a.prepared_dir / f"Y_{part}.pkl")) for part in ("val", "test"))
    columns = list(xtr.columns)
    groups = dataset_groups(a.dataset, meta, xtr)
    cat = [i for i, g in enumerate(groups) if len(g) > 1]
    if a.top_k > len(groups) or any(list(frame.columns) != columns for frame in (xv, xte)):
        raise ValueError("Feature groups or frame schema mismatch")

    threshold = float(json.loads((a.stage1_dir / "threshold.json").read_text())["threshold"])
    pv, pt = (np.load(a.stage1_dir / f"p_attack_{s}.npy", allow_pickle=False) for s in ("val", "test"))
    if (pv.shape != (len(xv),) or pt.shape != (len(xte),) or not np.isfinite(pv).all()
            or not np.isfinite(pt).all() or not ((0 <= pv) & (pv <= 1)).all()
            or not ((0 <= pt) & (pt <= 1)).all()
            or select_threshold((yv != normal).astype(int), pv, 0.01)["threshold"] != threshold):
        raise ValueError("Reference gate scores are invalid or misaligned")
    rng_anchor, rng_pool, rng_bg = (np.random.default_rng(s) for s in np.random.SeedSequence(a.sample_seed).spawn(3))
    anchor_ids, strata = sample_routed(ye, pt >= threshold, names, a.per_class, rng_anchor)
    if not anchor_ids:
        raise ValueError("No test alerts passed the frozen gate")
    validation_ids = np.flatnonzero(pv >= threshold)
    validation_ids = rng_pool.permutation(validation_ids)[:a.pool_cap]
    pool = xv.iloc[validation_ids].to_numpy(dtype=float)
    compact_pool = compact_rows(pool, groups)
    keep = unique_pool(compact_pool)
    pool, compact_pool = pool[keep], compact_pool[keep]
    base = xtr.iloc[rng_bg.choice(len(xtr), min(a.background, len(xtr)), replace=False)].to_numpy(dtype=float)
    compact_base = compact_rows(base, groups)
    scale = train_scale(compact_base)
    anchors = xte.iloc[anchor_ids].to_numpy(dtype=float)
    compact_anchors = compact_rows(anchors, groups)
    knn = [nearest(compact_pool, row, cat, scale, a.neighbors) for row in compact_anchors]
    neighbor_ids = np.stack([item[0] for item in knn])
    donor_rng = np.random.default_rng(a.sample_seed + 1009)
    donor_ids = [donor_rng.choice(ids, size=a.donors, replace=False) for ids in neighbor_ids]
    random_orders = [[donor_rng.permutation(len(groups)) for _ in range(a.donors)] for _ in neighbor_ids]

    ids = [i for i in range(len(names)) if i != normal]
    model, model_hashes = load_second(a.e2_root / a.dataset, a.model_seed, "tabnet", "kmeans_smote", names, ids,
                                     extra_files=("test_proba.npy",))
    stage1 = joblib.load(a.stage1_dir / "model.joblib")
    tree = shap.TreeExplainer(stage1.booster_, model_output="raw", feature_perturbation="tree_path_dependent")
    stage1_rank = []
    for row in anchors:
        sv = tree.shap_values(pd.DataFrame(row.reshape(1, -1), columns=columns))
        sv = np.asarray(sv, dtype=float)
        if sv.ndim == 3 and sv.shape[1] == 1:
            sv = sv[:, 0, :]
        stage1_rank.append(top_groups(group_magnitudes(sv[0], groups), a.top_k))

    import torch
    torch.set_num_threads(1)
    probs = validated_probs(model.predict_proba(pd.DataFrame(anchors, columns=columns)), len(anchors), len(ids))
    model_dir = (a.e2_root / a.dataset / "tabnet_kmeans_smote" / f"seed{a.model_seed}" / "runs" /
                 "tabnet_kmeans_smote" / f"seed{a.model_seed}")
    oracle = np.load(model_dir / "test_proba.npy", mmap_mode="r", allow_pickle=False)
    true_attack = ye[anchor_ids] != normal
    positions = np.cumsum(ye != normal)[anchor_ids] - 1
    if not true_attack.any() or not np.allclose(probs[true_attack], oracle[positions[true_attack]],
                                                rtol=1e-4, atol=1e-5):
        raise ValueError("Reloaded TabNet scores disagree with the archived test probabilities")
    mask = np.asarray(model.explain_masks(pd.DataFrame(anchors, columns=columns)), dtype=float)
    if mask.shape != anchors.shape or not np.isfinite(mask).all():
        raise ValueError("TabNet returned invalid masks")
    mask_rank = [top_groups(group_magnitudes(row, groups), a.top_k) for row in mask]
    attack_names = [names[i] for i in ids]
    raw_explainer = LimeTabularExplainer(base, feature_names=columns, class_names=attack_names,
                                         random_state=a.lime_seed)
    compact = compact_rows(base, groups)
    grouped_explainer = (LimeTabularExplainer(
        compact, feature_names=[f"group_{i}" for i in range(len(groups))],
        categorical_features=cat, class_names=attack_names, random_state=a.lime_seed) if cat else None)

    variants = {"tree_shap": stage1_rank, "tabnet_masks": mask_rank}
    for method in (("standard_lime", "grouped_lime") if cat else ("standard_lime",)):
        explainer = raw_explainer if method == "standard_lime" else grouped_explainer
        ranks = []
        for i, row in enumerate(anchors):
            target = int(np.argmax(probs[i]))
            if method == "standard_lime":
                exp = explainer.explain_instance(row, model.predict_proba, labels=(target,),
                                                 num_features=a.top_k, num_samples=a.lime_samples)
                weights = lime_weight(exp, target, len(columns))
                rank = top_groups(group_magnitudes(weights, groups), a.top_k)
            else:
                compact_row = compact_anchors[i]
                predict = lambda values: model.predict_proba(pd.DataFrame(expand_rows(values, groups), columns=columns))
                exp = explainer.explain_instance(compact_row, predict, labels=(target,),
                                                 num_features=a.top_k, num_samples=a.lime_samples)
                weights = lime_weight(exp, target, len(groups))
                rank = top_groups(np.abs(weights), a.top_k)
            ranks.append(rank)
        variants[method] = ranks

    # One local support threshold per anchor, calibrated only from genuine validation neighbors.
    cutoffs, anchor_to_pool = [], []
    real_neighbor_radii = []
    local_neighbors = compact_pool[neighbor_ids]
    for i, neighborhood in enumerate(local_neighbors):
        cutoff, loo = local_reference_cutoff(neighborhood, cat, scale)
        cutoffs.append(cutoff)
        real_neighbor_radii.extend(loo.tolist())
        anchor_to_pool.append(float(distances(compact_anchors[i:i+1], neighborhood, cat, scale).min()))

    measurements = defaultdict(lambda: {k: [] for k in (
        "top_nearest_local_distance", "random_nearest_local_distance", "top_outlier",
        "random_outlier", "anchor_nearest_local_distance", "outlier_threshold")})
    for i, row in enumerate(anchors):
        neighborhood = local_neighbors[i]
        target_order = {"tree_shap": variants["tree_shap"][i],
                        "tabnet_masks": variants["tabnet_masks"][i],
                        **{k: v[i] for k, v in variants.items() if k in ("standard_lime", "grouped_lime")}}
        for method, top in target_order.items():
            if not top:
                continue
            donors = pool[donor_ids[i]]
            rand = random_orders[i]
            top_hybrids = np.vstack([donor_replace(row, d, groups, top) for d in donors])
            random_hybrids = np.vstack([donor_replace(row, d, groups, order[:len(top)])
                                        for d, order in zip(donors, rand)])
            top_dist = distances(compact_rows(top_hybrids, groups), neighborhood, cat, scale).min(axis=1)
            random_dist = distances(compact_rows(random_hybrids, groups), neighborhood, cat, scale).min(axis=1)
            rec = measurements[method]
            rec["top_nearest_local_distance"].extend(top_dist.tolist())
            rec["random_nearest_local_distance"].extend(random_dist.tolist())
            rec["top_outlier"].extend((top_dist > cutoffs[i]).astype(float).tolist())
            rec["random_outlier"].extend((random_dist > cutoffs[i]).astype(float).tolist())
            rec["anchor_nearest_local_distance"].append(anchor_to_pool[i])
            rec["outlier_threshold"].append(cutoffs[i])
            rec.setdefault("anchor_outlier", []).append(float(anchor_to_pool[i] > cutoffs[i]))

    result = {}
    for method, fields in measurements.items():
        result[method] = {
            "anchors": int(len(fields["anchor_nearest_local_distance"])),
            "top_hybrids": stats(fields["top_nearest_local_distance"]),
            "random_hybrids": stats(fields["random_nearest_local_distance"]),
            "top_outlier_fraction": stats(fields["top_outlier"]),
            "random_outlier_fraction": stats(fields["random_outlier"]),
            "test_anchor_outlier_fraction": stats(fields["anchor_outlier"]),
            "anchor_to_local_pool": stats(fields["anchor_nearest_local_distance"]),
            "local_p95_reference_cutoff": stats(fields["outlier_threshold"]),
        }
    return {"schema_version": 1, "dataset": a.dataset, "scope": "exploratory plausibility diagnostic for donor hybrids",
            "model_seed": a.model_seed, "sample_seed": a.sample_seed, "lime_seed": a.lime_seed,
            "anchors": len(anchor_ids), "anchor_strata": strata, "neighbors_per_anchor": a.neighbors,
            "donors_per_anchor": a.donors, "top_k": a.top_k,
            "local_reference": "P95 leave-one-out nearest-neighbor distance among 24 genuine routed validation neighbors, using clipped train-background-scaled group L1",
            "validation_pool_distinct": len(compact_pool), "background_rows": len(base),
            "genuine_neighbor_leave_one_out_distance": stats(real_neighbor_radii),
            "source_split_sha256": expected, "stage2_artifact_sha256": model_hashes,
            "stage1_score_manifest_sha256": file_sha256(a.stage1_dir / "score_manifest.json"),
            "source_files_sha256": {name: file_sha256(Path(__file__).resolve().parent / name) for name in (
                "e6_donor_plausibility.py", "e6_explanation_audit.py", "e6_real_neighbors.py",
                "e2_artifacts.py", "e3_matched_fpr.py", "e5_explain_alerts.py", "All_models.py",
                "threshold_audit.py", "tabnet_model.py")},
            "versions": {name: version(name) for name in ("numpy", "pandas", "lime", "pytorch-tabnet", "scikit-learn")},
            "metrics": result,
            "limitations": ["One predeclared model seed and one LIME seed; this is not a replacement for the five-seed E6 study.",
                            "Local empirical distance is a plausibility proxy, not a network-protocol or causal validity check.",
                            "Hybrid rows were never used as alert examples or training data.",
                            "Thresholds use genuine validation neighborhoods; test anchors are descriptive and were not used to select models or thresholds."]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", choices=("nsl-kdd", "cicids-2017"), required=True)
    p.add_argument("--prepared-dir", type=Path, required=True)
    p.add_argument("--stage1-dir", type=Path, required=True)
    p.add_argument("--e2-root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--per-class", type=int, default=30)
    p.add_argument("--neighbors", type=int, default=24)
    p.add_argument("--donors", type=int, default=8)
    p.add_argument("--pool-cap", type=int, default=8192)
    p.add_argument("--background", type=int, default=512)
    p.add_argument("--lime-samples", type=int, default=500)
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--sample-seed", type=int, default=101)
    p.add_argument("--lime-seed", type=int, default=42)
    p.add_argument("--model-seed", type=int, default=42)
    a = p.parse_args()
    if min(a.per_class, a.neighbors, a.donors, a.pool_cap, a.background, a.lime_samples, a.top_k) < 1:
        p.error("All sample sizes must be positive")
    if a.donors > a.neighbors or a.out.exists():
        p.error("Donors cannot exceed neighbors and output must not exist")
    report = run(a)
    atomic_write(a.out, json.dumps(report, allow_nan=False, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"dataset": report["dataset"], "anchors": report["anchors"],
                      "methods": list(report["metrics"])}, allow_nan=False))


if __name__ == "__main__":
    main()
