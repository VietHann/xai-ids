"""Validate and aggregate full NSL-KDD E5 census receipts across model seeds."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics

import numpy as np

SEEDS = (42, 43, 44, 45, 46)
N_ROWS = 22544
SHARD_ROWS = 256
N_ALERTS = 11392
E5_CODE = ("e5_full_nsl.py", "e5_explain_alerts.py", "e3_matched_fpr.py", "tabnet_model.py")
CLASSES = ("Normal", "DoS", "Probe", "R2L", "U2R")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def close(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-14)


def distribution(values):
    values = [float(v) for v in values]
    if not values:
        raise ValueError("Cannot summarize an empty seed metric")
    return {"mean": statistics.mean(values),
            "sample_sd": statistics.stdev(values) if len(values) > 1 else 0.0,
            "min": min(values), "max": max(values)}


def explanation_stats(values):
    values = np.asarray(values, dtype=np.float64)
    if values.ndim != 1 or len(values) == 0 or not np.isfinite(values).all():
        raise ValueError("Expected finite per-alert values")
    return {"n": int(len(values)), "mean": float(values.mean()),
            "p50": float(np.percentile(values, 50)),
            "p95": float(np.percentile(values, 95))}


def validate_shards(work, manifest, summary, rows, shard_rows, routed):
    reports = []
    expected_ranges = [(start, min(start + shard_rows, rows)) for start in range(0, rows, shard_rows)]
    if len(expected_ranges) != summary.get("shards"):
        raise ValueError("Summary shard count does not match the configured row coverage")
    lime_r2, lime_ms = [], []
    counts = {}
    n_alerts = 0
    max_shap = 0.0
    for start, stop in expected_ranges:
        path = work / f"shard-{start:05d}.json"
        if not path.is_file():
            raise ValueError(f"Missing E5 shard receipt: {path.name}")
        report = load_json(path)
        n = report.get("routed")
        r2 = report.get("lime_r2_sorted")
        times = report.get("lime_ms_sorted")
        na = report.get("lime_r2_na")
        class_counts = report.get("predicted_class_counts")
        if (report.get("start") != start or report.get("stop") != stop
            or report.get("explained") != n or not isinstance(n, int) or n < 0
            or len(times) != n or len(r2) + na != n or na < 0
            or sum(class_counts.values()) != n
            or not np.isfinite(r2).all() or not np.isfinite(times).all()
            or any(value < 0 for value in times)):
            raise ValueError(f"E5 shard does not reconcile: {path.name}")
        reports.append(report)
        n_alerts += n
        lime_r2.extend(r2)
        lime_ms.extend(times)
        max_shap = max(max_shap, float(report["max_shap_error"]))
        for label, count in class_counts.items():
            counts[label] = counts.get(label, 0) + int(count)
    if n_alerts != routed or summary.get("routed") != routed or summary.get("explained") != routed:
        raise ValueError("E5 route/explanation total does not match the trusted gate")
    if summary.get("input_rows") != rows or summary.get("lime_r2_na") != 0:
        raise ValueError("E5 full summary has incomplete rows or missing LIME R-squared values")
    if counts != summary.get("predicted_attack_class_counts"):
        raise ValueError("Per-class prediction totals do not reconcile")
    if not close(max_shap, summary.get("max_treeshap_additivity_error")):
        raise ValueError("TreeSHAP additivity summary does not match shard receipts")
    for key, values in (("lime_r2", lime_r2), ("lime_per_alert_ms", lime_ms)):
        expected = explanation_stats(values)
        actual = summary.get(key, {})
        if expected["n"] != actual.get("n") or any(not close(expected[k], actual.get(k)) for k in ("mean", "p50", "p95")):
            raise ValueError(f"{key} summary does not match per-alert shard receipts")
    if manifest.get("rows") != rows or manifest.get("routed") != routed:
        raise ValueError("E5 manifest does not match full test coverage")
    return reports


def per_class_summary(evaluations):
    names = evaluations[0]["class_names"]
    if tuple(names) != CLASSES:
        raise ValueError("NSL class order differs from the frozen dataset metadata")
    output = {}
    for index, name in enumerate(names):
        precisions, recalls, f1s, missed = [], [], [], []
        supports = []
        for result in evaluations:
            cm = result["confusion"]
            classes = result["classes"]
            if tuple(result["class_names"]) != CLASSES or tuple(classes) != CLASSES or len(cm) != len(CLASSES) or any(len(row) != len(CLASSES) for row in cm):
                raise ValueError("Invalid end-to-end confusion matrix")
            row_support = sum(cm[index])
            if classes[name]["support"] != row_support:
                raise ValueError("Per-class support does not match confusion matrix")
            tp = cm[index][index]
            predicted = sum(cm[row][index] for row in range(len(CLASSES)))
            precisions.append(tp / predicted if predicted else 0.0)
            recalls.append(float(classes[name]["recall"]))
            f1s.append(float(classes[name]["f1"]))
            supports.append(int(classes[name]["support"]))
            missed.append(0 if index == 0 else int(cm[index][0]))
        if len(set(supports)) != 1:
            raise ValueError("Test support changed across seeds")
        output[name] = {"support": supports[0], "precision": distribution(precisions),
                        "recall": distribution(recalls), "f1": distribution(f1s),
                        "missed_at_gate": None if index == 0 else distribution(missed)}
    return output


def confusion_summary(evaluations):
    if not evaluations:
        raise ValueError("Cannot summarize missing confusion matrices")
    matrices = [row["confusion"] for row in evaluations]
    result = {}
    for i, true_label in enumerate(CLASSES):
        result[true_label] = {}
        for j, predicted_label in enumerate(CLASSES):
            result[true_label][predicted_label] = distribution([matrix[i][j] for matrix in matrices])
    return result


def build_report(run_root, e1_root, *, seeds=SEEDS, expected_rows=N_ROWS,
                 expected_alerts=N_ALERTS, shard_rows=SHARD_ROWS, code_dir=None):
    run_root, e1_root = Path(run_root), Path(e1_root)
    code_dir = Path(code_dir) if code_dir else Path(__file__).resolve().parent
    current_code = {name: sha256(code_dir / name) for name in E5_CODE}
    detail, evaluations, source_sha, prepared_sha = [], [], None, None
    manifests = []
    for seed in seeds:
        bundle_path = run_root / f"nsl-seed{seed}" / "bundle.json"
        work = run_root / f"e5-full-nsl-seed{seed}"
        evaluation_path = run_root / f"nsl-seed{seed}" / "evaluation.json"
        e1_path = e1_root / "nsl-kdd" / "lgbm" / f"seed{seed}.json"
        bundle = load_json(bundle_path)
        manifest = load_json(work / "manifest.json")
        summary = load_json(work / "full-summary.json")
        evaluation = load_json(evaluation_path)
        e1 = load_json(e1_path)
        test_eval = evaluation["results"]["two_tabnet"]["test"]
        threshold = evaluation["results"]["two_tabnet"]["threshold"]
        prepared = {key.removeprefix("prepared/"): value for key, value in bundle["files"].items()
                    if key.startswith("prepared/")}
        if bundle.get("seed") != seed or evaluation.get("seed") != seed or summary.get("model_seed") != seed:
            raise ValueError(f"Seed identity mismatch at seed {seed}")
        if e1.get("seed") != seed or e1.get("data_sha256") != prepared:
            raise ValueError(f"E1 and Core prepared data differ at seed {seed}")
        if (not close(e1["threshold"]["threshold"], threshold["threshold"])
            or not close(e1["threshold"]["val_fpr"], threshold["val_fpr"])
            or not close(e1["threshold"]["val_fnr"], threshold["val_fnr"])):
            raise ValueError(f"E1 and Core validation threshold receipt differs at seed {seed}")
        for key in ("n_normal", "n_attack", "tn", "fp", "fn", "tp", "alerts"):
            if e1["test"].get(key) != test_eval["gate"].get(key):
                raise ValueError(f"E1 and Core test gate counts differ at seed {seed}: {key}")
        for key in ("fpr", "fnr", "recall", "precision", "roc_auc", "average_precision"):
            if not close(e1["test"][key], test_eval["gate"][key]):
                raise ValueError(f"E1 and Core test gate metrics differ at seed {seed}: {key}")
        for name, receipt in e1["test"]["attack_classes"].items():
            if (test_eval["classes"][name]["support"] != receipt["support"]
                or test_eval["classes"][name]["missed_at_gate"] != receipt["fn"]):
                raise ValueError(f"E1 per-class gate counts differ at seed {seed}: {name}")
        if manifest.get("bundle_sha256") != sha256(bundle_path):
            raise ValueError(f"E5 manifest does not identify the Core bundle at seed {seed}")
        if manifest.get("code_sha256") != current_code:
            raise ValueError(f"E5 code hash differs from current runner at seed {seed}")
        if manifest.get("source_sha256") != bundle.get("source_sha256"):
            raise ValueError(f"E5 input source differs from the Core bundle at seed {seed}")
        if source_sha is None:
            source_sha, prepared_sha = bundle["source_sha256"], prepared
        elif bundle["source_sha256"] != source_sha or prepared != prepared_sha:
            raise ValueError("The seed bundles do not share the same trusted data split")
        routed = test_eval["gate"]["alerts"]
        rows = expected_rows
        confusion_rows = test_eval["confusion"]
        if (sum(sum(row) for row in confusion_rows) != rows
            or test_eval["gate"]["n_normal"] + test_eval["gate"]["n_attack"] != rows
            or sum(test_eval["gate"][key] for key in ("tn", "fp", "fn", "tp")) != rows):
            raise ValueError(f"Core test evaluation does not cover all rows at seed {seed}")
        if (summary.get("input_rows") != rows or summary.get("routed") != routed
            or summary.get("explained") != routed or summary.get("threshold") != threshold["threshold"]):
            raise ValueError(f"E5 summary does not match Core evaluation at seed {seed}")
        if expected_alerts is not None and routed != expected_alerts:
            raise ValueError(f"Unexpected frozen gate alert count at seed {seed}")
        shards = validate_shards(work, manifest, summary, rows, shard_rows, routed)
        evaluation_test = {**test_eval, "class_names": evaluation["classes"]}
        evaluations.append(evaluation_test)
        manifests.append(manifest)
        detail.append({
            "seed": seed, "provenance_status": "verified-current-manifest",
            "bundle_json_sha256": sha256(bundle_path), "e5_manifest_sha256": sha256(work / "manifest.json"),
            "summary_sha256": sha256(work / "full-summary.json"), "e5_code_sha256": current_code,
            "input_rows": rows, "routed": routed, "explained": summary["explained"],
            "predicted_attack_class_counts": summary["predicted_attack_class_counts"],
            "stage1_gate_test": test_eval["gate"],
            "end_to_end_test": {"multiclass_macro_f1": test_eval["multiclass_macro_f1"],
                            "multiclass_mcc": test_eval["multiclass_mcc"],
                            "wrong_attack_type": test_eval["wrong_attack_type"]},
            "test_confusion_matrix": test_eval["confusion"],
            "per_class_test": {name: test_eval["classes"][name] for name in CLASSES},
            "lime_r2": summary["lime_r2"], "lime_per_alert_ms": summary["lime_per_alert_ms"],
            "lime_r2_na": summary["lime_r2_na"],
            "max_treeshap_additivity_error": summary["max_treeshap_additivity_error"],
            "measured_shard_seconds": summary["measured_shard_seconds"],
            "shards_revalidated": len(shards), "versions": summary["versions"],
        })
    if not detail:
        raise ValueError("No E5 seed runs provided")
    baseline_settings = {k: v for k, v in manifests[0].items() if k not in ("seed", "bundle_sha256")}
    if any({k: v for k, v in row.items() if k not in ("seed", "bundle_sha256")} != baseline_settings
           for row in manifests[1:]):
        raise ValueError("E5 settings or runtime differ across seeds")
    total_rows = sum(row["input_rows"] for row in detail)
    total_alerts = sum(row["explained"] for row in detail)
    stage1 = {metric: distribution([row["stage1_gate_test"][metric] for row in detail])
              for metric in ("fpr", "fnr", "precision", "roc_auc", "average_precision")}
    end_to_end = {metric: distribution([row["end_to_end_test"][metric] for row in detail])
              for metric in ("multiclass_macro_f1", "multiclass_mcc")}
    xai = {}
    for metric, field, stat_key in (("lime_r2_mean", "lime_r2", "mean"),
                                    ("lime_r2_p50", "lime_r2", "p50"),
                                    ("lime_r2_p95", "lime_r2", "p95"),
                                    ("lime_ms_mean", "lime_per_alert_ms", "mean"),
                                    ("lime_ms_p50", "lime_per_alert_ms", "p50"),
                                    ("lime_ms_p95", "lime_per_alert_ms", "p95")):
        xai[metric] = distribution([row[field][stat_key] for row in detail])
    class_eval = per_class_summary(evaluations)
    return {
        "schema_version": 2, "dataset": "NSL-KDD",
        "scope": "full E5 census per seed, all routed alerts on official KDDTest+",
        "seeds": list(seeds),
        "method": {"gate": "Stage 1 LightGBM, threshold selected on validation at max FPR 0.01",
                   "stage2": "TabNet with k-Means SMOTE; independently trained Core bundle per seed",
                   "explainers": ["Stage 1 path-dependent TreeSHAP raw margin", "Stage 1 masks",
                                  "Stage 2 LIME for predicted attack class"],
                   "background_rows": 512, "top_k": 8, "lime_samples_per_alert": 500,
                   "shard_rows": shard_rows, "threads": manifests[0]["threads"],
                   "lime_seed_rule": "model seed + shard start row"},
        "source_sha256": source_sha, "prepared_sha256": prepared_sha,
        "coverage": {"rows_per_seed": expected_rows,
                     "routed_alerts_per_seed": detail[0]["routed"],
                     "explained_alerts_per_seed": detail[0]["explained"],
                     "aggregate_rows": total_rows, "aggregate_alerts": total_alerts},
        "seeds_detail": detail,
        "across_seed_summary": {"stage1_gate_test": stage1, "end_to_end_test": end_to_end,
                                "lime_across_seed_statistics": xai,
                                "per_class_test": class_eval,
                                "confusion_matrix_test": confusion_summary(evaluations)},
        "max_shap_additivity_error": max(row["max_treeshap_additivity_error"] for row in detail),
        "all_lime_r2_finite": all(row["lime_r2_na"] == 0 for row in detail),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-root", type=Path, required=True,
                   help="Directory containing nsl-seed42..46 and e5-full-nsl-seed42..46")
    p.add_argument("--e1-root", type=Path, required=True,
                   help="E1 receipts root containing nsl-kdd/lgbm/seed42..46.json")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    result = build_report(args.run_root, args.e1_root)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temp = args.out.with_suffix(args.out.suffix + ".tmp")
    temp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(args.out)
    print(f"Validated {len(result['seeds'])} full E5 runs: {result['coverage']['aggregate_alerts']} explanations")


if __name__ == "__main__":
    main()
