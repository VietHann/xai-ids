from __future__ import annotations

import csv
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))
sys.path.insert(0, str(ROOT / "scripts"))

from audit_medbiot_mirai_preflight import digest_rows, parse_cfm_total
from genis_cfm_join import E1_15_CFM_COLUMNS, E1_15_TARGET_FEATURES


def test_digest_rows_maps_fifteen_features_and_counts_invalid_and_duplicates(tmp_path: Path):
    path = tmp_path / "capture.csv"
    columns = [E1_15_CFM_COLUMNS.get(name, name) for name in E1_15_TARGET_FEATURES]
    fieldnames = ["Flow ID", *columns]
    valid = {"Flow ID": "a", **{name: "1.25" for name in columns}}
    invalid = {"Flow ID": "b", **{name: "1.25" for name in columns}}
    invalid[columns[0]] = "NaN"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow(valid)
        writer.writerow(valid)
        writer.writerow(invalid)

    result = digest_rows(path)

    assert result["rows"] == 3
    assert result["eligible_finite_15_feature_rows"] == 2
    assert result["invalid_rows"] == 1
    assert result["unique_15_feature_vectors"] == 1
    assert result["duplicate_rows_within_capture"] == 1
    assert result["invalid_reasons"] == {f"non_finite:{columns[0]}": 1}


def test_digest_rows_rejects_missing_frozen_feature(tmp_path: Path):
    path = tmp_path / "bad.csv"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["Flow ID"])
        writer.writeheader()

    with pytest.raises(ValueError, match="missing required CICFlowMeter fields"):
        digest_rows(path)


def test_parse_cfm_total_uses_final_completion_marker(tmp_path: Path):
    path = tmp_path / "cfm.log"
    path.write_text("sample.pcap is done. total 383 flows\n", encoding="utf-8")
    assert parse_cfm_total(path) == 383


def test_parse_cfm_total_returns_none_without_completion_marker(tmp_path: Path):
    path = tmp_path / "incomplete.log"
    path.write_text("extraction stopped early\n", encoding="utf-8")
    assert parse_cfm_total(path) is None
