from pathlib import Path
import sys

import numpy as np

FRAMEWORK = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FRAMEWORK))
import genis_cicids_transfer as transfer  # noqa: E402
import genis_shift_diagnostic as diagnostic  # noqa: E402


def test_capture_receipt_identity_is_derived_from_mapped_rows():
    capture_ids = np.asarray([
        "benign-background-activity", "attack-bruteforce-smb",
        "attack-bruteforce-smb", "benign-background-activity",
    ], dtype=object)
    labels = np.asarray([0, 1, 1, 0], dtype=np.uint8)

    all_ids, benign_id, attack_id = transfer._capture_summary(capture_ids, labels)

    assert all_ids == ["attack-bruteforce-smb", "benign-background-activity"]
    assert benign_id == "benign-background-activity"
    assert attack_id == "attack-bruteforce-smb"


def test_capture_summary_rejects_multiple_attack_capture_ids():
    capture_ids = np.asarray(["benign", "attack-smb", "attack-ssh"], dtype=object)
    labels = np.asarray([0, 1, 1], dtype=np.uint8)

    try:
        transfer._capture_summary(capture_ids, labels)
    except ValueError as exc:
        assert "one benign and one attack capture" in str(exc)
    else:
        raise AssertionError("expected multiple attack capture IDs to be rejected")


def test_diagnostic_shap_sampling_is_deterministic_and_capped():
    mask = np.ones(10000, dtype=bool)

    first = diagnostic._sample_group(mask, seed=42, max_rows=500)
    second = diagnostic._sample_group(mask, seed=42, max_rows=500)

    assert len(first) == 500
    assert np.array_equal(first, second)
    assert np.all(first[:-1] < first[1:])


def test_diagnostic_keeps_all_rows_when_group_is_small():
    mask = np.asarray([False, True, False, True])

    result = diagnostic._sample_group(mask, seed=42, max_rows=10)

    assert np.array_equal(result, np.asarray([1, 3]))
