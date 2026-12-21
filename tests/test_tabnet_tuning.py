import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
spec = importlib.util.spec_from_file_location("tabnet_tuning", FRAMEWORK / "tabnet_tuning.py")
tt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tt)


def test_grid_has_24_unique_configs_with_tied_widths():
    configs = list(tt.grid_configs())
    assert len(configs) == 24
    assert len({tuple(sorted(c.items())) for c in configs}) == 24
    assert all(c["n_a"] == c["n_d"] for c in configs)
    assert {c["n_d"] for c in configs} == {8, 16, 32}


def test_grid_keeps_documented_defaults_out_of_search():
    keys = set(tt.GRID) | {"n_a"}
    assert keys == {"n_d", "n_steps", "lambda_sparse", "learning_rate", "n_a"}
