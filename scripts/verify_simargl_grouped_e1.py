#!/usr/bin/env python3
"""Independently verify grouped-vector SIMARGL2021 E1 receipts and aggregates."""
from __future__ import annotations

import argparse
import csv
import io
import hashlib
import json
import math
from pathlib import Path
import statistics


MODELS = ("lgbm", "rf", "ada", "knn", "mlp", "dnn", "svm")
SEEDS = (42, 43, 44, 45, 46)
CLASSES = ("Denial of Service", "Port Scanning")
SPLITS = ("validation", "test")
METRICS = ("fpr", "fnr", "f1", "roc_auc", "average_precision")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_json(path: Path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def close(actual: float, expected: float, where: str) -> None:
    if not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-12):
        raise ValueError(f"{where}: {actual!r} != {expected!r}")


def read_csv(path: Path, key_fields: tuple[str, ...]):
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    keyed = {tuple(row[field] for field in key_fields): row for row in rows}
    if len(keyed) != len(rows):
        raise ValueError(f"Duplicate keys in {path}")
    return keyed


def verify(results_dir: Path, prepared_dir: Path | None = None) -> dict:
    results_dir = Path(results_dir)
    manifest_path = results_dir / "manifest.json"
    receipt_path = results_dir / "run-receipt.json"
    manifest = load_json(manifest_path)
    receipt = load_json(receipt_path)
    if receipt.get("protocol") != "simargl2021-grouped-vector-e1-v1":
        raise ValueError("Unexpected grouped-vector protocol receipt")
    if receipt.get("result_manifest_sha256") != sha256(manifest_path):
        raise ValueError("Run receipt does not bind the result manifest")
    if manifest.get("models") != list(MODELS) or manifest.get("seeds") != list(SEEDS):
        raise ValueError("Manifest model/seed matrix differs from the 35-run protocol")
    options = manifest.get("options", {})
    if options.get("max_fpr") != 0.01 or options.get("max_epochs") != 30 or options.get("patience") != 5:
        raise ValueError("Manifest E1 options differ from the documented protocol")
    input_hashes = manifest.get("input_sha256", {}).get("simargl2021")
    if not isinstance(input_hashes, dict) or set(input_hashes) != {
        "meta.json", "X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl", "X_test.pkl", "Y_test.pkl"
    }:
        raise ValueError("Manifest has an incomplete SIMARGL input hash inventory")
    repo = Path(__file__).resolve().parents[1]
    for name, expected in manifest.get("code_sha256", {}).items():
        path = repo / "Framework" / name
        if not path.is_file() or sha256(path) != expected:
            raise ValueError(f"E1 source code hash mismatch: {name}")

    if prepared_dir is not None:
        prep = load_json(Path(prepared_dir) / "source-audit.json")
        meta = load_json(Path(prepared_dir) / "meta.json")
        audit = prep["preprocessing"]
        if prep["manifest"].get("source_schema") != "public-LABEL":
            raise ValueError("Prepared source is not public LABEL")
        if prep["manifest"].get("archive_sha256") != "489dae3e6cae1851aa44fd56621d2e65e5742d22c9d32abbd52c7dc1e81d5d40":
            raise ValueError("Prepared archive is not the audited SIMARGL2021 public v1 archive")
        if audit.get("split_policy") != "grouped-vector-random-keep-label-conflicts":
            raise ValueError("Prepared split is not grouped-vector and label-conflict preserving")
        if audit.get("conflicting_label_vector_groups_retained") != 2773:
            raise ValueError("Unexpected number of retained conflicting-label vector groups")
        if audit.get("pairwise_feature_vector_overlap") != {"train_val": 0, "train_test": 0, "val_test": 0}:
            raise ValueError("Feature-vector hashes overlap across partitions")
        if audit.get("unique_vector_label_pairs") != 1_269_840:
            raise ValueError("Unexpected vector/label-pair count")
        prepared_inputs = {
            "meta.json": Path(prepared_dir) / "meta.json",
            **{name: Path(prepared_dir) / name for name in input_hashes if name != "meta.json"},
        }
        for name, path in prepared_inputs.items():
            if not path.is_file() or sha256(path) != input_hashes[name]:
                raise ValueError(f"Prepared data hash mismatch: {name}")
        if meta.get("split_policy") != "grouped-vector-random-keep-label-conflicts":
            raise ValueError("Prepared metadata uses an unexpected split policy")
        if meta.get("scaler") != "maxabs" or meta.get("split_seed") != 42:
            raise ValueError("Prepared transform or split seed differs from the recorded protocol")
        grouped_code = repo / "RoEduNet-SIMARGL2021" / "public_grouped_prepare.py"
        preprocessing_code = repo / "Framework" / "prep_utils.py"
        if sha256(grouped_code) != audit.get("grouped_preparer_sha256"):
            raise ValueError("Grouped preparation source hash mismatch")
        if sha256(preprocessing_code) != audit.get("shared_preprocessing_sha256"):
            raise ValueError("Shared preprocessing source hash mismatch")

    run_records = {}
    run_file_hashes = {}
    for model in MODELS:
        for seed in SEEDS:
            relative = Path("simargl2021") / model / f"seed{seed}"
            json_path = results_dir / relative.with_suffix(".json")
            log_path = results_dir / relative.with_suffix(".log")
            if not json_path.is_file() or not log_path.is_file():
                raise ValueError(f"Missing completed run pair: {relative}")
            run = load_json(json_path)
            if run.get("dataset") != "RoEduNet-SIMARGL2021" or run.get("model") != model or run.get("seed") != seed:
                raise ValueError(f"Run identity mismatch: {relative}")
            if run.get("selection_split") != "validation":
                raise ValueError(f"Threshold selection did not use validation: {relative}")
            if run.get("data_sha256") != input_hashes:
                raise ValueError(f"Run input hashes differ from manifest: {relative}")
            if run["splits"]["test"]["original_rows"] != 380_959 or run["splits"]["test"]["evaluated_rows"] != 380_959:
                raise ValueError(f"Unexpected test support: {relative}")
            if run["test"]["n_normal"] != 345_102 or run["test"]["n_attack"] != 35_857:
                raise ValueError(f"Unexpected test class support: {relative}")
            if run["threshold"]["max_fpr"] != 0.01 or run["validation"]["fpr"] > 0.01 + 1e-12:
                raise ValueError(f"Validation threshold budget exceeded: {relative}")
            log_text = log_path.read_text(encoding="utf-8")
            if f"{model} seed={seed}" not in log_text or "test FPR=" not in log_text:
                raise ValueError(f"Run log identity or completion line missing: {relative}")
            run_records[(model, seed)] = run
            run_file_hashes[str(relative.with_suffix(".json"))] = sha256(json_path)
            run_file_hashes[str(relative.with_suffix(".log"))] = sha256(log_path)

    summary = read_csv(results_dir / "summary.csv", ("dataset", "model"))
    if set(summary) != {("simargl2021", model) for model in MODELS}:
        raise ValueError("Summary does not contain exactly one row per model")
    for model in MODELS:
        row = summary[("simargl2021", model)]
        if int(row["seed_count"]) != len(SEEDS) or row["seeds"] != "42 43 44 45 46":
            raise ValueError(f"Summary seed metadata mismatch for {model}")
        for split in SPLITS:
            for metric in METRICS:
                values = [run_records[(model, seed)][split][metric] for seed in SEEDS]
                close(float(row[f"{split}_{metric}_mean"]), statistics.mean(values), f"{model} {split} {metric} mean")
                close(float(row[f"{split}_{metric}_sd"]), statistics.stdev(values), f"{model} {split} {metric} SD")

    classes = read_csv(results_dir / "classes.csv", ("dataset", "model", "split", "attack_class"))
    expected_class_rows = {("simargl2021", model, split, cls) for model in MODELS for split in SPLITS for cls in CLASSES}
    if set(classes) != expected_class_rows:
        raise ValueError("Class table does not contain exactly 28 model/split/class rows")
    for model in MODELS:
        for split in SPLITS:
            for cls in CLASSES:
                row = classes[("simargl2021", model, split, cls)]
                values = [run_records[(model, seed)][split]["attack_classes"][cls] for seed in SEEDS]
                supports = {int(value["support"]) for value in values}
                if len(supports) != 1 or int(row["support"]) != supports.pop():
                    raise ValueError(f"Class support mismatch: {model}/{split}/{cls}")
                if int(row["seed_count"]) != len(SEEDS):
                    raise ValueError(f"Class seed count mismatch: {model}/{split}/{cls}")
                for field, key in (("fn", "fn"), ("fnr", "fnr"), ("recall", "recall")):
                    metric_values = [float(value[key]) for value in values]
                    close(float(row[f"{field}_mean"]), statistics.mean(metric_values),
                          f"{model} {split} {cls} {field} mean")
                    close(float(row[f"{field}_sd"]), statistics.stdev(metric_values),
                          f"{model} {split} {cls} {field} SD")

    derived_rows = []
    for (model, seed), run in sorted(run_records.items()):
        validation, test = run["validation"], run["test"]
        threshold = run["threshold"]
        class_metrics = test["attack_classes"]
        derived_rows.append({
            "dataset": run["dataset"], "model": model, "seed": seed,
            "threshold": threshold["threshold"], "threshold_rule": threshold["rule"],
            "validation_budget": threshold["max_fpr"], "validation_fpr": validation["fpr"],
            "validation_fnr": validation["fnr"], "validation_f1": validation["f1"],
            **{f"test_{key}": test[key] for key in ("n_normal", "n_attack", "tn", "fp", "fn", "tp",
                                                       "fpr", "fnr", "f1", "roc_auc", "average_precision")},
            "dos_test_support": class_metrics["Denial of Service"]["support"],
            "dos_test_fn": class_metrics["Denial of Service"]["fn"],
            "dos_test_fnr": class_metrics["Denial of Service"]["fnr"],
            "portscan_test_support": class_metrics["Port Scanning"]["support"],
            "portscan_test_fn": class_metrics["Port Scanning"]["fn"],
            "portscan_test_fnr": class_metrics["Port Scanning"]["fnr"],
            "train_time_s": run["train_time_s"],
            "test_inference_time_s": run["test_inference_time_s"],
        })
    runs_path = results_dir / "runs.csv"
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(derived_rows[0]))
    writer.writeheader()
    writer.writerows(derived_rows)
    runs_content = buffer.getvalue()
    # Verification is read-only when the derived artifact already matches. This
    # keeps CI/tests usable with the repository mounted read-only.
    encoded_runs = runs_content.encode("utf-8")
    if not runs_path.is_file() or runs_path.read_bytes() != encoded_runs:
        runs_path.write_bytes(encoded_runs)

    return {
        "status": "verified",
        "complete_runs": len(run_records),
        "models": list(MODELS),
        "seeds": list(SEEDS),
        "test_pairs": 380_959,
        "test_normal": 345_102,
        "test_dos": 35_442,
        "test_port_scanning": 415,
        "conflicting_vector_groups_retained": 2773,
        "summary_rows": len(summary),
        "class_rows": len(classes),
        "validation_fpr_max": max(run["validation"]["fpr"] for run in run_records.values()),
        "input_fingerprint_sets": 1,
        "result_manifest_sha256": sha256(manifest_path),
        "source_code_sha256": manifest["code_sha256"],
        "summary_sha256": sha256(results_dir / "summary.csv"),
        "classes_sha256": sha256(results_dir / "classes.csv"),
        "runs_sha256": sha256(runs_path),
        "run_files_sha256": run_file_hashes,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path,
                        default=Path("docs/results/e1-simargl2021-grouped-vector"))
    parser.add_argument("--prepared-dir", type=Path,
                        help="Optional private prepared data directory to verify against the manifest")
    parser.add_argument("--write-receipt", action="store_true",
                        help="Write a content-hash-bound verification receipt beside the run artifacts")
    args = parser.parse_args()
    result = verify(args.results_dir, args.prepared_dir)
    if args.write_receipt:
        target = args.results_dir / "verification-receipt.json"
        target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "run_files_sha256"}, indent=2))


if __name__ == "__main__":
    main()
