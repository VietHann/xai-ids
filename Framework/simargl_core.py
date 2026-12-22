"""Train and use a one-stage offline Core bundle for public SIMARGL2021 v1."""
import argparse
import csv
import hashlib
import html
import json
import os
import platform
from pathlib import Path
import shutil
import sys
from importlib.metadata import version
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import MaxAbsScaler, OneHotEncoder

REPO = Path(__file__).resolve().parents[1]
SIMARGL = REPO / "RoEduNet-SIMARGL2021"
sys.path.insert(0, str(SIMARGL))
sys.path.insert(0, str(REPO / "Framework"))

from public_archive_audit import CLASSES, LABELS, MEMBERS, NUMERIC, TOP_FEATURES  # noqa: E402
from public_forward_stage1 import (  # noqa: E402
    COUNT, HASH, LABEL, PROTO, collapse, extract_member, label_groups, make_splits,
    read_cache, validate_member, weighted_metrics, write_cache,
)
from threshold_audit import operating_point, select_threshold  # noqa: E402

DATASET = "SIMARGL2021 public v1"
BUNDLE_SCHEMA = 1
THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def _sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _json_write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(path)


LIME_BACKGROUND_ROWS = 512
LIME_SAMPLES = 500


def save_lime_background(directory, x_train, seed):
    """Store genuine transformed train rows for Stage 1 LIME and return the bundle fields that bind them."""
    rows = np.sort(np.random.default_rng(seed).choice(
        len(x_train), min(LIME_BACKGROUND_ROWS, len(x_train)), replace=False))
    path = Path(directory) / "lime-background.npy"
    np.save(path, x_train.iloc[rows].to_numpy(dtype=np.float64), allow_pickle=False)
    return {"lime_background_file": path.name, "lime_background_sha256": _sha256(path),
            "lime_background_rows": len(rows)}


def load_lime_background(directory, manifest, model_features):
    """Return the background frame, or None for a bundle trained before LIME support."""
    if "lime_background_file" not in manifest:
        return None
    directory = Path(directory).resolve()
    path = directory / manifest["lime_background_file"]
    if path.parent.resolve() != directory or _sha256(path) != manifest.get("lime_background_sha256"):
        raise ValueError("SIMARGL LIME background is missing or its checksum differs")
    values = np.load(path, allow_pickle=False)
    if values.ndim != 2 or values.shape[1] != len(model_features) or not np.isfinite(values).all():
        raise ValueError("SIMARGL LIME background does not match the model schema")
    return pd.DataFrame(values, columns=model_features)


def add_lime(explanations, transformed, scores, model, background, categorical, top_k, seed):
    """Add a P(Attack) LIME surrogate to each explained alert; one-hot columns of a field move together."""
    from stage1_lime import Stage1Lime

    columns = list(transformed.columns)
    grouped = [tuple(j for j, name in enumerate(columns) if name.startswith(f"{field}_")) for field in categorical]
    used = {j for group in grouped for j in group}
    groups = [group for group in grouped if group] + [(j,) for j in range(len(columns)) if j not in used]
    engine = Stage1Lime(model, background, seed, groups)
    started = perf_counter()
    for i, explanation in explanations.items():
        explanation["stage1_lime"], _ = engine.explain(
            transformed.iloc[i].to_numpy(dtype=np.float64), scores[i], min(top_k, len(groups)), LIME_SAMPLES)
    return (perf_counter() - started) * 1000


def lime_html(explanation):
    if "stage1_lime" not in explanation:
        return ""
    lime = explanation["stage1_lime"]
    return (f"<p>LIME for P(Attack), surrogate R2 {lime['surrogate_r2']:.3g}</p><ul>" + "".join(
        f"<li>{html.escape(part['group'])}: {part['weight']:+.6g}</li>" for part in lime["top_groups"]) + "</ul>")


