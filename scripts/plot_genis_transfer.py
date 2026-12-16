#!/usr/bin/env python3
"""Export a receipt-checked per-scenario GeNIS transfer table and SVG chart."""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import statistics
import xml.etree.ElementTree as ET


RESULTS = (
    ("Dos-Hulk", "genis-cicids-transfer-20261217.json"),
    ("Brute Force SMB", "genis-cicids-transfer-bruteforce-smb-20261217.json"),
    ("Brute Force SSH (capture A)", "genis-cicids-transfer-bruteforce-ssh-20261217.json"),
    ("Brute Force FTP", "genis-cicids-transfer-bruteforce-ssh-ftp-20261217.json"),
    ("Brute Force SSH (capture B)", "genis-cicids-transfer-bruteforce-ssh-ftp-20261217.json"),
    ("DoS Slowloris", "genis-cicids-transfer-dos-slowloris-20261217.json"),
    ("DoS UDP", "genis-cicids-transfer-dos-udp-20261217.json"),
)


def summarize(result_dir: Path) -> list[dict]:
    rows = []
    for scenario, filename in RESULTS:
        report = json.loads((Path(result_dir) / filename).read_text(encoding="utf-8"))
        if (report.get("status") != "completed_supplementary_external_stage1_transfer"
                or report.get("dataset") != "GeNIS: GECAD Network Intrusion Scenarios, Zenodo v1.0.0"
                or len(report.get("runs", [])) != 5):
            raise ValueError(f"Unexpected transfer report identity or seed support: {filename}")
        detail = scenario
        if scenario.endswith("(capture A)"):
            detail = "bruteforce-ssh"
        elif scenario.endswith("(capture B)"):
            detail = "bruteforce-ssh"
        elif scenario == "Brute Force FTP":
            detail = "bruteforce-ftp"
        elif scenario in {"Dos-Hulk", "Brute Force SMB", "DoS Slowloris", "DoS UDP"}:
            detail = {"Dos-Hulk": "dos-hulk", "Brute Force SMB": "bruteforce-smb",
                      "DoS Slowloris": "dos-slowloris", "DoS UDP": "dos-udp"}[scenario]
        else:
            raise ValueError(f"Unexpected chart scenario: {scenario}")
        per_seed = [run["test"]["per_detail_label"][detail] for run in report["runs"]]
        supports = {int(item["support"]) for item in per_seed}
        if len(supports) != 1 or any(item.get("label") != "Malicious" for item in per_seed):
            raise ValueError(f"Per-seed attack support or label mismatch: {filename} / {detail}")
        fnrs = [float(item["fnr"]) for item in per_seed]
        fprs = [float(run["test"]["fpr"]) for run in report["runs"]]
        aucs = [float(run["test"]["roc_auc"]) for run in report["runs"]]
        if not all(math.isfinite(x) for x in (*fnrs, *fprs, *aucs)):
            raise ValueError(f"Non-finite metric in {filename}")
        rows.append({
            "scenario": scenario,
            "detail_label": detail,
            "attack_support": supports.pop(),
            "fnr_mean": statistics.fmean(fnrs),
            "fnr_sd_sample": statistics.stdev(fnrs),
            "fpr_mean": statistics.fmean(fprs),
            "fpr_sd_sample": statistics.stdev(fprs),
            "roc_auc_mean": statistics.fmean(aucs),
            "seed_fnr": fnrs,
            "result_json": filename,
            "join_receipt_sha256": report["target"]["join_receipt_sha256"],
            "mapped_csv_sha256": report["target"]["mapped_csv_sha256"],
        })
    return rows


def write_csv(rows: list[dict], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = ("scenario", "detail_label", "attack_support", "fnr_mean",
              "fnr_sd_sample", "fpr_mean", "fpr_sd_sample", "roc_auc_mean",
              "seed_fnr", "result_json", "join_receipt_sha256", "mapped_csv_sha256")
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "seed_fnr": json.dumps(row["seed_fnr"], separators=(",", ":"))})


def _text(parent: ET.Element, x: float, y: float, value: str, *, size: int = 14,
          anchor: str = "start", weight: str = "normal", fill: str = "#17212b") -> None:
    item = ET.SubElement(parent, "text", {
        "x": f"{x:.1f}", "y": f"{y:.1f}", "font-size": str(size),
        "text-anchor": anchor, "font-weight": weight, "fill": fill,
        "font-family": "Arial, Helvetica, sans-serif",
    })
    item.text = value


