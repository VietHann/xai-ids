from pathlib import Path
import sys

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "RoEduNet-SIMARGL2021"))
from public_forward_stage1 import COUNT, HASH, LABEL
from public_grouped_prepare import SPLIT_POLICY, grouped_split, split_audit


def fixture_pairs():
    rows = []
    for label in range(3):
        for index in range(40):
            rows.append({HASH: f"{label}-{index}", LABEL: label, COUNT: 1})
    rows.append({HASH: "conflict", LABEL: 0, COUNT: 4})
    rows.append({HASH: "conflict", LABEL: 1, COUNT: 2})
    return pd.DataFrame(rows)


def test_grouped_split_keeps_duplicate_vectors_and_conflicts_within_one_split():
    frame = fixture_pairs()
    split = grouped_split(frame, 42)
    groups = {name: set(data[HASH]) for name, data in split.items()}
    assert not (groups["train"] & groups["val"])
    assert not (groups["train"] & groups["test"])
    assert not (groups["val"] & groups["test"])
    owner = [name for name, data in split.items() if "conflict" in set(data[HASH])]
    assert len(owner) == 1
    assert (split[owner[0]][HASH] == "conflict").sum() == 2
    assert all(set(data[LABEL].unique()) == {0, 1, 2} for data in split.values())
    audit = split_audit(frame, split)
    assert audit["split_policy"] == SPLIT_POLICY
    assert audit["conflicting_label_vector_groups_retained"] == 1
    assert not any(audit["pairwise_feature_vector_overlap"].values())


def test_grouped_split_is_deterministic_and_rejects_duplicate_pairs():
    frame = fixture_pairs()
    first = grouped_split(frame, 42)
    second = grouped_split(frame, 42)
    for name in first:
        pd.testing.assert_frame_equal(first[name], second[name])
    with pytest.raises(ValueError, match="unique feature-vector/label pairs"):
        grouped_split(pd.concat([frame, frame.iloc[[0]]], ignore_index=True), 42)


def test_grouped_split_rejects_invalid_fractions():
    with pytest.raises(ValueError, match="fractions"):
        grouped_split(fixture_pairs(), test_size=0.6, val_size=0.4)
