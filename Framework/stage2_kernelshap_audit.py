"""Bounded offline KernelSHAP audit of TabNet on routed NSL-KDD alerts."""
import argparse
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from All_models import load_artifacts, load_dataset_meta
from e3_matched_fpr import load_second, validated_probs
from e5_explain_alerts import atomic_write, validate_stage1_schema
from e6_explanation_audit import PREFIXES, compact_rows, expand_rows, group_magnitudes, jaccard, lime_weight, nsl_groups, stats, top_groups
from nsl_core import paths, verify_bundle
from threshold_audit import NO_ALERT_THRESHOLD, verify_score_manifest

BACKGROUND = 12
LIME_BACKGROUND = 512
BUDGETS = (128, 256)
TOP_K = 5
SAMPLE_SEED = 101
KERNEL_SEEDS = (42, 43)
L1 = "num_features(12)"


def choose_rows(y, scores, cutoff, class_names, normal, rng):
    y, scores = np.asarray(y), np.asarray(scores)
    if (y.ndim != 1 or scores.shape != y.shape or not np.isfinite(scores).all()
        or not np.isin(y, range(len(class_names))).all() or np.any((scores < 0) | (scores > 1))
        or not (0 <= cutoff <= 1 or cutoff == NO_ALERT_THRESHOLD)):
        raise ValueError("Invalid routed test sample inputs")
    selected, support = [], {}
    for i, label in enumerate(class_names):
        eligible = np.flatnonzero((y == i) & (scores >= cutoff))
        ids = np.sort(rng.choice(eligible, min(len(eligible), 4 if i == normal else 1), replace=False))
        support[label] = {"routed":len(eligible), "sampled":len(ids)}
        selected.extend(ids.tolist())
    return selected, support


def group_predictor(model, groups, columns, classes, target=None):
    if target is not None and not 0 <= target < classes:
        raise ValueError("Invalid TabNet class column")

    def score(x):
        frame = pd.DataFrame(expand_rows(np.asarray(x), groups), columns=columns)
        q = validated_probs(model.predict_proba(frame), len(frame), classes)
        return q if target is None else q[:, target]

    return score


def kernel_values(explainer, row, target_score, n_masks, seed):
    # KernelExplainer in SHAP 0.46 uses NumPy's process-local global RNG.
    np.random.seed(seed)
    start = perf_counter()
    a = np.asarray(explainer.shap_values(row.reshape(1, -1), nsamples=n_masks,
                                         l1_reg=L1, silent=True), dtype=float)
    ms = (perf_counter() - start) * 1000
    base = np.asarray(explainer.expected_value, dtype=float)
    if a.shape != (1, len(row)) or base.size != 1 or not np.isfinite(a).all() or not np.isfinite(base).all():
        raise ValueError("Invalid scalar-output KernelSHAP values")
    error = abs(float(base.reshape(-1)[0]) + float(a.sum()) - target_score)
    if error > 1e-6:
        raise ValueError("KernelSHAP did not reconstruct the selected TabNet probability")
    return a[0], error, ms


