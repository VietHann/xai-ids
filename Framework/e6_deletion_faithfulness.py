"""Training-reference deletion metrics for genuine E6 alert anchors."""
from __future__ import annotations

import numpy as np


DELETION_KS = (1, 3, 5)
DELETION_RANDOM_REPEATS = 20


def training_reference(compact_train, groups):
    """Build a train-only median/mode reference in compact group space."""
    rows = np.asarray(compact_train, dtype=float)
    if (rows.ndim != 2 or rows.shape[1] != len(groups) or len(rows) == 0
            or not np.isfinite(rows).all()):
        raise ValueError("Expected finite non-empty compact training rows aligned to groups")
    reference = np.empty(len(groups), dtype=float)
    for index, group in enumerate(groups):
        if len(group) > 1:
            values, counts = np.unique(rows[:, index], return_counts=True)
            reference[index] = values[np.flatnonzero(counts == counts.max())[0]]
        else:
            reference[index] = np.median(rows[:, index])
    return reference


def deletion_faithfulness(anchor, ranking, reference, score, *, seed,
                          ks=DELETION_KS, random_repeats=DELETION_RANDOM_REPEATS):
    """Replace top-ranked compact feature groups with a train-only reference.

    The comparison uses the same reference and number of replaced groups for
    top-ranked and random controls. This is a feature-ablation diagnostic;
    the hybrid rows are not asserted to be valid network flows.
    """
    row = np.asarray(anchor, dtype=float)
    baseline = np.asarray(reference, dtype=float)
    order = [int(i) for i in ranking]
    if (row.ndim != 1 or baseline.shape != row.shape or not np.isfinite(row).all()
            or not np.isfinite(baseline).all() or not len(row)):
        raise ValueError("Anchor and reference must be matching finite vectors")
    if (len(set(order)) != len(order) or any(i < 0 or i >= len(row) for i in order)
            or random_repeats < 1 or not ks or any(k < 1 for k in ks)):
        raise ValueError("Invalid feature ranking, deletion sizes, or random repeat count")
    if not order:
        return {}

    rng = np.random.default_rng(seed)
    variants = []
    for requested_k in ks:
        k = min(int(requested_k), len(order), len(row))
        if not k:
            continue
        top = row.copy()
        top[order[:k]] = baseline[order[:k]]
        variants.append(top)
        for _ in range(random_repeats):
            chosen = rng.permutation(len(row))[:k]
            control = row.copy()
            control[chosen] = baseline[chosen]
            variants.append(control)

    values = np.asarray(score(np.asarray(variants, dtype=float)), dtype=float)
    if values.shape != (len(variants),) or not np.isfinite(values).all():
        raise ValueError("Scorer must return one finite scalar per deletion variant")
    original = np.asarray(score(row.reshape(1, -1)), dtype=float)
    if original.shape != (1,) or not np.isfinite(original).all():
        raise ValueError("Scorer must return one finite scalar for the anchor")
    original_score = float(original[0])

    result = {}
    offset = 0
    for requested_k in ks:
        k = min(int(requested_k), len(order), len(row))
        if not k:
            continue
        top_score = float(values[offset])
        random_scores = values[offset + 1:offset + 1 + random_repeats]
        offset += 1 + random_repeats
        top_change = abs(original_score - top_score)
        random_changes = np.abs(original_score - random_scores)
        prefix = f"k{requested_k}"
        result[f"{prefix}_effective_k"] = int(k)
        result[f"{prefix}_top_score_after"] = top_score
        result[f"{prefix}_random_score_after"] = float(np.mean(random_scores))
        result[f"{prefix}_top_abs_change"] = float(top_change)
        result[f"{prefix}_random_abs_change"] = float(np.mean(random_changes))
        result[f"{prefix}_top_minus_random_abs_change"] = float(top_change - np.mean(random_changes))
        result[f"{prefix}_top_directed_drop"] = float(original_score - top_score)
        result[f"{prefix}_random_directed_drop"] = float(original_score - np.mean(random_scores))
        result[f"{prefix}_top_minus_random_directed_drop"] = float(
            original_score - top_score - (original_score - np.mean(random_scores)))
        result[f"{prefix}_random_repeats"] = int(len(random_scores))
    return result
