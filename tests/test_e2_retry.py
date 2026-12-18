import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

FW = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FW))

from e2_budget_matrix import (ARTIFACTS, PRIOR_LAUNCHER_SHA256, SOURCES, archive_incomplete, epoch_plan, launch_run,
                              launcher_lock, matrix_plan, run_matrix)
from experiment_identity import DATASETS
from threshold_audit import file_sha256
import e2_budget_matrix


def prepared(folder, dataset, repeats=24):
    folder.mkdir()
    canonical, names = DATASETS[dataset]
    (folder / "meta.json").write_text(json.dumps({
        "dataset": canonical, "class_names": names, "normal_class": names[0],
        "oversample": "none", "feature_names": ["value"],
    }), encoding="utf-8")
    for split in ("train", "val", "test"):
        labels = np.tile(np.arange(len(names)), repeats if split == "train" else 8)
        pd.to_pickle(pd.DataFrame({"value": labels.astype(float)}), folder / f"X_{split}.pkl")
        pd.to_pickle(labels, folder / f"Y_{split}.pkl")
    return folder


def test_e2_lock_survives_launcher_close_until_training_child_exits(tmp_path):
    with launcher_lock(tmp_path) as lock_fd:
        with pytest.raises(ValueError, match="active launcher"):
            with launcher_lock(tmp_path):
                pytest.fail("Concurrent launcher obtained the same output lock")
        worker = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"],
                                  stdin=subprocess.PIPE, pass_fds=(lock_fd,))
    try:
        with pytest.raises(ValueError, match="training worker"):
            with launcher_lock(tmp_path):
                pytest.fail("Retry could move a still-running worker's output")
    finally:
        worker.communicate(timeout=5)
    with launcher_lock(tmp_path):
        assert worker.returncode == 0


