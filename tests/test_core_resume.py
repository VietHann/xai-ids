import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from core_resume import STATE_NAME, inventory, output_lock, run_stage, start


def make_stage(path, content="receipt-bound artifact"):
    path.mkdir(parents=True, exist_ok=True)
    (path / "model.bin").write_text(content, encoding="utf-8")


def test_resume_reuses_only_hash_verified_stage(tmp_path):
    root = tmp_path / "run"
    identity = {"source": "a" * 64, "config": {"seed": 42}}
    state = start(root, identity, resume=False)
    stage_dir = root / "prepared"
    calls = []

    def prepare():
        calls.append("prepare")
        make_stage(stage_dir)

    run_stage(root, state, "prepare", ["prepared"], prepare)
    assert calls == ["prepare"]

    resumed = start(root, identity, resume=True)
    _, reused = run_stage(root, resumed, "prepare", ["prepared"], prepare)
    assert reused
    assert calls == ["prepare"]

    (stage_dir / "model.bin").write_text("tampered", encoding="utf-8")
    _, reused = run_stage(root, resumed, "prepare", ["prepared"], prepare)
    assert not reused
    assert calls == ["prepare", "prepare"]
    archived = list((root / ".recovery").glob("prepare-*/prepared/model.bin"))
    assert len(archived) == 1
    assert archived[0].read_text(encoding="utf-8") == "tampered"
    assert (stage_dir / "model.bin").read_text(encoding="utf-8") == "receipt-bound artifact"


def test_resume_refuses_changed_source_or_config(tmp_path):
    root = tmp_path / "run"
    original = {"source": "a" * 64, "config": {"seed": 42}}
    start(root, original, resume=False)
    with pytest.raises(ValueError, match="identity mismatch"):
        start(root, {"source": "b" * 64, "config": {"seed": 42}}, resume=True)
    with pytest.raises(ValueError, match="identity mismatch"):
        start(root, {"source": "a" * 64, "config": {"seed": 43}}, resume=True)


def test_uncheckpointed_partial_stage_is_preserved_before_rerun(tmp_path):
    root = tmp_path / "run"
    state = start(root, {"run": 1}, resume=False)
    partial = root / "stage1"
    make_stage(partial, "partial output")
    run_stage(root, state, "stage1", ["stage1"], lambda: make_stage(partial, "complete output"))
    archived = list((root / ".recovery").glob("stage1-*/stage1/model.bin"))
    assert len(archived) == 1
    assert archived[0].read_text(encoding="utf-8") == "partial output"
    assert (partial / "model.bin").read_text(encoding="utf-8") == "complete output"


def test_resume_requires_incomplete_receipt_and_does_not_overwrite_completion(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    with pytest.raises(ValueError, match="requires an incomplete"):
        start(root, {"run": 1}, resume=True)
    (root / "TRAINING_STARTED").write_text("incomplete", encoding="utf-8")
    (root / STATE_NAME).write_text("not json", encoding="utf-8")
    with pytest.raises(ValueError, match="receipt is missing or invalid"):
        start(root, {"run": 1}, resume=True)
    (root / STATE_NAME).write_text(json.dumps({"schema_version": 1, "identity": {"run": 1}, "stages": {}}), encoding="utf-8")
    (root / "bundle.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="already completed"):
        start(root, {"run": 1}, resume=True)


def test_one_output_directory_cannot_have_two_writers(tmp_path):
    root = tmp_path / "run"
    with output_lock(root):
        with pytest.raises(ValueError, match="active train/resume"):
            with output_lock(root):
                pass


def test_stage_reuse_requires_protocol_receipt_validator(tmp_path):
    root = tmp_path / "run"
    state = start(root, {"run": 1}, resume=False)
    stage_dir = root / "stage2"
    run_stage(root, state, "stage2", ["stage2"], lambda: make_stage(stage_dir),
              validator=lambda: True)
    resumed = start(root, {"run": 1}, resume=True)
    called = []
    receipts = iter((False, True))
    def rerun():
        called.append("rerun")
        make_stage(stage_dir, "rerun output")
    _, reused = run_stage(root, resumed, "stage2", ["stage2"],
                          rerun, validator=lambda: next(receipts))
    assert not reused
    assert called == ["rerun"]


def test_stage_inventory_rejects_hardlinks(tmp_path):
    root = tmp_path / "run"
    stage = root / "stage"
    stage.mkdir(parents=True)
    original = tmp_path / "outside.bin"
    original.write_text("same inode", encoding="utf-8")
    (stage / "artifact.bin").hardlink_to(original)
    with pytest.raises(ValueError, match="hard-linked"):
        inventory(root, ["stage"])
