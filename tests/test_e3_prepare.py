"""E3 preparation must verify completed bytes and preserve interrupted outputs."""
import json
from pathlib import Path
import sys

import pytest

FW = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FW))

import e3_prepare


def job(tmp_path, artifacts=("threshold.json", "scores.bin")):
    folder = tmp_path / "nsl-kdd" / "stage1" / "seed42"
    return ("nsl-kdd", "stage1", 42, folder, folder, artifacts, ["fake-e3-stage"])


def fake_success(command, *, stdout, stderr, env, check):
    assert check is True
    folder = Path(stdout.name).parent
    (folder / "threshold.json").write_text('{"threshold": 0.5}\n')
    (folder / "scores.bin").write_bytes(b"stable score artifact")


def test_e3_completed_marker_is_verified_before_reuse(tmp_path, monkeypatch):
    current = job(tmp_path)
    monkeypatch.setattr(e3_prepare.subprocess, "run", fake_success)
    e3_prepare.run_job(current)
    folder = current[3]
    marker = json.loads((folder / "done.json").read_text())
    assert e3_prepare.verify_done(folder, folder / "done.json", current[5])
    assert set(marker) == set(current[5])

    def unexpected_run(*args, **kwargs):
        raise AssertionError("verified E3 run should be reused")

    monkeypatch.setattr(e3_prepare.subprocess, "run", unexpected_run)
    e3_prepare.run_job(current)


def test_e3_changed_completed_artifact_fails_closed(tmp_path, monkeypatch):
    current = job(tmp_path)
    monkeypatch.setattr(e3_prepare.subprocess, "run", fake_success)
    e3_prepare.run_job(current)
    folder = current[3]
    (folder / "scores.bin").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum mismatch"):
        e3_prepare.run_job(current)
    assert (folder / "done.json").is_file()
    assert not (folder.parent / ".incomplete").exists()


def test_e3_interrupted_tabnet_run_preserves_log_and_reuses_checkpoint_dir(tmp_path, monkeypatch):
    current = list(job(tmp_path))
    current[1] = "tabnet"
    folder = current[3]
    folder.mkdir(parents=True)
    (folder / "run.log").write_text("interrupted output\n")
    checkpoint = folder / ".checkpoints" / "tabnet_none" / "seed42"
    checkpoint.mkdir(parents=True)
    (checkpoint / "checkpoint.json").write_text('{"identity": "bound"}\n')
    (checkpoint / "checkpoint-test.pt").write_bytes(b"checkpoint bytes")

    monkeypatch.setattr(e3_prepare.subprocess, "run", fake_success)
    e3_prepare.run_job(tuple(current))

    saved = list((folder.parent / ".incomplete").glob("seed42-*/files"))
    assert len(saved) == 1
    assert (saved[0] / "run.log").read_text() == "interrupted output\n"
    assert (folder / ".checkpoints/tabnet_none/seed42/checkpoint.json").is_file()
    assert (folder / ".checkpoints/tabnet_none/seed42/checkpoint-test.pt").read_bytes() == b"checkpoint bytes"
    assert e3_prepare.verify_done(folder, folder / "done.json", current[5])


def test_e3_nonempty_root_without_manifest_is_not_adopted(tmp_path):
    root = tmp_path / "e3"
    root.mkdir()
    prior = root / "old-output.json"
    prior.write_text("keep\n")
    with pytest.raises(ValueError, match="nonempty E3 output root"):
        e3_prepare.write_manifest(root, {"schema_version": 2})
    assert prior.read_text() == "keep\n"


def test_e3_manifest_is_bound_to_wrapper_and_checkpoint_policy(tmp_path):
    code = tmp_path / "Framework"
    code.mkdir()
    for name in ("e3_prepare.py", "two_stage.py", "stage2.py", "All_models.py", "tabnet_model.py", "threshold_audit.py"):
        (code / name).write_text(name)
    data = tmp_path / "prepared"
    data.mkdir()
    (data / "meta.json").write_text("meta")
    e2 = {"datasets": {"nsl-kdd": {"data_sha256": {"meta.json": e3_prepare.file_sha256(data / "meta.json")}}}}
    result = e3_prepare.build_manifest(code, e2, {"nsl-kdd": (data, 13, 6)}, (42,), 2)
    assert result["schema_version"] == 2
    assert result["code_sha256"]["e3_prepare.py"] == e3_prepare.file_sha256(code / "e3_prepare.py")
    assert result["tabnet_checkpoint_policy"].startswith("identity-bound")

