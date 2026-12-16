import random
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from All_models import set_seed  # noqa: E402


def test_set_seed_applies_python_numpy_and_tensorflow_seed(monkeypatch):
    calls = {"seed": [], "determinism": 0}
    tensorflow = ModuleType("tensorflow")
    tensorflow.random = SimpleNamespace(set_seed=lambda seed: calls["seed"].append(seed))
    tensorflow.config = SimpleNamespace(
        experimental=SimpleNamespace(enable_op_determinism=lambda: calls.__setitem__("determinism", 1))
    )
    monkeypatch.setitem(sys.modules, "tensorflow", tensorflow)

    set_seed(73)
    first_python = random.random()
    first_numpy = np.random.random()
    set_seed(73)

    assert random.random() == first_python
    assert np.random.random() == first_numpy
    assert calls == {"seed": [73, 73], "determinism": 1}
