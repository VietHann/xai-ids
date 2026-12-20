"""Census Stage 1 TreeSHAP on every routed public SIMARGL2021 test vector."""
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

DATASET = "RoEduNet-SIMARGL2021"
E1_KEY = "simargl2021"
MODEL = "lgbm"
FIELDS = ("fpr", "fnr", "f1", "roc_auc", "average_precision")


def atomic_json(path, value):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def manifest_digest(manifest):
    import hashlib
    return hashlib.sha256(json.dumps(manifest, sort_keys=True, allow_nan=False).encode()).hexdigest()


def legacy_resume_manifest_matches(existing, current, source_dir):
    """Accept the exact old E5 envelope across an unrelated E6 source change.

    Earlier E5 manifests fingerprinted ``e6_stage1_real_neighbors.py`` even
    though E5 does not import it. Accept that historical envelope only when both
    old source hashes match tracked snapshots and every other field is identical.
    """
    snapshots = Path(source_dir).resolve().parent / "docs" / "source-snapshots"
    accepted = {
        "e5_simargl_public.py": snapshots / "e5_simargl_public-3a5993c.py",
        "e6_stage1_real_neighbors.py": snapshots / "e6_stage1_real_neighbors-3a5993c.py",
    }
    legacy_codes = dict(current.get("code_sha256", {}))
    for name, path in accepted.items():
        if not path.is_file():
            return False
        legacy_codes[name] = file_sha256(path)
    legacy = dict(current)
    legacy["code_sha256"] = legacy_codes
    return existing == legacy


def close(actual, expected, field, seed):
    if not np.isclose(actual, expected, rtol=1e-9, atol=1e-12):
        raise ValueError(f"E1 parity failure for seed {seed}, {field}: {actual} != {expected}")


def class_rows(labels, scores_test, threshold, class_names, normal_id):
    predictions = scores_test >= threshold
    output = {}
    for class_id, name in enumerate(class_names):
        actual = labels == class_id
        support = int(actual.sum())
        fn = int(np.count_nonzero(actual & ~predictions)) if class_id != normal_id else None
        routed = int(np.count_nonzero(actual & predictions))
        output[name] = {"support": support, "routed": routed, "missed": support - routed if fn is not None else None,
                        "fn": fn, "fnr": fn / support if fn is not None and support else None}
    return output


def summarize_attributions(class_names, feature_names, state):
    results = {}
    for name in class_names:
        count = state["counts"][name]
        order = np.argsort(-state["abs_sum"][name], kind="stable")
        ranking = []
        for j in order:
            ranking.append({"feature": feature_names[j],
                            "mean_abs_shap": float(state["abs_sum"][name][j] / count) if count else None,
                            "mean_signed_shap": float(state["signed_sum"][name][j] / count) if count else None})
        results[name] = {"routed_support": count, "ranking": ranking[:len(feature_names)] if count else []}
    return results


