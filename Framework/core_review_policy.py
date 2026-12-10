"""Optional validation-only routing of existing alerts to human review. No alert is suppressed."""
import json
from math import floor, isfinite
from pathlib import Path

import numpy as np
from e3_matched_fpr import load_second, validated_probs
from e4_alert_review import REVIEW_FRACTIONS, cutoff_for_review
from threshold_audit import NO_ALERT_THRESHOLD, file_sha256

FILENAME = "review_policy.json"
RULE = "stage2_max_probability_le_cutoff_ties_together"
PUBLIC_FIELDS = ("schema_version", "dataset", "seed", "fit_split", "rule", "status",
                 "stage1_threshold", "target_fraction", "cutoff", "validation_rows",
                 "validation_routed", "validation_flagged")


def calibrate(p_attack, x_val, stage2, n_attack_classes, gate, fraction):
    p = np.asarray(p_attack, dtype=np.float64)
    if (p.shape != (len(x_val),) or not np.isfinite(p).all() or np.any((p < 0) | (p > 1))
            or not (0 <= gate <= 1 or gate == NO_ALERT_THRESHOLD) or fraction not in REVIEW_FRACTIONS):
        raise ValueError("Invalid review calibration scores, gate, or fraction")
    routed = np.flatnonzero(p >= gate)
    conf = (validated_probs(stage2.predict_proba(x_val.iloc[routed]), len(routed), n_attack_classes).max(axis=1)
            if len(routed) else np.array([], dtype=float))
    cutoff = cutoff_for_review(conf, fraction)
    return {"status": "fitted" if cutoff is not None else "no_eligible_cutoff",
            "stage1_threshold": gate, "target_fraction": fraction, "cutoff": cutoff,
            "validation_rows": len(x_val), "validation_routed": len(routed),
            "validation_flagged": int((conf <= cutoff).sum()) if cutoff is not None else 0}


def bindings(prepared, stage1, second, transform):
    if transform is None:
        raise ValueError("Frozen Core review policy requires its dataset-specific transform")
    return {k: file_sha256(v) for k, v in {
        "meta": prepared/"meta.json", "transform": transform, "x_val": prepared/"X_val.pkl",
        "val_gate_scores": stage1/"p_attack_val.npy", "gate": stage1/"threshold.json",
        "stage1_model": stage1/"model.joblib", "stage2_model": second/"model.zip",
        "stage2_config": second/"model.json", "stage2_classes": second/"label_map.json",
    }.items()}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate(doc, dataset, seed, gate, bound):
    try:
        c, f = doc["cutoff"], doc["target_fraction"]
        n, r, k = (doc[x] for x in ("validation_rows", "validation_routed", "validation_flagged"))
        good = (set(doc) == {*PUBLIC_FIELDS, "binding_sha256"}
                and type(doc["schema_version"]) is int and type(doc["seed"]) is int
                and type(doc["stage1_threshold"]) in (int, float) and isfinite(doc["stage1_threshold"])
                and (0 <= gate <= 1 or gate == NO_ALERT_THRESHOLD)
                and (doc["schema_version"], doc["dataset"], doc["seed"], doc["fit_split"], doc["rule"]) ==
                (1, dataset, seed, "validation", RULE) and doc["binding_sha256"] == bound
                and doc["stage1_threshold"] == gate and f in REVIEW_FRACTIONS
                and all(type(i) is int for i in (n,r,k)) and 0 <= k <= r <= n and k <= floor(r*f)
                and ((doc["status"] == "no_eligible_cutoff" and c is None and k == 0)
                     or (doc["status"] == "fitted" and type(c) in (int,float)
                         and isfinite(c) and 0 < c <= 1 and k > 0)))
    except (KeyError, TypeError, AttributeError):
        good = False
    if not good:
        raise ValueError("Invalid or stale frozen review policy")
    return doc


def fit(p, dataset, seed, fraction):
    # Only existing TRAINED models and validation inputs are read. No test data or labels.
    import pandas as pd
    from All_models import load_dataset_meta
    names, normal = load_dataset_meta(p["prepared"])
    ids = [j for j in range(len(names)) if j != normal]
    bound = bindings(p["prepared"], p["stage1"], p["stage2"], p["transform"])
    sm = read(p["stage1"]/"score_manifest.json")
    em = read(p["experiment"]/"manifest.json")["datasets"][dataset]["data_sha256"]
    if (sm["data_sha256"]["X_val.pkl"] != bound["x_val"] or em["X_val.pkl"] != bound["x_val"]
            or sm["scores_sha256"]["p_attack_val.npy"] != bound["val_gate_scores"]):
        raise ValueError("Validation inputs differ from model manifests")
    gate = float(read(p["stage1"]/"threshold.json")["threshold"])
    model, _ = load_second(p["experiment"]/dataset, seed, "tabnet", "kmeans_smote", names, ids)
    x = pd.read_pickle(p["prepared"]/"X_val.pkl")
    scores = np.load(p["stage1"]/"p_attack_val.npy", allow_pickle=False)
    doc = {"schema_version": 1, "dataset": dataset, "seed": seed, "fit_split": "validation",
           "rule": RULE, "binding_sha256": bound, **calibrate(scores,x,model,len(ids),gate,fraction)}
    return validate(doc, dataset, seed, gate, bound)
