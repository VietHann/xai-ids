#!/usr/bin/env python3
"""Verify and publish compact E6 grouped-vector SIMARGL receipts."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path


SEEDS = (42, 43, 44, 45, 46)
INPUTS = ("meta.json", "X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl", "X_test.pkl", "Y_test.pkl")


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def json_file(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Extracted Colab E6 receipt folder")
    parser.add_argument("--e1-results", type=Path, required=True)
    parser.add_argument("--prepared-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New compact publication directory")
    args = parser.parse_args()
    source, e1, prepared, out = (path.resolve() for path in
                                 (args.source, args.e1_results, args.prepared_dir, args.out))
    if out.exists() and any(out.iterdir()):
        parser.error("Output directory must be new or empty")
    result_path = source / "e6-stage1-grouped-v2-20261218.json"
    refit_path = source / "refit-manifest.json"
    result, refit = json_file(result_path), json_file(refit_path)
    e1_manifest_path = e1 / "manifest.json"
    e1_manifest = json_file(e1_manifest_path)
    input_hashes = {name: digest(prepared / name) for name in INPUTS}
    if (result.get("dataset") != "simargl2021-public-LABEL"
            or result.get("schema_version") != 2
            or result.get("model_seeds") != list(SEEDS)
            or result.get("anchors") != 90
            or result.get("reference_gate_seed") != 42
            or result.get("e1_manifest_sha256") != digest(e1_manifest_path)
            or result.get("prepared_input_sha256") != input_hashes
            or input_hashes != e1_manifest.get("input_sha256", {}).get("simargl2021")
            or result.get("stage1_rebuild_manifest_sha256") != digest(refit_path)
            or refit.get("input_sha256") != input_hashes
            or refit.get("e1_manifest_sha256") != digest(e1_manifest_path)
            or refit.get("model_seeds") != list(SEEDS)
            or result.get("e1_receipt_sha256") != refit.get("e1_receipt_sha256")):
        parser.error("E6 report/refit manifest does not bind the approved grouped-vector E1 data")

    repo = Path(__file__).resolve().parents[1]
    verified_sources = {}
    for name, expected_hash in result.get("source_files_sha256", {}).items():
        current = repo / "Framework" / name
        matched = current.is_file() and digest(current) == expected_hash
        if not matched:
            candidates = (repo / "docs" / "source-snapshots").glob(f"{Path(name).stem}-*.py")
            matched = any(path.is_file() and digest(path) == expected_hash for path in candidates)
        if not matched:
            parser.error(f"E6 source file has no matching current file or snapshot: {name}")
        verified_sources[name] = expected_hash

    seed_receipts = {}
    for seed in SEEDS:
        receipt_path = source / f"seed{seed}-refit-receipt.json"
        receipt = json_file(receipt_path)
        seed_meta = result["model_artifacts"][str(seed)]
        e1_receipt_path = e1 / "simargl2021" / "lgbm" / f"seed{seed}.json"
        if (receipt.get("seed") != seed
                or receipt.get("dataset") != "RoEduNet-SIMARGL2021"
                or receipt.get("input_sha256") != input_hashes
                or receipt.get("e1_manifest_sha256") != digest(e1_manifest_path)
                or receipt.get("e1_receipt_sha256") != digest(e1_receipt_path)
                or seed_meta.get("e1_receipt_sha256") != digest(e1_receipt_path)
                or seed_meta.get("refit_receipt_sha256") != digest(receipt_path)):
            parser.error(f"E6 refit receipt does not bind E1/data for seed {seed}")
        seed_receipts[str(seed)] = {"sha256": digest(receipt_path), "receipt": receipt}

    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(result_path, out / "result.json")
    shutil.copyfile(refit_path, out / "refit-manifest.json")
    for seed in SEEDS:
        shutil.copyfile(source / f"seed{seed}-refit-receipt.json", out / f"seed{seed}-refit-receipt.json")
    receipt = {
        "status": "verified",
        "protocol": "e6-simargl2021-grouped-vector-stage1-v1",
        "dataset": result["dataset"],
        "anchors": result["anchors"],
        "model_seeds": list(SEEDS),
        "e1_manifest_sha256": digest(e1_manifest_path),
        "e1_receipt_sha256": result["e1_receipt_sha256"],
        "prepared_input_sha256": input_hashes,
        "source_code_sha256": verified_sources,
        "stage1_rebuild_manifest_sha256": digest(refit_path),
        "seed_refit_receipts": {seed: row["sha256"] for seed, row in seed_receipts.items()},
        "published_sha256": {
            name: digest(out / name) for name in (
                "result.json", "refit-manifest.json", *(f"seed{seed}-refit-receipt.json" for seed in SEEDS))
        },
    }
    (out / "artifact-receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": "verified", "seeds": len(SEEDS), "anchors": result["anchors"],
                      "out": str(out), "result_sha256": digest(out / "result.json")}, indent=2))


if __name__ == "__main__":
    main()