def run_seed(args, seed, data, names, normal_id, arrays, out, expected, manifest_hash):
    import pandas as pd
    import shap

    x_train, x_val, x_test, y_train_raw, y_val_raw, y_test_raw = arrays
    y_train = (y_train_raw != normal_id).astype(np.int8)
    y_val = (y_val_raw != normal_id).astype(np.int8)
    y_test = (y_test_raw != normal_id).astype(np.int8)
    if any(np.unique(y).size != 2 for y in (y_train, y_val, y_test)):
        raise ValueError("Every split must contain Normal and Attack")

    seed_dir = out / f"seed{seed}"
    result_path = seed_dir / "summary.json"
    alerts_path = seed_dir / "alerts.jsonl.gz"
    if result_path.is_file() and alerts_path.is_file():
        old = json.loads(result_path.read_text(encoding="utf-8"))
        if old.get("manifest_sha256") != manifest_hash or old.get("alerts_sha256") != file_sha256(alerts_path):
            raise ValueError(f"Completed E5 seed receipt mismatch: {seed}")
        print(f"Ready: E5 SIMARGL seed {seed} (resume)", flush=True)
        return old
    seed_dir.mkdir(parents=True, exist_ok=True)
    # The model, scaler, encoder and threshold are fit/selected without test labels.
    random.seed(seed)
    np.random.seed(seed)
    model, model_name, train_info, train_s = build_and_train_model(
        MODEL, x_train, y_train, x_val, y_val, n_classes=2, seed=seed, max_epochs=args.max_epochs,
        patience=args.patience,
    )
    if model_name != MODEL:
        raise ValueError(f"Expected LightGBM; got {model_name}")
    p_val = scores(model, model_name, x_val)
    threshold_report = select_threshold(y_val, p_val, args.max_fpr)
    threshold = float(threshold_report["threshold"])
    for field in ("threshold", "val_fpr", "val_fnr", "max_fpr"):
        close(threshold_report[field], expected["threshold"][field], f"threshold.{field}", seed)
    val_metrics = report_metrics(y_val, p_val, threshold)
    for field in FIELDS:
        close(val_metrics[field], expected["validation"][field], f"validation.{field}", seed)

    p_test = scores(model, model_name, x_test)
    test_metrics = report_metrics(y_test, p_test, threshold)
    for field in FIELDS:
        close(test_metrics[field], expected["test"][field], f"test.{field}", seed)
    for label, row in attack_metrics(y_test_raw, names, normal_id, p_test, threshold).items():
        for field in ("support", "fn", "fnr", "recall"):
            wanted = expected["test"]["attack_classes"][label][field]
            if wanted is not None:
                close(row[field], wanted, f"test.attack_classes.{label}.{field}", seed)

    # Compare the exact prepared split receipts before interpreting any test result.
    for filename, digest in expected["data_sha256"].items():
        if file_sha256(data / filename) != digest:
            raise ValueError(f"E1 prepared data hash differs for seed {seed}: {filename}")

    validate_features = list(x_test.columns)
    if len(validate_features) != len(set(validate_features)) or not np.isfinite(p_test).all():
        raise ValueError("Invalid test feature schema or predictions")
    tree = shap.TreeExplainer(model.booster_, model_output="raw", feature_perturbation="tree_path_dependent")
    labels_by_name = {name: y_test_raw == i for i, name in enumerate(names)}
    state = {"counts": {name: 0 for name in names},
             "abs_sum": {name: np.zeros(len(validate_features), dtype=np.float64) for name in names},
             "signed_sum": {name: np.zeros(len(validate_features), dtype=np.float64) for name in names}}
    examples = {}
    meta = json.loads((data / "meta.json").read_text(encoding="utf-8"))
    background_ids = np.sort(np.random.default_rng(seed).choice(
        len(x_train), min(args.background_rows, len(x_train)), replace=False))
    background = x_train.iloc[background_ids]
    lime = Stage1LimeExplainer(
        "simargl2021-public-LABEL", meta, x_train, model, seed, background=background,
    )
    lime_r2 = []
    lime_ms = []
    lime_r2_by_class = {name: [] for name in names}
    max_error = 0.0
    explained = 0
    xai_seconds = 0.0
    tmp_alerts = seed_dir / "alerts.jsonl.gz.tmp"
    with gzip.open(tmp_alerts, "wt", encoding="utf-8", newline="") as stream:
        for start in range(0, len(x_test), args.batch_rows):
            stop = min(start + args.batch_rows, len(x_test))
            block = x_test.iloc[start:stop]
            routed = p_test[start:stop] >= threshold
            local_indices = np.flatnonzero(routed)
            if not len(local_indices):
                continue
            flagged = block.iloc[local_indices]
            true_ids = y_test_raw[start:stop][local_indices]
            begin = perf_counter()
            values_raw = tree.shap_values(flagged, check_additivity=True)
            raw_margin = model.booster_.predict(flagged, raw_score=True)
            values, base, raw_margin, errors = shap_margin_parts(
                values_raw, tree.expected_value, raw_margin, len(validate_features))
            xai_seconds += perf_counter() - begin
            max_error = max(max_error, float(errors.max(initial=0.0)))
            for class_id, class_name in enumerate(names):
                mask = true_ids == class_id
                if mask.any():
                    rows = values[mask]
                    state["counts"][class_name] += int(mask.sum())
                    state["abs_sum"][class_name] += np.abs(rows).sum(axis=0)
                    state["signed_sum"][class_name] += rows.sum(axis=0)
            explained += len(flagged)
            for local_pos, (index, sv, margin, error, class_id) in enumerate(
                zip(local_indices, values, raw_margin, errors, true_ids)
            ):
                row_index = start + int(index)
                feature_values = x_test.iloc[row_index].to_numpy(dtype=np.float64)
                weights, top_ids = top_weights(validate_features, sv, args.top_k)
                for item, feature_id in zip(weights, top_ids):
                    item["transformed_value"] = float(feature_values[feature_id])
                lime_result = lime.explain(
                    feature_values, float(p_test[row_index]), top_k=args.top_k,
                    samples=args.lime_samples,
                )
                lime_r2.append(lime_result["surrogate_r2"])
                lime_ms.append(lime_result["latency_ms"])
                lime_r2_by_class[names[int(class_id)]].append(lime_result["surrogate_r2"])
                record = {
                    "alert_id": f"simargl2021-public-test-seed{seed}-row{row_index}",
                    "input_row_index": row_index,
                    "true_class": names[int(class_id)],
                    "stage1_prediction": "Attack",
                    "stage1_attack_probability": float(p_test[row_index]),
                    "stage1_threshold": threshold,
                    "explanation": {
                        "method": "Tree-path-dependent TreeSHAP",
                        "target": "binary Attack raw margin",
                        "base_margin": base,
                        "raw_margin": float(margin),
                        "top_features": weights,
                        "remaining_sum": float(sv.sum() - sv[top_ids].sum()),
                        "additivity_error": float(error),
                        "stage1_lime": lime_result,
                    },
                }
                stream.write(json.dumps(record, allow_nan=False, separators=(",", ":")) + "\n")
                # One highest-scored, deterministically selected routed alert per true class for HTML.
                class_name = names[int(class_id)]
                if class_name not in examples or record["stage1_attack_probability"] > examples[class_name]["stage1_attack_probability"]:
                    examples[class_name] = record
            print(f"E5 seed {seed}: explained {explained:,} routed rows through test row {stop:,}/{len(x_test):,}", flush=True)
    os.replace(tmp_alerts, alerts_path)

    classes = class_rows(y_test_raw, p_test, threshold, names, normal_id)
    routed_expected = int(sum(row["routed"] for row in classes.values()))
    if routed_expected != explained or explained != int(np.count_nonzero(p_test >= threshold)):
        raise ValueError("E5 routed-alert coverage does not reconcile with test predictions")
    result = {
        "dataset": DATASET, "source_schema": "public-LABEL", "model": MODEL, "seed": seed,
        "threshold": threshold_report, "selection_split": "validation", "train_time_s": train_s,
        "training_info": train_info, "input_rows": len(x_test), "alerts": explained,
        "explained_alerts": explained, "unexplained_alerts": 0,
        "class_coverage": classes, "test_metrics": test_metrics,
        "stage1_xai": ["Tree-path-dependent TreeSHAP on binary Attack raw margin; LightGBM training cover",
                        "LIME probability surrogate for P(Attack)"],
        "tree_shap_additivity_error_max": max_error, "tree_shap_seconds": xai_seconds,
        "tree_shap_ms_per_alert": xai_seconds * 1000 / explained if explained else None,
        "global_routed_alerts_by_true_class": summarize_attributions(names, validate_features, state),
        "stage1_lime": {
            "target": "P(Attack)", "background_rows": len(background),
            "background_train_row_indices": background_ids.tolist(),
            "lime_samples_per_alert": args.lime_samples,
            "r2": {"mean": float(np.mean(lime_r2)), "p50": float(np.percentile(lime_r2, 50)),
                   "p95": float(np.percentile(lime_r2, 95)), "count": len(lime_r2)},
            "latency_ms": {"mean": float(np.mean(lime_ms)), "p50": float(np.percentile(lime_ms, 50)),
                           "p95": float(np.percentile(lime_ms, 95)), "count": len(lime_ms)},
            "r2_by_true_class": {
                name: {"mean": float(np.mean(values)), "p50": float(np.percentile(values, 50)),
                       "p95": float(np.percentile(values, 95)), "count": len(values)}
                for name, values in lime_r2_by_class.items() if values
            },
        },
        "local_example_alerts_by_true_class": examples,
        "alerts_sha256": file_sha256(alerts_path), "alerts_file": alerts_path.name,
        "manifest_sha256": manifest_hash,
    }
    atomic_json(result_path, result)
    print(f"Ready: E5 SIMARGL seed {seed}: {explained:,}/{explained:,}, max additivity {max_error:.3g}", flush=True)
    return result


