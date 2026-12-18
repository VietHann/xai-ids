#!/usr/bin/env python3
"""Verify and summarize partial CICIDS capture-day E1 checkpoint exports."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import shutil


SEEDS = (42, 43, 44, 45, 46)
MODELS = ("ada", "knn", "mlp", "rf", "dnn", "lgbm", "svm")
FOLDS = (
    ("tuesday", "wednesday", ("monday", "thursday", "friday")),
    ("wednesday", "thursday", ("monday", "tuesday", "friday")),
    ("thursday", "friday", ("monday", "tuesday", "wednesday")),
    ("friday", "tuesday", ("monday", "wednesday", "thursday")),
)
CODE_PATHS = (
    "CICIDS-2017/capture_audit.py",
    "CICIDS-2017/cicids_preprocessing.py",
    "Framework/All_models.py",
    "Framework/threshold_audit.py",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_code_revision(repo: Path, revision: str, expected: dict[str, str]) -> None:
    if set(expected) != set(CODE_PATHS):
        raise ValueError("Checkpoint manifest source list does not match the audited runner")
    for relative in CODE_PATHS:
        try:
            contents = subprocess.run(
                ["git", "show", f"{revision}:{relative}"], cwd=repo,
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ).stdout
        except (OSError, subprocess.CalledProcessError) as exc:
            raise ValueError(f"Cannot read {relative} from source revision {revision}") from exc
        if hashlib.sha256(contents).hexdigest() != expected[relative]:
            raise ValueError(f"Source hash mismatch at {revision}:{relative}")


def verify_raw_inputs(raw_dir: Path, captures: dict) -> None:
    expected_files = set()
    for day, details in captures.items():
        file_hashes = details.get("files_sha256")
        if not isinstance(file_hashes, dict) or not file_hashes:
            raise ValueError(f"Manifest has no raw input hashes for {day}")
        for name, expected_hash in file_hashes.items():
            path = raw_dir / name
            expected_files.add(name)
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"Raw input is missing or linked: {path}")
            if sha256(path) != expected_hash:
                raise ValueError(f"Raw input hash mismatch: {path}")
    actual_files = {p.name for p in raw_dir.glob("*.pcap_ISCX.csv")}
    if actual_files != expected_files:
        raise ValueError("Raw CICIDS capture inventory differs from checkpoint manifest")


def expected_row(seed: int, model: str, test_day: str, value: dict) -> None:
    fold = next((item for item in FOLDS if item[0] == test_day), None)
    if fold is None:
        raise ValueError(f"Unexpected CICIDS test day: {test_day}")
    validation_day, train_days = fold[1], fold[2]
    if (value.get("seed") != seed or value.get("model") != model
            or value.get("days") != {"train": list(train_days), "validation": validation_day,
                                      "test": test_day}
            or value.get("max_epochs") != 30 or value.get("patience") != 5):
        raise ValueError(f"Checkpoint identity mismatch: seed{seed}-{test_day}-{model}.json")
    for section in ("validation", "test"):
        metrics = value.get(section)
        if not isinstance(metrics, dict) or any(
            not isinstance(metrics.get(name), (int, float))
            or not math.isfinite(metrics.get(name))
            or not 0 <= metrics.get(name) <= 1
            for name in ("fpr", "fnr")
        ):
            raise ValueError(f"Checkpoint lacks finite {section} operating-point metrics")
    for name in ("validation_roc_auc", "validation_average_precision",
                 "test_roc_auc", "test_average_precision"):
        if (not isinstance(value.get(name), (int, float))
                or not math.isfinite(value[name]) or not 0 <= value[name] <= 1):
            raise ValueError(f"Checkpoint lacks finite {name}")


def audit(roots: list[Path], raw_dir: Path, repo: Path, revision: str) -> dict:
    manifests = []
    for root in roots:
        manifest_path = root / "manifest.json"
        if not manifest_path.is_file() or manifest_path.is_symlink():
            raise ValueError(f"Checkpoint manifest missing or linked: {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifests.append((root, manifest, sha256(manifest_path)))
    reference = manifests[0][1]
    if any(manifest != reference for _, manifest, _ in manifests[1:]):
        raise ValueError("Checkpoint manifests differ; do not combine these runs")
    if (reference.get("selection_split") != "validation_day"
            or tuple(reference.get("seeds", ())) != SEEDS
            or tuple(reference.get("models", ())) != MODELS
            or reference.get("max_epochs") != 30 or reference.get("patience") != 5
            or reference.get("validation_max_fpr") != 0.01):
        raise ValueError("Checkpoint manifest does not match the declared CICIDS day protocol")
    verify_raw_inputs(raw_dir, reference.get("captures", {}))
    verify_code_revision(repo, revision, reference.get("code_sha256", {}))

    observed = {}
    files = []
    for root, _, manifest_hash in manifests:
        for path in sorted(root.glob("seed*-*.json")):
            if path.is_symlink():
                raise ValueError(f"Refusing linked run checkpoint: {path}")
            stem = path.stem
            parts = stem.split("-")
            if len(parts) != 3 or not parts[0].startswith("seed"):
                raise ValueError(f"Unexpected run checkpoint name: {path.name}")
            seed, test_day, model = int(parts[0][4:]), parts[1], parts[2]
            if seed not in SEEDS or model not in MODELS:
                raise ValueError(f"Unexpected run cell: {path.name}")
            key = (seed, test_day, model)
            if key in observed:
                raise ValueError(f"Duplicate run cell across checkpoint folders: {path.name}")
            value = json.loads(path.read_text(encoding="utf-8"))
            expected_row(seed, model, test_day, value)
            observed[key] = value
            files.append({"path": str(path), "sha256": sha256(path),
                          "manifest_sha256": manifest_hash})

    expected = {(seed, day, model) for seed in SEEDS for day, _, _ in FOLDS for model in MODELS}
    missing = sorted(expected - observed.keys())
    extra = sorted(observed.keys() - expected)
    if extra:
        raise ValueError(f"Unexpected run cells: {extra}")
    grouped = {}
    metric_names = ("fpr", "fnr", "recall", "roc_auc", "average_precision")
    for (seed, day, model), value in observed.items():
        bucket = grouped.setdefault((model, day), {metric: [] for metric in metric_names})
        for metric in metric_names:
            actual = (value["test"].get(metric) if metric in value["test"]
                      else value.get(f"test_{metric}"))
            if not isinstance(actual, (int, float)):
                raise ValueError(f"Missing test {metric} in seed{seed}-{day}-{model}")
            bucket[metric].append(float(actual))
    summaries = []
    for (model, day), metric_values in sorted(grouped.items()):
        cells = [observed[(seed, day, model)] for seed in SEEDS if (seed, day, model) in observed]
        supports = {(cell["test"].get("n_normal"), cell["test"].get("n_attack"))
                    for cell in cells}
        if len(supports) != 1 or any(
            not isinstance(count, int) or count < 1 for count in next(iter(supports))
        ):
            raise ValueError(f"Test support differs across seeds for {model}/{day}")
        summaries.append({
            "model": model, "test_day": day,
            "seeds": [cell["seed"] for cell in cells],
            "support": {"normal": cells[0]["test"]["n_normal"],
                        "attack": cells[0]["test"]["n_attack"]},
            "metrics": {
                metric: {"mean": statistics.mean(values),
                         "sd_sample": statistics.stdev(values) if len(values) > 1 else None}
                for metric, values in metric_values.items()
            },
        })
    per_seed = {str(seed): sum(key[0] == seed for key in observed) for seed in SEEDS}
    return {
        "schema_version": 1,
        "status": "complete" if not missing else "partial",
        "dataset": "CICIDS-2017 official publisher CSVs; capture-day supplemental Stage 1 audit",
        "source_revision": revision,
        "protocol": {"selection_split": "validation_day", "models": list(MODELS),
                     "seeds_expected": list(SEEDS), "test_days": [f[0] for f in FOLDS],
                     "max_fpr": 0.01, "max_epochs": 30, "patience": 5,
                     "summary_unit": "seed-level results grouped by test day; folds are not pooled"},
        "raw_capture_manifest": reference["captures"],
        "checkpoint_manifests": [
            {"path": str(root / "manifest.json"), "sha256": digest}
            for root, _, digest in manifests
        ],
        "observed_runs": len(observed), "expected_runs": len(expected),
        "runs_by_seed": per_seed,
        "missing_runs": [{"seed": seed, "test_day": day, "model": model}
                         for seed, day, model in missing],
        "run_receipts": files,
        "summary_by_model_and_test_day": summaries,
        "scope_note": (
            "Supplemental rows only. These capture-day populations were already examined; "
            "this is not a new confirmatory holdout and does not change the primary E1 denominator."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint-dir", type=Path, action="append", required=True)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--publish-receipts-to", type=Path)
    args = parser.parse_args()
    result = audit(args.checkpoint_dir, args.raw_dir, Path.cwd(), args.source_revision)
    if args.publish_receipts_to is not None:
        destination = args.publish_receipts_to
        destination.mkdir(parents=True, exist_ok=False)
        copied = set()
        for root in args.checkpoint_dir:
            manifest = root / "manifest.json"
            if not copied:
                shutil.copyfile(manifest, destination / "manifest.json")
                copied.add("manifest.json")
            for path in root.glob("seed*-*.json"):
                target = destination / path.name
                if target.exists():
                    raise ValueError(f"Duplicate published receipt name: {path.name}")
                shutil.copyfile(path, target)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temp = args.out.with_name(args.out.name + ".tmp")
    temp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(args.out)
    print(f"status={result['status']} runs={result['observed_runs']}/{result['expected_runs']}")
    print(f"receipt={args.out.resolve()}")


if __name__ == "__main__":
    main()
