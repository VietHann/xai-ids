"""Measure CICIDS E1 sensitivity to flowlint's label-associated offload feature."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DEFAULT_BASELINE = REPO / "docs/results/e1-cic-uncapped/summary.csv"
SPLITS = ("train", "val", "test")
ARRAYS = tuple(f"{kind}_{split}.pkl" for split in SPLITS for kind in ("X", "Y"))
PACKET_SIZE_FAMILY = (
    "Packet Length Std", "Total Length of Bwd Packets", "Subflow Bwd Bytes",
    "Packet Length Variance", "Bwd Packet Length Mean", "Avg Bwd Segment Size",
    "Bwd Packet Length Max", "Total Length of Fwd Packets", "Subflow Fwd Bytes",
    "Average Packet Size", "Packet Length Mean", "Max Packet Length",
)
VARIANTS = {
    "drop-max-packet-length": ("Max Packet Length",),
    "keep-port-and-initial-windows": PACKET_SIZE_FAMILY,
}


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def source_manifest(data_dir, dropped):
    data_dir = Path(data_dir)
    meta = json.loads((data_dir / "meta.json").read_text(encoding="utf-8"))
    features = list(meta["feature_names"])
    if len(features) != len(set(features)) or any(name not in features for name in dropped):
        raise ValueError("Requested feature ablation does not match the prepared CICIDS columns")
    return {
        "schema_version": 1,
        "dataset": meta.get("dataset"),
        "parent_feature_set": features,
        "dropped_features": list(dropped),
        "parent_prepared_files_sha256": {
            name: sha256(data_dir / name) for name in ("meta.json", *ARRAYS)
        },
        "feature_names": [name for name in features if name not in dropped],
    }


def create_variant(data_dir, variant_dir, dropped):
    data_dir, variant_dir = Path(data_dir), Path(variant_dir)
    provenance = source_manifest(data_dir, dropped)
    manifest_path = variant_dir / "source_manifest.json"
    if variant_dir.exists() and any(variant_dir.iterdir()):
        if not manifest_path.is_file():
            raise ValueError(f"Refusing to adopt or overwrite an unverified variant directory: {variant_dir}")
        recorded = json.loads(manifest_path.read_text(encoding="utf-8"))
        if any(recorded.get(key) != value for key, value in provenance.items()):
            raise ValueError(f"Variant source identity changed: {variant_dir}")
        generated = recorded.get("variant_files_sha256", {})
        if set(generated) != {"meta.json", *ARRAYS} or any(
                not (variant_dir / name).is_file() or sha256(variant_dir / name) != digest
                for name, digest in generated.items()):
            raise ValueError(f"Prepared feature-ablation artifact hash mismatch: {variant_dir}")
        return recorded

    variant_dir.mkdir(parents=True, exist_ok=True)
    for split in SPLITS:
        frame = pd.read_pickle(data_dir / f"X_{split}.pkl")
        if list(frame.columns) != provenance["parent_feature_set"]:
            raise ValueError(f"Prepared columns changed in X_{split}.pkl")
        frame.drop(columns=list(dropped)).to_pickle(variant_dir / f"X_{split}.pkl")
        shutil.copyfile(data_dir / f"Y_{split}.pkl", variant_dir / f"Y_{split}.pkl")

    meta = json.loads((data_dir / "meta.json").read_text(encoding="utf-8"))
    meta["feature_names"] = provenance["feature_names"]
    meta["feature_set"] = "top-ablation"
    meta["flowlint_sensitivity"] = {
        "dropped_features": list(dropped),
        "source_prepared_sha256": provenance["parent_prepared_files_sha256"],
    }
    (variant_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    provenance["variant_files_sha256"] = {
        name: sha256(variant_dir / name) for name in ("meta.json", *ARRAYS)
    }
    manifest_path.write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return provenance


def run_variant(data_dir, out_dir, model, seeds, max_fpr, max_epochs, patience, plan_only=False):
    out_dir = Path(out_dir)
    jobs = []
    for variant, dropped in VARIANTS.items():
        variant_dir = out_dir / "prepared" / variant
        report_dir = out_dir / "runs" / variant
        provenance = (source_manifest(data_dir, dropped) if plan_only
                      else create_variant(data_dir, variant_dir, dropped))
        command = [
            sys.executable, str(HERE / "e1_matrix.py"), "--cicids-2017", str(variant_dir),
            "--out", str(report_dir), "--models", model, "--seeds", *map(str, seeds),
            "--max-fpr", str(max_fpr), "--max-epochs", str(max_epochs), "--patience", str(patience),
        ]
        jobs.append({"variant": variant, "dropped_features": list(dropped),
                     "feature_names": provenance["feature_names"], "argv": command,
                     "report_dir": str(report_dir)})
    if plan_only:
        print(json.dumps({"jobs": jobs}, indent=2))
        return jobs

    out_dir.mkdir(parents=True, exist_ok=True)
    for job in jobs:
        subprocess.run(job["argv"], check=True)
    return jobs


def aggregate(out_dir, baseline_path=DEFAULT_BASELINE, model="lgbm"):
    out_dir, baseline_path = Path(out_dir), Path(baseline_path)
    baseline = []
    with baseline_path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["dataset"] == "cicids-2017" and row["model"] == model:
                baseline.append({"variant": "published-primary", **row})
    if len(baseline) != 1:
        raise ValueError(f"Expected one primary result row for {model}, found {len(baseline)}")

    rows = baseline
    identities = {}
    for variant in VARIANTS:
        manifest = json.loads((out_dir / "runs" / variant / "manifest.json").read_text(encoding="utf-8"))
        if (manifest.get("models") != [model] or manifest.get("seeds") != [42, 43, 44, 45, 46]
                or manifest.get("options", {}).get("max_fpr") != 0.01
                or any(manifest.get("options", {}).get(name) is not None
                       for name in ("max_train_rows", "max_validation_rows", "max_test_rows"))):
            raise ValueError(f"The completed E1 run does not match the registered full-data 5-seed recipe: {variant}")
        identities[variant] = {
            "e1_manifest_sha256": sha256(out_dir / "runs" / variant / "manifest.json"),
            "manifest": manifest,
        }
        path = out_dir / "runs" / variant / "summary.csv"
        with path.open(newline="", encoding="utf-8") as stream:
            found = [row for row in csv.DictReader(stream)
                     if row["dataset"] == "cicids-2017" and row["model"] == model]
        if len(found) != 1:
            raise ValueError(f"Expected one run summary for {variant}/{model}, found {len(found)}")
        rows.append({"variant": variant, **found[0]})

    destination = out_dir / "summary.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    receipt = {
        "schema_version": 1,
        "scope": "exploratory CICIDS2017 E1 feature ablation; not a replacement for the registered E1 result",
        "model": model,
        "seeds": [42, 43, 44, 45, 46],
        "max_fpr": 0.01,
        "threshold_selection": "validation only; per-run receipt in each run directory",
        "baseline_summary_sha256": sha256(baseline_path),
        "runner_source_sha256": sha256(Path(__file__)),
        "framework_source_sha256": {
            name: sha256(HERE / name) for name in ("e1_matrix.py", "e1_stage1_bench.py", "All_models.py")
        },
        "source_data_dir": "prepared/<variant>/",
        "variants": {
            name: json.loads((out_dir / "prepared" / name / "source_manifest.json").read_text(encoding="utf-8"))
            for name in VARIANTS
        },
        "run_identities": identities,
        "summary_sha256": sha256(destination),
        "interpretation_limits": [
            "FlowLint reports potential capture/offload artifacts from this feature table; the oversized-frame flag is a proxy, not packet-level ground truth.",
            "The local CSV source hashes differ from the FlowLint paper's CIC-IDS2017 files; this local rerun is exploratory.",
            "The packet-size-family ablation leaves only destination port and two initial-window features; it is a diagnostic feature set, not the proposed final detector.",
            "This is a feature sensitivity check on the already used row split and is not an independent capture holdout.",
        ],
    }
    receipt_path = out_dir / "receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return destination, receipt_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--model", default="lgbm", choices=("lgbm", "rf", "ada", "knn", "svm", "mlp", "dnn"))
    parser.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    parser.add_argument("--max-fpr", type=float, default=0.01)
    parser.add_argument("--max-epochs", type=int, default=30)
    parser.add_argument("--patience", type=int, default=5)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--aggregate", action="store_true", help="Aggregate completed runs without rerunning")
    args = parser.parse_args()
    if args.aggregate:
        aggregate(args.out_dir, model=args.model)
    else:
        run_variant(args.data_dir, args.out_dir, args.model, args.seeds,
                    args.max_fpr, args.max_epochs, args.patience, args.plan_only)


if __name__ == "__main__":
    main()
