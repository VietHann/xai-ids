"""Train and use a one-stage offline Core bundle for the SIMARGL2022 ALERT sensor."""
import argparse
import csv
import hashlib
import html
import json
import os
import platform
from pathlib import Path
import sys
from importlib.metadata import version
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

REPO = Path(__file__).resolve().parents[1]
SIMARGL = REPO / "RoEduNet-SIMARGL2021"
sys.path.insert(0, str(SIMARGL))
sys.path.insert(0, str(REPO / "Framework"))

from experiment_identity import SIMARGL2022_CAPTURE_DAYS, simargl2022_inventory  # noqa: E402
from simargl_preprocessing import (  # noqa: E402
    CAPTURE_DAY, CATEGORICAL, TOP_FEATURES, load_simargl, strict_capture_split,
)
from simargl_core import (  # noqa: E402
    _fitted_transform, _json_write, _read_input, _sha256, add_lime, lime_html, load_lime_background,
    save_lime_background,
)
from threshold_audit import operating_point, select_threshold, wilson_95  # noqa: E402

DATASET = "SIMARGL2022 sensor v1"
CLASS_NAMES = ("Normal", "Denial of Service", "Port Scanning")
EXPECTED_SUPPORT = {
    "train": {"Normal": 1_822_385, "Denial of Service": 7_677, "Port Scanning": 156},
    "val": {"Normal": 165_238, "Denial of Service": 0, "Port Scanning": 15},
    "test": {"Normal": 68_683, "Denial of Service": 0, "Port Scanning": 14},
}
BUNDLE_SCHEMA = 1
THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def _support(y):
    return {name: int(np.count_nonzero(np.asarray(y) == index))
            for index, name in enumerate(CLASS_NAMES)}


def _operating_point_with_fnr_interval(y, scores, threshold):
    result = operating_point(y, scores, threshold)
    result["fnr_wilson_95_row_level"] = wilson_95(result["fn"], result["n_attack"])
    return result


def _source_manifest(raw_dir, identity, members):
    raw_dir = Path(raw_dir)
    expected = set(members)
    actual = {path.name for path in raw_dir.glob("*.csv") if not path.name.startswith("malware-")}
    if actual != expected:
        raise ValueError("SIMARGL2022 raw directory differs from the audited v1 inventory")
    file_receipts = {}
    for name, member in sorted(members.items()):
        path = raw_dir / name
        if not path.is_file() or path.stat().st_size != member["bytes"]:
            raise ValueError(f"SIMARGL2022 file size differs from inventory: {name}")
        # load_simargl performs the full SHA-256 check while parsing each file.
        file_receipts[name] = {"bytes": member["bytes"], "sha256": member["sha256"],
                               "rows": member["rows"], "alert": member["alert"]}
    return {
        "dataset": DATASET, "source_schema": "ALERT", "source_identity": identity,
        "source_files": file_receipts, "capture_days": SIMARGL2022_CAPTURE_DAYS,
        "raw_features": list(TOP_FEATURES),
        "code_sha256": {
            "simargl2022_core.py": _sha256(Path(__file__)),
            "simargl_preprocessing.py": _sha256(SIMARGL / "simargl_preprocessing.py"),
            "experiment_identity.py": _sha256(REPO / "Framework" / "experiment_identity.py"),
            "simargl_core.py": _sha256(REPO / "Framework" / "simargl_core.py"),
            "All_models.py": _sha256(REPO / "Framework" / "All_models.py"),
            "threshold_audit.py": _sha256(REPO / "Framework" / "threshold_audit.py"),
        },
    }


def _load_splits(raw_dir, manifest):
    _, members = simargl2022_inventory(include_malware=False)
    frame = load_simargl(raw_dir, TOP_FEATURES, False, members, keep_capture_day=True)
    numeric = [name for name in TOP_FEATURES if name not in CATEGORICAL]
    finite = np.isfinite(frame[numeric].to_numpy(copy=False)).all(axis=1)
    if not finite.all():
        raise ValueError(f"SIMARGL2022 source contains {int((~finite).sum())} non-finite feature rows")
    splits, audit = strict_capture_split(frame, TOP_FEATURES, list(CLASS_NAMES))
    if set(audit) != set(SIMARGL2022_CAPTURE_DAYS):
        raise ValueError("SIMARGL2022 strict capture split inventory differs")
    for name in ("train", "val", "test"):
        _, y = splits[name]
        observed = _support(y)
        if observed != EXPECTED_SUPPORT[name] or observed != audit[name]["support_strict"]:
            raise ValueError(f"SIMARGL2022 {name} support differs from the locked capture-day result")
    manifest["split_audit"] = audit
    return splits


