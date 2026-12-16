from pathlib import Path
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
