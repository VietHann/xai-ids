"""Full Stage 1 TreeSHAP + LIME census on routed alerts for E1 NSL/CICIDS seeds."""
import argparse
import fcntl
import gzip
import html
from importlib.metadata import version
import json
import os
from pathlib import Path
import random
import statistics
from time import perf_counter

import numpy as np

from All_models import build_and_train_model, load_artifacts, load_dataset_meta
from e1_stage1_bench import attack_metrics, report_metrics, scores
from e5_explain_alerts import shap_margin_parts, top_weights
from e5_stage1_lime import Stage1LimeExplainer, select_execution_seeds
from threshold_audit import file_sha256, select_threshold

DATASETS = {"nsl-kdd": "NSL-KDD", "cicids-2017": "CICIDS-2017"}
E1_FIELDS = ("threshold", "val_fpr", "val_fnr", "max_fpr")
METRICS = ("fpr", "fnr", "f1", "roc_auc", "average_precision")
ARTIFACTS = ("meta.json", "X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl",
             "X_test.pkl", "Y_test.pkl")


def write_json(path, value):
    path = Path(path)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temp, path)


def near(actual, expected, label):
    if actual is None or expected is None:
        if actual is expected:
            return
        raise ValueError(f"E1 parity failure {label}: {actual} != {expected}")
    if not np.isclose(actual, expected, rtol=1e-9, atol=1e-12):
        raise ValueError(f"E1 parity failure {label}: {actual} != {expected}")


def mean_sd(values):
    return {"mean": statistics.mean(values),
            "sd": statistics.stdev(values) if len(values) > 1 else None}