def _fitted_transform(train, others):
    scaler = MaxAbsScaler().fit(train[NUMERIC])
    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=np.float32)
    encoder.fit(train[[PROTO]])
    names = [*NUMERIC, *encoder.get_feature_names_out([PROTO]).tolist()]

    def apply(frame):
        values = np.column_stack((scaler.transform(frame[NUMERIC]), encoder.transform(frame[[PROTO]])))
        result = pd.DataFrame(values, columns=names, index=frame.index)
        if not np.isfinite(result.to_numpy()).all():
            raise ValueError("Transformed SIMARGL features must be finite")
        return result

    return [apply(frame) for frame in (train, *others)], scaler, encoder, names


def _source_manifest(archive, audit_path, audit, chunk_rows):
    if chunk_rows <= 0:
        raise ValueError("Chunk size must be positive")
    archive_sha = _sha256(archive)
    audit_sha = _sha256(audit_path)
    if (audit.get("provenance", {}).get("archive_sha256") != archive_sha
            or audit.get("mapping") != LABELS or audit.get("top_features") != TOP_FEATURES):
        raise ValueError("Archive, schema, or labels differ from the SIMARGL2021 public audit")
    return {
        "dataset": DATASET, "source_schema": "public-LABEL", "archive_sha256": archive_sha,
        "audit_sha256": audit_sha, "chunk_rows": chunk_rows,
        "members": list(MEMBERS), "raw_features": list(TOP_FEATURES),
        "label_mapping": LABELS,
        "code_sha256": {
            "simargl_core.py": _sha256(Path(__file__)),
            "public_forward_stage1.py": _sha256(SIMARGL / "public_forward_stage1.py"),
            "public_archive_audit.py": _sha256(SIMARGL / "public_archive_audit.py"),
            "simargl_preprocessing.py": _sha256(SIMARGL / "simargl_preprocessing.py"),
            "All_models.py": _sha256(REPO / "Framework" / "All_models.py"),
            "threshold_audit.py": _sha256(REPO / "Framework" / "threshold_audit.py"),
        },
    }


