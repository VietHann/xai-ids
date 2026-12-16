#!/usr/bin/env python3
"""Validate E5 Stage 1 LIME receipts and write a seed-level figure."""

import argparse
import os
from pathlib import Path
import sys

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))

from report_research import draw_e5_stage1_lime, e5_stage1_lime_tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, required=True,
                        help="Published results directory containing e5-stage1-lime/")
    parser.add_argument("--output-dir", type=Path, required=True,
                        help="Output directory for validated CSV tables and PNG/SVG figure")
    args = parser.parse_args()
    # Output filenames are distinct from the manifest and receipt filenames,
    # so results can be regenerated beside their published source receipts.
    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary, seeds, _ = e5_stage1_lime_tables(args.results_dir, args.output_dir)
    draw_e5_stage1_lime(summary, seeds, args.output_dir)
    print(f"Wrote Stage 1 LIME tables and figures to {args.output_dir}")


if __name__ == "__main__":
    main()
