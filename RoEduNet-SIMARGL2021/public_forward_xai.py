"""TreeSHAP audit for the offline SIMARGL public Stage 1 model only."""
from copy import deepcopy
import html
from pathlib import Path

import numpy as np
import pandas as pd

from public_archive_audit import write_json
from e5_explain_alerts import atomic_write, shap_margin_parts, validate_stage1_schema
from e6_explanation_audit import compact_rows, effects, group_magnitudes, stats, top_groups

SEED = 101
CAP = 9
N_DONORS = 8
TOP_K = 5


def check_parity(observed, reference):
    def stable(report):
        r = deepcopy(report)
        r.pop("train_seconds")
        # Optional XAI entrypoint changes runner bytes, not the data, model or metrics.
        r["provenance"].pop("code_sha256")
        return r
    if stable(observed) != stable(reference):
        raise ValueError("Cannot explain: recomputed baseline differs from verified reference")


def protocol_groups(columns):
    proto = tuple(j for j, c in enumerate(columns) if c.startswith("PROTOCOL_MAP_"))
    if len(proto) < 2 or len(set(columns)) != len(columns):
        raise ValueError("Expected a unique feature schema with one-hot protocol columns")
    return [(j,) for j in range(len(columns)) if j not in proto] + [proto]


def select_alerts(y, scores, cutoff, rng, cap=CAP):
    y, p = np.asarray(y), np.asarray(scores)
    if y.shape != p.shape or y.ndim != 1 or not np.isin(y, [0, 1]).all() or not np.isfinite(p).all():
        raise ValueError("Labels and alert scores are not aligned")
    ranked = {}
    for kind, label in (("true_positive", 1), ("false_positive", 0)):
        routed = np.flatnonzero((y == label) & (p >= cutoff))
        ranked[kind] = np.sort(rng.choice(routed, size=min(cap, len(routed)), replace=False))
    return ranked


def render_private_html(records):
    h = html.escape
    items = ["<!doctype html><meta charset=\"utf-8\"><h1>SIMARGL Stage 1 TreeSHAP</h1>",
             "<p>Private benchmark sample. Raw margin, not probability and not causality.</p>"]
    for row in records:
        items.append(f"<section><h2>{h(row['sample_id'])} ({h(row['stratum'])})</h2>"
                     f"<p>Score {row['attack_score']:.6g}; margin {row['raw_margin']:.6g}; "
                     f"baseline {row['base_margin']:.6g}; other contributions {row['remaining_sum']:.6g}</p><ul>")
        for item in row["top_groups"]:
            items.append(f"<li>{h(item['group'])}: signed {item['signed_sum']:+.6g}</li>")
        items.append("</ul></section>")
    return "\n".join(items) + "\n"


def explain_routed(model, train, test, y, p, cutoff, baseline, directory):
    import shap

    cols = list(train.columns)
    if list(test.columns) != cols:
        raise ValueError("Train and test feature columns differ")
    validate_stage1_schema(model, cols)
    groups = protocol_groups(cols)
    rng = np.random.default_rng(SEED)
    selected = select_alerts(y, p, cutoff, rng)
    context = baseline["test_strict"]
    if not selected["true_positive"].size or not selected["false_positive"].size or len(train) < N_DONORS:
        raise ValueError("Pilot requires routed true/false positives and enough genuine train donors")
    ids = np.concatenate(list(selected.values()))
    labels = [kind for kind, rows in selected.items() for _ in rows]
    x = test.iloc[ids]
    bg = train.iloc[rng.choice(len(train), min(len(train), 512), replace=False)].to_numpy()
    compact_rows(bg, groups)
    compact_rows(x.to_numpy(), groups)  # reject invalid one-hot states
    if not np.allclose(model.predict_proba(x)[:, 1], p[ids], atol=1e-10, rtol=1e-7):
        raise ValueError("Routed sample scores diverge from the verified scoring pass")
    tree = shap.TreeExplainer(model.booster_, model_output="raw", feature_perturbation="tree_path_dependent")
    weights, base, margin, err = shap_margin_parts(tree.shap_values(x), tree.expected_value,
                                                 model.booster_.predict(x, raw_score=True), len(cols))
    def score(values):
        return model.predict_proba(pd.DataFrame(values, columns=cols))[:, 1]

    records, contrasts = [], []
    for j, (row, ix, kind) in enumerate(zip(x.to_numpy(), ids, labels)):
        top = top_groups(group_magnitudes(weights[j], groups), TOP_K)
        donors = bg[rng.choice(len(bg), N_DONORS, replace=False)]
        permutations = [rng.permutation(len(groups)) for _ in donors]
        contrasts.append(effects(p[ix], row, donors, groups, top, permutations, score))
        top_rows = [
            {"group": cols[groups[g][0]] if len(groups[g]) == 1 else "PROTOCOL_MAP",
             "signed_sum": float(weights[j, list(groups[g])].sum())}
            for g in top
        ]
        records.append({"sample_id":f"sample-{j+1}", "stratum":kind, "attack_score":float(p[ix]),
                        "stage1_threshold":cutoff, "raw_margin":float(margin[j]), "base_margin":base,
                        "remaining_sum":float(weights[j].sum() - sum(r["signed_sum"] for r in top_rows)),
                        "top_groups":top_rows, "additivity_error":float(err[j])})

    summary = {
        "scope": "Public SIMARGL; strict forward part4 test; Stage 1 only",
        "model_seed": baseline["seed"], "sample_seed": SEED, "threshold": cutoff,
        "strict_test_counts": {k:context[k] for k in ("tp", "fp", "tn", "fn")},
        "sample_counts": {k:len(ix) for k, ix in selected.items()},
        "groups":len(groups), "one_hot_group":"PROTOCOL_MAP", "top_k":TOP_K,
        "train_donor_pool":len(bg), "donors_per_alert":N_DONORS,
        "max_additivity_error":float(err.max()),
        "donor_effects":{k:stats([v[k] for v in contrasts if v is not None])
                         for k in ("top_abs_change","random_abs_change","paired_abs_delta")},
        "limitations":["Selected routed true and false positives, not a prevalence estimate.",
                       "False negatives were not routed; they are not covered by alert explanations.",
                       "Hybrid donor vectors can break dependencies even when one-hot encoding is valid.",
                       "No Stage 2, no traffic replay, no interpretation as causal evidence."],
    }
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    write_json(directory/"aggregate.json", summary)
    write_json(directory/"private-alerts.json", records)
    atomic_write(directory/"private-alerts.html", render_private_html(records))
