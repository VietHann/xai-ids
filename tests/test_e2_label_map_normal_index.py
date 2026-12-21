import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, FRAMEWORK / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


e2 = _load("e2_budget_matrix")
stage2 = _load("stage2")

NAMES = ["A", "B", "C", "D"]


@pytest.mark.parametrize("normal_index", [0, 1, 3])
def test_expected_map_excludes_normal_wherever_it_sits(normal_index):
    m = e2.expected_stage2_label_map(NAMES, normal_index)
    assert m["normal_class"] == NAMES[normal_index]
    assert m["all_classes"] is False
    assert m["original_ids"] == [i for i in range(4) if i != normal_index]
    assert m["names"] == [NAMES[i] for i in m["original_ids"]]


@pytest.mark.parametrize("normal_index", [0, 1, 3])
def test_expected_map_matches_stage2_writer(normal_index):
    original_ids, attack_names = stage2.label_map(NAMES, normal_index)
    m = e2.expected_stage2_label_map(NAMES, normal_index)
    assert m["original_ids"] == original_ids
    assert m["names"] == attack_names
