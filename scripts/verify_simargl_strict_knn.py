#!/usr/bin/env python3
"""Verify the supplemental exact KNN strict-forward result and its inputs."""

import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PREPARED = ROOT / ".local/runs/simargl2021-public-e1-strict-prepared"
DEFAULT_RESULT = ROOT / "docs/results/e1-simargl2021-strict-forward/knn-exact.json"
DEFAULT_RECEIPT = ROOT / "docs/results/e1-simargl2021-strict-forward/knn-exact-receipt.json"
DEFAULT_CODE = ROOT / "scripts/colab_simargl_strict_knn_sklearn.py"


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify(prepared_dir=DEFAULT_PREPARED, result_path=DEFAULT_RESULT,
           receipt_path=DEFAULT_RECEIPT, code_path=DEFAULT_CODE):
    prepared, result_path, receipt_path, code_path = map(
        Path, (prepared_dir, result_path, receipt_path, code_path))
    result = json.loads(result_path.read_text(encoding="utf-8"))
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    meta = json.loads((prepared / "meta.json").read_text(encoding="utf-8"))
    prep = json.loads((prepared / "strict-preparation.json").read_text(encoding="utf-8"))
    if receipt.get("status") != "verified" or result.get("status") != "complete":
        raise ValueError("Result or receipt is not complete")
    if meta.get("source_schema") != "public-LABEL" or meta.get("split_policy") != "forward-strict-feature-novelty":
        raise ValueError("Prepared data is not the SIMARGL public-LABEL strict-forward split")
    archive_hash = meta.get("source_identity", {}).get("archive_sha256")
    if archive_hash != receipt.get("source_archive_sha256"):
        raise ValueError("Source archive identity mismatch")
    if prep.get("unique_label_pairs") != {
        "train": 923449, "validation_strict": 172861, "test_strict": 173489
    }:
        raise ValueError("Strict split support mismatch")
    expected_inputs = receipt["prepared_data_sha256"]
    result_inputs = result.get("input_sha256", {})
    for name, expected in expected_inputs.items():
        if sha256(prepared / name) != expected:
            raise ValueError(f"Prepared input was modified: {name}")
        if result_inputs.get(name) != expected:
            raise ValueError(f"Result input identity mismatch: {name}")
    if sha256(result_path) != receipt["execution"]["result_sha256"]:
        raise ValueError("Result JSON hash mismatch")
    if sha256(code_path) != receipt["execution"]["code_sha256"]:
        raise ValueError("Scoring code hash mismatch")
    if result.get("model") != "sklearn.neighbors.KNeighborsClassifier(n_neighbors=5, weights=distance, algorithm=auto)":
        raise ValueError("Estimator configuration mismatch")
    if result.get("seed") is not None or result.get("seed_policy", "").find("no duplicated seed rows") < 0:
        raise ValueError("Deterministic KNN must be represented as one run, not repeated seeds")
    if result.get("support") != {"train": 923449, "validation": 172861, "test": 173489}:
        raise ValueError("Result split support mismatch")
    expected_test = {
        "n_normal": 173450, "n_attack": 39, "tn": 172815,
        "fp": 635, "fn": 39, "tp": 0,
    }
    observed = {key: result["test"].get(key) for key in expected_test}
    if observed != expected_test or result["test"].get("fnr") != 1.0:
        raise ValueError("Test metrics/support mismatch")
    if result["threshold"].get("max_fpr") != 0.01 or result["validation"].get("fpr", 1) > 0.01:
        raise ValueError("Validation-only threshold violates the registered FPR budget")
    if receipt.get("test", {}).get("fn") != result["test"]["fn"]:
        raise ValueError("Receipt and result metrics differ")
    return {
        "status": "verified", "result_sha256": sha256(result_path),
        "code_sha256": sha256(code_path), "train_pairs": 923449,
        "validation_pairs": 172861, "test_pairs": 173489,
        "test_attack_support": 39, "test_attack_detected": 0,
        "test_fnr": result["test"]["fnr"], "primary_e1_denominator_changed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared-dir", type=Path, default=DEFAULT_PREPARED)
    parser.add_argument("--result", type=Path, default=DEFAULT_RESULT)
    parser.add_argument("--receipt", type=Path, default=DEFAULT_RECEIPT)
    parser.add_argument("--code", type=Path, default=DEFAULT_CODE)
    args = parser.parse_args()
    print(json.dumps(verify(args.prepared_dir, args.result, args.receipt, args.code), indent=2))


if __name__ == "__main__":
    main()
