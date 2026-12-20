import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

from e5_simargl_public import (class_rows, legacy_resume_manifest_matches,
                               summarize_attributions)


def test_class_rows_reports_routing_and_attack_misses_by_true_class():
    labels = np.array([0, 0, 1, 2], dtype=np.int64)
    probabilities = np.array([0.9, 0.1, 0.8, 0.2])

    result = class_rows(labels, probabilities, 0.5, ["Normal", "DoS", "Port Scan"], 0)

    assert result["Normal"] == {"support": 2, "routed": 1, "missed": None, "fn": None, "fnr": None}
    assert result["DoS"] == {"support": 1, "routed": 1, "missed": 0, "fn": 0, "fnr": 0.0}
    assert result["Port Scan"] == {"support": 1, "routed": 0, "missed": 1, "fn": 1, "fnr": 1.0}


def test_summarize_attributions_handles_empty_class_and_stable_feature_order():
    state = {
        "counts": {"Normal": 0, "Attack": 2},
        "abs_sum": {"Normal": np.zeros(2), "Attack": np.array([1.0, 4.0])},
        "signed_sum": {"Normal": np.zeros(2), "Attack": np.array([-1.0, 2.0])},
    }

    result = summarize_attributions(["Normal", "Attack"], ["x<1", "y"], state)

    assert result["Normal"] == {"routed_support": 0, "ranking": []}
    assert result["Attack"]["routed_support"] == 2
    assert result["Attack"]["ranking"][0] == {
        "feature": "y", "mean_abs_shap": 2.0, "mean_signed_shap": 1.0,
    }


def test_legacy_e5_manifest_resume_accepts_only_exact_tracked_source_snapshot():
    root = Path(__file__).resolve().parents[1]
    current = {
        "dataset": "RoEduNet-SIMARGL2021",
        "e1_receipt_sha256": {"42": "a" * 64},
        "code_sha256": {
            "e5_simargl_public.py": "current-e5",
            "e5_stage1_lime.py": "lime-source",
            "e6_explanation_audit.py": "group-source",
        },
    }
    snapshots = root / "docs" / "source-snapshots"
    old = {
        **current,
        "code_sha256": {
            **current["code_sha256"],
            "e5_simargl_public.py": "e5_simargl_public-3a5993c.py",
            "e6_stage1_real_neighbors.py": "e6_stage1_real_neighbors-3a5993c.py",
        },
    }
    for filename, key in (
        ("e5_simargl_public-3a5993c.py", "e5_simargl_public.py"),
        ("e6_stage1_real_neighbors-3a5993c.py", "e6_stage1_real_neighbors.py"),
    ):
        import hashlib
        digest = hashlib.sha256((snapshots / filename).read_bytes()).hexdigest()
        old["code_sha256"][key] = digest

    assert legacy_resume_manifest_matches(old, current, root / "Framework")

    changed_receipt = {**old, "e1_receipt_sha256": {"42": "b" * 64}}
    assert not legacy_resume_manifest_matches(changed_receipt, current, root / "Framework")
    changed_dependency = {**old, "code_sha256": {**old["code_sha256"], "e6_explanation_audit.py": "other"}}
    assert not legacy_resume_manifest_matches(changed_dependency, current, root / "Framework")
