import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

e2 = pytest.importorskip("e2_budget_matrix")


def test_reads_tuned_best_json(tmp_path):
    path = tmp_path / "best.json"
    path.write_text(json.dumps({"best": {"trial": 11, "config": {
        "n_steps": 3, "n_d": 16, "n_a": 16, "lambda_sparse": 1e-4, "learning_rate": 0.02}}}))
    cfg = e2.read_tabnet_config(path)
    assert cfg == {"learning_rate": 0.02, "lambda_sparse": 1e-4, "n_a": 16, "n_d": 16, "n_steps": 3}
    assert list(cfg) == sorted(cfg)  # stable key order for the manifest hash


def test_rejects_keys_outside_the_tuned_set(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"best": {"config": {"n_d": 16, "batch_size": 4096}}}))
    with pytest.raises(ValueError):
        e2.read_tabnet_config(path)


def test_rejects_missing_best_config(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"seed": 42}))
    with pytest.raises(ValueError):
        e2.read_tabnet_config(path)


def test_reads_tuned_kmeans_best_json(tmp_path):
    path = tmp_path / "kbest.json"
    path.write_text(json.dumps({"best": {"config": {"kmeans_clusters": 200, "k_neighbors": 2}}}))
    assert e2.read_kmeans_config(path) == {"k_neighbors": 2, "kmeans_clusters": 200}


def test_rejects_kmeans_with_extra_keys(tmp_path):
    path = tmp_path / "kbad.json"
    path.write_text(json.dumps({"best": {"config": {"kmeans_clusters": 200, "k_neighbors": 2, "n_d": 8}}}))
    with pytest.raises(ValueError):
        e2.read_kmeans_config(path)
