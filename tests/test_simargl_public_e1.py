import sys
from pathlib import Path

import pandas as pd

FW = Path(__file__).resolve().parents[1] / "Framework"
SIM = Path(__file__).resolve().parents[1] / "RoEduNet-SIMARGL2021"
sys.path.insert(0, str(FW))
sys.path.insert(0, str(SIM))

from public_e1_prepare import HASH, LABEL, remove_conflicting_vectors


def test_public_e1_drops_all_labels_for_conflicting_vectors():
    source = pd.DataFrame({
        HASH: [10, 10, 20, 30],
        LABEL: [0, 1, 2, 2],
        "feature": [1, 1, 2, 3],
        "_count": [9, 2, 4, 5],
    })

    kept, conflict_groups = remove_conflicting_vectors(source)

    assert conflict_groups == 1
    assert kept[HASH].tolist() == [20, 30]
    assert kept[LABEL].tolist() == [2, 2]
    assert not kept[HASH].duplicated().any()


def test_public_e1_retains_single_label_vector_multiplicity():
    source = pd.DataFrame({
        HASH: [10, 20], LABEL: [0, 1], "feature": [1, 2], "_count": [11, 4],
    })

    kept, conflict_groups = remove_conflicting_vectors(source)

    assert conflict_groups == 0
    assert kept[HASH].tolist() == [10, 20]
    assert kept["_count"].tolist() == [11, 4]
