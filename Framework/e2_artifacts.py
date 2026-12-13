"""Verify the E2 training provenance and the files a downstream consumer reads."""
import json
from pathlib import Path

from e2_budget_matrix import ARTIFACTS, TASKS
from experiment_identity import DATASETS, controlled
from threshold_audit import file_sha256


PUBLISHED = Path(__file__).resolve().parents[1] / "docs" / "results"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def e2_manifest(root, dataset):
    path = controlled(root, root / "manifest.json")
    try:
        manifest = read_json(path)
        suite = manifest["datasets"][dataset]
        hashes = suite["data_sha256"]
        if not isinstance(hashes, dict) or set(hashes) != set(ARTIFACTS):
            raise ValueError("E2 manifest must bind every prepared split and its metadata")
    except (KeyError, TypeError) as exc:
        raise ValueError("E2 manifest is missing the requested dataset") from exc
    return path, manifest, suite


def verify_e2_split(root, dataset, prepared):
    _, _, suite = e2_manifest(root, dataset)
    hashes = suite["data_sha256"]
    if any(file_sha256(prepared / name) != digest for name, digest in hashes.items()):
        raise ValueError("Prepared split differs from E2 training manifest")
    return hashes


def recorded_files(receipt, path, manifest, suite, dataset, seed, model, sampler, classes):
    budget_key = "none" if sampler == "none" else "balanced"
    try:
        binding = receipt["binding"]
        budget = suite["tabnet_budget"][budget_key] if model == "tabnet" else None
        expected = {
            "manifest_sha256": file_sha256(path), "data_sha256": suite["data_sha256"],
            "dataset": dataset, "canonical_dataset": DATASETS[dataset][0], "classes": classes,
            "model": model, "sampler": sampler, "seed": seed, "device": "cpu", "all_classes": False,
            "original_rows": suite["attack_rows"],
            "expected_rows": suite["attack_rows" if sampler == "none" else "balanced_rows"],
            "budget": budget,
        }
        if "code_sha256" in manifest:
            expected["code_sha256"] = manifest["code_sha256"]
        if "cpu_threads_per_worker" in manifest:
            expected["threads"] = manifest["cpu_threads_per_worker"]
        if (seed not in manifest.get("seeds", suite.get("seeds", [])) or receipt["budget"] != budget
                or binding.get("all_classes") is not False
                or any(binding.get(key) != value for key, value in expected.items())):
            raise ValueError("E2 receipt binding differs from the training manifest or requested model")
        return receipt["files_sha256"]
    except (AttributeError, KeyError, TypeError) as exc:
        raise ValueError("Incomplete E2 receipt binding or training manifest") from exc


def published_files(dataset, seed, model, sampler, data_hashes, extra_files):
    configs = {("tabnet", "kmeans_smote"): "two_tabnet", ("lgbm", "none"): "two_lgbm"}
    archive = read_json(PUBLISHED / "e3-matched" / "audit.json")
    if archive["manifest"]["datasets"][dataset]["data_sha256"] != data_hashes:
        raise ValueError("Legacy E2 split differs from the published E3 archive")
    system = configs.get((model, sampler))
    records = [run["stage2"] for run in archive["runs"]
               if (run["dataset"], run["seed"], run["system"]) == (dataset, seed, system)]
    if len(records) != 1:
        raise ValueError("Legacy E2 run has no matching published checkpoint fingerprints")
    if not extra_files:
        return records[0]
    neighbors = read_json(PUBLISHED / f"e6-real-neighbors-{dataset}.json")
    files = neighbors["stage2_sha256"].get(str(seed), {})
    if (system != "two_tabnet" or neighbors["source_split_sha256"] != data_hashes
            or any(files.get(name) != digest for name, digest in records[0].items())):
        raise ValueError("Legacy E2 archive does not bind the requested E6 artifacts")
    return files


def portable_files(bundle, dataset, seed, root, run, names):
    from nsl_core import paths, verify_bundle

    bundle = bundle.resolve()
    if (paths(bundle, seed, dataset)["stage2"] != run.resolve()
            or bundle / "experiment" != root.resolve() or verify_bundle(bundle, dataset) != seed):
        raise ValueError("Legacy E2 checkpoint does not belong to the requested Core bundle")
    files = read_json(bundle / "bundle.json")["files"]
    return {name: files.get((run.resolve() / name).relative_to(bundle).as_posix()) for name in names}


def verify_second(e2_dir, seed, model, sampler, classes, *, legacy_bundle=None, extra_files=()):
    root, dataset = e2_dir.parent, e2_dir.name
    if dataset not in ("nsl-kdd", "cicids-2017") or (model, sampler) not in TASKS:
        raise ValueError("Unsupported E2 dataset, model, or sampler")
    path, manifest, suite = e2_manifest(root, dataset)
    config = f"{model}_{sampler}"
    job = e2_dir / config / f"seed{seed}"
    run = job / "runs" / config / f"seed{seed}"
    receipt = read_json(controlled(root, job / "complete.json"))
    if (not isinstance(receipt, dict) or type(receipt.get("seed")) is not int
            or (receipt.get("dataset"), receipt.get("seed"), receipt.get("model"), receipt.get("resampling_method"))
            != (dataset, seed, model, sampler)):
        raise ValueError("Wrong completed E2 run")
    files = ("model.zip", "model.json") if model == "tabnet" else ("model.joblib",)
    names = (*files, "label_map.json", *extra_files)
    if "marker_version" not in receipt:
        if legacy_bundle is not None:
            expected = portable_files(legacy_bundle, dataset, seed, root, run, names)
        else:
            expected = published_files(dataset, seed, model, sampler, suite["data_sha256"], extra_files)
    elif type(receipt["marker_version"]) is int and receipt["marker_version"] == 2:
        expected = recorded_files(receipt, path, manifest, suite, dataset, seed, model, sampler, classes)
    else:
        raise ValueError("Unsupported E2 receipt version")
    if not isinstance(expected, dict) or any(not expected.get(name) for name in names):
        raise ValueError("E2 provenance lacks a fingerprint for a required artifact")
    actual = {}
    for name in names:
        actual[name] = file_sha256(controlled(root, run / name))
        if actual[name] != expected[name]:
            raise ValueError(f"E2 artifact fingerprint mismatch: {name}")
    return run, actual
