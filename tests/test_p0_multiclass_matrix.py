"""P0 rerun identity, artifacts and Colab package checks."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tarfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Framework"
sys.path.insert(0, str(FW))
sys.path.insert(0, str(ROOT / "scripts"))

from experiment_identity import DATASETS  # noqa: E402
from p0_multiclass_matrix import split_support, train_p0_model, valid_completed  # noqa: E402
from package_colab_p0 import main as package_p0  # noqa: E402


def make_data(folder, rows_per_class=16):
    folder.mkdir()
    dataset_name, names = DATASETS["nsl-kdd"]
    (folder / "meta.json").write_text(json.dumps({
        "dataset": dataset_name, "class_names": list(names), "normal_class": names[0],
        "oversample": "none", "feature_names": ["f0", "f1"],
    }))
    rng = np.random.default_rng(71)
    for split, factor in (("train", 3), ("val", 1), ("test", 1)):
        y = np.repeat(np.arange(len(names)), rows_per_class * factor)
        X = np.column_stack((y + rng.normal(0, .1, len(y)), -y + rng.normal(0, .1, len(y))))
        pd.to_pickle(pd.DataFrame(X, columns=["f0", "f1"]), folder / f"X_{split}.pkl")
        pd.to_pickle(y, folder / f"Y_{split}.pkl")
    return folder


def test_split_support_is_class_named_and_fails_closed():
    assert split_support(np.array([0, 1, 1, 2]), ["Normal", "DoS", "Probe"]) == {
        "Normal": 1, "DoS": 2, "Probe": 1}
    import pytest
    with pytest.raises(ValueError, match="missing at least one class"):
        split_support(np.array([0, 1]), ["Normal", "DoS", "Probe"])
    with pytest.raises(ValueError, match="outside class map"):
        split_support(np.array([0, 5]), ["Normal", "DoS"])


def test_p0_adaboost_uses_unweighted_standard_recipe_consistently():
    from sklearn.datasets import make_classification
    X, y = make_classification(n_samples=120, n_features=6, n_informative=5, n_redundant=0,
                               n_classes=3, n_clusters_per_class=1, random_state=12)
    frame = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])
    model, name, info, elapsed = train_p0_model("ada", frame[:90], y[:90], frame[90:], y[90:],
                                                n_classes=3, seed=42, max_epochs=30, patience=5)
    assert name == "ada" and "no class weights" in info["recipe"]
    assert elapsed >= 0 and len(model.classes_) == 3
    assert np.isfinite(model.predict_proba(frame[90:])).all()


def test_p0_matrix_runs_resume_and_rejects_damaged_receipts(tmp_path):
    import pytest
    data = make_data(tmp_path / "prepared")
    out = tmp_path / "matrix"
    script = FW / "p0_multiclass_matrix.py"
    args = [sys.executable, str(script), "--nsl-kdd", str(data), "--out", str(out),
            "--models", "knn", "--seeds", "42"]
    result = subprocess.run(args, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    run = out / "nsl-kdd/knn/seed42"
    assert valid_completed(run, json.loads((out / "manifest.json").read_text())[
        "run_identities"]["nsl-kdd"]["knn"]["42"])
    record = json.loads((run / "metrics.json").read_text())
    assert record["selection_split"] == "validation"
    assert record["test"]["confusion_matrix"]
    assert record["class_support"]["test"] == {name: 16 for name in DATASETS["nsl-kdd"][1]}
    with (out / "classes.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 10 and all(row["support"] == "16" for row in rows)

    rerun = subprocess.run(args, capture_output=True, text=True)
    assert rerun.returncode == 0, rerun.stdout + rerun.stderr
    assert "Retained verified" in rerun.stdout

    metrics = run / "metrics.json"
    original = metrics.read_bytes()
    metrics.write_bytes(original + b" ")
    assert not valid_completed(run, json.loads((out / "manifest.json").read_text())[
        "run_identities"]["nsl-kdd"]["knn"]["42"])
    refused = subprocess.run(args, capture_output=True, text=True)
    assert refused.returncode != 0 and "invalid receipt" in refused.stderr


def test_colab_p0_package_contains_the_three_locked_inputs(tmp_path, monkeypatch):
    import pytest
    folders = {name: make_data(tmp_path / name) for name in ("nsl-kdd", "cicids-2017", "simargl2021")}
    # Only the NSL fixture has a valid schema. Reuse it for archive-layout testing;
    # protocol identity is checked by the actual runner before any training begins.
    out = tmp_path / "p0-input.tar.gz"
    monkeypatch.setattr(sys, "argv", ["package_colab_p0.py", "--nsl-kdd", str(folders["nsl-kdd"]),
        "--cicids-2017", str(folders["cicids-2017"]), "--simargl2021", str(folders["simargl2021"]),
        "--out", str(out)])
    package_p0()
    with tarfile.open(out, "r:gz") as archive:
        names = set(archive.getnames())
    assert "Framework/p0_multiclass_matrix.py" in names
    assert "Framework/class_selection.py" in names
    assert "input-manifest.json" in names
    assert all(f"prepared/{name}/meta.json" in names for name in folders)
    manifest = json.loads(out.with_suffix(out.suffix + ".manifest.json").read_text())
    assert manifest["protocol"] == "p0-multiclass-current-prepared-v2"
