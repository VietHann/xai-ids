import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("e7_fine_cicids", ROOT / "Framework" / "e7_fine_cicids.py")
e7 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e7)


def test_fifteen_unique_classes_with_benign_normal():
    assert len(e7.CLASS_NAMES) == 15
    assert len(set(e7.CLASS_NAMES)) == 15
    assert e7.NORMAL_CLASS == "BENIGN" and e7.NORMAL_CLASS in e7.CLASS_NAMES


@pytest.mark.parametrize("raw,expected", [
    ("BENIGN", "BENIGN"),
    ("DoS Hulk", "DoS Hulk"),
    ("DDoS", "DDoS"),
    ("PortScan", "PortScan"),
    ("FTP-Patator", "FTP-Patator"),
    ("Bot", "Bot"),
    ("Infiltration", "Infiltration"),
    ("Heartbleed", "Heartbleed"),
    ("Web Attack \x96 Brute Force", "Web Attack Brute Force"),
    ("Web Attack \x96 XSS", "Web Attack XSS"),
    ("Web Attack - Sql Injection", "Web Attack Sql Injection"),
    ("  Web Attack \x96 XSS  ", "Web Attack XSS"),
])
def test_known_labels_map_to_fine_classes(raw, expected):
    assert e7.map_fine_label(raw) == expected


@pytest.mark.parametrize("raw", ["", "Unknown", "Web Attack \x96 Other", "DoS"])
def test_unknown_labels_are_rejected(raw):
    assert e7.map_fine_label(raw) is None
