"""Guard the external transfer report's preflight and degenerate metrics."""
from pathlib import Path
import sys

import numpy as np
import pytest

FW = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FW))
import trustlab_transfer as t


def valid_manifest():
    categories = []
    for name in sorted(t.EXPECTED_CATEGORIES):
        categories.append({
            "category": name,
            "label_matches_category": True,
            "labels": {t.LABELS[name]: 1},
            "malformed_rows": 0,
            "selected_feature_nonfinite": {feature: 0 for feature in t.TARGET_FEATURES},
        })
    return {
        "commit": t.TRUST_COMMIT,
        "category_count": 16,
        "total_rows": 4_501_678,
        "selected_feature_schema_consistent": True,
        "all_files_have_expected_single_class_labels": True,
        "all_selected_features_finite": True,
        "categories": categories,
    }


def test_preflight_requires_pinned_complete_inventory():
    t.validate_preflight(valid_manifest())
    bad = valid_manifest()
    bad["categories"].pop()
    with pytest.raises(ValueError, match="Missing, duplicate, or unexpected"):
        t.validate_preflight(bad)
    bad = valid_manifest()
    bad["commit"] = "other"
    with pytest.raises(ValueError, match="commit mismatch"):
        t.validate_preflight(bad)


def test_preflight_rejects_wrong_label_and_nonfinite_features():
    bad = valid_manifest()
    bad["categories"][0]["labels"] = {"wrong": 1}
    with pytest.raises(ValueError, match="Unexpected in-file labels"):
        t.validate_preflight(bad)
    bad = valid_manifest()
    bad["categories"][0]["selected_feature_nonfinite"][next(iter(t.TARGET_FEATURES))] = 1
    with pytest.raises(ValueError, match="Non-finite feature"):
        t.validate_preflight(bad)


def test_binary_metrics_handles_single_class_categories():
    y = np.ones(3, dtype=np.uint8)
    counts = np.array([0, 0, 1, 2])
    result = t.binary_metrics(counts, y, np.array([0.2, 0.8, 0.9]))
    assert result["fnr"] == pytest.approx(1 / 3)
    assert result["roc_auc"] is None
    assert result["average_precision"] is None
