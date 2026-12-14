import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))
import core_job
import nsl_core


def test_job_receipt_transitions_are_atomic_and_terminal(tmp_path):
    path = tmp_path / "job.json"
    core_job.create_job(path, dataset="nsl-kdd", seed=42, container="worker")
    core_job.update_job(path, phase="explanations", detections_sha256="a" * 64)
    core_job.update_job(path, state="completed", phase="completed")
    assert core_job.read_job(path)["state"] == "completed"
    with pytest.raises(ValueError, match="terminal"):
        core_job.update_job(path, state="failed")


def test_job_receipt_refuses_reuse_and_symlinks(tmp_path):
    path = tmp_path / "job.json"
    core_job.create_job(path, dataset="nsl-kdd", seed=42, container="worker")
    with pytest.raises(ValueError, match="already exists"):
        core_job.create_job(path, dataset="nsl-kdd", seed=42, container="other")
    link = tmp_path / "link.json"
    link.symlink_to(path)
    with pytest.raises(ValueError, match="symlink"):
        core_job.read_job(link)


def test_async_detect_requires_worker_and_status_path(tmp_path, monkeypatch):
    from types import SimpleNamespace
    root = tmp_path / "bundle"
    # Bundle validation is covered separately; stop before reading its inventory.
    args = SimpleNamespace(bundle=root, input_csv=tmp_path / "input.csv",
                           out_json=tmp_path / "report.json", out_html=tmp_path / "report.html",
                           detections_json=tmp_path / "decisions.json", job_status_json=tmp_path / "job.json",
                           async_xai=True, use_alert_id=False, stage1_lime=False, max_explained=1)
    with pytest.raises(ValueError, match="through scripts/local.sh"):
        nsl_core.detect(args)


def test_async_detect_records_job_and_forwards_status(tmp_path, monkeypatch):
    from types import SimpleNamespace
    root = tmp_path / "bundle"
    root.mkdir()
    (root / "bundle.json").write_text("{}")
    input_csv = tmp_path / "input.csv"
    input_csv.write_text("x\n1\n")
    status = tmp_path / "job.json"
    outputs = SimpleNamespace(bundle=root, input_csv=input_csv,
                              out_json=tmp_path / "report.json", out_html=tmp_path / "report.html",
                              detections_json=tmp_path / "decisions.json", job_status_json=status,
                              async_xai=True, use_alert_id=False, stage1_lime=False, max_explained=1)
    monkeypatch.setenv("XAI_ASYNC_CONTAINER", "worker-1")
    monkeypatch.setattr(nsl_core, "_verified_bundle", lambda *args: (42, 1))
    monkeypatch.setattr(nsl_core, "paths", lambda *args: {"transform": "transform.json", "prepared": "prepared",
                                                               "stage1": "stage1", "experiment": "experiment"})
    calls = []
    monkeypatch.setattr(nsl_core, "run", lambda *args: calls.append(args))
    nsl_core.detect(outputs)
    receipt = json.loads(status.read_text())
    assert receipt["state"] == "running" and receipt["container"] == "worker-1"
    (call,) = calls
    assert "--job-status-json" in call and call[call.index("--job-status-json") + 1] == status


def test_e5_output_path_validation_accounts_for_async_receipt():
    source = (ROOT / "Framework/e5_explain_alerts.py").read_text()
    assert "2 + bool(a.detections_json) + bool(a.job_status_json)" in source
