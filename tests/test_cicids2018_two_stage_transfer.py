from __future__ import annotations

import json
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import pytest

from Framework.cicids2018_two_stage_transfer import (
    CLASS_NAMES,
    DEFAULT_MANIFEST,
    ATTACK_CLASS_NAMES,
    binary_metrics,
    canonical_sha256,
    mean_sd,
    multiclass_metrics,
    target_family,
    validate_target_schema,
    verify_zip_metadata,
)


def test_all_pinned_cicids2018_labels_have_a_frozen_stage2_mapping():
    manifest = json.loads(DEFAULT_MANIFEST.read_text(encoding="utf-8"))
    validate_target_schema(manifest)
    assert target_family("BENIGN") == "BENIGN"
    assert target_family("DoS Hulk - Attempted") == "DoS/DDoS"
    assert target_family("DDoS-HOIC") == "DoS/DDoS"
    assert target_family("FTP-BruteForce - Attempted") == "Brute Force"
    assert target_family("Web Attack - XSS") == "Web Attack"
    assert target_family("Botnet Ares") == "Bot"
    assert target_family("Infiltration - NMAP Portscan") == "Infiltration"


def test_unlisted_target_label_fails_closed():
    with pytest.raises(ValueError, match="no frozen CICIDS2017 family mapping"):
        target_family("Newly Added Attack")


def test_zip_metadata_verifier_checks_exact_members_crc_and_sizes(tmp_path):
    archive = tmp_path / "target.zip"
    payload = b"label,feature\nBENIGN,1\n"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as zf:
        zf.writestr("day.csv", payload)
    with ZipFile(archive) as zf:
        info = zf.getinfo("day.csv")
        expected = {"day.csv": {"crc32": f"{info.CRC:08x}",
                                 "bytes": info.file_size,
                                 "compressed_bytes": info.compress_size}}
        verify_zip_metadata(zf, expected)
        with pytest.raises(ValueError, match="metadata differs"):
            verify_zip_metadata(zf, {"day.csv": {**expected["day.csv"], "crc32": "00000000"}})
        with pytest.raises(ValueError, match="names/count differ"):
            verify_zip_metadata(zf, {"other.csv": expected["day.csv"]})


def test_binary_metrics_preserve_integer_confusion_counts_and_rates():
    result = binary_metrics(np.array([90, 10, 5, 95], dtype=np.int64))
    assert result == {
        "tn": 90, "fp": 10, "fn": 5, "tp": 95,
        "normal_support": 100, "attack_support": 100,
        "fpr": 0.1, "fnr": 0.05, "precision": 95 / 105,
        "recall": 0.95, "f1": 2 * (95 / 105) * 0.95 / ((95 / 105) + 0.95),
    }


def test_multiclass_metrics_report_zero_support_class_without_hiding_it():
    matrix = np.zeros((7, 7), dtype=np.int64)
    matrix[0, 0] = 4
    matrix[1, 1] = 2
    matrix[1, 2] = 1
    result = multiclass_metrics(matrix, CLASS_NAMES)
    assert result["classes"]["PortScan"]["support"] == 0
    assert result["classes"]["PortScan"]["recall"] is None
    assert result["classes"]["PortScan"]["precision"] == 0.0
    assert result["accuracy"] == 6 / 7
    assert result["macro_f1_present_classes"] is not None
    assert result["macro_f1_all_classes_zero_fill"] < result["macro_f1_present_classes"]
    assert ATTACK_CLASS_NAMES == CLASS_NAMES[1:]


def test_mean_sd_uses_sample_standard_deviation_and_omits_undefined_values():
    result = mean_sd([1.0, 3.0, None, 2.0])
    assert result == {"mean": 2.0, "sd_sample": 1.0, "seed_count": 3}
    assert canonical_sha256({"x": 1, "y": [2, 3]}) == canonical_sha256({"y": [2, 3], "x": 1})