def train(args):
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Output directory must be empty; existing bundles are never overwritten")
    marker = out / "TRAINING_STARTED"
    marker.write_text("Incomplete unless bundle.json exists.\n", encoding="utf-8")

    for key in THREAD_ENV:
        os.environ[key] = str(args.threads)
    identity, members = simargl2022_inventory(include_malware=False)
    manifest = _source_manifest(args.raw_dir, identity, members)
    splits = _load_splits(args.raw_dir, manifest)
    x_train_raw, y_train_multi = splits["train"]
    x_val_raw, y_val_multi = splits["val"]
    x_test_raw, y_test_multi = splits["test"]
    transformed, scaler, encoder, model_features = _fitted_transform(
        x_train_raw, (x_val_raw, x_test_raw)
    )
    x_train, x_val, x_test = transformed
    y_train = (y_train_multi != 0).astype(np.int8)
    y_val = (y_val_multi != 0).astype(np.int8)
    y_test = (y_test_multi != 0).astype(np.int8)
    if set(np.unique(y_train)) != {0, 1} or set(np.unique(y_val)) != {0, 1}:
        raise ValueError("Both Normal and Attack are required in SIMARGL2022 train and validation")

    from All_models import build_and_train_model

    model, name, info, train_seconds = build_and_train_model(
        "lgbm", x_train, y_train, x_val, y_val, n_classes=2, seed=args.seed,
    )
    if name != "lgbm" or list(model.classes_) != [0, 1]:
        raise ValueError("SIMARGL2022 Core requires LightGBM with Normal=0 and Attack=1")

    val_prob = model.predict_proba(x_val)[:, 1]
    selected = select_threshold(y_val, val_prob, 0.01)
    threshold = selected["threshold"]
    test_started = perf_counter()
    test_prob = model.predict_proba(x_test)[:, 1]
    inference_seconds = perf_counter() - test_started
    report = {
        "dataset": DATASET, "scope": "Stage 1 only; sensor ALERT; strict capture-day split",
        "source": manifest, "seed": args.seed, "training": info,
        "runtime": {"python": platform.python_version(),
                    "packages": {package: version(package) for package in
                                 ("numpy", "pandas", "scikit-learn", "lightgbm", "joblib")}},
        "train_seconds": train_seconds, "validation_threshold": selected,
        "selection_split": "2022-03-19 strict capture-day validation, FPR budget 1%",
        "support": {name: {"multiclass": _support(y_multi),
                           "binary": {"normal": int((y_multi == 0).sum()),
                                      "attack": int((y_multi != 0).sum())}}
                    for name, (_, y_multi) in splits.items()},
        "validation_operating_point": _operating_point_with_fnr_interval(y_val, val_prob, threshold),
        "test_operating_point": _operating_point_with_fnr_interval(y_test, test_prob, threshold),
        "test_auc": float(roc_auc_score(y_test, test_prob)),
        "test_average_precision": float(average_precision_score(y_test, test_prob)),
        "test_inference_seconds": inference_seconds,
        "test_inference_rows_per_second": len(y_test) / inference_seconds if inference_seconds else None,
        "attack_class_gate_support": {
            class_name: {"support": int(np.count_nonzero(y_test_multi == index)),
                         "missed": int(np.count_nonzero((y_test_multi == index) & (test_prob < threshold))),
                         "fnr": (float(np.count_nonzero((y_test_multi == index) & (test_prob < threshold)) /
                                       np.count_nonzero(y_test_multi == index))
                                 if np.count_nonzero(y_test_multi == index) else None),
                         "fnr_wilson_95_row_level": (
                             wilson_95(int(np.count_nonzero((y_test_multi == index) & (test_prob < threshold))),
                                       int(np.count_nonzero(y_test_multi == index)))
                             if np.count_nonzero(y_test_multi == index) else None)}
            for index, class_name in enumerate(CLASS_NAMES) if index != 0
        },
        "limitations": [
            "SIMARGL2022 ALERT is a separate sensor version; it does not replace SIMARGL2021 public LABEL in the primary denominator.",
            "Validation and test contain no DoS and only 15 and 14 novel Port Scanning vectors respectively.",
            "Capture days come from the same released sensor collection; this is not an external-site holdout.",
            "Wilson intervals for observed FNR/FPR are descriptive row-level intervals and assume independent rows; capture-level dependence can make them too narrow.",
            "Offline raw feature CSV inference only; no PCAP/live capture or SLA claim.",
        ],
    }
    model_file = out / "model.joblib"
    temp_model = out / "model.joblib.tmp"
    joblib.dump({"model": model, "scaler": scaler, "encoder": encoder,
                 "model_features": model_features}, temp_model, compress=3)
    temp_model.replace(model_file)
    bundle = {
        **save_lime_background(out, x_train, args.seed),
        "schema_version": BUNDLE_SCHEMA, "dataset": DATASET, "source_schema": "ALERT",
        "source_identity": identity, "source_files_sha256": identity["source_files_sha256"],
        "model_file": model_file.name, "model_sha256": _sha256(model_file),
        "input_features": list(TOP_FEATURES), "model_features": model_features,
        "classes": {"0": "Normal", "1": "Attack"}, "threshold": selected,
        "model": "LightGBM binary Stage 1", "training_seed": args.seed,
        "selection_split": "SIMARGL2022 capture-day validation, FPR budget 1%",
    }
    _json_write(out / "evaluation.json", report)
    _json_write(out / "bundle.json", bundle)
    marker.unlink()
    print(json.dumps({"bundle": str(out), "threshold": selected,
                      "validation": report["validation_operating_point"],
                      "test": report["test_operating_point"],
                      "support": report["support"]}, allow_nan=False))


