"""Verify capture boundaries and input inventory without external data."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "CICIDS-2017"))
from capture_audit import DAYS, EXPECTED, capture_manifest, holdout_folds  # noqa: E402


def test_holdouts_cover_mixed_days_and_never_cross_split():
    folds = list(holdout_folds())
    assert [f["test"] for f in folds] == list(DAYS[1:])
    assert set(f["validation"] for f in folds) == set(DAYS[1:])
    for f in folds:
        assert f["validation"] != f["test"]
        assert set(f["train"]) == set(DAYS) - {f["validation"], f["test"]}
        assert "monday" in f["train"]


def test_capture_manifest_rejects_incomplete_or_unexpected_files(tmp_path):
    for day, count in EXPECTED.items():
        for i in range(count):
            (tmp_path / f"{day.title()}-WorkingHours-{i}.pcap_ISCX.csv").touch()
    assert {d: len(files) for d, files in capture_manifest(tmp_path).items()} == EXPECTED
    next(tmp_path.glob("Monday*.csv")).unlink()
    with pytest.raises(ValueError, match="Expected 8 files"):
        capture_manifest(tmp_path)
    (tmp_path / "Saturday-WorkingHours.pcap_ISCX.csv").touch()
    with pytest.raises(ValueError, match="Unexpected capture name"):
        capture_manifest(tmp_path)
