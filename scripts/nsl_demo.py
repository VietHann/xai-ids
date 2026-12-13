"""Exercise both NSL-KDD alert paths using rows from the original benchmark test file."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

CODE = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(CODE))

from nsl_core import paths, verify_bundle  # noqa: E402
from nsl_csv_transform import RAW_COLUMNS  # noqa: E402
from threshold_audit import file_sha256  # noqa: E402


def demo_rows(bundle, test_file):
    seed = verify_bundle(bundle)
    metadata = json.loads((bundle / "bundle.json").read_text(encoding="utf-8"))
    if file_sha256(test_file) != metadata["source_sha256"]["test"]:
        raise ValueError("Test file does not match the bundle's source hash")

    stage1 = paths(bundle, seed)["stage1"]
    scores = np.load(stage1 / "p_attack_test.npy", allow_pickle=False)
    threshold = json.loads((stage1 / "threshold.json").read_text(encoding="utf-8"))["threshold"]
    with test_file.open(encoding="utf-8", newline="") as source:
        rows = list(csv.reader(source))
    if scores.shape != (len(rows),) or any(len(row) != len(RAW_COLUMNS) + 2 for row in rows):
        raise ValueError("Benchmark rows do not match the NSL-KDD schema and cached scores")

    alerted = np.flatnonzero(scores >= threshold)[:2].tolist()
    clear = np.flatnonzero(scores < threshold)[:2].tolist()
    if len(alerted) != 2 or len(clear) != 2:
        raise ValueError("Expected at least two benchmark rows for each alert path")
    return {"mixed": [rows[i][:-2] for i in sorted(alerted + clear)],
            "clear": [rows[i][:-2] for i in clear]}


def run_demo(bundle, test_file, out, threads):
    out = out.resolve()
    if out.is_relative_to(bundle):
        raise ValueError("Demo reports must be outside the bundle")
    samples = demo_rows(bundle, test_file)
    out.mkdir(parents=True, exist_ok=False)
    counts = {}
    for name, rows in samples.items():
        csv_path, json_path, html_path = (out / f"{name}.{ext}" for ext in ("csv", "json", "html"))
        with csv_path.open("x", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(RAW_COLUMNS)
            writer.writerows(rows)
        subprocess.run([
            sys.executable, str(CODE / "nsl_core.py"), "detect-and-explain", "--bundle", str(bundle),
            "--input-csv", str(csv_path), "--out-json", str(json_path), "--out-html", str(html_path),
            "--max-explained", "2", "--threads", str(threads),
        ], check=True)
        report = json.loads(json_path.read_text(encoding="utf-8"))
        expected_alerts = 2 if name == "mixed" else 0
        actual = report["counts"]
        if (actual["rows"], actual["alerts"], actual["explained"]) != (len(rows), expected_alerts, expected_alerts):
            raise ValueError(f"Unexpected {name} demo counts: {actual}")
        if not html_path.stat().st_size or (name == "clear" and report["timings_ms"]["stage2_ms"] != 0):
            raise ValueError(f"Unexpected {name} HTML or Stage 2 timing")
        counts[name] = actual
    with (out / "demo-counts.json").open("x", encoding="utf-8") as output:
        json.dump(counts, output, indent=2)
        output.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--test-file", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New directory for the demo")
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("--threads must be positive")
    try:
        run_demo(args.bundle.resolve(), args.test_file, args.out, args.threads)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
