from pathlib import Path
import sys

import pandas as pd
import pytest

SIM = Path(__file__).resolve().parents[1] / "RoEduNet-SIMARGL2021"
sys.path.insert(0, str(SIM))

from public_forward_stage1 import COUNT, HASH, LABEL  # noqa: E402
from public_part2_holdout import split_parts, support  # noqa: E402


def fixture_parts():
    part1 = pd.DataFrame([
        {HASH: f"p1-{index}", LABEL: 0 if index < 50 else 2, COUNT: index + 1}
        for index in range(100)
    ] + [
        {HASH: "conflict", LABEL: 0, COUNT: 3},
        {HASH: "conflict", LABEL: 2, COUNT: 2},
    ])
    part2 = pd.DataFrame([
        {HASH: f"p1-{index}", LABEL: 0 if index < 50 else 1, COUNT: 7}
        for index in range(100)
    ] + [
        {HASH: f"p2-{index}", LABEL: 0 if index < 25 else 1, COUNT: index + 2}
        for index in range(50)
    ])
    return part1, part2


def test_part2_holdout_keeps_feature_groups_disjoint_and_remaps_unseen_family():
    train, validation, test, removed = split_parts(*fixture_parts(), seed=42)
    train_hashes, val_hashes, test_hashes = map(
        lambda frame: set(frame[HASH]), (train, validation, test))
    assert not (train_hashes & val_hashes)
    assert not (train_hashes & test_hashes)
    assert not (val_hashes & test_hashes)
    assert "conflict" in (train_hashes | val_hashes)
    assert removed == 100
    assert set(train[LABEL].unique()) == {0, 2}
    assert set(validation[LABEL].unique()) == {0, 2}
    assert set(test[LABEL].unique()) == {0, 1}
    assert len(test) == 50


def test_part2_holdout_is_deterministic_and_reports_support_multiplicity():
    part1, part2 = fixture_parts()
    first = split_parts(part1, part2, seed=42)
    second = split_parts(part1, part2, seed=42)
    for first_frame, second_frame in zip(first[:3], second[:3]):
        pd.testing.assert_frame_equal(first_frame, second_frame)
    report = support(first[2])
    assert report["unique_feature_label_pairs"] == 50
    assert report["classes"]["Normal"]["source_rows"] > 0
    assert report["classes"]["Denial of Service"]["source_rows"] > 0


def test_part2_holdout_rejects_unexpected_partition_support():
    part1, part2 = fixture_parts()
    with pytest.raises(ValueError, match="unique feature/label pairs"):
        split_parts(pd.concat([part1, part1.iloc[[0]]], ignore_index=True), part2)
    with pytest.raises(ValueError, match="both binary Normal/Attack"):
        split_parts(part1, part2[part2[LABEL] == 0])