def test_e2_retry_archives_partial_job_and_reuses_completed_receipt(tmp_path):
    dataset = "nsl-kdd"
    data = prepared(tmp_path / "prepared", dataset)
    out = tmp_path / "matrix"
    out.mkdir()
    plan = epoch_plan(2048, 2048, 2)
    rows = 96
    code = {name: file_sha256(FW / name) for name in SOURCES}
    code["e2_budget_matrix.py"] = PRIOR_LAUNCHER_SHA256
    manifest = {"code_sha256": code, "datasets": {dataset: {
        "seeds": [42, 43], "attack_rows": rows, "balanced_rows": rows, "tabnet_budget": plan,
        "data_sha256": {name: file_sha256(data / name) for name in ARTIFACTS},
    }}}
    (out / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    model_dir = out / dataset / "lgbm_none"
    job = model_dir / "seed42"
    partial = job / "runs" / "lgbm_none" / "seed42" / "model.joblib"
    partial.parent.mkdir(parents=True)
    partial.write_bytes(b"interrupted checkpoint")
    (job / "run.log").write_bytes(b"preserved log")
    args = (FW, out, dataset, data, "lgbm", "none", 42, plan, rows, 1)
    with pytest.raises(FileExistsError):
        launch_run(*args)
    with pytest.raises(ValueError, match="exclusive launcher lock"):
        launch_run(*args, retry_incomplete=True)

    with launcher_lock(out) as lock_fd:
        record = launch_run(*args, retry_incomplete=True, lock_fd=lock_fd)
        assert record["binding"]["code_sha256"] == code
        archive, = (model_dir / ".incomplete").glob("seed42-*/files")
        assert (archive / partial.relative_to(job)).read_bytes() == b"interrupted checkpoint"
        assert (archive / "run.log").read_bytes() == b"preserved log"
        assert file_sha256(partial) == record["files_sha256"]["model.joblib"]
        marker = job / "complete.json"
        complete = marker.read_bytes()
        assert launch_run(*args, retry_incomplete=True, lock_fd=lock_fd) == record
        assert marker.read_bytes() == complete
        assert list((model_dir / ".incomplete").glob("seed42-*/files")) == [archive]
        marker.write_text(json.dumps({"model": "lgbm", "seed": 42}), encoding="utf-8")
        with pytest.raises(ValueError, match="legacy"):
            launch_run(*args, retry_incomplete=True, lock_fd=lock_fd)
        assert list((model_dir / ".incomplete").glob("seed42-*/files")) == [archive]
        marker.write_bytes(complete)
        (data / "X_val.pkl").write_bytes(b"changed input")
        with pytest.raises(ValueError, match="trusted experiment manifest"):
            launch_run(*args, retry_incomplete=True, lock_fd=lock_fd)
        assert marker.read_bytes() == complete


def test_matrix_rejects_unbound_recipe_before_preserving_jobs(tmp_path):
    nsl = prepared(tmp_path / "nsl", "nsl-kdd", repeats=512)
    cic = prepared(tmp_path / "cic", "cicids-2017", repeats=512)
    out = tmp_path / "matrix"
    partial = out / "nsl-kdd/tabnet_none/seed42"
    partial.mkdir(parents=True)
    (partial / "run.log").write_text("old log", encoding="utf-8")
    args = SimpleNamespace(nsl_kdd=nsl, cicids_2017=cic, seeds=[42], step_cap=4,
                           threads_per_worker=1, retry_incomplete=True, workers=1)
    manifest, queue = matrix_plan(args, out)
    with launcher_lock(out) as lock_fd:
        with pytest.raises(ValueError, match="nonempty output without its experiment manifest"):
            run_matrix(args, out, manifest, queue, lock_fd)
        manifest["code_sha256"]["stage2.py"] = "other source"
        (out / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        expected, queue = matrix_plan(args, out)
        with pytest.raises(ValueError, match="data, code or experiment settings differ"):
            run_matrix(args, out, expected, queue, lock_fd)
    assert (partial / "run.log").read_text(encoding="utf-8") == "old log"
    assert not (partial.parent / ".incomplete").exists()


def test_e2_retry_preserves_epoch_checkpoints_and_archives_partial_outputs(tmp_path):
    out = tmp_path / "matrix"
    job = out / "nsl-kdd" / "tabnet_none" / "seed42"
    checkpoints = job / ".checkpoints" / "tabnet_none" / "seed42"
    checkpoints.mkdir(parents=True)
    (checkpoints / ("checkpoint-" + "a" * 64 + ".pt")).write_bytes(b"verified epoch checkpoint")
    (job / "run.log").write_text("interrupted output", encoding="utf-8")

    archive_incomplete(out, job)

    checkpoint, = checkpoints.glob("checkpoint-*.pt")
    assert checkpoint.read_bytes() == b"verified epoch checkpoint"
    preserved, = (job.parent / ".incomplete").glob("seed42-*/files")
    assert (preserved / "run.log").read_text(encoding="utf-8") == "interrupted output"


def test_e2_tabnet_launch_passes_checkpoint_directory(tmp_path, monkeypatch):
    out = tmp_path / "matrix"
    out.mkdir()
    observed = {}
    bound = {"budget": {"epochs": 4, "patience_epochs": 2}}
    monkeypatch.setattr(e2_budget_matrix, "bound_inputs", lambda *args: bound)
    monkeypatch.setattr(e2_budget_matrix, "verified_record", lambda *args: {"ok": True})

    def fake_run(argv, **kwargs):
        observed["argv"] = argv
        observed["stdout"] = kwargs["stdout"].name

    monkeypatch.setattr(e2_budget_matrix.subprocess, "run", fake_run)
    result = launch_run(FW, out, "nsl-kdd", tmp_path, "tabnet", "none", 42,
                        {}, 100, 1)

    job = out / "nsl-kdd" / "tabnet_none" / "seed42"
    argv = observed["argv"]
    option = argv.index("--checkpoint-dir")
    assert Path(argv[option + 1]) == job / ".checkpoints"
    assert result == {"ok": True}
