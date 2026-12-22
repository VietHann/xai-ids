from pathlib import Path
import sys

import pytest

FW = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FW))
from tuning_identity import DATA_FILES, refuse_changed, tuning_identity


def identity(folder, **changes):
    values = {"seed": 42, "device": "cpu", "grid": {"n_d": [8]}} | changes
    return tuning_identity(FW / "tabnet_tuning.py", folder, **values)


@pytest.fixture
def data(tmp_path):
    for name in DATA_FILES:
        (tmp_path / name).write_text(name)
    return tmp_path


def test_identity_covers_data_code_grid_and_runtime_but_not_test_split(data):
    value = identity(data)
    assert set(value["data_sha256"]) == set(DATA_FILES) and not any("test" in name for name in value["data_sha256"])
    assert "tabnet_tuning.py" in value["code_sha256"]
    assert value["runtime"]["packages"]["numpy"] and value["runtime"]["accelerator"] == "cpu"
    refuse_changed(value, identity(data))


def test_resume_refuses_changed_data_grid_seed_or_missing_identity(data):
    stored = identity(data)
    for changed in (identity(data, seed=43), identity(data, grid={"n_d": [16]})):
        with pytest.raises(SystemExit, match="another experiment"):
            refuse_changed(stored, changed)
    (data / "X_train.pkl").write_text("other data at the same path")
    with pytest.raises(SystemExit, match="data_sha256"):
        refuse_changed(stored, identity(data))
    with pytest.raises(SystemExit, match="no identity"):
        refuse_changed(None, stored)
