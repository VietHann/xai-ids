"""Verify the SIMARGL2021 strict temporal E1 receipt and aggregate outputs."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


MODELS = ("lgbm", "rf", "ada", "mlp", "dnn", "svm")
SEEDS = (42, 43, 44, 45, 46)
EXPECTED_DATA = "RoEduNet-SIMARGL2021"


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(results_dir, prepared_dir):
    results, prepared = Path(results_dir), Path(prepared_dir)
    manifest = json.loads((results / "manifest.json").read_text(encoding="utf-8"))
    receipt = json.loads((results / "run-receipt.json").read_text(encoding="utf-8"))
    runtime = json.loads((results / "runtime.json").read_text(encoding="utf-8"))
    preparation = json.loads((prepared / "strict-preparation.json").read_text(encoding="utf-8"))
    if manifest["models"] != list(MODELS) or manifest["seeds"] != list(SEEDS):
        raise ValueError("Run manifest must contain six models and seeds 42–46")
    if receipt["status"] != "complete" or receipt["model_runs"] != 30:
        raise ValueError("Run receipt is not complete")
    if receipt["models"] != list(MODELS) or receipt["seeds"] != list(SEEDS):
        raise ValueError("Run receipt model/seed inventory mismatch")
    if runtime["gpu"] != "Tesla T4":
        raise ValueError("Expected the recorded Tesla T4 runtime")
    if sha256(results / "manifest.json") != receipt["manifest_sha256"]:
        raise ValueError("Manifest hash does not match run receipt")
    if sha256(results / "summary.csv") != receipt["summary_sha256"]:
        raise ValueError("Summary hash does not match run receipt")
    if sha256(results / "classes.csv") != receipt["classes_sha256"]:
        raise ValueError("Class summary hash does not match run receipt")
    if sha256(results / "runtime.json") != receipt["runtime_sha256"]:
        raise ValueError("Runtime hash does not match run receipt")
    if sha256(prepared / "strict-preparation.json") != receipt["preparation_receipt_sha256"]:
        raise ValueError("Prepared split receipt hash does not match run receipt")
    prepared_meta = json.loads((prepared / "meta.json").read_text(encoding="utf-8"))
    if prepared_meta["dataset"] != EXPECTED_DATA or prepared_meta["split_policy"] != "forward-strict-feature-novelty":
        raise ValueError("Prepared split identity/policy mismatch")
    if (prepared_meta.get("source_schema") != "public-LABEL"
            or prepared_meta["source_identity"].get("archive_sha256")
            != "489dae3e6cae1851aa44fd56621d2e65e5742d22c9d32abbd52c7dc1e81d5d40"):
        raise ValueError("Prepared split is not the audited SIMARGL2021 public-LABEL archive")
    if preparation["unique_label_pairs"] != {
            "train": 923449, "validation_strict": 172861, "test_strict": 173489}:
        raise ValueError("Preparation receipt pair counts do not match the strict split")
    recorded_inputs = manifest["input_sha256"]["simargl2021"]
    if any(sha256(prepared / name) != digest for name, digest in recorded_inputs.items()):
        raise ValueError("Prepared input files differ from the run manifest")

    expected_support = {"train": 923449, "validation": 172861, "test": 173489}
    shared_data_hashes = set()
    observed_files = {}
    for model in MODELS:
        for seed in SEEDS:
            stem = results / "simargl2021" / model / f"seed{seed}"
            report_path, log_path = stem.with_suffix(".json"), stem.with_suffix(".log")
            report = json.loads(report_path.read_text(encoding="utf-8"))
            if (report["dataset"] != EXPECTED_DATA or report["model"] != model or report["seed"] != seed
                    or report["selection_split"] != "validation" or report["max_epochs"] != 30
                    or report["patience"] != 5 or report["threshold"]["max_fpr"] != 0.01
                    or report["validation"]["fpr"] > 0.01):
                raise ValueError(f"Run identity/threshold mismatch: {model}/{seed}")
            if any(report["splits"][split]["original_rows"] != count
                   or report["splits"][split]["evaluated_rows"] != count
                   for split, count in expected_support.items()):
                raise ValueError(f"Split support mismatch: {model}/{seed}")
            if (report["validation"]["n_attack"] != 75 or report["test"]["n_attack"] != 39
                    or report["test"]["n_normal"] != 173450
                    or report["test"]["attack_classes"]["Denial of Service"]["support"] != 0
                    or report["test"]["attack_classes"]["Port Scanning"]["support"] != 39):
                raise ValueError(f"Strict holdout class support mismatch: {model}/{seed}")
            shared_data_hashes.add(json.dumps(report["data_sha256"], sort_keys=True))
            for label, path in ((f"{model}/seed{seed}.json", report_path),
                                (f"{model}/seed{seed}.log", log_path)):
                actual = sha256(path)
                if receipt["run_files_sha256"].get(label) != actual:
                    raise ValueError(f"Run artifact hash mismatch: {label}")
                observed_files[label] = actual
    if len(shared_data_hashes) != 1 or set(receipt["run_files_sha256"]) != set(observed_files):
        raise ValueError("Run inputs differ or receipt inventory is incomplete")

    with (results / "summary.csv").open(newline="", encoding="utf-8") as stream:
        summary = list(csv.DictReader(stream))
    with (results / "classes.csv").open(newline="", encoding="utf-8") as stream:
        classes = list(csv.DictReader(stream))
    if len(summary) != 6 or {row["model"] for row in summary} != set(MODELS):
        raise ValueError("Summary must contain one aggregate row per model")
    if len(classes) != 24:
        raise ValueError("Expected four attack/split class rows for every model")
    return {"status": "verified", "complete_runs": len(observed_files) // 2,
            "models": list(MODELS), "seeds": list(SEEDS),
            "input_fingerprint_sets": len(shared_data_hashes),
            "summary_rows": len(summary), "class_rows": len(classes),
            "test_attack_support": 39, "test_attack_families": ["Port Scanning"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, required=True)
    parser.add_argument("--prepared-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.results_dir, args.prepared_dir), indent=2))


if __name__ == "__main__":
    main()
