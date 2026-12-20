import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from audit_cupid_human_preflight import FEATURE_MAP, audit


def write_csv(path, rows, *, missing=None):
    header = ["", "Src IP", "Label", *FEATURE_MAP.values()]
    if missing:
        header.remove(missing)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        for row in rows:
            writer.writerow([row.get(name, "1") for name in header])


def test_cupid_preflight_allows_normal_surfing_from_a_pentester_ip(tmp_path):
    path = tmp_path / "human.csv"
    rows = [
        {"": "0", "Src IP": "10.10.10.1", "Label": "0"},
        {"": "1", "Src IP": "10.10.10.1", "Label": "1"},
    ]
    write_csv(path, rows)

    result = audit(path)

    assert result["status"] == "pass"
    assert result["rows"] == 2
    assert result["label_support"] == {"0": 1, "1": 1, "other": 0}
    assert result["attack_label_source_ip_mismatches"] == 0
    assert result["benign_rows_from_attack_hosts"] == 1
    assert result["model_loaded"] is False


def test_cupid_preflight_stops_when_attack_label_has_unlisted_source(tmp_path):
    path = tmp_path / "human.csv"
    rows = [
        {"": "0", "Src IP": "192.168.1.31", "Label": "1"},
        {"": "1", "Src IP": "10.10.10.1", "Label": "1"},
    ]
    write_csv(path, rows)

    result = audit(path)

    assert result["status"] == "stop"
    assert "attack_label_from_unlisted_source_ip" in result["errors"]
    assert result["model_loaded"] is False


def test_cupid_preflight_stops_on_missing_frozen_feature(tmp_path):
    path = tmp_path / "human.csv"
    rows = [{"": "0", "Src IP": "192.168.1.31", "Label": "0"}]
    write_csv(path, rows, missing="Bwd Init Win Bytes")

    result = audit(path)

    assert result["status"] == "stop"
    assert "Bwd Init Win Bytes" in result["missing_columns"]
    assert result["model_loaded"] is False
