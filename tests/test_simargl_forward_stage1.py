from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "RoEduNet-SIMARGL2021"))
from public_forward_stage1 import HASH, LABEL, COUNT, MEMBERS, NUMERIC, PROTO, collapse, make_splits, normalize, transform, weighted_metrics


def frame(vals, labels, protos=None):
    return normalize(pd.DataFrame({**dict.fromkeys(NUMERIC, vals),
                                   PROTO: protos or ["tcp"] * len(vals), "LABEL": labels}))


def test_collapse_retains_conflicting_labels_and_exact_counts():
    d = frame([0., -0., 0.], ["Normal flow", "Normal flow", "XMAS Scan"])
    assert len(set(d[HASH])) == 1
    rows = collapse(d)
    assert rows[LABEL].tolist() == [0, 2]
    assert rows[COUNT].tolist() == [2, 1]


def test_forward_holdout_is_label_blind_and_prior_validation_is_excluded():
    n, a = "Normal flow", "XMAS Scan"
    parts = dict(zip(MEMBERS, [frame([1], [n]), frame([1], [n]),
                              frame([1, 2], [a, n]), frame([2, 3], [a, a])]))
    tr, _, _, val_new, test_new = make_splits(parts)
    assert tr[COUNT].tolist() == [2]
    assert val_new.tolist() == [False, True]
    assert test_new.tolist() == [False, True]


def test_transform_only_fits_on_train():
    n, a = "Normal flow", "XMAS Scan"
    train = frame([1, 2], [n, a])
    held = frame([10], [a], ["unseen"])
    xt, xv = transform(train, (held,))
    assert list(xt) == [*NUMERIC, f"{PROTO}_tcp"]
    assert xv[NUMERIC[0]].iloc[0] == 5
    assert xv[f"{PROTO}_tcp"].iloc[0] == 0


def test_weighted_metrics_match_raw_expansion_and_tie_gate():
    y, score, w = np.array([0, 1, 0, 1]), np.array([.2, .5, .5, .1]), np.array([2, 3, 5, 4])
    got = weighted_metrics(y, score, .5, w)
    expanded = weighted_metrics(np.repeat(y, w), np.repeat(score, w), .5, np.ones(int(w.sum()), dtype=int))
    assert got == expanded
    assert (got["fp"], got["fn"], got["tp"], got["tn"]) == (5, 4, 3, 2)