def mean_sd(values):
    return {"mean": statistics.mean(values), "sd": statistics.stdev(values) if len(values) > 1 else None}


def aggregate(results, names):
    summary = {"dataset": DATASET, "source_schema": "public-LABEL", "model": MODEL,
               "seeds": [row["seed"] for row in results], "seed_count": len(results),
               "input_rows": results[0]["input_rows"],
               "explained_alerts": {name: {"mean": statistics.mean(r["class_coverage"][name]["routed"] for r in results),
                                            "support": results[0]["class_coverage"][name]["support"]}
                                    for name in names},
               "metrics": {}, "tree_shap_ms_per_alert": mean_sd([r["tree_shap_ms_per_alert"] for r in results]),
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
               "global_routed_alerts_by_true_class": {}}
    for metric in FIELDS:
        summary["metrics"][metric] = mean_sd([r["test_metrics"][metric] for r in results])
    for name in names:
        summary["global_routed_alerts_by_true_class"][name] = {"routed_support": results[0]["global_routed_alerts_by_true_class"][name]["routed_support"],
                                                                   "ranking": []}
        if not results[0]["global_routed_alerts_by_true_class"][name]["routed_support"]:
            continue
        for rank, first in enumerate(results[0]["global_routed_alerts_by_true_class"][name]["ranking"]):
            feature = first["feature"]
            vals_abs, vals_signed = [], []
            for result in results:
                match = next(row for row in result["global_routed_alerts_by_true_class"][name]["ranking"]
                             if row["feature"] == feature)
                vals_abs.append(match["mean_abs_shap"])
                vals_signed.append(match["mean_signed_shap"])
            summary["global_routed_alerts_by_true_class"][name]["ranking"].append(
                {"feature": feature, "mean_abs_shap": mean_sd(vals_abs), "mean_signed_shap": mean_sd(vals_signed),
                 "rank_seed42": rank + 1})
    return summary


