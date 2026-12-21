import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import kmeans_smote_tuning as kt  # noqa: E402


def test_grid_has_six_unique_configs_including_default():
    configs = list(kt.grid_configs())
    assert len(configs) == 6
    assert len({tuple(sorted(c.items())) for c in configs}) == 6
    assert {"kmeans_clusters": 100, "k_neighbors": 2} in configs


def test_grid_values_are_the_protocol_values():
    assert kt.GRID == {"kmeans_clusters": [50, 100, 200], "k_neighbors": [2, 5]}
