"""Verify the published SIMARGL2021 scenario-holdout receipts and aggregates."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics

PROTOCOL = "simargl2021-public-capture-scenario-supplement-v1"
METRICS = ("fpr", "fnr", "recall", "precision", "f1", "roc_auc", "average_precision")


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def close(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-13, abs_tol=1e-15)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=Path("docs/results/e1-simargl2021-scenario-holdout"))
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--audit", type=Path, default=Path("docs/results/simargl-public-archive.json"))
    a = p.parse_args()
    root = a.results.resolve()
    manifest = json.loads((root / "manifest.json").read_text())
    result = json.loads((root / "result.json").read_text())
    expected = json.loads(a.audit.read_text())
    if manifest.get("protocol") != PROTOCOL or result.get("protocol") != PROTOCOL:
        p.error("Unexpected protocol identity")
    if manifest.get("archive_sha256") != digest(a.archive):
        p.error("Public SIMARGL2021 archive SHA-256 mismatch")
    if manifest.get("audit_sha256") != digest(a.audit) or expected["provenance"]["archive_sha256"] != digest(a.archive):
        p.error("Archive audit does not bind the supplied dataset")
    repo = Path(__file__).resolve().parents[1]
    code_paths = {"public_scenario_holdout.py": repo / "RoEduNet-SIMARGL2021/public_scenario_holdout.py",
                  "public_forward_stage1.py": repo / "RoEduNet-SIMARGL2021/public_forward_stage1.py",
                  "public_archive_audit.py": repo / "RoEduNet-SIMARGL2021/public_archive_audit.py",
                  "All_models.py": repo / "Framework/All_models.py",
                  "threshold_audit.py": repo / "Framework/threshold_audit.py"}
    if manifest.get("code_sha256") != {name: digest(path) for name, path in code_paths.items()}:
        p.error("Model/preparation code does not match the run manifest")
    if manifest.get("manifest_sha256") is not None:
        p.error("Manifest must not recursively contain its own digest")
    if result.get("manifest_sha256") != digest(root / "manifest.json"):
        p.error("Result does not bind the input/run manifest")
    support = manifest["support"]
    if manifest.get("feature_hash_overlap") != {"train_validation": 0, "train_test": 0, "validation_test": 0}:
        p.error("Feature vector overlap remains between partitions")
    if (support["validation"]["classes"]["Denial of Service"]["unique_vectors"] != 0
            or support["test"]["classes"]["Denial of Service"]["unique_vectors"] != 19785
            or support["test"]["classes"]["Normal"]["unique_vectors"] != 100538):
        p.error("Unexpected support in the locked validation/test split")
    seeds = manifest.get("seeds", [])
    runs = result.get("runs", [])
    if seeds != [42, 43, 44, 45, 46] or [r.get("seed") for r in runs] != seeds:
        p.error("Expected the five locked seeds 42–46")
    for run in runs:
        seed_path = root / f"seed{run['seed']}.json"
        disk = json.loads(seed_path.read_text())
        if disk != run:
            p.error(f"Aggregate and per-seed receipt differ for seed {run['seed']}")
        if run["threshold"].get("max_fpr") != 0.01 or run["test"]["fn"] != 0:
            p.error(f"Unexpected threshold or test miss count for seed {run['seed']}")
    for metric in METRICS:
        values = [run["test"][metric] for run in runs]
        expected_mean = statistics.mean(values)
        expected_sd = statistics.stdev(values)
        aggregate = result["summary"][metric]
        if not close(aggregate["mean"], expected_mean) or not close(aggregate["sd"], expected_sd):
            p.error(f"Incorrect summary statistic for {metric}")
    receipt = {"protocol": PROTOCOL, "archive_sha256": digest(a.archive),
               "audit_sha256": digest(a.audit), "manifest_sha256": digest(root / "manifest.json"),
               "result_sha256": digest(root / "result.json"),
               "seed_receipts_sha256": {f"seed{s}.json": digest(root / f"seed{s}.json") for s in seeds},
               "run_count": len(runs), "verified": True}
    receipt_path = root / "verification-receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
