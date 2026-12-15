"""Bounded offline KernelSHAP audit of TabNet on routed NSL-KDD alerts."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from time import perf_counter
import warnings

import numpy as np
import pandas as pd

from All_models import load_artifacts, load_dataset_meta
from e3_matched_fpr import load_second, validated_probs
from e5_explain_alerts import atomic_write, validate_stage1_schema
from e6_explanation_audit import PREFIXES, compact_rows, dataset_groups, expand_rows, group_magnitudes, jaccard, lime_weight, stats, top_groups
from nsl_core import CIC_DATASET, DATASET, paths, verify_bundle
from threshold_audit import NO_ALERT_THRESHOLD, file_sha256, verify_score_manifest

BACKGROUND = 12
LIME_BACKGROUND = 512
BUDGETS = (128, 256)
TOP_K = 5
SAMPLE_SEED = 101
ATTACKS_PER_TRUE_CLASS = 25
KERNEL_SEEDS = (42, 43)
L1 = "num_features(12)"
NUMERICAL_WARNINGS = Counter()


def choose_rows(y, scores, cutoff, class_names, normal, rng, attacks_per_true_class=1):
    y, scores = np.asarray(y), np.asarray(scores)
    if (y.ndim != 1 or scores.shape != y.shape or not np.isfinite(scores).all()
        or not np.isin(y, range(len(class_names))).all() or np.any((scores < 0) | (scores > 1))
        or not (0 <= cutoff <= 1 or cutoff == NO_ALERT_THRESHOLD)):
        raise ValueError("Invalid routed test sample inputs")
    selected, support = [], {}
    for i, label in enumerate(class_names):
        eligible = np.flatnonzero((y == i) & (scores >= cutoff))
        requested = 4 if i == normal else attacks_per_true_class
        ids = np.sort(rng.choice(eligible, min(len(eligible), requested), replace=False))
        support[label] = {"routed":len(eligible), "sampled":len(ids)}
        selected.extend(ids.tolist())
    return selected, support


def validate_fixed_rows(rows, y, scores, cutoff, class_names):
    y, scores = np.asarray(y), np.asarray(scores)
    if (not isinstance(rows, list) or not rows or any(type(i) is not int for i in rows)
        or len(set(rows)) != len(rows) or min(rows) < 0 or max(rows) >= len(y)):
        raise ValueError("Fixed sample must contain unique in-range integer test row indices")
    if scores.shape != y.shape or not np.isfinite(scores).all() or np.any(scores[rows] < cutoff):
        raise ValueError("Every fixed sample row must pass this bundle's Stage 1 gate")
    if not np.isin(y[rows], range(len(class_names))).all():
        raise ValueError("Fixed sample contains an invalid true class")
    support = {label: {"routed":int(np.count_nonzero((y == i) & (scores >= cutoff))),
                       "sampled":int(np.count_nonzero(y[rows] == i))}
               for i, label in enumerate(class_names)}
    digest = hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
    return rows, support, digest


def is_full_routed_census(rows, scores, cutoff):
    scores = np.asarray(scores, dtype=float)
    rows = np.asarray(rows, dtype=int)
    return (scores.ndim == 1 and rows.ndim == 1 and np.isfinite(scores).all()
            and np.array_equal(np.sort(rows), np.flatnonzero(scores >= cutoff)))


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
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        a = np.asarray(explainer.shap_values(row.reshape(1, -1), nsamples=n_masks,
                                             l1_reg=L1, silent=True), dtype=float)
    NUMERICAL_WARNINGS.update(f"{w.category.__module__}.{w.category.__name__}" for w in caught)
    ms = (perf_counter() - start) * 1000
    base = np.asarray(explainer.expected_value, dtype=float)
    if a.shape != (1, len(row)) or base.size != 1 or not np.isfinite(a).all() or not np.isfinite(base).all():
        raise ValueError("Invalid scalar-output KernelSHAP values")
    error = abs(float(base.reshape(-1)[0]) + float(a.sum()) - target_score)
    if error > 1e-6:
        raise ValueError(f"KernelSHAP did not reconstruct the selected TabNet probability (error={error:.9g})")
    return a[0], error, ms


def main():
    NUMERICAL_WARNINGS.clear()
    import joblib
    import shap
    from lime.lime_tabular import LimeTabularExplainer

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True, help="Trusted Core bundle")
    p.add_argument("--out", type=Path, required=True, help="Report JSON outside the model bundle")
    p.add_argument("--dataset", choices=(DATASET, CIC_DATASET), default=DATASET)
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu", help="TabNet inference device")
    p.add_argument("--attacks-per-true-class", type=int, default=ATTACKS_PER_TRUE_CLASS,
                   help="Maximum routed test alerts sampled per true attack class (benign remains capped at 4)")
    p.add_argument("--row-indices-file", type=Path,
                   help="Optional JSON list of fixed test row indices shared across model seeds")
    p.add_argument("--census-ranking", action="store_true",
                   help="Run one locked 256-mask/seed-42 KernelSHAP ranking per row in a complete routed census")
    a = p.parse_args()
    if a.attacks_per_true_class < 1:
        p.error("--attacks-per-true-class must be positive")
    root = a.bundle.resolve()
    if a.out.resolve().is_relative_to(root):
        p.error("Output must be outside the model bundle")
    seed = verify_bundle(root, a.dataset)
    files = paths(root, seed, a.dataset)
    stage1, prepared = files["stage1"], files["prepared"]
    verify_score_manifest(prepared, stage1)
    meta = json.loads((prepared/"meta.json").read_text())
    expected_dataset = {DATASET: "NSL-KDD", CIC_DATASET: "CICIDS-2017"}[a.dataset]
    if meta.get("dataset") != expected_dataset or meta.get("oversample") != "none":
        p.error(f"Expected genuine unresampled {expected_dataset} train rows")
    names, normal = load_dataset_meta(prepared)
    train, _, test, _, _, y = load_artifacts(prepared)
    cols = list(train.columns)
    if cols != meta["feature_names"] or list(test.columns) != cols:
        raise ValueError("Prepared feature order differs from metadata")
    cutoff = float(json.loads((stage1/"threshold.json").read_text())["threshold"])
    scores = np.load(stage1/"p_attack_test.npy", allow_pickle=False)
    rng = np.random.default_rng(SAMPLE_SEED)
    fixed_sample_hash = None
    if a.row_indices_file:
        try:
            rows, support, fixed_sample_hash = validate_fixed_rows(
                json.loads(a.row_indices_file.read_text()), y, scores, cutoff, names)
        except (ValueError, TypeError) as exc:
            p.error(str(exc))
    else:
        rows, support = choose_rows(y, scores, cutoff, names, normal, rng, a.attacks_per_true_class)
    full_routed_census = a.row_indices_file is not None and is_full_routed_census(rows, scores, cutoff)
    if a.census_ranking and not full_routed_census:
        p.error("--census-ranking requires every row routed by the frozen Stage 1 gate")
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
    model, fingerprints = load_second(files["experiment"]/a.dataset, seed, "tabnet", "kmeans_smote",
                                      names, ids, legacy_bundle=root, device=a.device)
    runtime = {"device": a.device}
    if a.device == "cuda":
        import torch
        if not torch.cuda.is_available():
            p.error("CUDA requested but no CUDA device is available")
        from importlib.metadata import version
        runtime.update({"python_version": __import__("platform").python_version(),
                        "torch_version": torch.__version__, "cuda_version": torch.version.cuda,
                        "gpu_name": torch.cuda.get_device_name(0), "numpy_version": np.__version__,
                        "scikit_learn_version": version("scikit-learn"),
                        "shap_version": shap.__version__, "pytorch_tabnet_version": version("pytorch-tabnet")})
    q = validated_probs(model.predict_proba(x), len(x), len(ids))
    targets = q.argmax(axis=1)
    if a.census_ranking:
        masks = None
    else:
        masks = np.asarray(model.explain_masks(x), dtype=float)
        if masks.shape != x.shape or not np.isfinite(masks).all() or (masks < 0).any():
            raise ValueError("Invalid TabNet masks")
    groups = dataset_groups(a.dataset, meta, train)
    dim_names = ([cols[g[0]] if len(g) == 1 else PREFIXES[i].rstrip("_")
                  for i, g in enumerate(groups)] if a.dataset == DATASET
                 else [cols[g[0]] for g in groups])
    cat = [i for i,g in enumerate(groups) if len(g) > 1]
    compact = compact_rows(x.to_numpy(), groups)
    if len(train) < BACKGROUND:
        raise ValueError("Not enough genuine background records")
    background_indices = rng.choice(len(train), min(LIME_BACKGROUND, len(train)), replace=False)
    true_bg = compact_rows(train.iloc[background_indices].to_numpy(), groups)
    bg = true_bg[:BACKGROUND].copy()  # uniform first entries of the sampled genuine train rows
    predict = group_predictor(model, groups, cols, len(attacks))
    if not np.allclose(predict(compact), q, atol=1e-7, rtol=1e-6):
        raise ValueError("Grouping changed TabNet probabilities on original alerts")
    lime = (None if a.census_ranking else LimeTabularExplainer(
             true_bg, feature_names=dim_names, class_names=attacks,
             categorical_features=cat, categorical_names={i:["unknown", *[cols[k] for k in groups[i]]] for i in cat},
             mode="classification", random_state=42))
    expl = {int(k):shap.KernelExplainer(group_predictor(model,groups,cols,len(attacks),int(k)), bg, link="identity")
            for k in np.unique(targets)}
    errors = []
    base_scores = {}
    latencies = {str(n):[] for n in BUDGETS}
    budget_rank, random_seed_rank, mask_rank, lime_rank, lime_r2 = [], [], [], [], []
    global_abs_by_predicted_class = {name: np.zeros(len(groups), dtype=np.float64) for name in attacks}
    global_support_by_predicted_class = Counter()
    run_started = perf_counter()
    for row_i, row in enumerate(compact):
        if row_i == 0 or (row_i + 1) % 500 == 0 or row_i + 1 == len(compact):
            print(json.dumps({"kernelshap_progress": row_i + 1, "of": len(compact), "model_seed": seed}),
                  flush=True)
        label = int(targets[row_i])
        q0 = float(q[row_i, label])
        # CUDA may differ slightly by batch shape; check local accuracy against the exact
        # same grouped predictor and one-row batch that KernelExplainer evaluates at the anchor.
        target_score = float(predict(row.reshape(1, -1))[0, label])
        if a.census_ranking:
            values, error, elapsed_ms = kernel_values(
                expl[label], row, target_score, BUDGETS[1], KERNEL_SEEDS[0])
            errors.append(error)
            latencies[str(BUDGETS[1])].append(elapsed_ms)
            global_abs_by_predicted_class[attacks[label]] += np.abs(values)
            global_support_by_predicted_class[attacks[label]] += 1
            base_scores[attacks[label]] = float(expl[label].expected_value)
            continue
        k1, e1, t1 = kernel_values(expl[label], row, target_score, BUDGETS[0], KERNEL_SEEDS[0])
        k2, e2, t2 = kernel_values(expl[label], row, target_score, BUDGETS[1], KERNEL_SEEDS[0])
        k3, e3, t3 = kernel_values(expl[label], row, target_score, BUDGETS[1], KERNEL_SEEDS[1])
        errors.extend([e1,e2,e3])
        latencies[str(BUDGETS[0])].append(t1)
        latencies[str(BUDGETS[1])].extend([t2,t3])
        lo, hi, alternative = (top_groups(np.abs(w),TOP_K) for w in (k1,k2,k3))
        budget_rank.append(jaccard(lo,hi)); random_seed_rank.append(jaccard(hi,alternative))
        global_abs_by_predicted_class[attacks[label]] += np.abs(k2)
        global_support_by_predicted_class[attacks[label]] += 1
        base_scores[attacks[label]] = float(expl[label].expected_value)
        mask_rank.append(jaccard(hi,top_groups(group_magnitudes(masks[row_i],groups), TOP_K)))
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            lx = lime.explain_instance(row, predict, labels=(label,), num_features=TOP_K,num_samples=500)
        NUMERICAL_WARNINGS.update(f"{w.category.__module__}.{w.category.__name__}" for w in caught)
        if not np.isclose(lx.predict_proba[label],q0,atol=1e-7,rtol=1e-6):
            raise ValueError("LIME comparison did not target the predicted TabNet class")
        lime_rank.append(jaccard(hi,top_groups(np.abs(lime_weight(lx,label,len(groups))),TOP_K)))
        lime_r2.append(float(lx.score))
    full_routed_census = a.row_indices_file is not None and is_full_routed_census(rows, scores, cutoff)
    report = {
        "dataset":expected_dataset, "dataset_id":a.dataset,
        "attack_class_names":attacks,
        "scope":"full gate-routed test census; offline Stage 2 only" if full_routed_census
                else "class-stratified gate-routed test sample; offline Stage 2 only",
        "model_seed":seed, "sample_seed":SAMPLE_SEED, "gate_threshold":cutoff, "alerts":len(rows),
        "inference_device":a.device, "requested_attacks_per_true_class":a.attacks_per_true_class,
        "sample_selection":("all rows routed by this seed's frozen Stage 1 gate" if full_routed_census
                            else "fixed shared test-row indices" if fixed_sample_hash
                            else "seeded true-class stratified routed test sample"),
        "shared_sample_indices_sha256":fixed_sample_hash,
        "runtime":runtime,
        "by_true_label":support, "by_predicted_attack_class":dict(Counter(attacks[j] for j in targets)),
        "target":"TabNet conditional probability for the predicted attack type; identity link",
        "background_rows":len(bg), "lime_background_rows":None if a.census_ranking else len(true_bg),
        "lime_samples":None if a.census_ranking else 500,
        "groups":len(groups), "top_k":TOP_K,
        "requested_kernel_masks":[BUDGETS[1]] if a.census_ranking else list(BUDGETS),
        "kernel_seeds":[KERNEL_SEEDS[0]] if a.census_ranking else list(KERNEL_SEEDS),
        "kernel_l1_reg":L1, "tabnet_artifacts_sha256":fingerprints, "shap_version":shap.__version__,
        "bundle_manifest_sha256":file_sha256(root / "bundle.json"),
        "source_artifact_sha256": {
            name:file_sha256(Path(__file__).resolve().parent / name)
            for name in ("stage2_kernelshap_audit.py", "e6_explanation_audit.py", "tabnet_model.py",
                         "e3_matched_fpr.py", "All_models.py", "nsl_core.py", "threshold_audit.py")
        } | {"colab_kernelshap_run.py":file_sha256(root.parents[2] / "scripts" / "colab_kernelshap_run.py")
             if (root.parents[2] / "scripts" / "colab_kernelshap_run.py").is_file()
             else "executed-from-local-colab-cli"},
        "prepared_data_sha256": {
            name:file_sha256(prepared / name)
            for name in ("meta.json", "X_train.pkl", "Y_train.pkl", "X_test.pkl", "Y_test.pkl")
        },
        "lime_background_row_indices_sha256":None if a.census_ranking else hashlib.sha256(
            np.asarray(background_indices, dtype="<i8").tobytes()).hexdigest(),
        "kernel_background_row_indices_sha256":hashlib.sha256(
            np.asarray(background_indices[:BACKGROUND], dtype="<i8").tobytes()).hexdigest(),
        "local_explainer_numerical_warning_counts":dict(NUMERICAL_WARNINGS),
        "conditional_probability_baseline_by_predicted_class":base_scores,
        "max_additivity_error":max(errors),
        "kernel_ms_by_requested_budget":({str(BUDGETS[1]):stats(latencies[str(BUDGETS[1])])}
                                          if a.census_ranking else {k:stats(v) for k,v in latencies.items()}),
        "top_k_jaccard_128_vs_256":None if a.census_ranking else stats(budget_rank),
        "top_k_jaccard_seed_42_vs_43_at_256":None if a.census_ranking else stats(random_seed_rank),
        "top_k_jaccard_vs_masks":None if a.census_ranking else stats(mask_rank),
        "top_k_jaccard_vs_lime":None if a.census_ranking else stats(lime_rank),
        "stage2_kernelshap_mean_abs_by_predicted_class": {
            name: {"support":int(global_support_by_predicted_class[name]),
                  "top_features":[{"feature":dim_names[j],
                                    "mean_abs":float(global_abs_by_predicted_class[name][j] /
                                                     global_support_by_predicted_class[name])}
                                   for j in np.argsort(-global_abs_by_predicted_class[name], kind="stable")[:TOP_K]]}
            for name in attacks if global_support_by_predicted_class[name]
        },
        "lime_r2":None if a.census_ranking else stats(lime_r2),
        "limitations":["One model seed and one train background; rankings are descriptive for the fixed class-stratified test sample.",
                       "Coalitions preserve grouped one-hot exclusivity where groups exist, not other feature relationships or real flows.",
                       "Additivity is a bookkeeping check, not evidence of causal validity or stable feature rankings.",
                       "No changes to model, gate, or online alert path."],
    }
    if a.census_ranking:
        report.update({
            "scope": "full gate-routed test census; offline Stage 2 only",
            "census_ranking_only": True,
            "elapsed_seconds": perf_counter() - run_started,
            "limitations": [
                "One locked 256-mask KernelSHAP seed is applied to every row routed by this seed's frozen Stage 1 gate.",
                "Budget and explainer-seed stability are reported separately on the fixed stratified sample.",
                "This census uses a previously evaluated test split and is not an independent holdout.",
                "KernelSHAP coalitions preserve grouped one-hot exclusivity where groups exist, not all flow constraints.",
                "Full coverage and additivity do not establish causal validity, explanation faithfulness, or SOC usefulness.",
            ],
        })
    atomic_write(a.out, json.dumps(report,indent=2,allow_nan=False) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
