import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

spec = importlib.util.spec_from_file_location("e8_unsw_nb15", FRAMEWORK / "e8_unsw_nb15.py")
e8 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e8)


def test_protocol_constants():
    assert len(e8.CLASS_NAMES) == 10 and len(set(e8.CLASS_NAMES)) == 10
    assert e8.NORMAL_CLASS in e8.CLASS_NAMES
    assert e8.CLASS_NAMES[0] == e8.NORMAL_CLASS
    assert e8.CATEGORICAL == ["proto", "service", "state"]


def _synthetic(rows_per_class=30, seed=0):
    rng = np.random.default_rng(seed)
    n = rows_per_class * len(e8.CLASS_NAMES)
    y = np.repeat(np.arange(len(e8.CLASS_NAMES)), rows_per_class)
    rng.shuffle(y)
    X = pd.DataFrame({
        "dur": rng.random(n) + y,
        "sbytes": rng.integers(0, 1000, n) + y * 10,
        "proto": rng.choice(["tcp", "udp", "arp"], n),
        "service": rng.choice(["-", "http", "dns"], n),
        "state": rng.choice(["FIN", "CON"], n),
    })
    return X, y


def test_run_seed_end_to_end_on_small_synthetic_data(tmp_path):
    X_train, y_train = _synthetic(seed=1)
    X_test, y_test = _synthetic(rows_per_class=10, seed=2)
    result = e8.run_seed(X_train, y_train, X_test, y_test, seed=42, out_dir=tmp_path)
    assert result["seed"] == 42
    assert result["protocol"] == e8.PROTOCOL
    assert result["n_test"] == len(y_test)
    assert len(result["per_class"]) == 10
    assert 0.0 <= result["macro_f1_test"] <= 1.0
    # One-hot columns for the three categorical fields must be present after encoding.
    assert result["n_features_after_encoding"] > 2
    saved = json.loads((tmp_path / "result.json").read_text())
    assert saved["macro_f1_test"] == result["macro_f1_test"]


def test_fnr_is_one_minus_recall_per_class(tmp_path):
    X_train, y_train = _synthetic(seed=3)
    X_test, y_test = _synthetic(rows_per_class=10, seed=4)
    result = e8.run_seed(X_train, y_train, X_test, y_test, seed=43, out_dir=tmp_path)
    for row in result["per_class"]:
        if row["fnr"] is not None:
            assert abs(row["fnr"] + row["recall"] - 1.0) < 1e-12
