"""Stage 1 threshold selection and reproducible, validation-only budget sweep."""
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_curve

# Scores are validated probabilities in [0, 1]. This finite sentinel never alerts,
# even on a future score equal to 1, and round-trips through strict JSON.
NO_ALERT_THRESHOLD = 2.0
DEFAULT_BUDGETS = (0.0, 0.001, 0.005, 0.01, 0.02, 0.05)
SPLITS = ("val", "test")


def checked_scores(y_bin, p_attack):
    y, p = np.asarray(y_bin), np.asarray(p_attack, dtype=np.float64)
    if y.ndim != 1 or p.ndim != 1 or y.shape != p.shape:
        raise ValueError("Binary labels and scores must be matching one-dimensional arrays")
    if not np.all(np.isin(y, [0, 1])) or len(np.unique(y)) != 2:
        raise ValueError("Need both normal (0) and attack (1) labels, and no other labels")
    if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Attack scores must be finite probabilities in [0, 1]")
    return y.astype(np.int8), p


def select_threshold(y_bin, p_attack, max_fpr):
    """Pick the smallest observed score meeting the empirical validation FPR budget.

    Alerting uses >= and therefore never splits tied scores. If no observed
    threshold qualifies, explicitly disable alerts. Test labels are not inputs.
    """
    budget = float(max_fpr)
    if not np.isfinite(budget) or not 0 <= budget <= 1:
        raise ValueError("max_fpr must be finite and in [0, 1]")
    y, p = checked_scores(y_bin, p_attack)
    fpr, tpr, thresholds = roc_curve(y, p, drop_intermediate=False)
    # Replace the ROC sentinel with a constant that remains safe on new inputs.
    candidates = np.flatnonzero((fpr <= budget) & np.isfinite(thresholds))
    if not len(candidates):
        return {"threshold": NO_ALERT_THRESHOLD, "rule": "no_alert_within_budget",
                "max_fpr": budget, "val_fpr": 0.0, "val_fnr": 1.0}
    i = candidates[np.argmin(thresholds[candidates])]
    return {"threshold": float(thresholds[i]), "rule": "min_threshold_within_max_fpr",
            "max_fpr": budget, "val_fpr": float(fpr[i]), "val_fnr": float(1 - tpr[i])}


def wilson_95(k, n):
    """Descriptive row-level binomial interval; not a grouped/capture guarantee."""
    z = 1.959963984540054
    p = k / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * np.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / den
    return [max(0.0, float(center - half)), min(1.0, float(center + half))]


def operating_point(y, p, threshold):
    y, p = checked_scores(y, p)
    alert = p >= threshold
    normal = y == 0
    attack = ~normal
    n_normal, n_attack = int(normal.sum()), int(attack.sum())
    fp, fn = int(np.count_nonzero(alert & normal)), int(np.count_nonzero(~alert & attack))
    tp, tn = n_attack - fn, n_normal - fp
    return {
        "n_normal": n_normal, "n_attack": n_attack, "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "alerts": tp + fp, "fpr": fp / n_normal, "fnr": fn / n_attack,
        "recall": tp / n_attack, "precision": tp / (tp + fp) if tp + fp else None,
        "fpr_wilson_95_row_level": wilson_95(fp, n_normal),
    }


def audit_thresholds(y_val, p_val, y_test, p_test, budgets=DEFAULT_BUDGETS):
    points = [select_threshold(y_val, p_val, budget) for budget in budgets]
    rows = []
    configs = [("validation_budget", p) for p in points]
    configs += [("fixed_reference", {"threshold": 0.5, "rule": "fixed_0.5", "max_fpr": None})]
    for kind, sel in configs:
        threshold = sel["threshold"]
        val = operating_point(y_val, p_val, threshold)
        test = operating_point(y_test, p_test, threshold)
        budget = sel["max_fpr"]
        rows.append({
            "kind": kind, "threshold": threshold, "rule": sel["rule"], "max_fpr": budget,
            "validation": val, "test": test, "fpr_gap_test_minus_validation": test["fpr"] - val["fpr"],
            "test_within_budget_observed": test["fpr"] <= budget if budget is not None else None,
        })
    return {
        "selection_split": "validation",
        "uncertainty_note": "Wilson interval assumes independent rows; grouped flows may violate that assumption.",
        "rows": rows,
    }


def file_sha256(path):
    with Path(path).open("rb") as f:
        digest = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
        return digest.hexdigest()


def score_manifest(data_dir, stage1_dir):
    """Bind cached Stage 1 scores to the original split content and row order."""
    data, scores = Path(data_dir), Path(stage1_dir)
    inputs = [f"{kind}_{split}.pkl" for split in SPLITS for kind in ("X", "Y")]
    if (data / "meta.json").is_file():
        inputs.append("meta.json")
    return {
        "version": 1,
        "data_sha256": {f: file_sha256(data / f) for f in inputs},
        "scores_sha256": {f"p_attack_{s}.npy": file_sha256(scores / f"p_attack_{s}.npy") for s in SPLITS},
    }


def verify_score_manifest(data_dir, stage1_dir):
    path = Path(stage1_dir) / "score_manifest.json"
    if not path.is_file():
        raise ValueError("Missing score_manifest.json. Re-run Stage 1 with this revision before auditing.")
    expected = json.loads(path.read_text(encoding="utf-8"))
    if expected != score_manifest(data_dir, stage1_dir):
        raise ValueError("Stage 1 scores or split files differ from the recorded hashes.")
    return expected