def _load_bundle(directory):
    directory = Path(directory).resolve()
    manifest = json.loads((directory / "bundle.json").read_text(encoding="utf-8"))
    if (manifest.get("schema_version") != BUNDLE_SCHEMA or manifest.get("dataset") != DATASET
            or manifest.get("source_schema") != "ALERT" or manifest.get("input_features") != TOP_FEATURES):
        raise ValueError("Unsupported SIMARGL2022 Core bundle schema or source")
    model_file = directory / manifest["model_file"]
    if model_file.parent.resolve() != directory or _sha256(model_file) != manifest.get("model_sha256"):
        raise ValueError("SIMARGL2022 Core model is missing or checksum differs")
    payload = joblib.load(model_file)
    model, scaler, encoder = payload["model"], payload["scaler"], payload["encoder"]
    model_features = payload["model_features"]
    if (list(model.classes_) != [0, 1] or manifest.get("model_features") != model_features
            or manifest.get("threshold", {}).get("threshold") is None):
        raise ValueError("SIMARGL2022 Core bundle has invalid model classes, features, or gate")
    return manifest, model, scaler, encoder, model_features


def detect(args):
    manifest, model, scaler, encoder, model_features = _load_bundle(args.bundle)
    if (args.max_explained is not None and args.max_explained < 0) or args.top_k <= 0:
        raise ValueError("Explanation limits must be nonnegative and top-k must be positive")
    x, ids = _read_input(args.input_csv, args.id_column)
    transformed = pd.DataFrame(
        np.column_stack((scaler.transform(x[[name for name in TOP_FEATURES if name not in CATEGORICAL]]),
                         encoder.transform(x[list(CATEGORICAL)]))),
        columns=model_features,
    )
    if list(transformed.columns) != model_features or not np.isfinite(transformed.to_numpy()).all():
        raise ValueError("Transformed SIMARGL2022 input differs from model schema")
    started = perf_counter()
    scores = model.predict_proba(transformed)[:, 1]
    inference_ms = (perf_counter() - started) * 1000
    threshold = manifest["threshold"]["threshold"]
    alerts = np.flatnonzero(scores >= threshold)
    selected = alerts[:args.max_explained]
    explanations = {}
    max_additivity_error = None
    if len(selected):
        import shap
        from e5_explain_alerts import shap_margin_parts, top_weights

        rows = transformed.iloc[selected]
        explainer = shap.TreeExplainer(model.booster_, model_output="raw",
                                       feature_perturbation="tree_path_dependent")
        values, base, raw, errors = shap_margin_parts(
            explainer.shap_values(rows), explainer.expected_value,
            model.booster_.predict(rows, raw_score=True), len(model_features),
        )
        max_additivity_error = float(errors.max())
        for position, row_index in enumerate(selected):
            ranked, _ = top_weights(model_features, values[position], args.top_k)
            explanations[int(row_index)] = {
                "raw_margin": float(raw[position]), "base_margin": base,
                "additivity_error": float(errors[position]), "top_contributions": ranked,
            }
    lime_ms = None
    lime_status = "disabled"
    if args.stage1_lime:
        background = load_lime_background(args.bundle, manifest, model_features)
        lime_status = "unavailable: bundle has no LIME background, train a new bundle" if background is None else "included"
        if background is not None and explanations:
            lime_ms = add_lime(explanations, transformed, scores, model, background, CATEGORICAL, args.top_k,
                               manifest.get("training_seed", 42))
    records = []
    for i, (row_id, score) in enumerate(zip(ids, scores)):
        records.append({
            "alert_id": row_id, "input_row_index": i,
            "stage1_attack_score": float(score), "stage1_threshold": float(threshold),
            "decision": "attack" if score >= threshold else "normal",
            "explanation_status": "included" if i in explanations else (
                "not_alert" if score < threshold else "cap_reached"),
            **({"tree_shap": explanations[i]} if i in explanations else {}),
        })
    result = {
        "dataset": DATASET, "source_schema": "ALERT", "stage2": "not_applicable",
        "bundle_model_sha256": manifest["model_sha256"], "input_rows": len(records),
        "alerts": len(alerts), "explained_alerts": len(explanations),
        "inference_ms": inference_ms, "max_tree_shap_additivity_error": max_additivity_error,
        "stage1_lime": lime_status, "stage1_lime_ms": lime_ms,
        "records": records,
        "limitations": ["Feature CSV inference only; labels are not read or required.",
                        "SIMARGL2022 is reported separately from the primary SIMARGL2021 LABEL results.",
                        "Threshold was selected on 2022-03-19 validation; it is not a deployment SLA."],
    }
    out_json, out_html = Path(args.out_json).resolve(), Path(args.out_html).resolve()
    if out_json == out_html or out_json == Path(args.input_csv).resolve() or out_html == Path(args.input_csv).resolve():
        raise ValueError("Input and output paths must be distinct")
    if out_json.exists() or out_html.exists():
        raise FileExistsError("Refusing to overwrite an existing detect report")
    _json_write(out_json, result)
    body = ["<!doctype html><html><meta charset=\"utf-8\"><title>SIMARGL2022 offline alerts</title>",
            "<h1>SIMARGL2022 sensor v1 ALERT: Stage 1</h1>",
            f"<p>{len(alerts)} alert(s) in {len(records)} row(s); {len(explanations)} explained. "
            f"Threshold {threshold:.8g}. Inference {inference_ms:.3f} ms for this batch.</p>"]
    for record in records:
        body.append(f"<section><h2>{html.escape(record['alert_id'])}: {record['decision']}</h2>"
                    f"<p>Attack score {record['stage1_attack_score']:.6g}; "
                    f"threshold {record['stage1_threshold']:.6g}</p>")
        if "tree_shap" in record:
            body.append("<ul>" + "".join(
                f"<li>{html.escape(part['feature'])}: {part['weight']:+.6g}</li>"
                for part in record["tree_shap"]["top_contributions"]
            ) + "</ul>" + lime_html(record["tree_shap"]))
        body.append("</section>")
    body.append("</html>")
    out_html.parent.mkdir(parents=True, exist_ok=True)
    temp_html = out_html.with_name(out_html.name + ".tmp")
    temp_html.write_text("\n".join(body) + "\n", encoding="utf-8")
    temp_html.replace(out_html)
    print(json.dumps({"rows": len(records), "alerts": len(alerts),
                      "explained": len(explanations), "inference_ms": inference_ms}, allow_nan=False))


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    train_p = sub.add_parser("train", help="Train Stage 1 from the audited SIMARGL2022 ALERT sensor")
    train_p.add_argument("--raw-dir", type=Path, required=True)
    train_p.add_argument("--out", type=Path, required=True, help="New or empty bundle directory")
    train_p.add_argument("--seed", type=int, default=42)
    train_p.add_argument("--threads", type=int, default=2)
    detect_p = sub.add_parser("detect-and-explain", help="Score raw SIMARGL feature CSV and explain alerts")
    detect_p.add_argument("--bundle", type=Path, required=True)
    detect_p.add_argument("--input-csv", type=Path, required=True)
    detect_p.add_argument("--out-json", type=Path, required=True)
    detect_p.add_argument("--out-html", type=Path, required=True)
    detect_p.add_argument("--id-column")
    detect_p.add_argument("--max-explained", type=int, help="Default: explain every alert")
    detect_p.add_argument("--top-k", type=int, default=5)
    detect_p.add_argument("--stage1-lime", action=argparse.BooleanOptionalAction, default=True,
                          help="Also explain P(Attack) with LIME (default: on)")
    return p


def main():
    args = parser().parse_args()
    if args.command == "train":
        if args.seed < 0 or args.threads <= 0:
            raise SystemExit("seed must be nonnegative and threads must be positive")
        train(args)
    else:
        detect(args)


if __name__ == "__main__":
    main()
