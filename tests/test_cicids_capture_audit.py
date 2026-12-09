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


def test_attack_breakdown_excludes_benign_and_counts_threshold_tie():
    import numpy as np
    from capture_audit import attack_breakdown

    labels = ["BENIGN", "A", "A", "B", "B"]
    scores = [.01, .50, .49, .1, .9]
    kinds = {"A"}
    details, grouped = attack_breakdown(labels, scores, .5, kinds)
    assert details == {"A": {"n": 2, "missed": 1, "present_in_train": True},
                       "B": {"n": 2, "missed": 1, "present_in_train": False}}
    assert grouped == {"label_seen_in_train": {"n": 2, "missed": 1, "fnr": .5},
                       "label_absent_from_train": {"n": 2, "missed": 1, "fnr": .5}}
    details, grouped = attack_breakdown(labels, scores, .5, kinds, np.array([True, True, False, False, False]))
    assert set(details) == {"A"}
    assert grouped["label_seen_in_train"] == {"n": 1, "missed": 0, "fnr": 0.}
    assert grouped["label_absent_from_train"] == {"n": 0, "missed": 0, "fnr": None}


def test_attack_breakdown_checks_alignment():
    from capture_audit import attack_breakdown

    with pytest.raises(ValueError, match="not aligned"):
        attack_breakdown(["A"], [], .5, {"A"})
    with pytest.raises(ValueError, match="Boolean mask"):
        attack_breakdown(["A"], [.4], .5, {"A"}, [1])


def test_checkpoint_replays_completed_folds_and_checks_provenance(monkeypatch, tmp_path):
    import json
    import capture_audit as module

    monkeypatch.setattr(module, "capture_manifest", lambda path: {"monday": []})
    monkeypatch.setattr(module, "load_day", lambda files, features: (None, None, {"usable_rows": 1}))
    fold = next(module.holdout_folds())
    monkeypatch.setattr(module, "holdout_folds", lambda: iter([fold]))
    trained = []
    def fit(frames, hashes, picked, seed, fpr, kind):
        trained.append(kind)
        return {"model": kind, "days": picked, "test": {"fpr": .0, "fnr": .2}}
    monkeypatch.setattr(module, "fold_audit", fit)
    args = ["capture_audit.py", "--raw-dir", str(tmp_path), "--out", str(tmp_path/"out.json"),
            "--model", "ada", "--checkpoint-dir", str(tmp_path/"checkpoints")]
    monkeypatch.setattr(sys, "argv", args)
    module.main()
    module.main()
    assert trained == ["ada"]
    assert json.loads((tmp_path/"out.json").read_text())["folds"][0]["model"] == "ada"
    # A different seed cannot accidentally read the previous fold files.
    monkeypatch.setattr(sys, "argv", args + ["--seed", "43"])
    with pytest.raises(SystemExit):
        module.main()