def write_svg(rows: list[dict], output: Path) -> None:
    width, height = 1320, 600
    left, right, top, bottom = 330, 1140, 115, 490
    chart = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg",
                                "width": str(width), "height": str(height),
                                "viewBox": f"0 0 {width} {height}",
                                "role": "img", "aria-labelledby": "title desc"})
    title = ET.SubElement(chart, "title", {"id": "title"})
    title.text = "Frozen CICIDS Stage 1 false negative rate across GeNIS attack captures"
    desc = ET.SubElement(chart, "desc", {"id": "desc"})
    desc.text = "Mean and sample standard deviation of five seed-level attack false negative rates. Each scenario uses the same benign background capture."
    _text(chart, 40, 42, "CICIDS Stage 1 transfer to GeNIS PCAP scenarios", size=23, weight="bold")
    _text(chart, 40, 70, "FNR mean ± sample SD across seeds 42–46; source-validation thresholds frozen at max FPR 1%", size=13, fill="#52616d")
    axis_y = bottom
    for tick in (0, 20, 40, 60, 80, 100):
        x = left + (right-left) * tick / 100
        ET.SubElement(chart, "line", {"x1": f"{x:.1f}", "y1": str(top-14), "x2": f"{x:.1f}", "y2": str(axis_y), "stroke": "#d7dee5", "stroke-width": "1"})
        _text(chart, x, axis_y+25, str(tick), size=12, anchor="middle", fill="#52616d")
    _text(chart, (left+right)/2, axis_y+52, "False negative rate (%)", size=13, anchor="middle")
    step = (bottom-top) / len(rows)
    bar_h = 23
    for index, row in enumerate(rows):
        y = top + step*(index+0.5)
        label = f"{row['scenario']} (n={row['attack_support']:,})"
        _text(chart, left-18, y+5, label, size=13, anchor="end")
        mean = row["fnr_mean"]*100
        sd = row["fnr_sd_sample"]*100
        x0, x1 = left, left+(right-left)*mean/100
        color = "#bd4b4b" if mean >= 90 else "#d18a36" if mean >= 50 else "#35806f"
        ET.SubElement(chart, "rect", {"x": f"{x0:.1f}", "y": f"{y-bar_h/2:.1f}", "width": f"{max(0,x1-x0):.1f}", "height": str(bar_h), "rx": "3", "fill": color})
        err = (right-left)*sd/100
        lo, hi = max(left,x1-err), min(right,x1+err)
        ET.SubElement(chart, "line", {"x1": f"{lo:.1f}", "y1": f"{y:.1f}", "x2": f"{hi:.1f}", "y2": f"{y:.1f}", "stroke": "#17212b", "stroke-width": "2"})
        for xx in (lo,hi):
            ET.SubElement(chart, "line", {"x1": f"{xx:.1f}", "y1": f"{y-6:.1f}", "x2": f"{xx:.1f}", "y2": f"{y+6:.1f}", "stroke": "#17212b", "stroke-width": "2"})
        _text(chart, min(right+40,x1+10), y+5, f"{mean:.1f}% ± {sd:.1f}", size=12, fill="#34434f")
    ET.SubElement(chart, "line", {"x1": str(left), "y1": str(top-14), "x2": str(left), "y2": str(axis_y), "stroke": "#8796a3", "stroke-width": "1.4"})
    _text(chart, 40, 560, "FPR is reported per scenario against the same 6,753-flow benign-background capture; do not treat bars as independent benign tests.", size=12, fill="#52616d")
    _text(chart, 40, 580, "Exploratory, selected after preflight; CICFlowMeter 4.0 feature shift; not E1, E6 faithfulness, or production validation.", size=12, fill="#52616d")
    output.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(chart, space="  ")
    output.write_bytes(ET.tostring(chart, encoding="utf-8", xml_declaration=True))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result-dir", type=Path, default=Path("docs/results"))
    parser.add_argument("--out-csv", type=Path, default=Path("docs/results/genis-transfer-summary-20261217.csv"))
    parser.add_argument("--out-svg", type=Path, default=Path("docs/results/genis-transfer-fnr-20261217.svg"))
    args = parser.parse_args()
    rows = summarize(args.result_dir)
    write_csv(rows, args.out_csv)
    write_svg(rows, args.out_svg)
    print(json.dumps({"rows": len(rows), "csv": str(args.out_csv), "svg": str(args.out_svg)}, sort_keys=True))


if __name__ == "__main__":
    main()