def _load_forward_data(archive, audit, work, chunk_rows, cache_source=None):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    manifest_path = work / "manifest.json"
    manifest = {"source": "h2020simargl/simargl2021-network-intrusion-detection-dataset",
                **_source_manifest(archive, audit[0], audit[1], chunk_rows)}
    if manifest_path.exists():
        if json.loads(manifest_path.read_text(encoding="utf-8")) != manifest:
            raise ValueError("SIMARGL cache is bound to different data, audit, code, or chunk size")
    else:
        if any(work.iterdir()):
            raise ValueError("Refusing to adopt a nonempty SIMARGL cache without its manifest")
        _json_write(manifest_path, manifest)

    parts = {}
    cache_manifest = work / "cache-files.json"
    cache_receipt = {"source_manifest_sha256": hashlib.sha256(
        json.dumps(manifest, sort_keys=True).encode()).hexdigest(), "member_sha256": {}}
    if cache_manifest.exists():
        stored = json.loads(cache_manifest.read_text(encoding="utf-8"))
        if stored.get("source_manifest_sha256") != cache_receipt["source_manifest_sha256"]:
            raise ValueError("SIMARGL cache receipt refers to different source or code")
        cache_receipt = stored

    def save_cache_receipt():
        _json_write(cache_manifest, cache_receipt)

    imported = {}
    if cache_source is not None:
        source = Path(cache_source)
        old_manifest_path, old_receipt_path = source / "manifest.json", source / "cache-files.json"
        if not old_manifest_path.is_file() or not old_receipt_path.is_file():
            raise ValueError("Reusable cache needs its source manifest and per-member receipt")
        old_manifest = json.loads(old_manifest_path.read_text(encoding="utf-8"))
        old_receipt = json.loads(old_receipt_path.read_text(encoding="utf-8"))
        expected_code = {
            "public_forward_stage1.py": _sha256(SIMARGL / "public_forward_stage1.py"),
            "public_archive_audit.py": _sha256(SIMARGL / "public_archive_audit.py"),
            "simargl_preprocessing.py": _sha256(SIMARGL / "simargl_preprocessing.py"),
        }
        old_manifest_digest = hashlib.sha256(json.dumps(old_manifest, sort_keys=True).encode()).hexdigest()
        old_code = old_manifest.get("code_sha256", {})
        if (old_manifest.get("archive_sha256") != manifest["archive_sha256"]
                or old_manifest.get("labels") != LABELS
                or old_manifest.get("top_features") != TOP_FEATURES
                or any(old_code.get(name) != digest for name, digest in expected_code.items())
                or old_receipt.get("source_manifest_sha256") != old_manifest_digest):
            raise ValueError("Reusable SIMARGL cache source identity or extraction code differs")
        for member in MEMBERS:
            source_file = source / f"{member}.npz"
            digest = old_receipt.get("member_sha256", {}).get(member)
            if not source_file.is_file() or _sha256(source_file) != digest:
                raise ValueError(f"Reusable SIMARGL cache member missing or checksum mismatch: {member}")
            frame = read_cache(source_file)
            validate_member(frame, audit[1]["parts"][member])
            imported[member] = digest

    import zipfile
    with zipfile.ZipFile(archive) as source:
        if {name for name in source.namelist() if name.lower().endswith(".csv")} != set(MEMBERS):
            raise ValueError("SIMARGL archive inventory differs from the audited four-member v1")
        for member in MEMBERS:
            cache = work / f"{member}.npz"
            if cache.exists():
                if cache_receipt["member_sha256"].get(member) != _sha256(cache):
                    raise ValueError(f"SIMARGL cache checksum missing or mismatched: {member}")
                frame = read_cache(cache)
            elif member in imported:
                source_file = Path(cache_source) / f"{member}.npz"
                shutil.copy2(source_file, cache)
                cache_receipt["member_sha256"][member] = _sha256(cache)
                save_cache_receipt()
                frame = read_cache(cache)
            else:
                print(f"Reconstructing {member}", flush=True)
                frame = extract_member(source, member, chunk_rows)
                write_cache(cache, frame)
                cache_receipt["member_sha256"][member] = _sha256(cache)
                save_cache_receipt()
            validate_member(frame, audit[1]["parts"][member])
            parts[member] = frame
            print(f"{member}: {len(frame):,} unique labeled vectors", flush=True)

    train, val, test, val_new, test_new = make_splits(parts)
    for split, frame, mask in (("validation", parts[MEMBERS[2]], val_new),
                               ("test", parts[MEMBERS[3]], test_new)):
        for i, kind in enumerate(CLASSES):
            actual = int((mask & frame[LABEL].eq(i).to_numpy()).sum())
            expected = audit[1]["forward_file_split"][split]["by_class"][kind][
                "remaining_unique_same_label_vectors"]
            if actual != expected:
                raise ValueError(f"Strict {split} support differs from the audited split")

    strict_val, strict_test = val[val_new], test[test_new]
    transformed, scaler, encoder, model_features = _fitted_transform(train, (strict_val, test))
    x_train, x_val, x_test = transformed
    y_train, y_val, y_test = (frame[LABEL].ne(0).to_numpy(dtype=np.int8)
                              for frame in (train, strict_val, test))
    if any(set(np.unique(y)) != {0, 1} for y in (y_train, y_val, y_test[test_new])):
        raise ValueError("Both binary classes are required in train, strict validation, and strict test")
    return {
        "manifest": manifest, "parts": parts, "train": train, "strict_val": strict_val,
        "test": test, "test_new": test_new, "x_train": x_train, "x_val": x_val,
        "x_test": x_test, "y_train": y_train, "y_val": y_val, "y_test": y_test,
        "scaler": scaler, "encoder": encoder, "model_features": model_features,
    }


