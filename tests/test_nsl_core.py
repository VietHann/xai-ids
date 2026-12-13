import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from nsl_core import RECIPE, bundle_files, check_sources, create_output, detect, paths, verify_bundle
from threshold_audit import file_sha256


def fake_bundle(root):
    files = {}
    for path in bundle_files(root, 42):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(path.name)
        files[path.relative_to(root).as_posix()] = file_sha256(path)
    manifest = root / "bundle.json"
    manifest.write_text(json.dumps({"schema_version": 1, "recipe": RECIPE, "seed": 42, "files": files}))
    return manifest


def test_sources_require_separate_distinct_files(tmp_path):
    train = tmp_path / "train"
    other = tmp_path / "other"
    train.write_text("train")
    with pytest.raises(ValueError, match="separate"):
        check_sources(train, train)
    other.write_text("train")
    with pytest.raises(ValueError, match="contents"):
        check_sources(train, other)
    other.write_text("test")
    assert check_sources(train, other) == {"train": file_sha256(train), "test": file_sha256(other)}


def test_no_train_overwrite(tmp_path):
    output = tmp_path / "bundle"
    create_output(output)
    with pytest.raises(ValueError, match="empty"):
        create_output(output)


def test_bundle_inventory_and_tampering(tmp_path):
    m = fake_bundle(tmp_path)
    assert verify_bundle(tmp_path) == 42
    data = json.loads(m.read_text())
    data["files"]["../untrusted"] = "a" * 64
    m.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="inventory"):
        verify_bundle(tmp_path)
    del data["files"]["../untrusted"]
    m.write_text(json.dumps(data))
    (paths(tmp_path, 42)["stage1"] / "model.joblib").write_text("changed")
    with pytest.raises(ValueError, match="hash mismatch"):
        verify_bundle(tmp_path)


def test_bundle_refuses_outside_symlink_even_if_digest_matches(tmp_path):
    root = tmp_path / "bundle"
    fake_bundle(root)
    checkpoint = paths(root, 42)["stage2"] / "model.zip"
    outside = tmp_path / "outside.zip"
    checkpoint.rename(outside)
    checkpoint.symlink_to(outside)
    with pytest.raises(ValueError, match="hash mismatch"):
        verify_bundle(root)


def test_detect_routes_to_existing_cli_with_bundle_seed(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import nsl_core
    root = tmp_path / "bundle"
    fake_bundle(root)
    outputs = SimpleNamespace(bundle=root, input_csv=tmp_path / "raw.csv",
                              out_json=tmp_path / "alerts.json", out_html=tmp_path / "alerts.html",
                              detections_json=tmp_path / "detections.json",
                              max_explained=20, use_alert_id=True, stage1_lime=True)
    calls = []
    monkeypatch.setattr(nsl_core, "run", lambda *args: calls.append(args))
    detect(outputs)
    (invoked,) = calls
    assert invoked[0] == "e5_explain_alerts.py"
    assert "--stage1-lime" in invoked
    assert invoked[invoked.index("--seed") + 1] == 42
    assert invoked[invoked.index("--id-column") + 1] == "alert_id"
    assert invoked[invoked.index("--detections-json") + 1] == outputs.detections_json
    outputs.detections_json = root / "bundle.json"
    with pytest.raises(ValueError, match="outside"):
        detect(outputs)
