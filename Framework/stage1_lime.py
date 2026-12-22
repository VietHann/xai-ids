"""Stage 1 LIME on prepared features; NSL-KDD one-hot columns are grouped, CICIDS-2017 columns are all numeric."""
from itertools import combinations
import os
from time import perf_counter

import numpy as np
import pandas as pd

from e3_matched_fpr import validated_probs
from e5_explain_alerts import shap_margin_parts, validate_stage1_schema
from e6_explanation_audit import compact_rows, expand_rows, group_magnitudes, jaccard, lime_weight, nsl_groups, stats, top_groups


class Stage1Lime:
    """Fit a local surrogate of P(Attack), not the raw margin or the gate."""

    def __init__(self, model, background, seed, groups=None):
        from lime.lime_tabular import LimeTabularExplainer

        self.columns = list(background.columns)
        validate_stage1_schema(model, self.columns)
        self.model = model
        self.groups = nsl_groups(self.columns) if groups is None else groups
        # One-hot columns are named "<field>_<level>"; the shared prefix is the field.
        self.names = [self.columns[g[0]] if len(g) == 1
                      else os.path.commonprefix([self.columns[j] for j in g]).rpartition("_")[0] or f"group {i}"
                      for i, g in enumerate(self.groups)]
        cat = [i for i, g in enumerate(self.groups) if len(g) > 1]
        self.engine = LimeTabularExplainer(
            compact_rows(background.to_numpy(), self.groups), feature_names=self.names,
            categorical_features=cat or None, categorical_names={
                i: ["unknown", *[self.columns[c] for c in self.groups[i]]] for i in cat
            }, class_names=["Normal", "Attack"], mode="classification", random_state=seed,
        )

    def probabilities(self, compact):
        x = pd.DataFrame(expand_rows(compact, self.groups), columns=self.columns)
        return validated_probs(self.model.predict_proba(x), len(x), 2)

    def explain(self, original, expected_score, top_k, samples):
        row = compact_rows(np.asarray(original).reshape(1, -1), self.groups)[0]
        expl = self.engine.explain_instance(row, self.probabilities, labels=(1,),
                                            num_features=min(top_k, len(self.groups)), num_samples=samples)
        target = float(expl.predict_proba[1])
        if not np.isclose(target, expected_score, atol=1e-10, rtol=1e-7):
            raise ValueError("LIME original Attack score disagrees with Stage 1")
        weights = lime_weight(expl, 1, len(self.groups))
        chosen = top_groups(np.abs(weights), top_k)
        r2 = float(expl.score)
        if not np.isfinite(r2):
            raise ValueError("Non-finite Stage 1 LIME surrogate score")
        return {
            "target_class": "Attack", "target_space": "probability", "attack_probability": target,
            "surrogate_r2": r2,
            "top_groups": [{"group": self.names[i], "weight": float(weights[i])} for i in chosen],
        }, chosen


def add_stage1_lime(alerts, flagged, stage1, background, count, top_k, samples, seed, *, groups=None):
    if not count:
        return 0.0
    if list(flagged.columns) != list(background.columns) or count > min(len(flagged), len(alerts)):
        raise ValueError("Stage 1 LIME background or row alignment mismatch")
    start = perf_counter()
    engine = Stage1Lime(stage1, background, seed, groups)
    for i, row in enumerate(flagged.iloc[:count].to_numpy()):
        alert = alerts[i]
        payload, _ = engine.explain(row, alert["stage1_attack_score"], top_k, samples)
        alert["explanation"]["stage1_lime"] = payload
    return (perf_counter() - start) * 1000