def train(args):
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Output directory must be empty; existing bundles are never overwritten")
    marker = out / "TRAINING_STARTED"
    marker.write_text("Incomplete unless bundle.json exists.\n", encoding="utf-8")

    for key in THREAD_ENV:
        os.environ[key] = str(args.threads)
    audit_data = json.loads(Path(args.audit).read_text(encoding="utf-8"))
    data = _load_forward_data(Path(args.archive), (Path(args.audit), audit_data), args.work,
                              args.chunk_rows, args.cache_source)

    from All_models import build_and_train_model
    model, name, info, seconds = build_and_train_model(
        "lgbm", data["x_train"], data["y_train"], data["x_val"], data["y_val"],
        n_classes=2, seed=args.seed,
    )
    if name != "lgbm" or list(model.classes_) != [0, 1]:
        raise ValueError("SIMARGL Core requires the audited LightGBM model and Normal=0/Attack=1 order")

    val_prob = model.predict_proba(data["x_val"])[:, 1]
    selected = select_threshold(data["y_val"], val_prob, 0.01)
    threshold = selected["threshold"]
    test_prob = model.predict_proba(data["x_test"])[:, 1]
    strict = data["test_new"]
    strict_metrics = weighted_metrics(data["y_test"][strict], test_prob[strict], threshold,
                                      np.ones(int(strict.sum()), dtype=np.int64))
    all_metrics = weighted_metrics(data["y_test"], test_prob, threshold,
                                   np.ones(len(data["y_test"]), dtype=np.int64))
    source_weighted = weighted_metrics(data["y_test"], test_prob, threshold,
                                       data["test"][COUNT].to_numpy(dtype=np.int64))
    report = {
        "dataset": DATASET, "scope": "Stage 1 only; public-LABEL; temporal file split",
        "provenance": data["manifest"], "seed": args.seed, "training": info,
        "runtime": {"python": platform.python_version(),
                    "packages": {name: version(name) for name in
                                 ("numpy", "pandas", "scikit-learn", "lightgbm", "joblib")}},
        "train_seconds": seconds, "train_members": list(MEMBERS[:2]),
        "validation_member": MEMBERS[2], "test_member": MEMBERS[3],
        "selection_split": "strict_validation_part3", "model_features": data["model_features"],
        "support": {"train": label_groups(data["train"]),
                    "validation_strict": label_groups(data["strict_val"]),
                    "test_strict": label_groups(data["test"].loc[strict]),
                    "test_all_distinct": label_groups(data["test"])},
        "threshold": selected, "validation_strict": operating_point(data["y_val"], val_prob, threshold),
        "test_strict": strict_metrics, "test_all_distinct": all_metrics,
        "test_weighted_source": source_weighted,
        "limitations": [
            "SIMARGL2021 public LABEL archive, not the SIMARGL2022 ALERT sensor files.",
            "Strict temporal test support is small and contains no DoS; it is not an independent capture certification.",
            "Metrics are unweighted over distinct strict-test vectors; source-weighted metrics are reported separately.",
            "Offline feature CSV input only; no PCAP/live capture or SLA claim.",
        ],
    }
    model_file = out / "model.joblib"
    tmp_model = out / "model.joblib.tmp"
    joblib.dump({"model": model, "scaler": data["scaler"], "encoder": data["encoder"],
                 "model_features": data["model_features"]}, tmp_model, compress=3)
    tmp_model.replace(model_file)
    bundle = {
        **save_lime_background(out, data["x_train"], args.seed),
        "schema_version": BUNDLE_SCHEMA, "dataset": DATASET, "source_schema": "public-LABEL",
        "archive_sha256": data["manifest"]["archive_sha256"], "model_file": model_file.name,
        "model_sha256": _sha256(model_file), "input_features": list(TOP_FEATURES),
        "numeric_features": list(NUMERIC), "protocol_feature": PROTO,
        "classes": {"0": "Normal", "1": "Attack"}, "threshold": selected,
        "model": "LightGBM binary Stage 1", "training_seed": args.seed,
        "runtime": report["runtime"],
        "selection_split": "part3 strict validation, FPR budget 1%",
    }
    _json_write(out / "evaluation.json", report)
    _json_write(out / "bundle.json", bundle)
    marker.unlink()
    print(json.dumps({"bundle": str(out), "threshold": selected,
                      "strict_test": strict_metrics, "all_distinct_test": all_metrics}, allow_nan=False))


