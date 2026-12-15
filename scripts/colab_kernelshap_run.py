"""Run the locked NSL-KDD Stage 2 KernelSHAP audit on a Colab GPU VM."""
import json
import hashlib
from itertools import combinations
import os
import runpy
import subprocess
import sys
import tarfile
from pathlib import Path


ARCHIVE = Path("/content/xaiids-kernelshap-input.tar.gz")
DATA_ARCHIVE = Path("/content/xaiids-kernelshap-cicids-data.tar.gz")
ROOT = Path("/content/xaiids-kernelshap")
SEEDS = (42, 43, 44, 45, 46)


def aggregate_seed_reports(reports):
    if not reports:
        raise ValueError("At least one model-seed report is required")
    labels = reports[0].get("attack_class_names", [])
    if not labels or any(r.get("attack_class_names") != labels for r in reports):
        raise ValueError("Model-seed reports must agree on attack class names")
    stability = {}
    for label in labels:
        rankings = {}
        for report in reports:
            row = report["stage2_kernelshap_mean_abs_by_predicted_class"].get(label)
            if row:
                rankings[report["model_seed"]] = {x["feature"] for x in row["top_features"]}
        pairs = []
        for (seed_a, a), (seed_b, b) in combinations(sorted(rankings.items()), 2):
            pairs.append({"seeds": [seed_a, seed_b],
                          "jaccard": len(a & b) / len(a | b) if a | b else 1.0})
        stability[label] = {"support_by_seed": {
                                str(r["model_seed"]): r["stage2_kernelshap_mean_abs_by_predicted_class"].get(label, {}).get("support", 0)
                                for r in reports},
                            "top5_jaccard_pairs": pairs,
                            "mean_top5_jaccard": (sum(x["jaccard"] for x in pairs) / len(pairs)) if pairs else None}
    index_hashes = {r["shared_sample_indices_sha256"] for r in reports}
    if len(index_hashes) != 1:
        raise ValueError("Model-seed reports did not use the same fixed test rows")
    lime_background_hashes = {r["lime_background_row_indices_sha256"] for r in reports}
    kernel_background_hashes = {r["kernel_background_row_indices_sha256"] for r in reports}
    if len(lime_background_hashes) != 1 or len(kernel_background_hashes) != 1:
        raise ValueError("Model-seed reports did not use the same training background rows")
    return {
        "dataset": reports[0]["dataset"], "dataset_id": reports[0]["dataset_id"],
        "attack_class_names": labels,
        "scope": "Stage 2 KernelSHAP; fixed shared gate-routed test rows across five model seeds",
        "model_seeds": [r["model_seed"] for r in reports],
        "shared_sample_indices_sha256": index_hashes.pop(),
        "shared_lime_background_row_indices_sha256": lime_background_hashes.pop(),
        "shared_kernel_background_row_indices_sha256": kernel_background_hashes.pop(),
        "alerts": reports[0]["alerts"], "by_true_label": reports[0]["by_true_label"],
        "predicted_class_support_by_seed": {str(r["model_seed"]): r["by_predicted_attack_class"] for r in reports},
        "top5_feature_ranking_by_predicted_class_and_seed": {
            str(r["model_seed"]): r["stage2_kernelshap_mean_abs_by_predicted_class"] for r in reports},
        "cross_seed_top5_stability_by_predicted_class": stability,
        "max_additivity_error_by_seed": {str(r["model_seed"]): r["max_additivity_error"] for r in reports},
        "mean_top5_jaccard_budget_128_vs_256_by_seed": {
            str(r["model_seed"]): r["top_k_jaccard_128_vs_256"]["mean"] for r in reports},
        "mean_top5_jaccard_kernel_seed_42_vs_43_by_seed": {
            str(r["model_seed"]): r["top_k_jaccard_seed_42_vs_43_at_256"]["mean"] for r in reports},
        "reports": [f"stage2-kernelshap-{reports[0]['dataset_id']}-stratified-seed{r['model_seed']}.json" for r in reports],
        "limitations": ["Fixed test sample was stratified using true labels and routed by the existing gate; it is not a new independent holdout.",
                        "One shared sampled set and one training background do not establish full-census feature importance.",
                        "KernelSHAP coalitions preserve grouped one-hot exclusivity where groups exist but not all flow dependencies.",
                        "Cross-seed top-5 overlap is descriptive, not evidence of causal attribution or SOC usefulness."],
    }


