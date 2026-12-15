"""Validate and summarize train-derived dependency-block E6 diagnostics."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import statistics

MODEL_SEEDS = [42, 43, 44, 45, 46]
LIME_SEEDS = [42, 43, 44]
METHODS = ["tree_shap", "tabnet_masks", "standard_lime"]
FIELDS = [
    "top_outlier_fraction", "random_outlier_fraction", "top_supported_abs_change",
    "random_supported_abs_change", "paired_supported_abs_delta",
    "top_supported_directed_drop", "random_supported_directed_drop",
    "top_supported_n", "random_supported_n", "paired_supported_n",
]


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_matrix(input_dir):
    input_dir = Path(input_dir)
    expected = {(model_seed, lime_seed) for model_seed in MODEL_SEEDS for lime_seed in LIME_SEEDS}
    records = {}
    for path in sorted(input_dir.glob("cicids-model*-lime*.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        key = (report.get("model_seed"), report.get("lime_seed"))
        if key not in expected or key in records:
            raise ValueError(f"Unexpected or duplicate model/LIME seed in {path.name}: {key}")
        records[key] = (path, report)
    if set(records) != expected:
        raise ValueError(f"Incomplete 5 model × 3 LIME seed matrix: {len(records)}/{len(expected)}")

    reference = records[(MODEL_SEEDS[0], LIME_SEEDS[0])][1]
    reference_identity = (reference.get("dataset"), reference.get("anchors"),
                          reference.get("source_split_sha256"), reference.get("feature_grouping"),
                          reference.get("source_files_sha256"), reference.get("versions"))
    if (reference_identity[0] != "cicids-2017" or reference.get("scope") !=
            "exploratory train-correlation-block donor plausibility diagnostic"):
        raise ValueError("Expected CICIDS train-correlation-block reports")
    if reference.get("feature_grouping", {}).get("threshold") != 0.98:
        raise ValueError("Dependency-block threshold differs from the registered 0.98 recipe")
    for (model_seed, lime_seed), (path, report) in records.items():
        identity = (report.get("dataset"), report.get("anchors"), report.get("source_split_sha256"),
                    report.get("feature_grouping"), report.get("source_files_sha256"), report.get("versions"))
        if identity != reference_identity or report.get("schema_version") != 2:
            raise ValueError(f"Split, groups, source or environment mismatch in {path.name}")
        if (report.get("model_seed") != model_seed or report.get("lime_seed") != lime_seed
                or report.get("donors_per_anchor") != 8 or report.get("neighbors_per_anchor") != 24
                or report.get("top_k") != 5 or set(report.get("metrics", {})) != set(METHODS)):
            raise ValueError(f"Protocol mismatch in {path.name}")
        for method in METHODS:
            metrics = report["metrics"][method]
            if any(metrics.get(field, {}).get("n", 0) <= 0 for field in FIELDS
                   if field not in ("paired_supported_abs_delta",)):
                raise ValueError(f"Missing or empty {method} metrics in {path.name}")
            if not metrics.get("paired_supported_abs_delta", {}).get("n", 0):
                raise ValueError(f"No paired in-support donor comparisons in {path.name}: {method}")
    return records, reference


def model_seed_rows(records):
    rows = []
    for method in METHODS:
        for model_seed in MODEL_SEEDS:
            row = {"dataset": "cicids-2017", "method": method, "model_seed": model_seed,
                   "lime_replicates": len(LIME_SEEDS)}
            for field in FIELDS:
                values = [records[(model_seed, lime_seed)][1]["metrics"][method][field]["mean"]
                          for lime_seed in LIME_SEEDS]
                row[field] = statistics.mean(values)
            row["paired_outlier_delta"] = row["top_outlier_fraction"] - row["random_outlier_fraction"]
            rows.append(row)
    return rows


def aggregate_rows(seed_rows):
    summary = []
    for method in METHODS:
        rows = [row for row in seed_rows if row["method"] == method]
        out = {"dataset": "cicids-2017", "method": method, "model_seed_count": len(rows),
               "model_seeds": " ".join(map(str, MODEL_SEEDS)),
               "lime_seeds": " ".join(map(str, LIME_SEEDS))}
        for field in (*FIELDS, "paired_outlier_delta"):
            values = [row[field] for row in rows]
            out[field + "_mean"] = statistics.mean(values)
            out[field + "_sd"] = statistics.stdev(values)
        summary.append(out)
    return summary


def write_csv(path, rows):
    if not rows:
        raise ValueError("Cannot write an empty report table")
    path = Path(path)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def create_report(input_dir, output_dir):
    input_dir, output_dir = Path(input_dir), Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty report directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    records, reference = load_matrix(input_dir)
    per_seed = model_seed_rows(records)
    summary = aggregate_rows(per_seed)
    write_csv(output_dir / "per-model-seed.csv", per_seed)
    write_csv(output_dir / "summary.csv", summary)
    manifest = {
        "schema_version": 1,
        "dataset": "cicids-2017",
        "scope": reference["scope"],
        "model_seeds": MODEL_SEEDS,
        "lime_seeds": LIME_SEEDS,
        "run_count": len(records),
        "source_split_sha256": reference["source_split_sha256"],
        "feature_grouping": reference["feature_grouping"],
        "source_files_sha256": reference["source_files_sha256"],
        "versions": reference["versions"],
        "runs": {f"model{m}-lime{l}": sha256(records[(m, l)][0])
                 for m in MODEL_SEEDS for l in LIME_SEEDS},
        "summary_sha256": sha256(output_dir / "summary.csv"),
        "per_model_seed_sha256": sha256(output_dir / "per-model-seed.csv"),
        "interpretation_limits": [
            "Exploratory E6 diagnostic; model seed 42/LIME seed 42 was inspected as a pilot before extending the fixed recipe.",
            "P95 local support is a proximity proxy, not protocol validity or proof that a hybrid is a real flow.",
            "The 191 test anchors were sampled from a previously used split; they are not a new independent capture.",
            "Standard deviations summarize five model seeds after averaging three LIME seeds; they are not confidence intervals.",
            "Supported probability changes are sensitivity checks, not causal effects or complete explanation faithfulness tests.",
        ],
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                                                encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    summary = create_report(args.input_dir, args.out_dir)
    print(json.dumps({"run_count": 15, "methods": len(summary), "out_dir": str(args.out_dir)}))


if __name__ == "__main__":
    main()
