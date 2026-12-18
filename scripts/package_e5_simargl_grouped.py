#!/usr/bin/env python3
"""Verify and publish compact E5 SIMARGL grouped-vector receipts."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
from pathlib import Path


SEEDS = (42, 43, 44, 45, 46)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def canonical_digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Complete e5_simargl_public.py output")
    parser.add_argument("--e1-results", type=Path, required=True, help="Grouped-vector E1 result directory")
    parser.add_argument("--out", type=Path, required=True, help="New compact publication directory")
    args = parser.parse_args()
    source, e1, out = args.source.resolve(), args.e1_results.resolve(), args.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error("Output directory must be new or empty")

    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((source / "summary.json").read_text(encoding="utf-8"))
    manifest_hash = canonical_digest(manifest)
    e1_manifest_path = e1 / "manifest.json"
    e1_manifest = json.loads(e1_manifest_path.read_text(encoding="utf-8"))
    repo = Path(__file__).resolve().parents[1]
    verified_code = {}
    for name, expected_hash in manifest.get("code_sha256", {}).items():
        current = repo / "Framework" / name
        matched = current.is_file() and digest(current) == expected_hash
        if not matched:
            snapshots = (repo / "docs" / "source-snapshots").glob(f"{Path(name).stem}-*.py")
            matched = any(path.is_file() and digest(path) == expected_hash for path in snapshots)
        if not matched:
            parser.error(f"E5 source file has no matching current file or source snapshot: {name}")
        verified_code[name] = expected_hash
    if (manifest.get("dataset") != "RoEduNet-SIMARGL2021"
            or manifest.get("source_schema") != "public-LABEL"
            or manifest.get("seeds") != list(SEEDS)
            or manifest.get("input_sha256") != e1_manifest.get("input_sha256", {}).get("simargl2021")
            or summary.get("dataset") != "RoEduNet-SIMARGL2021"
            or summary.get("source_schema") != "public-LABEL"
            or summary.get("seeds") != list(SEEDS)
            or summary.get("seed_count") != len(SEEDS)
            or summary.get("manifest_sha256") != manifest_hash):
        parser.error("E5 aggregate does not bind the five grouped-vector E1 seed receipts")

    rows = []
    seed_files = {}
    for seed in SEEDS:
        seed_dir = source / f"seed{seed}"
        summary_path = seed_dir / "summary.json"
        alerts_path = seed_dir / "alerts.jsonl.gz"
        row = json.loads(summary_path.read_text(encoding="utf-8"))
        e1_receipt_path = e1 / "simargl2021" / "lgbm" / f"seed{seed}.json"
        e1_receipt = json.loads(e1_receipt_path.read_text(encoding="utf-8"))
        metrics_match = all(
            field in row.get("test_metrics", {})
            and field in e1_receipt.get("test", {})
            and math.isclose(row["test_metrics"][field], e1_receipt["test"][field],
                             rel_tol=1e-9, abs_tol=1e-12)
            for field in ("fpr", "fnr", "f1", "roc_auc", "average_precision")
        )
        if (row.get("seed") != seed or row.get("dataset") != "RoEduNet-SIMARGL2021"
                or row.get("source_schema") != "public-LABEL"
                or row.get("manifest_sha256") != manifest_hash
                or manifest.get("e1_receipt_sha256", {}).get(str(seed)) != digest(e1_receipt_path)
                or row.get("input_rows") != summary.get("input_rows")
                or row.get("alerts") != row.get("explained_alerts")
                or row.get("unexplained_alerts") != 0
                or row.get("selection_split") != "validation"
                or not metrics_match
                or not math.isclose(row.get("threshold", {}).get("threshold", -1),
                                    e1_receipt.get("threshold", {}).get("threshold", -2),
                                    rel_tol=1e-9, abs_tol=1e-12)
                or row.get("alerts_file") != alerts_path.name
                or row.get("alerts_sha256") != digest(alerts_path)
                or row.get("threshold", {}).get("max_fpr") != manifest.get("max_fpr")
                or row.get("threshold", {}).get("rule") != "min_threshold_within_max_fpr"
                or row.get("stage1_lime", {}).get("target") != "P(Attack)"
                or row.get("stage1_lime", {}).get("background_rows") != manifest.get("background_rows")
                or row.get("stage1_lime", {}).get("lime_samples_per_alert") != manifest.get("lime_samples")):
            parser.error(f"Incomplete or mismatched E5 seed receipt: {seed}")
        rows.append(row)
        seed_files[str(seed)] = {
            "summary_sha256": digest(summary_path),
            "alerts_sha256": digest(alerts_path),
            "alerts": row["alerts"],
        }
    expected_alerts = sum(summary["explained_alerts"][name]["mean"]
                          for name in summary["explained_alerts"]) * len(SEEDS)
    if (not math.isclose(sum(row["alerts"] for row in rows), expected_alerts, rel_tol=0, abs_tol=1e-8)
            or max(row["tree_shap_additivity_error_max"] for row in rows) != summary.get("max_additivity_error")):
        parser.error("E5 seed alert totals or TreeSHAP additivity do not reconcile with aggregate")

    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / "manifest.json", out / "manifest.json")
    shutil.copyfile(source / "summary.json", out / "summary.json")
    (out / "seed-receipts.json").write_text(json.dumps({
        "dataset": summary["dataset"], "manifest_sha256": manifest_hash, "seeds": rows,
    }, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    artifact = {
        "status": "verified",
        "protocol": "e5-simargl2021-grouped-vector-v1",
        "dataset": summary["dataset"],
        "source_schema": "public-LABEL",
        "seed_count": len(rows),
        "manifest_sha256": manifest_hash,
        "e1_manifest_sha256": digest(e1_manifest_path),
        "prepared_input_sha256": manifest["input_sha256"],
        "source_code_sha256": verified_code,
        "source_runs": seed_files,
        "published_sha256": {
            name: digest(out / name) for name in ("manifest.json", "summary.json", "seed-receipts.json")
        },
    }
    (out / "artifact-receipt.json").write_text(
        json.dumps(artifact, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": "verified", "seeds": len(rows), "alerts": sum(row["alerts"] for row in rows),
                      "manifest_sha256": manifest_hash, "published": str(out)}, indent=2))


if __name__ == "__main__":
    main()