def main():
    import argparse
    import json
    from pathlib import Path
    import joblib
    import shap

    from All_models import load_artifacts, load_dataset_meta
    from e5_explain_alerts import atomic_write
    from threshold_audit import NO_ALERT_THRESHOLD, file_sha256, verify_score_manifest

    p = argparse.ArgumentParser(description="Audit optional Stage 1 LIME on trusted NSL-KDD artifacts")
    p.add_argument("--prepared-dir", type=Path, required=True)
    p.add_argument("--stage1-dir", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    verify_score_manifest(a.prepared_dir, a.stage1_dir)
    meta = json.loads((a.prepared_dir / "meta.json").read_text())
    if meta.get("dataset") != "NSL-KDD" or meta.get("oversample") != "none":
        p.error("Expected genuine NSL-KDD train data with no resampling")
    names, normal = load_dataset_meta(a.prepared_dir)
    train, _, test, _, _, y_test = load_artifacts(a.prepared_dir)
    scores = np.load(a.stage1_dir / "p_attack_test.npy", allow_pickle=False)
    threshold = float(json.loads((a.stage1_dir/"threshold.json").read_text())["threshold"])
    if (scores.shape != (len(test),) or not np.isfinite(scores).all() or not np.all((0 <= scores) & (scores <= 1))
        or not (0 <= threshold <= 1 or threshold == NO_ALERT_THRESHOLD)):
        raise ValueError("Attack scores or gate are invalid")
    if list(train.columns) != meta["feature_names"] or list(test.columns) != meta["feature_names"]:
        raise ValueError("NSL-KDD artifact schema differs from metadata")
    rng = np.random.default_rng(101)
    idx = []
    strata = {}
    for i, name in enumerate(names):
        routed = np.flatnonzero((y_test == i) & (scores >= threshold))
        chosen = np.sort(rng.choice(routed, min(len(routed), 4 if i == normal else 2), replace=False))
        idx.extend(chosen.tolist())
        strata[name] = {"sampled": len(chosen), "routed": len(routed)}
    if not idx or not strata[names[normal]]["sampled"] or all(not strata[n]["sampled"] for n in names if n != names[normal]):
        raise ValueError("Pilot needs both true positives and benign false positives")
    model_path = a.stage1_dir / "model.joblib"
    model = joblib.load(model_path)  # trusted local experiment checkpoint only
    x = test.iloc[idx]
    bg = train.iloc[rng.choice(len(train), min(512, len(train)), replace=False)]
    seeds, top_k, samples = [42, 43, 44], 5, 500
    engines = {seed: Stage1Lime(model, bg, seed) for seed in seeds}
    tree = shap.TreeExplainer(model.booster_, model_output="raw", feature_perturbation="tree_path_dependent")
    weights, _, _, err = shap_margin_parts(tree.shap_values(x), tree.expected_value,
                                           model.booster_.predict(x, raw_score=True), x.shape[1])
    fidelities, agreement, stability, timings = [], [], [], []
    by_stratum = {name: [] for name in names}
    for i, row in enumerate(x.to_numpy()):
        actual = names[y_test[idx[i]]]
        ranks = []
        ref = top_groups(group_magnitudes(weights[i], engines[seeds[0]].groups), top_k)
        for seed in seeds:
            start = perf_counter()
            res, rank = engines[seed].explain(row, scores[idx[i]], top_k, samples)
            timings.append((perf_counter() - start) * 1000)
            fidelities.append(res["surrogate_r2"])
            by_stratum[actual].append(res["surrogate_r2"])
            agreement.append(jaccard(ref, rank))
            ranks.append(rank)
        stability.extend(jaccard(r, s) for r, s in combinations(ranks, 2))
    result = {"dataset": "NSL-KDD", "scope": "selected routed KDDTest+; Stage 1 probability surrogate",
              "background_rows":len(bg), "sample_seed":101, "lime_seeds":seeds, "top_k":top_k,
              "lime_samples":samples, "gate_threshold":threshold, "model_sha256":file_sha256(model_path),
              "alert_sample":strata, "alerts":len(idx), "tree_margin_max_additivity_error":float(err.max()),
              "surrogate_r2":stats(fidelities), "surrogate_r2_by_true_class":{c:stats(s) for c,s in by_stratum.items()},
              "top_group_jaccard_vs_treeshap":stats(agreement), "top_group_jaccard_across_lime_seeds":stats(stability),
              "lime_per_alert_ms":stats(timings),
              "limitations":["One-hot structure is preserved; numeric/cross-feature relationships are not guaranteed.",
                             "LIME explains probabilities; TreeSHAP explains raw margins. Top-group overlap is descriptive.",
                             "Selected alerts; not representative and not causal. No threshold or gate change."]}
    atomic_write(a.out, json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
