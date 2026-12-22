"""Offline detect-and-explain prototype for transformed CSV or raw NSL-KDD/CICIDS-2017 feature rows."""
import argparse
import csv
import html
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

import numpy as np
import pandas as pd

from All_models import load_dataset_meta
from e2_artifacts import verify_e2_split
from e3_matched_fpr import load_second, validated_probs
from threshold_audit import NO_ALERT_THRESHOLD, file_sha256, verify_score_manifest


def read_features(path, features, id_column=None):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = next(reader, None)
        if header and any(len(row) != len(header) for row in reader if row):
            raise ValueError("CSV has a row with the wrong number of fields")
    if not header or len(header) != len(set(header)):
        raise ValueError("CSV needs a header with unique column names")
    if id_column is not None and (id_column in features or id_column not in header):
        raise ValueError("ID column must be present and must not be a model feature")
    cols = [c for c in header if c != id_column]
    if cols != features:
        raise ValueError("CSV columns must exactly match the transformed feature list and order")
    df = pd.read_csv(path, dtype={id_column: "string"} if id_column else None, index_col=False,
                     on_bad_lines="error")
    if not len(df):
        raise ValueError("Input CSV has no feature rows")
    values = df[features].apply(pd.to_numeric, errors="raise").to_numpy(dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError("CSV feature values must be finite")
    ids = df[id_column].tolist() if id_column else [f"row-{i}" for i in range(len(df))]
    if any(not isinstance(i, str) or not i.strip() for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("Input row IDs must be nonempty and unique")
    return pd.DataFrame(values, columns=features), ids


def validate_stage1_schema(model, features):
    """LightGBM serializes ASCII spaces as underscores; CSV schema stays unchanged."""
    saved = list(model.feature_name_)
    canonical = [name.replace(" ", "_") for name in features]
    if len(set(canonical)) != len(canonical) or (saved != features and saved != canonical):
        raise ValueError("Stage 1 feature list differs from prepared metadata")
    if list(model.classes_) != [0, 1]:
        raise ValueError("Stage 1 output order must be Normal=0, Attack=1")


def detect_rows(x, ids, stage1, load_stage2, attack_names, threshold, review_cutoff=None):
    if len(ids) != len(x) or len(set(ids)) != len(ids):
        raise ValueError("Input IDs and rows are not aligned")
    if not (0 <= threshold <= 1 or threshold == NO_ALERT_THRESHOLD):
        raise ValueError("Invalid Stage 1 threshold")
    if review_cutoff is not None and not 0 <= review_cutoff <= 1:
        raise ValueError("Review cutoff must be in [0, 1]")
    if not attack_names:
        raise ValueError("Stage 2 needs an attack label map")
    if list(getattr(stage1, "classes_", ())) != [0, 1]:
        raise ValueError("Stage 1 output order must be Normal=0, Attack=1")
    t = perf_counter()
    p = validated_probs(stage1.predict_proba(x), len(x), 2)[:, 1]
    stage1_ms = (perf_counter() - t) * 1000
    idx = np.flatnonzero(p >= threshold)
    flagged = x.iloc[idx]
    if not len(idx):
        return [], flagged, None, {"stage1_ms": stage1_ms, "stage2_ms": 0.0}
    stage2 = load_stage2()
    t = perf_counter()
    q = validated_probs(stage2.predict_proba(flagged), len(idx), len(attack_names))
    stage2_ms = (perf_counter() - t) * 1000
    chosen = q.argmax(axis=1)
    alerts = []
    for j, i in enumerate(idx):
        score = float(q[j, chosen[j]])
        alerts.append({
            "alert_id": ids[i], "input_row_index": int(i), "stage1_attack_score": float(p[i]),
            "stage1_threshold": threshold, "predicted_attack_class": attack_names[chosen[j]],
            "stage2_class_index": int(chosen[j]), "stage2_top_score": score,
            "stage2_class_probabilities": {name: float(v) for name, v in zip(attack_names, q[j])},
            "low_stage2_confidence": None if review_cutoff is None else score <= review_cutoff,
        })
    return alerts, flagged, stage2, {"stage1_ms": stage1_ms, "stage2_ms": stage2_ms}


def review_count(alerts, status):
    """Distinguish disabled review (null) from a fitted policy with no eligible row (false)."""
    if status == "not_configured":
        return None
    if status == "no_eligible_cutoff":
        for row in alerts:
            row["low_stage2_confidence"] = False
    return sum(row["low_stage2_confidence"] is True for row in alerts)


def shap_margin_parts(shap_values, base, raw_margin, n_features):
    a = np.asarray(shap_values, dtype=np.float64)
    r = np.asarray(raw_margin, dtype=np.float64).reshape(-1)
    b = np.asarray(base, dtype=np.float64).reshape(-1)
    if a.shape != (len(r), n_features) or len(b) != 1 or not (
        np.isfinite(a).all() and np.isfinite(b).all() and np.isfinite(r).all()
    ):
        raise ValueError("Expected single-output LightGBM raw-margin SHAP values")
    err = np.abs(float(b[0]) + a.sum(axis=1) - r)
    if not np.allclose(a.sum(axis=1) + float(b[0]), r, rtol=1e-6, atol=1e-6):
        raise ValueError("TreeSHAP attributions do not reconstruct the Stage 1 raw margin")
    return a, float(b[0]), r, err


def top_weights(names, row, k):
    ind = np.argsort(-np.abs(row), kind="stable")[:k]
    return [{"feature": names[j], "weight": float(row[j])} for j in ind], ind


def explain_rows(alerts, x, stage1, stage2, attack_names, background, count, top_k, lime_samples, seed,
                 *, lime_elapsed_ms=None):
    from lime.lime_tabular import LimeTabularExplainer
    import shap

    stage_times = {}
    x = x.iloc[:count]
    features = list(x.columns)
    t = perf_counter()
    # LightGBM's interventional TreeSHAP can violate additivity on rare,
    # extreme benchmark rows. Path-dependent TreeSHAP uses training cover
    # recorded in the trees and retains an exact raw-margin decomposition.
    tree = shap.TreeExplainer(stage1.booster_, model_output="raw",
                              feature_perturbation="tree_path_dependent")
    values = tree.shap_values(x, check_additivity=True)
    a, base, raw, err = shap_margin_parts(values, tree.expected_value,
                                          stage1.booster_.predict(x, raw_score=True), len(features))
    stage_times["tree_shap_ms"] = (perf_counter() - t) * 1000

    t = perf_counter()
    masks = np.asarray(stage2.explain_masks(x), dtype=np.float64)
    if masks.shape != x.shape or not np.isfinite(masks).all() or (masks < 0).any():
        raise ValueError("Invalid TabNet masks")
    if not np.all(np.isclose(masks.sum(axis=1), 1.0) | np.isclose(masks.sum(axis=1), 0.0)):
        raise ValueError("Expected normalized masks or a zero-importance row")
    stage_times["tabnet_masks_ms"] = (perf_counter() - t) * 1000

    t = perf_counter()
    explainer = LimeTabularExplainer(background.to_numpy(dtype=np.float64), feature_names=features,
                                     class_names=attack_names, mode="classification", random_state=seed)
    for i in range(count):
        row = alerts[i]
        label = row["stage2_class_index"]
        begin = perf_counter() if lime_elapsed_ms is not None else None
        exp = explainer.explain_instance(x.iloc[i].to_numpy(dtype=np.float64), stage2.predict_proba,
                                         labels=(label,), num_features=min(top_k, len(features)),
                                         num_samples=lime_samples)
        if lime_elapsed_ms is not None:
            lime_elapsed_ms.append((perf_counter() - begin) * 1000)
        weights, selected = top_weights(features, a[i], top_k)
        mask, mask_indices = top_weights(features, masks[i], top_k)
        observed = x.iloc[i].to_numpy()
        for items, indices in ((weights, selected), (mask, mask_indices)):
            for item, index in zip(items, indices):
                item["transformed_value"] = float(observed[index])
        gate_feature = weights[0]
        gate_effect = "raised" if gate_feature["weight"] > 0 else "lowered"
        gate_summary = (f'{gate_feature["feature"]} {gate_effect} the Attack margin most in absolute terms.'
                        if gate_feature["weight"] else "The reported TreeSHAP contributions are all zero.")
        type_summary = f'TabNet assigned {attack_names[label]} (score {row["stage2_top_score"]:.3f}).'
        if mask[0]["weight"]:
            type_summary += f' {mask[0]["feature"]} had the highest selection weight.'
        score = float(exp.score)
        row["explanation"] = {
            "status": "explained",
            "summary": f"{gate_summary} {type_summary}",
            "stage1_tree_shap": {
                "target": "binary Attack raw margin", "base_margin": base, "raw_margin": float(raw[i]),
                "background": "training observations summarized by LightGBM tree cover",
                "top_features": weights, "remaining_sum": float(a[i].sum() - a[i, selected].sum()),
                "additivity_error": float(err[i]),
            },
            "stage2_masks": {"kind": "unsigned selection importance", "top_features": mask},
            "stage2_lime": {"target_class": attack_names[label], "surrogate_r2": score if np.isfinite(score) else None,
                            "terms": [{"term": str(term), "weight": float(val)} for term, val in exp.as_list(label=label)]},
        }
    stage_times["lime_ms"] = (perf_counter() - t) * 1000
    return stage_times


def render_html(report, limit):
    def e(s):
        return html.escape(str(s), quote=True)
    parts = ['<!doctype html><meta charset="utf-8"><title>XAI-IDS alert explanations</title>',
             '<h1>XAI-IDS alert explanations</h1>',
             f'<p>Alerts: {e(report["counts"]["alerts"])}. See JSON for the full report.</p>',
             '<p>Raw margin is not probability. Masks are unsigned, not causal explanations.</p>']
    if "review_policy" in report:
        policy = report["review_policy"]
        parts.append(f'<p>Review policy: {e(policy["status"])}; cutoff {e(policy["cutoff"])}; '
                     f'flagged for review: {e(report["counts"]["flagged_for_review"])}. '
                     'This flag never suppresses an alert.</p>')
        if policy["status"] in ("fitted", "no_eligible_cutoff"):
            parts.append(f'<p>Validation review target: {e(policy["target_fraction"])}; '
                         f'flagged {e(policy["validation_flagged"])} of {e(policy["validation_routed"])} '
                         'validation alerts.</p>')
    for row in report["alerts"][:limit]:
        parts += [f'<section><h2>{e(row["alert_id"])}</h2>',
                  f'<p>Class: {e(row["predicted_attack_class"])}. Gate score '
                  f'{e(row["stage1_attack_score"])}; threshold {e(row["stage1_threshold"])}.</p>']
        if "stage2_class_probabilities" in row:
            ranked = sorted(row["stage2_class_probabilities"].items(), key=lambda item: -item[1])
            parts.append("<p>Stage 2 probabilities: "
                         + "; ".join(f"{e(name)} {e(format(v, '.3f'))}" for name, v in ranked) + ".</p>")
        if "review_policy" in report:
            parts.append(f'<p>Low Stage 2 confidence: {e(row["low_stage2_confidence"])}.</p>')
        x = row["explanation"]
        if x["status"] == "explained":
            if "analyst_note" in x:
                note = x["analyst_note"]
                parts.append(f'<h3>Analyst note</h3><p>{e(note["assessment"])}</p>')
                for title, items in (("Why it was flagged", note["why_flagged"]),
                                     ("Why this attack type", note["why_this_type"])):
                    parts.append(f"<p>{e(title)}:</p><ul>")
                    parts.extend(f'<li>{e(i["feature"])} ({e(i["meaning"])}): {e(i["effect"])}</li>' for i in items)
                    parts.append("</ul>")
                if note["suggested_checks"]:
                    parts.append("<p>Suggested checks:</p><ul>")
                    parts.extend(f"<li>{e(check)}</li>" for check in note["suggested_checks"])
                    parts.append("</ul>")
                parts.append(f'<p><small>{e(" ".join(note["caveats"]))}</small></p>')
            elif "summary" in x:
                parts.append(f'<p>{e(x["summary"])}</p>')
            if "stage1_lime" in x:
                local = x["stage1_lime"]
                parts.append(f"<h3>Stage 1 LIME for Attack probability</h3><p>R²: {e(format(local['surrogate_r2'], '.4g'))}</p><ul>")
                parts.extend(f"<li>{e(g['group'])}: {e(format(g['weight'], '.5g'))}</li>" for g in local["top_groups"])
                parts.append("</ul>")
            for label, records, key in [
                ("Stage 1 TreeSHAP (raw margin)", x["stage1_tree_shap"]["top_features"], "feature"),
                ("Stage 2 selection importance", x["stage2_masks"]["top_features"], "feature"),
                ("Stage 2 LIME for predicted class", x["stage2_lime"]["terms"], "term"),
            ]:
                parts.append(f"<h3>{e(label)}</h3><ul>")
                parts.extend(f"<li>{e(item[key])}: {e(format(item['weight'], '.5g'))}</li>" for item in records)
                parts.append("</ul>")
        else:
            parts.append(f'<p>Explanation status: {e(x["status"])}.</p>')
        parts.append("</section>")
    return "\n".join(parts) + "\n"


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
        try:
            handle.write(content)
            handle.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def write_json(path, report):
    atomic_write(path, json.dumps(report, allow_nan=False, ensure_ascii=False, indent=2) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-csv", type=Path, required=True)
    p.add_argument("--id-column")
    raw = p.add_mutually_exclusive_group()
    raw.add_argument("--nsl-transform-spec", type=Path, help="Accept raw NSL-KDD CSV using this trusted train-only JSON")
    raw.add_argument("--cic-transform-spec", type=Path, help="Accept raw CICIDS-2017 top features using trusted train-only JSON")
    p.add_argument("--prepared-dir", type=Path, required=True)
    p.add_argument("--stage1-dir", type=Path, required=True)
    p.add_argument("--e2-root", type=Path, required=True)
    p.add_argument("--portable-bundle", type=Path, help="Verify legacy Stage 2 provenance against this Core bundle")
    p.add_argument("--dataset", choices=("nsl-kdd", "cicids-2017"), required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--out-json", type=Path, required=True)
    p.add_argument("--out-html", type=Path, required=True)
    p.add_argument("--detections-json", type=Path, help="Publish decisions before generating XAI")
    p.add_argument("--job-status-json", type=Path,
                   help="Update a durable Core XAI job receipt after decisions and explanations are written")
    review = p.add_mutually_exclusive_group()
    review.add_argument("--review-cutoff", type=float, help="Manual research cutoff; not a fitted Core policy")
    review.add_argument("--review-policy", type=Path, help="Frozen, validation-fitted Core review policy")
    p.add_argument("--stage1-lime", action="store_true", help="Also explain the Stage 1 Attack probability with LIME")
    p.add_argument("--max-explained", type=int, help="Default: explain every alert; set a cap only for a demo")
    p.add_argument("--html-alert-limit", type=int, default=20)
    p.add_argument("--top-k", type=int, default=8)
    p.add_argument("--lime-samples", type=int, default=500)
    p.add_argument("--background-rows", type=int, default=512)
    a = p.parse_args()
    started = perf_counter()
    outputs = {path.resolve() for path in (a.out_json, a.out_html, a.detections_json, a.job_status_json)
               if path is not None}
    if (a.max_explained is not None and a.max_explained < 0) or a.html_alert_limit < 0 or min(
        a.top_k, a.lime_samples, a.background_rows
    ) < 1 or len(outputs) != 2 + bool(a.detections_json) + bool(a.job_status_json):
        p.error("Invalid explanation limits or output paths")
    if a.input_csv.resolve() in outputs:
        p.error("Output must not overwrite the input CSV")
    if a.job_status_json and not a.detections_json:
        p.error("--job-status-json requires --detections-json")
    if a.nsl_transform_spec is not None and (
        a.dataset != "nsl-kdd" or a.nsl_transform_spec.resolve() in outputs
    ):
        p.error("The NSL transform requires --dataset nsl-kdd and a separate output path")
    if a.cic_transform_spec is not None and (
        a.dataset != "cicids-2017" or a.cic_transform_spec.resolve() in outputs
    ):
        p.error("The CIC transform requires --dataset cicids-2017 and a separate output path")
    m = verify_e2_split(a.e2_root, a.dataset, a.prepared_dir)
    verify_score_manifest(a.prepared_dir, a.stage1_dir)
    threshold = float(json.loads((a.stage1_dir / "threshold.json").read_text())["threshold"])
    meta = json.loads((a.prepared_dir / "meta.json").read_text())
    features = meta["feature_names"]
    classes, normal = load_dataset_meta(a.prepared_dir)
    class_ids = [j for j in range(len(classes)) if j != normal]
    attack_names = [classes[j] for j in class_ids]
    input_mode = "transformed_features_only"
    transform_metadata = {}
    if a.nsl_transform_spec is not None:
        from nsl_csv_transform import load_bound_spec, read_raw_csv
        spec = load_bound_spec(a.nsl_transform_spec, m, meta)
        x, ids, unknown = read_raw_csv(a.input_csv, spec, a.id_column)
        input_mode = "raw_nsl_kdd_features"
        transform_metadata = {
            "nsl_transform": {"sha256": file_sha256(a.nsl_transform_spec), "unknown_category_counts": unknown}
        }
    elif a.cic_transform_spec is not None:
        from cic_csv_transform import load_cic_bound_spec, read_raw_cic_csv
        spec = load_cic_bound_spec(a.cic_transform_spec, m, meta)
        x, ids = read_raw_cic_csv(a.input_csv, spec, a.id_column)
        input_mode = "raw_cicids_2017_top_features"
        transform_metadata = {"cic_transform": {"sha256": file_sha256(a.cic_transform_spec)}}
    else:
        x, ids = read_features(a.input_csv, features, a.id_column)

    import joblib
    # Only load the trusted model files produced by this project's training runs.
    stage1_path = a.stage1_dir / "model.joblib"
    stage1 = joblib.load(stage1_path)
    validate_stage1_schema(stage1, features)
    model_files = {"stage1_model_sha256": file_sha256(stage1_path)}
    def get_second():
        stage2, fingerprints = load_second(a.e2_root / a.dataset, a.seed, "tabnet", "kmeans_smote",
                                           classes, class_ids, legacy_bundle=a.portable_bundle)
        model_files["stage2_artifacts_sha256"] = fingerprints
        return stage2

    policy = {"status": "manual_cutoff" if a.review_cutoff is not None else "not_configured",
              "cutoff": a.review_cutoff}
    if a.review_policy is not None:
        from core_review_policy import PUBLIC_FIELDS, bindings, read, validate
        if a.review_policy.resolve() in outputs:
            raise ValueError("Report must not overwrite review policy")
        second = (a.e2_root / a.dataset / "tabnet_kmeans_smote" / f"seed{a.seed}" / "runs" /
                  "tabnet_kmeans_smote" / f"seed{a.seed}")
        bound = bindings(a.prepared_dir, a.stage1_dir, second, a.nsl_transform_spec or a.cic_transform_spec)
        fitted = validate(read(a.review_policy), a.dataset, a.seed, threshold, bound)
        policy = {k: fitted[k] for k in PUBLIC_FIELDS}
        policy["policy_sha256"] = file_sha256(a.review_policy)
    alerts, flagged, stage2, times = detect_rows(x, ids, stage1, get_second, attack_names, threshold, policy["cutoff"])
    flagged_count = review_count(alerts, policy["status"])
    count = len(alerts) if a.max_explained is None else min(a.max_explained, len(alerts))
    for i, row in enumerate(alerts):
        row["explanation"] = {"status": "pending" if i < count else "not_explained_limit"}
    report = {
        "schema_version":1, "input_mode":input_mode, "seed":a.seed, "dataset":a.dataset,
        "input_sha256":file_sha256(a.input_csv), "model_files":model_files,
        "stage1_threshold":threshold, "review_cutoff":policy["cutoff"], "review_policy":policy,
        "counts":{"rows":len(x),"alerts":len(alerts),"non_alerts":len(x)-len(alerts),"explained":0,"flagged_for_review":flagged_count},
        "timings_ms":times, "alerts":alerts,
        **transform_metadata,
        "notes":["Stage 2 was run only on routed alerts.", "Masks are unsigned and non-causal.",
                 "LIME is a local surrogate in transformed feature space; perturbations can be unrealistic.",
                 "Individual stage timings exclude model loading and file I/O."],
    }
    times["detection_ready_ms"] = (perf_counter() - started) * 1000
    if a.detections_json:
        write_json(a.detections_json, {**report, "report_phase": "detections"})
        if a.job_status_json:
            from core_job import update_job, utc_now
            update_job(a.job_status_json, phase="explanations", detections_ready_at=utc_now(),
                       detections_sha256=file_sha256(a.detections_json), detection_counts=report["counts"])
    xai_started = perf_counter()
    if count:
        # This file is from the same validated prepared artifact set; never load outside pickles.
        train = pd.read_pickle(a.prepared_dir / "X_train.pkl")
        if list(train.columns) != features or meta.get("oversample") != "none":
            raise ValueError("Expected genuine, non-resampled train background and matching feature order")
        bg = train.sample(n=min(a.background_rows,len(train)), random_state=a.seed)
        times.update(explain_rows(alerts, flagged, stage1, stage2, attack_names, bg, count,
                                  a.top_k, a.lime_samples, a.seed))
        if a.stage1_lime:
            from e6_explanation_audit import dataset_groups
            from stage1_lime import add_stage1_lime
            times["stage1_lime_ms"] = add_stage1_lime(alerts, flagged, stage1, bg, count,
                                                      a.top_k, a.lime_samples, a.seed,
                                                      groups=dataset_groups(a.dataset, meta, train))
        from alert_narrative import add_analyst_notes
        add_analyst_notes(alerts, a.dataset, count)
    times["explanations_ready_ms"] = (perf_counter() - xai_started) * 1000 if count else 0.0
    report["counts"]["explained"] = count
    write_json(a.out_json, report)
    atomic_write(a.out_html, render_html(report, a.html_alert_limit))
    if a.job_status_json:
        from core_job import update_job, utc_now
        update_job(a.job_status_json, state="completed", phase="completed", completed_at=utc_now(),
                   report_json_sha256=file_sha256(a.out_json), report_html_sha256=file_sha256(a.out_html),
                   final_counts=report["counts"])
    print(json.dumps({"counts":report["counts"],"timings_ms":times},allow_nan=False))


if __name__ == "__main__":
    main()
