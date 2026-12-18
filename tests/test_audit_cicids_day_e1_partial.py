import hashlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_cicids_day_e1_partial as audit  # noqa: E402


def _manifest(raw_dir):
    names = [
        "Monday-WorkingHours.pcap_ISCX.csv",
        "Tuesday-WorkingHours.pcap_ISCX.csv",
        "Wednesday-workingHours.pcap_ISCX.csv",
        "Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv",
        "Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv",
        "Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv",
        "Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv",
        "Friday-WorkingHours-Morning.pcap_ISCX.csv",
    ]
    by_day = {day: {} for day in ("monday", "tuesday", "wednesday", "thursday", "friday")}
    for name in names:
        content = name.encode()
        (raw_dir / name).write_bytes(content)
        day = name.split("-", 1)[0].lower()
        by_day[day][name] = hashlib.sha256(content).hexdigest()
    return {
        "selection_split": "validation_day", "seeds": list(audit.SEEDS),
        "models": list(audit.MODELS), "max_epochs": 30, "patience": 5,
        "validation_max_fpr": 0.01,
        "captures": {day: {"files_sha256": files} for day, files in by_day.items()},
        "code_sha256": {name: "0" * 64 for name in audit.CODE_PATHS},
    }


def _row(seed=42, model="ada", test_day="tuesday"):
    validation_day, train_days = next(
        (v, t) for d, v, t in audit.FOLDS if d == test_day
    )
    return {
        "seed": seed, "model": model,
        "days": {"train": list(train_days), "validation": validation_day, "test": test_day},
        "max_epochs": 30, "patience": 5,
        "validation": {"fpr": 0.01, "fnr": 0.1},
        "test": {"fpr": 0.02, "fnr": 0.2, "recall": 0.8,
                 "n_normal": 100, "n_attack": 25},
        "validation_roc_auc": 0.9, "validation_average_precision": 0.8,
        "test_roc_auc": 0.91, "test_average_precision": 0.81,
    }


def test_verify_code_revision_rejects_source_hash_mismatch(tmp_path, monkeypatch):
    def run(args, **kwargs):
        return type("Completed", (), {"stdout": b"source"})()

    monkeypatch.setattr(audit.subprocess, "run", run)
    expected = {name: hashlib.sha256(b"source").hexdigest() for name in audit.CODE_PATHS}
    audit.verify_code_revision(tmp_path, "abc1234", expected)
    expected[audit.CODE_PATHS[0]] = "f" * 64
    with pytest.raises(ValueError, match="Source hash mismatch"):
        audit.verify_code_revision(tmp_path, "abc1234", expected)


def test_expected_row_rejects_nonfinite_rates():
    value = _row()
    value["test"]["fnr"] = float("nan")
    with pytest.raises(ValueError, match="finite test operating-point"):
        audit.expected_row(42, "ada", "tuesday", value)


def test_audit_verifies_raw_inputs_and_keeps_incomplete_count(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    manifest = _manifest(raw)
    monkeypatch.setattr(audit, "verify_code_revision", lambda *args: None)
    root = tmp_path / "checkpoints"
    root.mkdir()
    (root / "manifest.json").write_text(json.dumps(manifest))
    (root / "seed42-tuesday-ada.json").write_text(json.dumps(_row()))

    result = audit.audit([root], raw, tmp_path, "abc1234")

    assert result["status"] == "partial"
    assert result["observed_runs"] == 1
    assert result["expected_runs"] == 140
    assert result["runs_by_seed"]["42"] == 1
    assert len(result["missing_runs"]) == 139
    assert result["summary_by_model_and_test_day"][0]["seeds"] == [42]

    (raw / "Monday-WorkingHours.pcap_ISCX.csv").write_bytes(b"modified")
    with pytest.raises(ValueError, match="Raw input hash mismatch"):
        audit.audit([root], raw, tmp_path, "abc1234")


def test_audit_rejects_mismatched_duplicate_cells(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    manifest = _manifest(raw)
    monkeypatch.setattr(audit, "verify_code_revision", lambda *args: None)
    roots = []
    for index in range(2):
        root = tmp_path / f"checkpoints-{index}"
        root.mkdir()
        (root / "manifest.json").write_text(json.dumps(manifest))
        (root / "seed42-tuesday-ada.json").write_text(json.dumps(_row()))
        roots.append(root)
    with pytest.raises(ValueError, match="Duplicate run cell"):
        audit.audit(roots, raw, tmp_path, "abc1234")


def test_audit_rejects_support_drift_across_seeds(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    manifest = _manifest(raw)
    monkeypatch.setattr(audit, "verify_code_revision", lambda *args: None)
    root = tmp_path / "checkpoints"
    root.mkdir()
    (root / "manifest.json").write_text(json.dumps(manifest))
    (root / "seed42-tuesday-ada.json").write_text(json.dumps(_row()))
    second = _row(seed=43)
    second["test"]["n_attack"] = 26
    (root / "seed43-tuesday-ada.json").write_text(json.dumps(second))
    with pytest.raises(ValueError, match="Test support differs"):
        audit.audit([root], raw, tmp_path, "abc1234")
