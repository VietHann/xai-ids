"""Run the locked NSL-KDD Stage 2 KernelSHAP audit on a Colab GPU VM."""
import json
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
        bundle = ROOT / ".local" / "runs" / f"{prefix}-seed{seed}"
        output = ROOT / f"stage2-kernelshap-{dataset}-stratified-seed{seed}.json"
        sys.argv = [str(script), "--bundle", str(bundle), "--out", str(output),
                    "--dataset", dataset, "--device", "cuda", "--attacks-per-true-class", "25",
                    "--row-indices-file", str(indices_file)]
        runpy.run_path(script, run_name="__main__")
        reports.append(json.loads(output.read_text()))
        import gc, torch
        gc.collect()
        torch.cuda.empty_cache()
    summary_path = ROOT / f"stage2-kernelshap-{dataset}-stratified-multiseed.json"
    summary_path.write_text(json.dumps(aggregate_seed_reports(reports), indent=2) + "\n")
    print(json.dumps({"output": str(summary_path), "model_seeds": SEEDS,
                      "alerts_per_seed": reports[0]["alerts"],
                      "shared_rows_sha256": reports[0]["shared_sample_indices_sha256"],
                      "runtime": reports[0]["runtime"]}))


if __name__ == "__main__":
    main()
