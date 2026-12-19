import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from core_resume import (
    STATE_NAME, has_resumable_tabnet_checkpoint, inventory, output_lock, run_stage, start,
)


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


def test_core_stage2_preserves_tabnet_checkpoint_and_resumes_under_launcher_lock(
    monkeypatch, tmp_path,
):
    import e2_budget_matrix

    root = tmp_path / "run"
    state = start(root, {"source": "a" * 64, "seed": 42}, resume=False)
    experiment = root / "experiment"
    job = experiment / "nsl-kdd" / "tabnet_kmeans_smote" / "seed42"
    checkpoints = job / ".checkpoints"
    checkpoints.mkdir(parents=True)
    (checkpoints / "checkpoint.json").write_text('{"checkpoint_file":"checkpoint-test.pt"}')
    (checkpoints / "checkpoint-test.pt").write_bytes(b"receipt-bound epoch state")
    (job / "run.log").write_text("interrupted attempt")
    prepared = root / "prepared"
    prepared.mkdir()
    assert has_resumable_tabnet_checkpoint(root, job)

    monkeypatch.setattr(e2_budget_matrix, "bound_inputs", lambda *args: {
        "test_binding": "fixed",
        "budget": {"epochs": 1, "patience_epochs": 1, "max_updates": 1},
    })
    monkeypatch.setattr(
        e2_budget_matrix, "verified_record",
        lambda raw, bound, output: {"marker_version": 2, "binding": bound},
    )
    observed = {}

    def fake_subprocess(argv, **kwargs):
        observed["argv"] = argv
        observed["checkpoint_exists_during_resume"] = (
            (checkpoints / "checkpoint.json").is_file()
            and (checkpoints / "checkpoint-test.pt").read_bytes() == b"receipt-bound epoch state"
        )

    monkeypatch.setattr(e2_budget_matrix.subprocess, "run", fake_subprocess)

    def resume_stage():
        return e2_budget_matrix.launch_run(
            Path(__file__).resolve().parents[1] / "Framework", experiment, "nsl-kdd",
            prepared, "tabnet", "kmeans_smote", 42, {"epochs": 1}, 100, 2,
            retry_incomplete=True, lock_fd=launcher_lock_fd,
        )

    with e2_budget_matrix.launcher_lock(experiment) as launcher_lock_fd:
        result, reused = run_stage(
            root, state, "stage2", [job.relative_to(root).as_posix()], resume_stage,
            preserve_incomplete=lambda: has_resumable_tabnet_checkpoint(root, job),
        )

    assert not reused
    assert result["binding"]["test_binding"] == "fixed"
    assert observed["checkpoint_exists_during_resume"]
    assert "--checkpoint-dir" in observed["argv"]
    assert (job / "complete.json").is_file()
    archived_logs = list((job.parent / ".incomplete").glob("*/files/run.log"))
    assert len(archived_logs) == 1
    assert archived_logs[0].read_text() == "interrupted attempt"


def test_core_checkpoint_recovery_refuses_unsafe_or_completed_stage(tmp_path):
    root = tmp_path / "run"
    job = root / "stage2"
    checkpoint = job / ".checkpoints"
    checkpoint.mkdir(parents=True)
    (checkpoint / "checkpoint.json").write_text("{}")
    (checkpoint / "checkpoint-valid.pt").write_bytes(b"checkpoint")
    assert has_resumable_tabnet_checkpoint(root, job)
    (job / "complete.json").write_text("{}")
    assert not has_resumable_tabnet_checkpoint(root, job)

    target = root / "real-stage"
    (target / ".checkpoints").mkdir(parents=True)
    (target / ".checkpoints" / "checkpoint.json").write_text("{}")
    (target / ".checkpoints" / "checkpoint-safe.pt").write_bytes(b"checkpoint")
    linked = root / "linked-stage"
    linked.symlink_to(target, target_is_directory=True)
    assert not has_resumable_tabnet_checkpoint(root, linked)

    linked.unlink()
    outside = tmp_path / "outside.pt"
    outside.write_bytes(b"hard-linked checkpoint")
    hardlinked = target / ".checkpoints" / "checkpoint-hardlinked.pt"
    hardlinked.hardlink_to(outside)
    assert not has_resumable_tabnet_checkpoint(root, target)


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