def main():
    import joblib
    import shap
    from lime.lime_tabular import LimeTabularExplainer

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True, help="Trusted NSL bundle created by nsl_core.py train")
    p.add_argument("--out", type=Path, required=True, help="Aggregate JSON outside the NSL bundle")
    a = p.parse_args()
    root = a.bundle.resolve()
    if a.out.resolve().is_relative_to(root):
        p.error("Output must be outside the model bundle")
    seed = verify_bundle(root)
    files = paths(root, seed)
    stage1, prepared = files["stage1"], files["prepared"]
    verify_score_manifest(prepared, stage1)
    meta = json.loads((prepared/"meta.json").read_text())
    if meta.get("dataset") != "NSL-KDD" or meta.get("oversample") != "none":
        p.error("Expected genuine unresampled NSL-KDD train rows")
    names, normal = load_dataset_meta(prepared)
    train, _, test, _, _, y = load_artifacts(prepared)
    cols = list(train.columns)
    if cols != meta["feature_names"] or list(test.columns) != cols:
        raise ValueError("Prepared feature order differs from metadata")
    cutoff = float(json.loads((stage1/"threshold.json").read_text())["threshold"])
    scores = np.load(stage1/"p_attack_test.npy", allow_pickle=False)
    rng = np.random.default_rng(SAMPLE_SEED)
    rows, support = choose_rows(y, scores, cutoff, names, normal, rng)
    if not support[names[normal]]["sampled"] or not any(support[c]["sampled"] for i,c in enumerate(names) if i != normal):
        raise ValueError("Pilot needs detected attacks and benign false positives")
    x = test.iloc[rows]
    gate = joblib.load(stage1/"model.joblib")  # only the verified local checkpoint
    validate_stage1_schema(gate, cols)
    gated = validated_probs(gate.predict_proba(x), len(x), 2)[:,1]
    if not np.allclose(gated, scores[rows], atol=1e-10, rtol=1e-7) or np.any(gated < cutoff):
        raise ValueError("Stage 1 checkpoint and cached routed sample disagree")
    ids = [i for i in range(len(names)) if i != normal]
    attacks = [names[i] for i in ids]
    model, fingerprints = load_second(files["experiment"]/"nsl-kdd", seed, "tabnet", "kmeans_smote",
                                      names, ids, legacy_bundle=root)
    q = validated_probs(model.predict_proba(x), len(x), len(ids))
    targets = q.argmax(axis=1)
    masks = np.asarray(model.explain_masks(x), dtype=float)
    if masks.shape != x.shape or not np.isfinite(masks).all() or (masks < 0).any():
        raise ValueError("Invalid TabNet masks")
    groups = nsl_groups(cols)
    dim_names = [cols[g[0]] if len(g) == 1 else PREFIXES[i].rstrip("_") for i,g in enumerate(groups)]
    cat = [i for i,g in enumerate(groups) if len(g) > 1]
    compact = compact_rows(x.to_numpy(), groups)
    if len(train) < BACKGROUND:
        raise ValueError("Not enough genuine background records")
    true_bg = compact_rows(train.iloc[rng.choice(len(train), min(LIME_BACKGROUND,len(train)), replace=False)].to_numpy(), groups)
    bg = true_bg[:BACKGROUND].copy()  # uniform first entries of the sampled genuine train rows
    predict = group_predictor(model, groups, cols, len(attacks))
    if not np.allclose(predict(compact), q, atol=1e-7, rtol=1e-6):
        raise ValueError("Grouping changed TabNet probabilities on original alerts")
    lime = LimeTabularExplainer(true_bg, feature_names=dim_names, class_names=attacks,
             categorical_features=cat, categorical_names={i:["unknown", *[cols[k] for k in groups[i]]] for i in cat},
             mode="classification", random_state=42)
    expl = {int(k):shap.KernelExplainer(group_predictor(model,groups,cols,len(attacks),int(k)), bg, link="identity")
            for k in np.unique(targets)}
    errors = []
    base_scores = {}
    latencies = {str(n):[] for n in BUDGETS}
    budget_rank, random_seed_rank, mask_rank, lime_rank, lime_r2 = [], [], [], [], []
    for row_i, row in enumerate(compact):
        label = int(targets[row_i])
        q0 = float(q[row_i, label])
        k1, e1, t1 = kernel_values(expl[label], row, q0, BUDGETS[0], KERNEL_SEEDS[0])
        k2, e2, t2 = kernel_values(expl[label], row, q0, BUDGETS[1], KERNEL_SEEDS[0])
        k3, e3, t3 = kernel_values(expl[label], row, q0, BUDGETS[1], KERNEL_SEEDS[1])
        errors.extend([e1,e2,e3])
        latencies[str(BUDGETS[0])].append(t1)
        latencies[str(BUDGETS[1])].extend([t2,t3])
        lo, hi, alternative = (top_groups(np.abs(w),TOP_K) for w in (k1,k2,k3))
        budget_rank.append(jaccard(lo,hi)); random_seed_rank.append(jaccard(hi,alternative))
        base_scores[attacks[label]] = float(expl[label].expected_value)
        mask_rank.append(jaccard(hi,top_groups(group_magnitudes(masks[row_i],groups), TOP_K)))
        lx = lime.explain_instance(row, predict, labels=(label,), num_features=TOP_K,num_samples=500)
        if not np.isclose(lx.predict_proba[label],q0,atol=1e-7,rtol=1e-6):
            raise ValueError("LIME comparison did not target the predicted TabNet class")
        lime_rank.append(jaccard(hi,top_groups(np.abs(lime_weight(lx,label,len(groups))),TOP_K)))
        lime_r2.append(float(lx.score))
    report = {
        "dataset":"NSL-KDD", "scope":"selected routed KDDTest+; offline Stage 2 only",
        "model_seed":seed, "sample_seed":SAMPLE_SEED, "gate_threshold":cutoff, "alerts":len(rows),
        "by_true_label":support, "by_predicted_attack_class":dict(Counter(attacks[j] for j in targets)),
        "target":"TabNet conditional probability for the predicted attack type; identity link",
        "background_rows":len(bg), "lime_background_rows":len(true_bg), "lime_samples":500,
        "groups":len(groups), "top_k":TOP_K, "requested_kernel_masks":list(BUDGETS), "kernel_seeds":list(KERNEL_SEEDS),
        "kernel_l1_reg":L1, "tabnet_artifacts_sha256":fingerprints, "shap_version":shap.__version__,
        "conditional_probability_baseline_by_predicted_class":base_scores,
        "max_additivity_error":max(errors), "kernel_ms_by_requested_budget":{k:stats(v) for k,v in latencies.items()},
        "top_k_jaccard_128_vs_256":stats(budget_rank), "top_k_jaccard_seed_42_vs_43_at_256":stats(random_seed_rank),
        "top_k_jaccard_vs_masks":stats(mask_rank), "top_k_jaccard_vs_lime":stats(lime_rank),
        "lime_r2":stats(lime_r2),
        "limitations":["Only one model seed and one small sampled train background.",
                       "Coalitions preserve one-hot exclusivity, not other feature relationships or real flows.",
                       "Additivity is a bookkeeping check, not evidence of causal validity or stable feature rankings.",
                       "No changes to model, gate, or online alert path."],
    }
    atomic_write(a.out, json.dumps(report,indent=2,allow_nan=False) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
