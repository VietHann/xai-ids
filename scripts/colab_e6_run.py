"""Execute the locked full E6 Stage 2 study inside a Colab kernel."""
import os
import runpy
import sys
from pathlib import Path


DATASET = os.environ.get("XAI_E6_DATASET")
if DATASET not in {"nsl-kdd", "cicids-2017"}:
    raise SystemExit("Set XAI_E6_DATASET to nsl-kdd or cicids-2017")

PREFIX = "nsl" if DATASET == "nsl-kdd" else "cic"
BUNDLE = f"/content/xaiids/{PREFIX}-seed42"
SCRIPT = "/content/xaiids/Framework/e6_real_neighbors.py"
sys.path.insert(0, "/content/xaiids/Framework")
sys.argv = [
    SCRIPT,
    "--dataset", DATASET,
    "--prepared-dir", f"{BUNDLE}/prepared",
    "--stage1-dir", f"{BUNDLE}/experiment/{DATASET}/stage1/seed42",
    "--e2-root", f"{BUNDLE}/experiment",
    "--core-bundles-root", "/content/xaiids",
    "--per-class", "30",
    "--neighbors", "24",
    "--donors", "8",
    "--pool-cap", "8192",
    "--background", "512",
    "--lime-samples", "500",
    "--top-k", "5",
    "--model-seeds", "42", "43", "44", "45", "46",
    "--lime-seeds", "42", "43", "44",
    "--device", "cuda",
    "--out", f"/content/xaiids/e6-{PREFIX}-full-colab.json",
]
_result = runpy.run_path(SCRIPT, run_name="__main__")
print(f"E6 complete: {DATASET}; receipt=/content/xaiids/e6-{PREFIX}-full-colab.json")
