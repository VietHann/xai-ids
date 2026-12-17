from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import plot_genis_transfer as report  # noqa: E402


def test_genis_transfer_summary_covers_all_capture_labels(tmp_path):
    root = Path(__file__).resolve().parents[1]
    rows = report.summarize(root / "docs/results")

    assert len(rows) == 7
    udp = next(row for row in rows if row["scenario"] == "DoS UDP")
    assert udp["attack_support"] == 65536
    assert udp["fnr_mean"] == 1.0

    csv_path = tmp_path / "summary.csv"
    svg_path = tmp_path / "summary.svg"
    report.write_csv(rows, csv_path)
    report.write_svg(rows, svg_path)
    assert "attack_support" in csv_path.read_text(encoding="utf-8")
    svg = ET.parse(svg_path).getroot()
    assert svg.attrib["viewBox"] == "0 0 1320 600"


def test_multicapture_receipts_record_the_actual_attack_capture_ids():
    root = Path(__file__).resolve().parents[1]
    expected = {
        "genis-cicids-transfer-bruteforce-smb-20261217.json": "attack-bruteforce-smb",
        "genis-cicids-transfer-bruteforce-ssh-20261217.json": "attack-bruteforce-ssh",
        "genis-cicids-transfer-bruteforce-ssh-ftp-20261217.json": "attack-bruteforce-ssh-ftp",
        "genis-cicids-transfer-dos-slowloris-20261217.json": "attack-dos-slowloris",
        "genis-cicids-transfer-dos-udp-20261217.json": "attack-dos-udp",
    }
    for filename, capture_id in expected.items():
        receipt = json.loads((root / "docs/results" / filename).read_text(encoding="utf-8"))
        assert receipt["attack_capture_id"] == capture_id
        assert receipt["capture_ids"] == sorted(["benign-background-activity", capture_id])