def _read_input(path, id_column):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        if header and any(len(row) != len(header) for row in reader if row):
            raise ValueError("CSV has a row with the wrong number of fields")
    if not header or len(header) != len(set(header)):
        raise ValueError("Input CSV needs a header with unique column names")
    if id_column is not None and (id_column in TOP_FEATURES or id_column not in header):
        raise ValueError("ID column must exist and must not be a model feature")
    feature_header = [name for name in header if name != id_column]
    if feature_header != TOP_FEATURES:
        raise ValueError("CSV columns must exactly match the SIMARGL public feature schema and order")
    df = pd.read_csv(path, dtype={PROTO: "string", **{name: "string" for name in ([id_column] if id_column else [])}},
                     index_col=False, on_bad_lines="error")
    if not len(df):
        raise ValueError("Input CSV has no feature rows")
    protocol = df[PROTO].fillna("").str.strip()
    if protocol.eq("").any():
        raise ValueError("PROTOCOL_MAP must be nonempty")
    numeric = df[NUMERIC].apply(pd.to_numeric, errors="raise").to_numpy(dtype=np.float32)
    if not np.isfinite(numeric).all():
        raise ValueError("Numeric SIMARGL features must be finite")
    x = pd.DataFrame(numeric, columns=NUMERIC)
    x[PROTO] = protocol.to_numpy(dtype=object)
    x = x[TOP_FEATURES]
    if id_column:
        ids = df[id_column].astype(str).tolist()
    else:
        ids = [f"row-{i + 1}" for i in range(len(x))]
    if any(not item.strip() for item in ids) or len(set(ids)) != len(ids):
        raise ValueError("Row IDs must be nonempty and unique")
    return x, ids


def _load_bundle(directory):
    directory = Path(directory)
    manifest = json.loads((directory / "bundle.json").read_text(encoding="utf-8"))
    if manifest.get("schema_version") != BUNDLE_SCHEMA or manifest.get("dataset") != DATASET:
        raise ValueError("Unsupported SIMARGL Core bundle schema or dataset")
    if manifest.get("source_schema") != "public-LABEL" or manifest.get("input_features") != TOP_FEATURES:
        raise ValueError("SIMARGL Core bundle has an unexpected source schema")
    model_file = directory / manifest["model_file"]
    if model_file.parent.resolve() != directory.resolve() or _sha256(model_file) != manifest.get("model_sha256"):
        raise ValueError("SIMARGL Core model is missing or its checksum differs")
    payload = joblib.load(model_file)
    model, scaler, encoder = payload["model"], payload["scaler"], payload["encoder"]
    names = payload["model_features"]
    if list(model.classes_) != [0, 1] or len(names) != len(set(names)):
        raise ValueError("SIMARGL Core bundle model has an invalid class or feature order")
    if manifest.get("threshold", {}).get("threshold") is None:
        raise ValueError("SIMARGL Core bundle is missing its selected gate threshold")
    return manifest, model, scaler, encoder, names


