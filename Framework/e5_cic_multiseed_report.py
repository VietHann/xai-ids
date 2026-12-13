"""Validate and aggregate full CICIDS-2017 E5 census receipts across seeds."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics

import numpy as np

SEEDS = (42, 43, 44, 45, 46)
N_ROWS = 277776
SHARD_ROWS = 2048
E5_CODE = ("e5_full_nsl.py", "e5_explain_alerts.py", "e3_matched_fpr.py", "tabnet_model.py")
CLASSES = ("BENIGN", "DoS/DDoS", "PortScan", "Brute Force", "Web Attack", "Bot", "Infiltration")
ATTACK_CLASSES = CLASSES[1:]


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
    expected = [(start, min(start + shard_rows, rows)) for start in range(0, rows, shard_rows)]
    if len(expected) != summary.get("shards"):
        raise ValueError("Summary shard count does not match configured row coverage")
    lime_r2, lime_ms, counts = [], [], {}
    n_alerts, max_shap = 0, 0.0
    for start, stop in expected:
        path = work / f"shard-{start:05d}.json"
        if not path.is_file():
            raise ValueError(f"Missing E5 shard receipt: {path.name}")
        report = load_json(path)
        n, r2 = report.get("routed"), report.get("lime_r2_sorted")
        times, na = report.get("lime_ms_sorted"), report.get("lime_r2_na")
        class_counts = report.get("predicted_class_counts")
        if (report.get("start") != start or report.get("stop") != stop
            or report.get("explained") != n or not isinstance(n, int) or n < 0
            or len(times) != n or len(r2) + na != n or na < 0
            or sum(class_counts.values()) != n
            or not np.isfinite(r2).all() or not np.isfinite(times).all()
            or any(value < 0 for value in times)):
            raise ValueError(f"E5 shard does not reconcile: {path.name}")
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
        expected_stats = explanation_stats(values)
        actual = summary.get(key, {})
        if expected_stats["n"] != actual.get("n") or any(
                not close(expected_stats[k], actual.get(k)) for k in ("mean", "p50", "p95")):
            raise ValueError(f"{key} summary does not match per-alert shard receipts")
    if manifest.get("rows") != rows or manifest.get("routed") != routed:
        raise ValueError("E5 manifest does not match full test coverage")
    return len(expected)


def class_summaries(evaluations):
    output = {}
    for i, name in enumerate(CLASSES):
        precision, recall, f1, missed, supports = [], [], [], [], []
        for result in evaluations:
            cm, classes = result["confusion"], result["classes"]
            if tuple(result["class_names"]) != CLASSES or len(cm) != len(CLASSES) or any(len(r) != len(CLASSES) for r in cm):
                raise ValueError("Invalid CICIDS end-to-end confusion matrix")
            if classes[name]["support"] != sum(cm[i]):
                raise ValueError(f"Per-class support does not match confusion matrix: {name}")
            tp = cm[i][i]
            predicted = sum(cm[row][i] for row in range(len(CLASSES)))
            precision.append(tp / predicted if predicted else 0.0)
            recall.append(float(classes[name]["recall"]))
            f1.append(float(classes[name]["f1"]))
            supports.append(int(classes[name]["support"]))
            if name in ATTACK_CLASSES:
                missed.append(int(classes[name]["missed_at_gate"]))
        if len(set(supports)) != 1:
            raise ValueError(f"Test support changed across seeds: {name}")
        output[name] = {"support": supports[0], "precision": distribution(precision),
                        "recall": distribution(recall), "f1": distribution(f1),
                        "missed_at_gate": distribution(missed) if missed else None}
    return output


def confusion_summary(evaluations):
    return {true: {pred: distribution([row["confusion"][i][j] for row in evaluations])
                   for j, pred in enumerate(CLASSES)}
            for i, true in enumerate(CLASSES)}


def build_report(run_root, e1_root, *, seeds=SEEDS, expected_rows=N_ROWS,
                 shard_rows=SHARD_ROWS, code_dir=None):
    run_root, e1_root = Path(run_root), Path(e1_root)
    code_dir = Path(code_dir) if code_dir else Path(__file__).resolve().parent
    current_code = {name: sha256(code_dir / name) for name in E5_CODE}
    details, evaluations, manifests = [], [], []
    source_sha, prepared_sha = None, None
    for seed in seeds:
        bundle_path = run_root / f"cic-seed{seed}" / "bundle.json"
        work = run_root / f"e5-full-cicids-seed{seed}"
        evaluation_path = run_root / f"cic-seed{seed}" / "evaluation.json"
        e1_path = e1_root / "cicids-2017" / "lgbm" / f"seed{seed}.json"
        bundle, manifest = load_json(bundle_path), load_json(work / "manifest.json")
        summary, evaluation, e1 = load_json(work / "full-summary.json"), load_json(evaluation_path), load_json(e1_path)
        test_eval = evaluation["results"]["two_tabnet"]["test"]
        threshold = evaluation["results"]["two_tabnet"]["threshold"]
        gate = test_eval["gate"]
        prepared = {key.removeprefix("prepared/"): value for key, value in bundle["files"].items()
                    if key.startswith("prepared/")}
        if bundle.get("seed") != seed or evaluation.get("seed") != seed or summary.get("model_seed") != seed or e1.get("seed") != seed:
            raise ValueError(f"Seed identity mismatch at seed {seed}")
        if tuple(evaluation["classes"]) != CLASSES:
            raise ValueError("CICIDS stage-two class order differs from frozen metadata")
        if e1.get("data_sha256") != prepared:
            raise ValueError(f"E1 and Core prepared data differ at seed {seed}")
        if (not close(e1["threshold"]["threshold"], threshold["threshold"])
            or not close(e1["threshold"]["val_fpr"], threshold["val_fpr"])
            or not close(e1["threshold"]["val_fnr"], threshold["val_fnr"])):
            raise ValueError(f"E1 and Core validation threshold differs at seed {seed}")
        for key in ("n_normal", "n_attack", "tn", "fp", "fn", "tp", "alerts"):
            if e1["test"].get(key) != gate.get(key):
                raise ValueError(f"E1 and Core test gate counts differ at seed {seed}: {key}")
        for key in ("fpr", "fnr", "recall", "precision", "roc_auc", "average_precision"):
            if not close(e1["test"][key], gate[key]):
                raise ValueError(f"E1 and Core gate metric differs at seed {seed}: {key}")
        for name, receipt in e1["test"]["attack_classes"].items():
            if test_eval["classes"][name]["support"] != receipt["support"] or test_eval["classes"][name]["missed_at_gate"] != receipt["fn"]:
                raise ValueError(f"E1 per-class gate counts differ at seed {seed}: {name}")
        if manifest.get("bundle_sha256") != sha256(bundle_path):
            raise ValueError(f"E5 manifest does not identify Core bundle at seed {seed}")
        if manifest.get("code_sha256") != current_code:
            raise ValueError(f"E5 code hash differs from current runner at seed {seed}")
        if manifest.get("source_sha256") != bundle.get("source_sha256"):
            raise ValueError(f"E5 source differs from Core bundle at seed {seed}")
        if source_sha is None:
            source_sha, prepared_sha = bundle["source_sha256"], prepared
        elif bundle["source_sha256"] != source_sha or prepared != prepared_sha:
            raise ValueError("Seed bundles do not share the same trusted data split")
        rows, routed = expected_rows, gate["alerts"]
        cm = test_eval["confusion"]
        if sum(map(sum, cm)) != rows or gate["n_normal"] + gate["n_attack"] != rows:
            raise ValueError(f"Core test evaluation does not cover every row at seed {seed}")
        if summary.get("input_rows") != rows or summary.get("routed") != routed or summary.get("explained") != routed or not close(summary.get("threshold"), threshold["threshold"]):
            raise ValueError(f"E5 summary does not match Core evaluation at seed {seed}")
        n_shards = validate_shards(work, manifest, summary, rows, shard_rows, routed)
        evaluations.append({**test_eval, "class_names": evaluation["classes"]})
        manifests.append(manifest)
        details.append({
            "seed": seed, "provenance_status": "verified-current-manifest",
            "bundle_json_sha256": sha256(bundle_path), "e5_manifest_sha256": sha256(work / "manifest.json"),
            "summary_sha256": sha256(work / "full-summary.json"), "e5_code_sha256": current_code,
            "input_rows": rows, "routed": routed, "explained": summary["explained"],
            "predicted_attack_class_counts": summary["predicted_attack_class_counts"],
            "stage1_gate_test": gate,
            "end_to_end_test": {key: test_eval[key] for key in ("multiclass_macro_f1", "multiclass_mcc", "wrong_attack_type")},
            "test_confusion_matrix": cm, "per_class_test": {name: test_eval["classes"][name] for name in CLASSES},
            "lime_r2": summary["lime_r2"], "lime_per_alert_ms": summary["lime_per_alert_ms"],
            "lime_r2_na": summary["lime_r2_na"], "max_treeshap_additivity_error": summary["max_treeshap_additivity_error"],
            "measured_shard_seconds": summary["measured_shard_seconds"], "shards_revalidated": n_shards,
            "versions": summary["versions"],
        })
    # Threshold and routed-alert count are learned per model seed; they must
    # match that seed's E1/Core receipt, but are expected to vary across seeds.
    variable_per_seed = ("seed", "bundle_sha256", "threshold", "routed")
    baseline = {k: v for k, v in manifests[0].items() if k not in variable_per_seed}
    if any({k: v for k, v in row.items() if k not in variable_per_seed} != baseline for row in manifests[1:]):
        raise ValueError("E5 settings or runtime differ across seeds")
    metric = lambda rows, name: distribution([row[name] for row in rows])
    xai = {name: distribution([row[field][stat] for row in details])
           for name, field, stat in (("lime_r2_mean", "lime_r2", "mean"), ("lime_r2_p50", "lime_r2", "p50"),
                                    ("lime_r2_p95", "lime_r2", "p95"), ("lime_ms_mean", "lime_per_alert_ms", "mean"),
                                    ("lime_ms_p50", "lime_per_alert_ms", "p50"), ("lime_ms_p95", "lime_per_alert_ms", "p95"))}
    return {
        "schema_version": 1, "dataset": "CICIDS-2017",
        "scope": "full E5 census per seed, all routed alerts on frozen deduplicated row split",
        "seeds": list(seeds), "method": {"gate": "Stage 1 LightGBM, threshold selected on validation at max FPR 0.01",
            "stage2": "TabNet with k-Means SMOTE; independently trained Core bundle per seed",
            "explainers": ["Stage 1 path-dependent TreeSHAP raw margin", "Stage 1 masks", "Stage 2 LIME for predicted attack class"],
            "background_rows": 512, "top_k": 8, "lime_samples_per_alert": 500,
            "shard_rows": shard_rows, "threads": manifests[0]["threads"], "lime_seed_rule": "model seed + shard start row"},
        "source_sha256": source_sha, "prepared_sha256": prepared_sha,
        "coverage": {"rows_per_seed": expected_rows, "routed_alerts_per_seed": {str(r["seed"]): r["routed"] for r in details},
                     "explained_alerts_per_seed": {str(r["seed"]): r["explained"] for r in details},
                     "aggregate_rows": expected_rows * len(details), "aggregate_alerts": sum(r["explained"] for r in details)},
        "seeds_detail": details,
        "across_seed_summary": {
            "stage1_gate_test": {key: metric([r["stage1_gate_test"] for r in details], key) for key in ("fpr", "fnr", "precision", "roc_auc", "average_precision")},
            "end_to_end_test": {key: metric([r["end_to_end_test"] for r in details], key) for key in ("multiclass_macro_f1", "multiclass_mcc")},
            "lime_across_seed_statistics": xai, "per_class_test": class_summaries(evaluations),
            "confusion_matrix_test": confusion_summary(evaluations)},
        "max_shap_additivity_error": max(r["max_treeshap_additivity_error"] for r in details),
        "all_lime_r2_finite": all(r["lime_r2_na"] == 0 for r in details),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--e1-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = build_report(args.run_root, args.e1_root)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temp = args.out.with_suffix(args.out.suffix + ".tmp")
    temp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(args.out)
    print(f"Validated {len(result['seeds'])} full E5 runs: {result['coverage']['aggregate_alerts']} explanations")


if __name__ == "__main__":
    main()
