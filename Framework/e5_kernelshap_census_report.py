"""Verify and summarize full gate-routed Stage 2 KernelSHAP census receipts."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "Framework"
SCRIPTS = ROOT / "scripts"
SEEDS = (42, 43, 44, 45, 46)
DATASETS = {"nsl-kdd": ("NSL-KDD", "nsl"), "cicids-2017": ("CICIDS-2017", "cic")}
RECEIPT_SOURCE_FILES = {
    "stage2_kernelshap_audit.py": FRAMEWORK / "stage2_kernelshap_audit.py",
    "e6_explanation_audit.py": FRAMEWORK / "e6_explanation_audit.py",
    "tabnet_model.py": FRAMEWORK / "tabnet_model.py",
    "e3_matched_fpr.py": FRAMEWORK / "e3_matched_fpr.py",
    "All_models.py": FRAMEWORK / "All_models.py",
    "nsl_core.py": FRAMEWORK / "nsl_core.py",
    "threshold_audit.py": FRAMEWORK / "threshold_audit.py",
    "colab_kernelshap_run.py": SCRIPTS / "colab_kernelshap_run.py",
}
SOURCE_FILES = RECEIPT_SOURCE_FILES | {
    "e5_kernelshap_census_report.py": FRAMEWORK / "e5_kernelshap_census_report.py",
}


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def json_sha256(value):
    payload = json.dumps(value, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_receipt(report, dataset_id, seed, bundle_root):
    if report.get("dataset_id") != dataset_id or report.get("dataset") != DATASETS[dataset_id][0]:
        raise ValueError(f"Wrong dataset in census receipt: {dataset_id} seed {seed}")
    if report.get("model_seed") != seed or report.get("census_ranking_only") is not True:
        raise ValueError(f"Wrong seed or non-census run in {dataset_id} seed {seed}")
    if (report.get("scope") != "full gate-routed test census; offline Stage 2 only"
            or report.get("sample_selection") != "all rows routed by this seed's frozen Stage 1 gate"):
        raise ValueError(f"Receipt does not describe the full frozen-gate route: {dataset_id} seed {seed}")
    if report.get("requested_kernel_masks") != [256] or report.get("kernel_seeds") != [42]:
        raise ValueError(f"Unexpected full-census KernelSHAP settings: {dataset_id} seed {seed}")
    if report.get("background_rows") != 12 or report.get("kernel_l1_reg") != "num_features(12)":
        raise ValueError(f"Unexpected KernelSHAP background or regularization: {dataset_id} seed {seed}")
    if report.get("inference_device") != "cuda" or report.get("runtime", {}).get("gpu_name") != "Tesla T4":
        raise ValueError(f"Expected the recorded Colab Tesla T4 runtime: {dataset_id} seed {seed}")
    count = report.get("alerts")
    if type(count) is not int or count < 1:
        raise ValueError(f"Invalid routed alert count: {dataset_id} seed {seed}")
    support = report.get("by_true_label", {})
    if not support or any(row.get("sampled") != row.get("routed") for row in support.values()):
        raise ValueError(f"True-label supports do not cover every routed row: {dataset_id} seed {seed}")
    if sum(row["sampled"] for row in support.values()) != count:
        raise ValueError(f"Routed-label counts do not sum to alert count: {dataset_id} seed {seed}")
    predicted = report.get("by_predicted_attack_class", {})
    if sum(predicted.values()) != count:
        raise ValueError(f"Predicted-class counts do not sum to alert count: {dataset_id} seed {seed}")
    if not math.isfinite(report.get("max_additivity_error", math.nan)) or report["max_additivity_error"] > 1e-6:
        raise ValueError(f"Invalid KernelSHAP additivity error: {dataset_id} seed {seed}")
    kernel_stats = report.get("kernel_ms_by_requested_budget", {}).get("256", {})
    if kernel_stats.get("n") != count or not math.isfinite(kernel_stats.get("p50", math.nan)):
        raise ValueError(f"KernelSHAP timing coverage differs from routed alerts: {dataset_id} seed {seed}")
    if len(report.get("shared_sample_indices_sha256", "")) != 64:
        raise ValueError(f"Missing full-routed-row hash: {dataset_id} seed {seed}")

    sys_path = str(FRAMEWORK)
    import sys
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    from nsl_core import paths, verify_bundle
    from threshold_audit import file_sha256, verify_score_manifest
    prefix = DATASETS[dataset_id][1]
    bundle = Path(bundle_root) / f"{prefix}-seed{seed}"
    verified_seed = verify_bundle(bundle, dataset_id)
    if verified_seed != seed or report.get("bundle_manifest_sha256") != sha256(bundle / "bundle.json"):
        raise ValueError(f"Bundle receipt mismatch: {dataset_id} seed {seed}")
    p = paths(bundle, seed, dataset_id)
    verify_score_manifest(p["prepared"], p["stage1"])
    threshold = float(read_json(p["stage1"] / "threshold.json")["threshold"])
    scores = np.load(p["stage1"] / "p_attack_test.npy", allow_pickle=False)
    routed_rows = np.flatnonzero(scores >= threshold).tolist()
    if len(routed_rows) != count or json_sha256(routed_rows) != report["shared_sample_indices_sha256"]:
        raise ValueError(f"Receipt does not match all rows routed by this frozen gate: {dataset_id} seed {seed}")
    for filename, expected in report.get("prepared_data_sha256", {}).items():
        if file_sha256(p["prepared"] / filename) != expected:
            raise ValueError(f"Prepared split hash mismatch: {dataset_id} seed {seed} {filename}")
    for filename, expected in report.get("tabnet_artifacts_sha256", {}).items():
        if file_sha256(p["stage2"] / filename) != expected:
            raise ValueError(f"TabNet artifact hash mismatch: {dataset_id} seed {seed} {filename}")
    source_receipts = report.get("source_artifact_sha256", {})
    for filename, path in RECEIPT_SOURCE_FILES.items():
        if source_receipts.get(filename) != sha256(path):
            raise ValueError(f"Source fingerprint mismatch: {dataset_id} seed {seed} {filename}")
    return p


def build_tables(receipts):
    per_seed, per_class = [], []
    for dataset_id, seed, report, _ in receipts:
        per_seed.append({
            "dataset": dataset_id,
            "model_seed": seed,
            "routed_alerts": report["alerts"],
            "max_additivity_error": report["max_additivity_error"],
            "kernelshap_256_p50_ms": report["kernel_ms_by_requested_budget"]["256"]["p50"],
            "kernelshap_256_p95_ms": report["kernel_ms_by_requested_budget"]["256"]["p95"],
            "elapsed_seconds": report["elapsed_seconds"],
            "gpu": report["runtime"]["gpu_name"],
            "scikit_learn": report["runtime"]["scikit_learn_version"],
        })
        for label, row in report["stage2_kernelshap_mean_abs_by_predicted_class"].items():
            per_class.append({
                "dataset": dataset_id,
                "model_seed": seed,
                "predicted_class": label,
                "support": row["support"],
                "top5_feature_ranking": json.dumps(row["top_features"], ensure_ascii=False, separators=(",", ":")),
            })
    return per_seed, per_class


def write_csv(path, rows):
    if not rows:
        raise ValueError("Cannot write an empty census summary table")
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def create_report(receipts_dir, bundles_dir, output_dir):
    receipts_dir, bundles_dir, output_dir = map(Path, (receipts_dir, bundles_dir, output_dir))
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty report directory: {output_dir}")
    receipts = []
    for dataset_id in DATASETS:
        for seed in SEEDS:
            path = receipts_dir / f"{dataset_id}-seed{seed}.json"
            report = read_json(path)
            validate_receipt(report, dataset_id, seed, bundles_dir)
            receipts.append((dataset_id, seed, report, path))
    by_dataset = {}
    for dataset_id in DATASETS:
        entries = [row for row in receipts if row[0] == dataset_id]
        prepared_hashes = {json.dumps(row[2]["prepared_data_sha256"], sort_keys=True) for row in entries}
        if len(prepared_hashes) != 1:
            raise ValueError(f"Model-seed bundles do not share a prepared split: {dataset_id}")
        backgrounds = {row[2]["kernel_background_row_indices_sha256"] for row in entries}
        if len(backgrounds) != 1:
            raise ValueError(f"KernelSHAP backgrounds differ across model seeds: {dataset_id}")
        by_dataset[dataset_id] = {
            "prepared_data_sha256": entries[0][2]["prepared_data_sha256"],
            "kernel_background_row_indices_sha256": entries[0][2]["kernel_background_row_indices_sha256"],
            "alerts_by_seed": {str(row[1]): row[2]["alerts"] for row in entries},
            "predicted_class_support_by_seed": {
                str(row[1]): row[2]["by_predicted_attack_class"] for row in entries},
            "top5_feature_ranking_by_predicted_class_and_seed": {
                str(row[1]): row[2]["stage2_kernelshap_mean_abs_by_predicted_class"] for row in entries},
            "max_additivity_error_by_seed": {str(row[1]): row[2]["max_additivity_error"] for row in entries},
            "elapsed_seconds_by_seed": {str(row[1]): row[2]["elapsed_seconds"] for row in entries},
            "runtime_by_seed": {str(row[1]): row[2]["runtime"] for row in entries},
        }
    output_dir.mkdir(parents=True, exist_ok=True)
    per_seed, per_class = build_tables(receipts)
    write_csv(output_dir / "per-seed.csv", per_seed)
    write_csv(output_dir / "per-class.csv", per_class)
    manifest = {
        "schema_version": 1,
        "scope": "Full census of test rows routed by each frozen Stage 1 gate, per model seed; descriptive Stage 2 KernelSHAP ranking only.",
        "model_seeds": list(SEEDS),
        "datasets": by_dataset,
        "method": {"kernel_masks": 256, "kernel_seed": 42, "l1_reg": "num_features(12)",
                   "background_rows": 12, "target": "TabNet conditional probability for its predicted attack type"},
        "source_files_sha256": {name: sha256(path) for name, path in SOURCE_FILES.items()},
        "run_receipts_sha256": {
            f"{dataset_id}-seed{seed}": sha256(path) for dataset_id, seed, _, path in receipts},
        "per_seed_csv_sha256": sha256(output_dir / "per-seed.csv"),
        "per_class_csv_sha256": sha256(output_dir / "per-class.csv"),
        "limitations": [
            "Per-seed alert rows differ with each frozen Stage 1 gate; results are not pooled across rows.",
            "The same previously used test split is summarized; this is not an independent holdout.",
            "Only one KernelSHAP budget/seed is run for the census; stability comparisons stay on the stratified five-seed sample.",
            "Grouped one-hot coalitions do not preserve all network flow dependencies.",
            "Full coverage and additivity do not establish faithfulness, causality, or analyst usefulness.",
        ],
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                                                   encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts-dir", type=Path, required=True)
    parser.add_argument("--bundles-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    manifest = create_report(args.receipts_dir, args.bundles_dir, args.out_dir)
    print(json.dumps({"datasets": list(manifest["datasets"]), "runs": len(manifest["run_receipts_sha256"]),
                      "out_dir": str(args.out_dir)}))


if __name__ == "__main__":
    main()
