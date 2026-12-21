import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

pytest.importorskip("pandas")
pytest.importorskip("numpy")
stage2 = pytest.importorskip("stage2")
from tabnet_model import DEFAULT_PARAMS, TabNetModel  # noqa: E402


def test_no_config_means_no_overrides():
    assert stage2.load_tabnet_hyperparameters(None) == {}


def test_reads_best_json_from_tuning(tmp_path):
    best = {"seed": 42, "best": {"trial": 11, "config": {
        "n_d": 16, "n_a": 16, "n_steps": 3, "lambda_sparse": 1e-4, "learning_rate": 0.02}}}
    path = tmp_path / "best.json"
    path.write_text(json.dumps(best))
    cfg = stage2.load_tabnet_hyperparameters(path)
    assert cfg == best["best"]["config"]


def test_reads_flat_json(tmp_path):
    path = tmp_path / "flat.json"
    path.write_text(json.dumps({"n_d": 32, "n_a": 32, "n_steps": 5}))
    assert stage2.load_tabnet_hyperparameters(str(path)) == {"n_d": 32, "n_a": 32, "n_steps": 5}


def test_rejects_non_tuned_keys(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"n_d": 16, "batch_size": 4096}))
    with pytest.raises(SystemExit, match="batch_size"):
        stage2.load_tabnet_hyperparameters(path)


def test_overrides_reach_tabnet_model_and_keep_other_defaults(tmp_path):
    path = tmp_path / "best.json"
    path.write_text(json.dumps({"best": {"config": {"n_d": 16, "n_a": 16, "n_steps": 3,
                                                  "lambda_sparse": 1e-4, "learning_rate": 0.02}}}))
    model = TabNetModel(seed=42, device="cpu", **stage2.load_tabnet_hyperparameters(path))
    assert model.params["n_d"] == 16 and model.params["n_a"] == 16
    assert model.params["lambda_sparse"] == 1e-4
    assert model.params["batch_size"] == DEFAULT_PARAMS["batch_size"]
    assert model.params["max_epochs"] == DEFAULT_PARAMS["max_epochs"]