def render_html(summary, results):
    esc = lambda value: html.escape(str(value), quote=True)
    lime_seed_sd = summary["stage1_lime"]["r2_mean_by_seed"]["sd"]
    lime_seed_sd_text = "n/a" if lime_seed_sd is None else f"{lime_seed_sd:.4f}"
    rows = []
    for result in results:
        metrics = result["test_metrics"]
        rows.append("<tr>" + "".join(f"<td>{esc(value)}</td>" for value in (
            result["seed"], result["alerts"], f"{metrics['fpr']*100:.4f}%", f"{metrics['fnr']*100:.4f}%",
            f"{metrics['f1']:.4f}", f"{result['tree_shap_additivity_error_max']:.3g}",
            f"{result['tree_shap_ms_per_alert']:.3f}",
            f"{result['stage1_lime']['r2']['mean']:.4f}",
            f"{result['stage1_lime']['latency_ms']['mean']:.3f}")) + "</tr>")
    examples = []
    for result in results:
        for class_name, item in result["local_example_alerts_by_true_class"].items():
            features = "".join(f"<li>{esc(f['feature'])}: value {esc(f['transformed_value'])}, SHAP {esc(f['weight'])}</li>"
                                for f in item["explanation"]["top_features"])
            lime_terms = "".join(f"<li>{esc(term['term'])}: {esc(term['weight'])}</li>"
                                 for term in item["explanation"]["stage1_lime"]["terms"])
            examples.append(f"<section><h3>Seed {result['seed']} · {esc(class_name)} · row {item['input_row_index']}</h3>"
                            f"<p>Attack score {item['stage1_attack_probability']:.6f}; threshold {item['stage1_threshold']:.6f}; "
                            f"raw margin {item['explanation']['raw_margin']:.6f}.</p>"
                            f"<h4>TreeSHAP raw margin</h4><ol>{features}</ol>"
                            f"<h4>LIME P(Attack), R²={item['explanation']['stage1_lime']['surrogate_r2']:.4g}</h4>"
                            f"<ol>{lime_terms}</ol></section>")
    return ("<!doctype html><meta charset='utf-8'><title>SIMARGL public E5</title>"
            "<h1>SIMARGL2021 public-LABEL · E5 Stage 1 TreeSHAP + LIME</h1>"
            "<p>Every routed vector in the five fixed test splits was explained. This is a random vector split, "
            "not a capture holdout. TreeSHAP targets raw Attack margin; LIME locally approximates P(Attack). "
            "Neither method establishes causality.</p>"
            "<table><thead><tr><th>Seed</th><th>Alerts explained</th><th>Test FPR</th><th>Test FNR</th>"
            "<th>F1</th><th>Max additivity error</th><th>TreeSHAP ms/alert</th>"
            "<th>Stage 1 LIME R² mean</th><th>Stage 1 LIME ms/alert</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>"
            f"<p>Mean alerts/seed: {statistics.mean(r['alerts'] for r in results):,.1f}; "
            f"maximum additivity error: {summary['max_additivity_error']:.3g}; "
            f"Stage 1 LIME R²: {summary['stage1_lime']['r2_mean_by_seed']['mean']:.4f} "
            f"(seed SD {lime_seed_sd_text}).</p>"
            "<h2>Deterministic local examples</h2>" + "".join(examples))