def detect(args):
    manifest, model, scaler, encoder, model_features = _load_bundle(args.bundle)
    if (args.max_explained is not None and args.max_explained < 0) or args.top_k <= 0:
        raise ValueError("Explanation limits must be nonnegative and top-k must be positive")
    x, ids = _read_input(args.input_csv, args.id_column)
    transformed = pd.DataFrame(
        np.column_stack((scaler.transform(x[NUMERIC]), encoder.transform(x[[PROTO]]))),
        columns=model_features,
    )
    if list(transformed.columns) != model_features or not np.isfinite(transformed.to_numpy()).all():
        raise ValueError("Transformed input differs from the model schema or contains non-finite values")
    started = perf_counter()
    scores = model.predict_proba(transformed)[:, 1]
    elapsed_ms = (perf_counter() - started) * 1000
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
            lime_ms = add_lime(explanations, transformed, scores, model, background, (PROTO,), args.top_k,
                               manifest.get("training_seed", 42))
    records = []
    for i, (row_id, score) in enumerate(zip(ids, scores)):
        record = {
            "alert_id": row_id, "input_row_index": i,
            "stage1_attack_score": float(score), "stage1_threshold": float(threshold),
            "decision": "attack" if score >= threshold else "normal",
            "explanation_status": "included" if i in explanations else (
                "not_alert" if score < threshold else "cap_reached"),
        }
        if i in explanations:
            record["tree_shap"] = explanations[i]
        records.append(record)
    result = {
        "dataset": DATASET, "source_schema": "public-LABEL", "stage2": "not_applicable",
        "bundle_model_sha256": manifest["model_sha256"], "input_rows": len(records),
        "alerts": int(len(alerts)), "explained_alerts": len(explanations),
        "inference_ms": elapsed_ms, "max_tree_shap_additivity_error": max_additivity_error,
        "stage1_lime": lime_status, "stage1_lime_ms": lime_ms,
        "records": records,
        "limitations": ["Feature CSV inference only; no labels are read or required.",
                        "The threshold is selected on SIMARGL2021 public part 3; this is not a deployment SLA.",
                        "The strict historical test has only 39 new Attack vectors, all Port Scanning."],
    }
    out_json, out_html = Path(args.out_json).resolve(), Path(args.out_html).resolve()
    if out_json == out_html or out_json == Path(args.input_csv).resolve() or out_html == Path(args.input_csv).resolve():
        raise ValueError("Input and output paths must be distinct")
    if out_json.exists() or out_html.exists():
        raise FileExistsError("Refusing to overwrite an existing detect report")
    _json_write(out_json, result)
    body = ["<!doctype html><html><meta charset=\"utf-8\"><title>SIMARGL offline alerts</title>",
            "<h1>SIMARGL2021 public v1: Stage 1 alerts</h1>",
            f"<p>{len(alerts)} alert(s) in {len(records)} row(s); {len(explanations)} explained. "
            f"Threshold {threshold:.8g}. Inference {elapsed_ms:.3f} ms for this batch.</p>"]
    for record in records:
        body.append(f"<section><h2>{html.escape(record['alert_id'])}: {record['decision']}</h2>"
                    f"<p>Attack score {record['stage1_attack_score']:.6g}; "
                    f"threshold {record['stage1_threshold']:.6g}</p>")
        if "tree_shap" in record:
            parts = record["tree_shap"]["top_contributions"]
            body.append("<ul>" + "".join(
                f"<li>{html.escape(part['feature'])}: {part['weight']:+.6g}</li>" for part in parts
            ) + "</ul>" + lime_html(record["tree_shap"]))
        body.append("</section>")
    body.append("</html>")
    out_html.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_html.with_name(out_html.name + ".tmp")
    tmp.write_text("\n".join(body) + "\n", encoding="utf-8")
    tmp.replace(out_html)
    print(json.dumps({"rows": len(records), "alerts": len(alerts),
                      "explained": len(explanations), "inference_ms": elapsed_ms}, allow_nan=False))


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    train_p = sub.add_parser("train", help="Train Stage 1 from SIMARGL2021 public v1 LABEL archive")
    train_p.add_argument("--archive", type=Path, required=True)
    train_p.add_argument("--audit", type=Path, required=True)
    train_p.add_argument("--work", type=Path, required=True, help="Private vector cache; do not publish")
    train_p.add_argument("--cache-source", type=Path,
                         help="Optional verified cache from the public E1 preparation; copied, never modified")
    train_p.add_argument("--out", type=Path, required=True, help="New or empty bundle directory")
    train_p.add_argument("--chunk-rows", type=int, default=250_000)
    train_p.add_argument("--seed", type=int, default=42)
    train_p.add_argument("--threads", type=int, default=2)
    detect_p = sub.add_parser("detect-and-explain", help="Score feature CSV and explain routed alerts")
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
