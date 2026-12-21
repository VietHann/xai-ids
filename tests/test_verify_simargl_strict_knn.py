import pytest

from scripts.verify_simargl_strict_knn import DEFAULT_PREPARED, verify


@pytest.mark.skipif(
    not DEFAULT_PREPARED.is_dir(),
    reason=(
        "optional SIMARGL prepared artifact is local-only and is not included "
        "in the source archive; run the verifier explicitly when it is available"
    ),
)
def test_supplemental_exact_knn_receipt_matches_prepared_data():
    result = verify()
    assert result["status"] == "verified"
    assert result["test_attack_support"] == 39
    assert result["test_attack_detected"] == 0
    assert result["test_fnr"] == 1.0
    assert result["primary_e1_denominator_changed"] is False