def main():
    from threadpoolctl import threadpool_limits

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", type=Path, required=True)
    p.add_argument("--e1-results", type=Path, required=True,
                   help="Folder with simargl2021/lgbm/seed{42..46}.json E1 receipts")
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
        p.error("Invalid seed, threshold budget or resource limit")
    try:
        execute_seeds = select_execution_seeds(args.seeds, args.execute_seeds)
    except ValueError as error:
        p.error(str(error))
    data, e1, out = args.data_dir.resolve(), args.e1_results.resolve(), args.out.resolve()
    meta = json.loads((data / "meta.json").read_text(encoding="utf-8"))
    if (meta.get("dataset") != DATASET or meta.get("source_schema") != "public-LABEL"
            or meta.get("oversample") != "none"):
        p.error("E5 requires the approved public-LABEL SIMARGL2021 non-oversampled split")
    names, normal_id = load_dataset_meta(data)
    if names != ["Normal", "Denial of Service", "Port Scanning"] or normal_id != 0:
        p.error("Unexpected SIMARGL public class metadata")
    arrays = load_artifacts(data)
    hashes = {name: file_sha256(data / name) for name in
              ("meta.json", "X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl", "X_test.pkl", "Y_test.pkl")}
    receipts = {}
    receipt_hashes = {}
    for seed in args.seeds:
        path = e1 / E1_KEY / MODEL / f"seed{seed}.json"
        receipt = json.loads(path.read_text(encoding="utf-8"))
        if (receipt.get("dataset") != DATASET or receipt.get("model") != MODEL or receipt.get("seed") != seed
                or receipt.get("selection_split") != "validation" or receipt.get("data_sha256") != hashes):
            p.error(f"E1 receipt does not bind this dataset/model/seed: {path}")
        receipts[seed] = receipt
        receipt_hashes[str(seed)] = file_sha256(path)
    script_dir = Path(__file__).resolve().parent
    manifest = {"dataset": DATASET, "source_schema": "public-LABEL", "model": MODEL,
                "seeds": args.seeds, "max_fpr": args.max_fpr, "max_epochs": args.max_epochs,
                "patience": args.patience, "batch_rows": args.batch_rows, "top_k": args.top_k,
                "background_rows": args.background_rows, "lime_samples": args.lime_samples,
                "threads": args.threads, "input_sha256": hashes, "e1_receipt_sha256": receipt_hashes,
                "code_sha256": {file: file_sha256(script_dir / file) for file in
                                ("e5_simargl_public.py", "e5_stage1_lime.py", "e1_stage1_bench.py",
                                 "e5_explain_alerts.py", "All_models.py", "threshold_audit.py",
                                 "e6_explanation_audit.py")},
                "versions": {name: version(name) for name in
                             ("numpy", "pandas", "scikit-learn", "lightgbm", "shap", "lime")}}
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        if existing != manifest:
            if not legacy_resume_manifest_matches(existing, manifest, script_dir):
                p.error("Resume refused: source, E1 receipts, code or configuration differs")
            manifest = existing
            print("Resuming the verified legacy E5 manifest; only its recorded unused E6 source differed.",
                  flush=True)
    else:
        if any(out.iterdir()):
            p.error("Refusing to adopt a nonempty output directory without manifest")
        atomic_json(manifest_path, manifest)
    manifest_hash = manifest_digest(manifest)
    for key, value in {"OMP_NUM_THREADS": args.threads, "OPENBLAS_NUM_THREADS": args.threads,
                       "MKL_NUM_THREADS": args.threads, "LOKY_MAX_CPU_COUNT": args.threads}.items():
        os.environ[key] = str(value)
    with (out / "run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            p.error("Another E5 census owns this output directory")
        with threadpool_limits(limits=args.threads):
            results = []
            for seed in args.seeds:
                seed_dir = out / f"seed{seed}"
                complete = (seed_dir / "summary.json").is_file() and (seed_dir / "alerts.jsonl.gz").is_file()
                if complete or seed in execute_seeds:
                    results.append(run_seed(args, seed, data, names, normal_id, arrays, out,
                                            receipts[seed], manifest_hash))
    if len(results) != len(args.seeds):
        completed = [r["seed"] for r in results]
        pending = [seed for seed in args.seeds if seed not in completed]
        atomic_json(out / "progress.json", {"manifest_sha256": manifest_hash,
                                            "configured_seeds": args.seeds,
                                            "completed_seeds": completed,
                                            "pending_seeds": pending})
        print(json.dumps({"completed_seeds": completed, "pending_seeds": pending,
                          "progress": str(out / "progress.json")}, indent=2), flush=True)
        return
    summary = aggregate(results, names)
    summary["manifest_sha256"] = manifest_hash
    atomic_json(out / "summary.json", summary)
    tmp_html = out / "report.html.tmp"
    tmp_html.write_text(render_html(summary, results), encoding="utf-8")
    os.replace(tmp_html, out / "report.html")
    print(json.dumps({"seeds": len(results), "rows_per_seed": results[0]["input_rows"],
                      "alerts_per_seed_mean": summary["explained_alerts"],
                      "max_additivity_error": summary["max_additivity_error"],
                      "summary": str(out / "summary.json"), "html": str(out / "report.html")},
                     indent=2, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
