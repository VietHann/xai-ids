from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))
sys.path.insert(0, str(ROOT / "scripts"))

from audit_medbiot_mirai_shift import (  # noqa: E402
    psi_with_reference_quantile_bins,
    validate_receipt_bindings,
)


def test_psi_is_zero_for_identical_distributions():
    values = np.arange(100, dtype=np.float64)
    result = psi_with_reference_quantile_bins(values, values)
    assert result["psi"] == pytest.approx(0.0, abs=1e-12)
    assert result["bins"] == 10


def test_psi_detects_a_large_distribution_shift():
    reference = np.linspace(0.0, 1.0, 1000)
    target = np.linspace(4.0, 5.0, 1000)
    result = psi_with_reference_quantile_bins(reference, target)
    assert result["psi"] > 1.0
    assert sum(result["source_bin_counts"]) == len(reference)
    assert sum(result["target_bin_counts"]) == len(target)


def test_psi_ignores_nonfinite_values_and_rejects_empty_support():
    result = psi_with_reference_quantile_bins([0.0, 1.0, np.nan], [0.0, 1.0, np.inf])
    assert result["source_train_rows"] == 2
    assert result["target_rows"] == 2
    with pytest.raises(ValueError, match="nonempty finite"):
        psi_with_reference_quantile_bins([np.nan], [1.0])


def test_receipt_binding_rejects_target_hash_mismatch():
    preflight = {
        "captures": {
            "capture": {
                "sha256": "csv-a",
                "source_pcap_sha256": "pcap-a",
                "eligible_finite_15_feature_rows": 20,
            }
        }
    }
    transfer = {
        "preflight_receipt_sha256": "pre-a",
        "source_transform_sha256": "transform-a",
        "source_transform_bundle_sha256": "bundle-a",
        "per_capture": {
            "capture": {
                "target_csv_sha256": "csv-b",
                "target_source_pcap_sha256": "pcap-a",
                "support": 20,
            }
        },
    }
    with pytest.raises(ValueError, match="target identity/support differs"):
        validate_receipt_bindings(
            preflight, transfer, preflight_sha256="pre-a",
            transform_sha256="transform-a", transform_bundle_sha256="bundle-a",
        )