def aggregate_census_reports(reports):
    if len(reports) != len(SEEDS) or sorted(r.get("model_seed") for r in reports) != list(SEEDS):
        raise ValueError("Full census requires one receipt for every model seed 42–46")
    datasets = {r.get("dataset_id") for r in reports}
    if len(datasets) != 1 or any(r.get("sample_selection") != "all rows routed by this seed's frozen Stage 1 gate"
                                  or not r.get("alerts", 0) or not r.get("census_ranking_only")
                                  for r in reports):
        raise ValueError("Census receipts must cover each seed's complete non-empty routed test set")
    kernel_backgrounds = {r.get("kernel_background_row_indices_sha256") for r in reports}
    if len(kernel_backgrounds) != 1 or None in kernel_backgrounds:
        raise ValueError("Full-census seeds must use the same KernelSHAP train-background row indices")
    return {
        "schema_version": 1,
        "dataset": reports[0]["dataset"],
        "dataset_id": reports[0]["dataset_id"],
        "scope": "Full per-seed census of test rows routed by each frozen Stage 1 gate; offline Stage 2 only",
        "aggregation": "Per-seed reports use each model's own full routed alert set; alert sets may differ between gates, so rankings are reported per seed without pooling rows.",
        "model_seeds": list(SEEDS),
        "alerts_by_seed": {str(r["model_seed"]): r["alerts"] for r in reports},
        "routed_true_label_support_by_seed": {str(r["model_seed"]): r["by_true_label"] for r in reports},
        "predicted_attack_support_by_seed": {str(r["model_seed"]): r["by_predicted_attack_class"] for r in reports},
        "top5_feature_ranking_by_predicted_class_and_seed": {
            str(r["model_seed"]): r["stage2_kernelshap_mean_abs_by_predicted_class"] for r in reports},
        "max_additivity_error_by_seed": {str(r["model_seed"]): r["max_additivity_error"] for r in reports},
        "runtime_by_seed": {str(r["model_seed"]): r["runtime"] for r in reports},
        "elapsed_seconds_by_seed": {str(r["model_seed"]): r["elapsed_seconds"] for r in reports},
        "reports": [f"stage2-kernelshap-{reports[0]['dataset_id']}-census-seed{r['model_seed']}.json" for r in reports],
        "limitations": [
            "Each seed explains all test rows routed by its own frozen Stage 1 gate; row sets can differ by seed.",
            "This is a full census of routed alerts on previously used test splits, not a new independent holdout.",
            "KernelSHAP groups one-hot fields where applicable but does not preserve all network-flow dependencies.",
            "Additivity and full coverage do not establish causal validity, explanation faithfulness, or SOC usefulness.",
        ],
    }


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def census_receipt_matches(report, seed, alert_count, row_hash, bundle_hash, audit_hash, runner_hash):
    sources = report.get("source_artifact_sha256", {})
    return (report.get("model_seed") == seed and report.get("alerts") == alert_count
            and report.get("shared_sample_indices_sha256") == row_hash
            and report.get("census_ranking_only") is True
            and report.get("sample_selection") == "all rows routed by this seed's frozen Stage 1 gate"
            and report.get("bundle_manifest_sha256") == bundle_hash
            and sources.get("stage2_kernelshap_audit.py") == audit_hash
            and sources.get("colab_kernelshap_run.py") == runner_hash)


