"""Tests for metadata-aware SHAP plot class selection."""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

from class_selection import resolve_class_index  # noqa: E402


def test_plot_class_defaults_to_first_attack_in_metadata_order():
    assert resolve_class_index(["BENIGN", "Scan", "DoS"]) == 1
    assert resolve_class_index(["Scan", "Normal", "DoS"]) == 0


def test_plot_class_accepts_explicit_metadata_id_and_rejects_invalid_ids():
    assert resolve_class_index(["Scan", "BENIGN", "DoS"], requested=2) == 2
    with pytest.raises(ValueError, match="Class index must be in"):
        resolve_class_index(["Scan", "BENIGN"], requested=2)
    with pytest.raises(ValueError, match="no non-normal"):
        resolve_class_index(["Normal", "BENIGN"])