def distribution(values):
    values = np.asarray(values, dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError("Expected finite per-alert measurements")
    if not len(values):
        return {"count": 0, "mean": None, "p50": None, "p95": None}
    return {"count": int(len(values)), "mean": float(values.mean()),
            "p50": float(np.percentile(values, 50)), "p95": float(np.percentile(values, 95))}


def class_coverage(y, p, threshold, names, normal):
    out = {}
    routed = p >= threshold
    for class_id, label in enumerate(names):
        mask = y == class_id
        support = int(mask.sum())
        count = int(np.count_nonzero(mask & routed))
        out[label] = {"support": support, "routed": count,
                      "missed": None if class_id == normal else support - count,
                      "fnr": None if class_id == normal or not support else (support - count) / support}
    return out


def global_rows(names, features, counts, abs_sums, signed_sums):
    output = {}
    for name in names:
        n = counts[name]
        order = np.argsort(-abs_sums[name], kind="stable")
        output[name] = {
            "routed_support": n,
            "ranking": ([{"feature": features[j],
                           "mean_abs_shap": float(abs_sums[name][j] / n),
                           "mean_signed_shap": float(signed_sums[name][j] / n)}
                          for j in order] if n else []),
        }
    return output


def run_seed(args, seed, data, names, normal, arrays, out, expected, manifest_hash):
    import shap

    x_train, x_val, x_test, y_train_raw, y_val_raw, y_test_raw = arrays
    y_train = (np.asarray(y_train_raw) != normal).astype(np.int8)
    y_val = (np.asarray(y_val_raw) != normal).astype(np.int8)
    y_test_raw = np.asarray(y_test_raw)
    y_test = (y_test_raw != normal).astype(np.int8)
    if any(np.unique(y).size != 2 for y in (y_train, y_val, y_test)):
        raise ValueError("Each E1 split must include Normal and Attack")

    seed_dir = out / f"seed{seed}"
    receipt_path = seed_dir / "summary.json"
    alert_path = seed_dir / "alerts.jsonl.gz"
    if receipt_path.is_file() and alert_path.is_file():
        previous = json.loads(receipt_path.read_text(encoding="utf-8"))
        if (previous.get("manifest_sha256") != manifest_hash
                or previous.get("alerts_sha256") != file_sha256(alert_path)):
            raise ValueError(f"Completed E5 receipt mismatch for seed {seed}")
        return previous
    seed_dir.mkdir(parents=True, exist_ok=True)

    random.seed(seed)
    np.random.seed(seed)
    model, model_name, train_info, train_seconds = build_and_train_model(
        "lgbm", x_train, y_train, x_val, y_val, n_classes=2, seed=seed,
        max_epochs=args.max_epochs, patience=args.patience)
    if model_name != "lgbm":
        raise ValueError(f"Expected LightGBM, received {model_name}")
    p_val = scores(model, model_name, x_val)
    threshold_report = select_threshold(y_val, p_val, args.max_fpr)
    for key in E1_FIELDS:
        near(threshold_report[key], expected["threshold"][key], f"seed{seed}.threshold.{key}")
    validation = report_metrics(y_val, p_val, threshold_report["threshold"])
    for key in METRICS:
        near(validation[key], expected["validation"][key], f"seed{seed}.validation.{key}")

    # Bind exact split artifacts before computing or publishing any test explanations.
    for name in ARTIFACTS:
        if file_sha256(data / name) != expected["data_sha256"][name]:
            raise ValueError(f"Prepared E1 input hash mismatch for seed {seed}: {name}")
    p_test = scores(model, model_name, x_test)
    test_metrics = report_metrics(y_test, p_test, threshold_report["threshold"])
    for key in METRICS:
        near(test_metrics[key], expected["test"][key], f"seed{seed}.test.{key}")
    actual_classes = attack_metrics(y_test_raw, names, normal, p_test, threshold_report["threshold"])
    for label, row in actual_classes.items():
        for key in ("support", "fn", "fnr", "recall"):
            near(row[key], expected["test"]["attack_classes"][label][key],
                 f"seed{seed}.test.attack_classes.{label}.{key}")

    features = list(x_test.columns)
    if len(features) != len(set(features)) or not np.isfinite(p_test).all():
        raise ValueError("Invalid E1 feature schema or non-finite scores")
    tree = shap.TreeExplainer(model.booster_, model_output="raw",
                              feature_perturbation="tree_path_dependent")
    counts = {name: 0 for name in names}
    abs_sums = {name: np.zeros(len(features), dtype=np.float64) for name in names}
    signed_sums = {name: np.zeros(len(features), dtype=np.float64) for name in names}
    examples = {}
    max_additivity_error = 0.0
    explained = 0
    xai_seconds = 0.0
    meta = json.loads((data / "meta.json").read_text(encoding="utf-8"))
    background_ids = np.sort(np.random.default_rng(seed).choice(
        len(x_train), min(args.background_rows, len(x_train)), replace=False))
    background = x_train.iloc[background_ids]
    lime = Stage1LimeExplainer(
        args.dataset, meta, x_train, model, seed, background=background,
    )
    lime_r2 = []
    lime_ms = []
    lime_r2_by_class = {name: [] for name in names}
    temp_path = seed_dir / "alerts.jsonl.gz.tmp"
    with gzip.open(temp_path, "wt", encoding="utf-8", newline="") as stream:
        for start in range(0, len(x_test), args.batch_rows):
            stop = min(start + args.batch_rows, len(x_test))
            block = x_test.iloc[start:stop]
            routed = p_test[start:stop] >= threshold_report["threshold"]
            positions = np.flatnonzero(routed)
            if not len(positions):
                continue
            flagged = block.iloc[positions]
            true_ids = y_test_raw[start:stop][positions]
            begin = perf_counter()
            raw_values = tree.shap_values(flagged, check_additivity=True)
            margins = model.booster_.predict(flagged, raw_score=True)
            values, base, margins, errors = shap_margin_parts(
                raw_values, tree.expected_value, margins, len(features))
            xai_seconds += perf_counter() - begin
            max_additivity_error = max(max_additivity_error, float(errors.max(initial=0.0)))
            for class_id, class_name in enumerate(names):
                selected = true_ids == class_id
                if selected.any():
                    selected_values = values[selected]
                    counts[class_name] += int(selected.sum())
                    abs_sums[class_name] += np.abs(selected_values).sum(axis=0)
                    signed_sums[class_name] += selected_values.sum(axis=0)
            for local_ix, shap_row, margin, error, class_id in zip(
                    positions, values, margins, errors, true_ids):
                row_ix = start + int(local_ix)
                feature_values = x_test.iloc[row_ix].to_numpy(dtype=np.float64)
                top, top_ids = top_weights(features, shap_row, args.top_k)
                for item, feature_ix in zip(top, top_ids):
                    item["transformed_value"] = float(feature_values[feature_ix])
                lime_result = lime.explain(
                    feature_values, float(p_test[row_ix]), top_k=args.top_k,
                    samples=args.lime_samples,
                )
                lime_r2.append(lime_result["surrogate_r2"])
                lime_ms.append(lime_result["latency_ms"])
                lime_r2_by_class[names[int(class_id)]].append(lime_result["surrogate_r2"])
                record = {
                    "alert_id": f"{args.dataset}-e1-test-seed{seed}-row{row_ix}",
                    "input_row_index": row_ix,
                    "true_class": names[int(class_id)],
                    "stage1_prediction": "Attack",
                    "stage1_attack_probability": float(p_test[row_ix]),
                    "stage1_threshold": float(threshold_report["threshold"]),
                    "explanation": {
                        "method": "Tree-path-dependent TreeSHAP",
                        "target": "binary Attack raw margin",
                        "base_margin": base,
                        "raw_margin": float(margin),
                        "top_features": top,
                        "remaining_sum": float(shap_row.sum() - shap_row[top_ids].sum()),
                        "additivity_error": float(error),
                        "stage1_lime": lime_result,
                    },
                }
                stream.write(json.dumps(record, allow_nan=False, separators=(",", ":")) + "\n")
                class_name = names[int(class_id)]
                if (class_name not in examples or record["stage1_attack_probability"]
                        > examples[class_name]["stage1_attack_probability"]):
                    examples[class_name] = record
                explained += 1
    os.replace(temp_path, alert_path)

    coverage = class_coverage(y_test_raw, p_test, threshold_report["threshold"], names, normal)
    routed_total = int(sum(row["routed"] for row in coverage.values()))
    if explained != routed_total or explained != int(np.count_nonzero(p_test >= threshold_report["threshold"])):
        raise ValueError("TreeSHAP alert coverage does not reconcile with E1 gate")
    receipt = {
        "dataset": DATASETS[args.dataset], "model": "lgbm", "seed": seed,
        "threshold": threshold_report, "selection_split": "validation",
        "train_time_s": train_seconds, "training_info": train_info,
        "input_rows": len(x_test), "alerts": explained, "explained_alerts": explained,
        "unexplained_alerts": 0, "class_coverage": coverage,
        "validation_metrics": validation, "test_metrics": test_metrics,
        "stage1_xai": ["TreeSHAP path-dependent binary Attack raw margin",
                        "LIME probability surrogate for P(Attack)"],
        "tree_shap_additivity_error_max": max_additivity_error,
        "tree_shap_seconds": xai_seconds,
        "tree_shap_ms_per_alert": xai_seconds * 1000 / explained if explained else None,
        "stage1_lime": {
            "target": "P(Attack)", "background_rows": len(background),
            "background_train_row_indices": background_ids.tolist(),
            "lime_samples_per_alert": args.lime_samples,
            "r2": distribution(lime_r2), "latency_ms": distribution(lime_ms),
            "r2_by_true_class": {name: distribution(rows) for name, rows in lime_r2_by_class.items()
                                  if rows},
        },
        "global_routed_alerts_by_true_class": global_rows(
            names, features, counts, abs_sums, signed_sums),
        "local_example_alerts_by_true_class": examples,
        "alerts_sha256": file_sha256(alert_path), "alerts_file": alert_path.name,
        "manifest_sha256": manifest_hash,
    }
    write_json(receipt_path, receipt)
    return receipt


def aggregate(results, names):
    summary = {
        "dataset": results[0]["dataset"], "model": "lgbm",
        "seeds": [r["seed"] for r in results], "seed_count": len(results),
        "input_rows": results[0]["input_rows"],
        "explained_alerts": {
            name: {"mean": statistics.mean(r["class_coverage"][name]["routed"] for r in results),
                   "support": results[0]["class_coverage"][name]["support"]}
            for name in names},
        "metrics": {field: mean_sd([r["test_metrics"][field] for r in results]) for field in METRICS},
        "tree_shap_ms_per_alert": mean_sd([r["tree_shap_ms_per_alert"] for r in results]),
        "stage1_lime": {
            "target": "P(Attack)",
            "r2_mean_by_seed": mean_sd([r["stage1_lime"]["r2"]["mean"] for r in results]),
            "r2_p50_by_seed": mean_sd([r["stage1_lime"]["r2"]["p50"] for r in results]),
            "latency_ms_mean_by_seed": mean_sd([r["stage1_lime"]["latency_ms"]["mean"]
                                                 for r in results]),
            "latency_ms_p50_by_seed": mean_sd([r["stage1_lime"]["latency_ms"]["p50"]
                                                for r in results]),
            "lime_samples_per_alert": results[0]["stage1_lime"]["lime_samples_per_alert"],
            "background_rows": results[0]["stage1_lime"]["background_rows"],
        },
        "max_additivity_error": max(r["tree_shap_additivity_error_max"] for r in results),
        "stage1_xai": results[0]["stage1_xai"],
        "global_routed_alerts_by_true_class": {},
    }
    for name in names:
        first = results[0]["global_routed_alerts_by_true_class"][name]
        out = {"routed_support": first["routed_support"], "ranking": []}
        for rank, feature_row in enumerate(first["ranking"]):
            feature = feature_row["feature"]
            abs_values = []
            signed_values = []
            for result in results:
                lookup = {r["feature"]: r for r in result["global_routed_alerts_by_true_class"][name]["ranking"]}
                abs_values.append(lookup[feature]["mean_abs_shap"])
                signed_values.append(lookup[feature]["mean_signed_shap"])
            out["ranking"].append({
                "feature": feature, "rank_seed42": rank + 1,
                "mean_abs_shap": mean_sd(abs_values),
                "mean_signed_shap": mean_sd(signed_values),
            })
        summary["global_routed_alerts_by_true_class"][name] = out
    return summary


def render_html(summary, results):
    rows = []
    for seed in results:
        for label, record in seed["local_example_alerts_by_true_class"].items():
            items = record["explanation"]["top_features"]
            features = "".join(f"<li>{html.escape(x['feature'])}: {x['weight']:.5g}</li>" for x in items)
            lime = record["explanation"]["stage1_lime"]
            terms = "".join(f"<li>{html.escape(x['term'])}: {x['weight']:.5g}</li>"
                            for x in lime["terms"])
            rows.append(f"<h3>Seed {seed['seed']} · {html.escape(label)}</h3>"
                        f"<p>p(Attack)={record['stage1_attack_probability']:.6g}; "
                        f"threshold={record['stage1_threshold']:.6g}; "
                        f"raw margin={record['explanation']['raw_margin']:.6g}</p>"
                        f"<h4>TreeSHAP raw margin</h4><ol>{features}</ol>"
                        f"<h4>LIME P(Attack), R²={lime['surrogate_r2']:.4g}</h4><ol>{terms}</ol>")
    return ("<!doctype html><meta charset='utf-8'><title>E5 Stage 1 explanations census</title>"
            "<style>body{font:16px system-ui;max-width:1000px;margin:2rem auto;padding:0 1rem}"
            "table{border-collapse:collapse}td,th{padding:.4rem;border:1px solid #aaa}</style>"
            f"<h1>E5 {html.escape(summary['dataset'])}: Stage 1 TreeSHAP + LIME</h1>"
            f"<p>{summary['seed_count']} seeds; {summary['input_rows']:,} test rows/seed; "
            f"mean alerts={sum(x['mean'] for x in summary['explained_alerts'].values()):,.1f}; "
            f"max additivity error={summary['max_additivity_error']:.3g}</p>"
            "<h2>Deterministic routed examples by seed and true class</h2>" + "".join(rows))


def main():
    from threadpoolctl import threadpool_limits

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", choices=tuple(DATASETS), required=True)
    p.add_argument("--data-dir", type=Path, required=True)
    p.add_argument("--e1-results", type=Path, required=True,
                   help="E1 result root with <dataset>/lgbm/seed{42..46}.json receipts")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    p.add_argument("--execute-seeds", type=int, nargs="+", default=None,
                   help="Run a subset while keeping the full --seeds list in the manifest")
    p.add_argument("--max-fpr", type=float, default=0.01)
    p.add_argument("--max-epochs", type=int, default=30)
    p.add_argument("--patience", type=int, default=5)
    p.add_argument("--batch-rows", type=int, default=2048)
    p.add_argument("--top-k", type=int, default=8)
    p.add_argument("--background-rows", type=int, default=512)
    p.add_argument("--lime-samples", type=int, default=500)
    p.add_argument("--threads", type=int, default=2)
    args = p.parse_args()
    if (not args.seeds or len(set(args.seeds)) != len(args.seeds) or min(args.seeds) < 0
            or min(args.batch_rows, args.top_k, args.background_rows, args.lime_samples,
                   args.threads, args.max_epochs, args.patience) < 1
            or not 0 <= args.max_fpr <= 1):
        p.error("Invalid seed, threshold, batch or resource limit")
    try:
        execute_seeds = select_execution_seeds(args.seeds, args.execute_seeds)
    except ValueError as error:
        p.error(str(error))
    data, e1, out = args.data_dir.resolve(), args.e1_results.resolve(), args.out.resolve()
    meta = json.loads((data / "meta.json").read_text(encoding="utf-8"))
    if meta.get("dataset") != DATASETS[args.dataset] or meta.get("oversample") != "none":
        p.error("E5 requires the matching non-oversampled E1 data split")
    names, normal = load_dataset_meta(data)
    arrays = load_artifacts(data)
    hashes = {name: file_sha256(data / name) for name in ARTIFACTS}
    expected, receipt_hashes = {}, {}
    for seed in args.seeds:
        receipt_path = e1 / args.dataset / "lgbm" / f"seed{seed}.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if (receipt.get("dataset") != DATASETS[args.dataset] or receipt.get("model") != "lgbm"
                or receipt.get("seed") != seed or receipt.get("selection_split") != "validation"
                or receipt.get("data_sha256") != hashes or receipt.get("max_epochs") != args.max_epochs
                or receipt.get("patience") != args.patience
                or receipt.get("threshold", {}).get("max_fpr") != args.max_fpr):
            p.error(f"E1 receipt does not bind this exact dataset/model/seed: {receipt_path}")
        expected[seed] = receipt
        receipt_hashes[str(seed)] = file_sha256(receipt_path)
    script_dir = Path(__file__).resolve().parent
    manifest = {
        "dataset": args.dataset, "dataset_name": DATASETS[args.dataset],
        "model": "lgbm", "source_schema": meta.get("source_schema", "official-prepared"),
        "seeds": args.seeds, "max_fpr": args.max_fpr,
        "max_epochs": args.max_epochs, "patience": args.patience,
        "batch_rows": args.batch_rows, "top_k": args.top_k, "threads": args.threads,
        "background_rows": args.background_rows, "lime_samples": args.lime_samples,
        "input_sha256": hashes, "e1_receipt_sha256": receipt_hashes,
        "code_sha256": {name: file_sha256(script_dir / name) for name in
                        ("e5_stage1_multiseed.py", "e5_stage1_lime.py", "e1_stage1_bench.py",
                         "e5_explain_alerts.py", "All_models.py", "threshold_audit.py",
                         "e6_explanation_audit.py", "e6_stage1_real_neighbors.py")},
        "versions": {name: version(name) for name in ("numpy", "pandas", "lightgbm", "shap", "lime")},
    }
    import hashlib
    manifest_hash = hashlib.sha256(json.dumps(manifest, sort_keys=True,
                                               allow_nan=False).encode()).hexdigest()
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    if manifest_path.exists() and json.loads(manifest_path.read_text()) != manifest:
        p.error("Resume refused: data, E1 receipts, code or config changed")
    if not manifest_path.exists():
        if any(out.iterdir()):
            p.error("Refusing to adopt a nonempty directory without its manifest")
        write_json(manifest_path, manifest)
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "LOKY_MAX_CPU_COUNT"):
        os.environ[key] = str(args.threads)
    with (out / "run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            p.error("Another E5 census is using this output directory")
        with threadpool_limits(limits=args.threads):
            results = []
            for seed in args.seeds:
                seed_dir = out / f"seed{seed}"
                complete = (seed_dir / "summary.json").is_file() and (seed_dir / "alerts.jsonl.gz").is_file()
                if complete or seed in execute_seeds:
                    results.append(run_seed(args, seed, data, names, normal, arrays, out,
                                            expected[seed], manifest_hash))
    if len(results) != len(args.seeds):
        completed = [r["seed"] for r in results]
        pending = [seed for seed in args.seeds if seed not in completed]
        write_json(out / "progress.json", {"manifest_sha256": manifest_hash,
                                            "configured_seeds": args.seeds,
                                            "completed_seeds": completed,
                                            "pending_seeds": pending})
        print(json.dumps({"completed_seeds": completed, "pending_seeds": pending,
                          "progress": str(out / "progress.json")}, indent=2), flush=True)
        return
    summary = aggregate(results, names)
    summary["manifest_sha256"] = manifest_hash
    write_json(out / "summary.json", summary)
    temp_html = out / "report.html.tmp"
    temp_html.write_text(render_html(summary, results), encoding="utf-8")
    os.replace(temp_html, out / "report.html")
    print(json.dumps({"dataset": args.dataset, "seeds": len(results),
                      "test_rows_per_seed": results[0]["input_rows"],
                      "explained_alerts_mean": summary["explained_alerts"],
                      "max_additivity_error": summary["max_additivity_error"],
                      "summary": str(out / "summary.json"),
                      "html": str(out / "report.html")}, indent=2, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