def main():
    if not ARCHIVE.is_file():
        raise SystemExit(f"Missing uploaded input archive: {ARCHIVE}")
    ROOT.mkdir(parents=True, exist_ok=True)
    dataset = os.environ.get("XAI_KERNELSHAP_DATASET", "nsl-kdd")
    if dataset not in ("nsl-kdd", "cicids-2017"):
        raise ValueError("XAI_KERNELSHAP_DATASET must be nsl-kdd or cicids-2017")
    prefix = "nsl" if dataset == "nsl-kdd" else "cic"
    with tarfile.open(ARCHIVE, "r:gz") as archive:
        root = ROOT.resolve()
        for member in archive.getmembers():
            target = (ROOT / member.name).resolve()
            if target != root and root not in target.parents:
                raise ValueError(f"Unsafe archive member: {member.name}")
        archive.extractall(ROOT)
    if DATA_ARCHIVE.is_file():
        with tarfile.open(DATA_ARCHIVE, "r:gz") as archive:
            root = ROOT.resolve()
            for member in archive.getmembers():
                target = (ROOT / member.name).resolve()
                if target != root and root not in target.parents:
                    raise ValueError(f"Unsafe dataset archive member: {member.name}")
            archive.extractall(ROOT)

    subprocess.run(
        [sys.executable, "-m", "pip", "install", "shap==0.50.0", "lime==0.2.0.1",
         "pytorch-tabnet==4.1.0"],
        check=True,
    )
    sys.path.insert(0, str(ROOT / "Framework"))
    from All_models import load_artifacts, load_dataset_meta
    from stage2_kernelshap_audit import choose_rows
    from threshold_audit import verify_score_manifest
    from nsl_core import paths, verify_bundle
    import numpy as np

    reference = ROOT / ".local" / "runs" / f"{prefix}-seed42"
    ref_seed = verify_bundle(reference, dataset)
    ref_paths = paths(reference, ref_seed, dataset)
    verify_score_manifest(ref_paths["prepared"], ref_paths["stage1"])
    names, normal = load_dataset_meta(ref_paths["prepared"])
    _, _, _, _, _, y = load_artifacts(ref_paths["prepared"])
    cutoff = json.loads((ref_paths["stage1"] / "threshold.json").read_text())["threshold"]
    scores = np.load(ref_paths["stage1"] / "p_attack_test.npy", allow_pickle=False)
    census = os.environ.get("XAI_KERNELSHAP_CENSUS", "0").strip().lower() in {"1", "true", "yes"}
    if census:
        rows_by_seed = {}
        reference_meta = json.loads((ref_paths["prepared"] / "meta.json").read_text())
        for seed in SEEDS:
            bundle = ROOT / ".local" / "runs" / f"{prefix}-seed{seed}"
            current_seed = verify_bundle(bundle, dataset)
            current = paths(bundle, current_seed, dataset)
            verify_score_manifest(current["prepared"], current["stage1"])
            _, _, _, _, _, current_y = load_artifacts(current["prepared"])
            current_names, current_normal = load_dataset_meta(current["prepared"])
            current_meta = json.loads((current["prepared"] / "meta.json").read_text())
            if (not np.array_equal(current_y, y) or current_names != names or current_normal != normal
                    or current_meta["feature_names"] != reference_meta["feature_names"]):
                raise ValueError("Model-seed bundles do not share the same prepared split/schema")
            current_cutoff = float(json.loads((current["stage1"] / "threshold.json").read_text())["threshold"])
            current_scores = np.load(current["stage1"] / "p_attack_test.npy", allow_pickle=False)
            routed_rows = np.flatnonzero(current_scores >= current_cutoff).tolist()
            if not routed_rows:
                raise ValueError(f"Seed {seed} gate routed no test alerts")
            rows_by_seed[seed] = (bundle, current, routed_rows)
    else:
        common_route = scores >= float(cutoff)
        for seed in SEEDS[1:]:
            bundle = ROOT / ".local" / "runs" / f"{prefix}-seed{seed}"
            current_seed = verify_bundle(bundle, dataset)
            current = paths(bundle, current_seed, dataset)
            verify_score_manifest(current["prepared"], current["stage1"])
            _, _, _, _, _, current_y = load_artifacts(current["prepared"])
            current_names, current_normal = load_dataset_meta(current["prepared"])
            current_meta = json.loads((current["prepared"] / "meta.json").read_text())
            reference_meta = json.loads((ref_paths["prepared"] / "meta.json").read_text())
            if (not np.array_equal(current_y, y) or current_names != names or current_normal != normal
                    or current_meta["feature_names"] != reference_meta["feature_names"]):
                raise ValueError("Model-seed bundles do not share the same prepared split/schema")
            current_cutoff = json.loads((current["stage1"] / "threshold.json").read_text())["threshold"]
            current_scores = np.load(current["stage1"] / "p_attack_test.npy", allow_pickle=False)
            common_route &= current_scores >= float(current_cutoff)
        rows, support = choose_rows(y, common_route.astype(float), .5, names, normal, np.random.default_rng(101), 25)
        if not support[names[normal]]["sampled"] or not all(support[name]["sampled"] for i, name in enumerate(names) if i != normal):
            raise ValueError("Fixed sample must contain benign false positives and every attack class")
        indices_file = ROOT / "shared-test-row-indices.json"
        indices_file.write_text(json.dumps(rows) + "\n")

    script = ROOT / "Framework" / "stage2_kernelshap_audit.py"
    reports = []
    for seed in SEEDS:
        if census:
            bundle, current, rows = rows_by_seed[seed]
            indices_file = ROOT / f"census-row-indices-seed{seed}.json"
            indices_file.write_text(json.dumps(rows) + "\n")
            output = ROOT / f"stage2-kernelshap-{dataset}-census-seed{seed}.json"
            if output.is_file():
                prior = json.loads(output.read_text())
                expected = (sha256(bundle / "bundle.json"),
                            sha256(ROOT / "Framework" / "stage2_kernelshap_audit.py"),
                            sha256(ROOT / "scripts" / "colab_kernelshap_run.py"))
                row_hash = hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
                if census_receipt_matches(prior, seed, len(rows), row_hash, *expected):
                    reports.append(prior)
                    print(json.dumps({"seed": seed, "status": "verified receipt reused", "alerts": len(rows)}), flush=True)
                    continue
                raise ValueError(f"Existing census receipt for seed {seed} does not match current gate/bundle")
        else:
            bundle = ROOT / ".local" / "runs" / f"{prefix}-seed{seed}"
            output = ROOT / f"stage2-kernelshap-{dataset}-stratified-seed{seed}.json"
        sys.argv = [str(script), "--bundle", str(bundle), "--out", str(output),
                    "--dataset", dataset, "--device", "cuda", "--attacks-per-true-class", "25",
                    "--row-indices-file", str(indices_file)]
        if census:
            sys.argv.append("--census-ranking")
        runpy.run_path(script, run_name="__main__")
        reports.append(json.loads(output.read_text()))
        print(json.dumps({"seed": seed, "status": "complete", "alerts": reports[-1]["alerts"]}), flush=True)
        import gc, torch
        gc.collect()
        torch.cuda.empty_cache()
    summary_path = ROOT / f"stage2-kernelshap-{dataset}-{'census' if census else 'stratified'}-multiseed.json"
    aggregate = aggregate_census_reports(reports) if census else aggregate_seed_reports(reports)
    summary_path.write_text(json.dumps(aggregate, indent=2) + "\n")
    print(json.dumps({"output": str(summary_path), "model_seeds": SEEDS,
                      "alerts_per_seed": (aggregate["alerts_by_seed"] if census else reports[0]["alerts"]),
                      "shared_rows_sha256": None if census else reports[0]["shared_sample_indices_sha256"],
                      "runtime_by_seed": aggregate.get("runtime_by_seed") if census else reports[0]["runtime"]}))


if __name__ == "__main__":
    main()
