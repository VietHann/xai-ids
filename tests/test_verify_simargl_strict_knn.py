from scripts.verify_simargl_strict_knn import verify


def test_supplemental_exact_knn_receipt_matches_prepared_data():
    result = verify()
    assert result["status"] == "verified"
    assert result["test_attack_support"] == 39
    assert result["test_attack_detected"] == 0
    assert result["test_fnr"] == 1.0
    assert result["primary_e1_denominator_changed"] is False
