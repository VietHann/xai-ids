"""Audit Stage 1 LIME against genuine validation vectors routed by a fixed gate."""
import argparse
from collections import defaultdict
import hashlib
from itertools import combinations
import json
import os
import random
import subprocess
import sys
import warnings
from pathlib import Path
from time import perf_counter
from importlib.metadata import version

import numpy as np
import pandas as pd

from All_models import build_and_train_model, load_artifacts, load_dataset_meta
from e1_stage1_bench import attack_metrics, report_metrics, scores
from e3_matched_fpr import validated_probs
from e5_explain_alerts import atomic_write, shap_margin_parts, validate_stage1_schema
from e6_explanation_audit import (compact_rows, dataset_groups, expand_rows, group_magnitudes,
                                  jaccard, lime_weight, sample_routed, top_groups)
from e6_real_neighbors import (gate_ids, in_training, nearest, score_surrogate, source_fingerprints,
                               train_scale, unique_pool, surrogate_values)
from e6_deletion_faithfulness import deletion_faithfulness, training_reference
from threshold_audit import file_sha256, verify_score_manifest


def model_path_for(root, dataset, seed):
    prefix = {"nsl-kdd": "nsl-seed", "cicids-2017": "cic-seed"}[dataset]
    bundle = root / f"{prefix}{seed}"
    return bundle, bundle / "experiment" / dataset / "stage1" / f"seed{seed}"


def summarize(records):
    keys = sorted({key for record in records for key in record})
    return {key: {"n": len(values), "mean": float(np.mean(values)),
                  "median": float(np.median(values)), "p95": float(np.percentile(values, 95))}
            for key in keys if (values := [record[key] for record in records if record.get(key) is not None])}


SIMARGL_DATASET = "simargl2021-public-LABEL"
SIMARGL_SOURCE = "h2020simargl/simargl2021-network-intrusion-detection-dataset"
SIMARGL_SEEDS = [42, 43, 44, 45, 46]
SIMARGL_ARTIFACTS = ("meta.json", "X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl",
                     "X_test.pkl", "Y_test.pkl")
SIMARGL_METRICS = ("fpr", "fnr", "f1", "roc_auc", "average_precision")
SIMARGL_E1_CODE = ("e1_stage1_bench.py", "All_models.py", "threshold_audit.py")


def feature_group_names(dataset, columns, groups):
    if dataset == SIMARGL_DATASET:
        return ["PROTOCOL_MAP" if len(group) > 1 else columns[group[0]] for group in groups]
    return [f"group_{i}" for i in range(len(groups))]


def lime_categorical_names(dataset, columns, groups, categorical_groups):
    """Return category labels in the same order used by compact_rows codes."""
    if dataset != SIMARGL_DATASET or not categorical_groups:
        return None
    if len(categorical_groups) != 1:
        raise ValueError("SIMARGL E6 expects one semantic PROTOCOL_MAP category")
    group_index = categorical_groups[0]
    levels = groups[group_index]
    if len(levels) < 2 or not all(columns[index].startswith("PROTOCOL_MAP_") for index in levels):
        raise ValueError("SIMARGL E6 protocol category levels do not match the encoded schema")
    labels = [columns[index].removeprefix("PROTOCOL_MAP_") for index in levels]
    return {group_index: ["all-zero", *labels]}


def compare_e1_value(actual, expected, name):
    if actual is None or expected is None:
        if actual is expected:
            return
        raise ValueError(f"SIMARGL E1 parity failure for {name}: {actual} != {expected}")
    if isinstance(actual, (int, np.integer)) and isinstance(expected, (int, np.integer)):
        if int(actual) != int(expected):
            raise ValueError(f"SIMARGL E1 parity failure for {name}: {actual} != {expected}")
    elif not np.isclose(float(actual), float(expected), rtol=1e-9, atol=1e-12):
        raise ValueError(f"SIMARGL E1 parity failure for {name}: {actual} != {expected}")


def verify_simargl_inputs(prepared_dir, e1_results, seeds):
    """Fail closed unless this is the audited grouped-vector public-LABEL E1 split."""
    meta_path = prepared_dir / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    identity = meta.get("source_identity", {})
    names, normal = load_dataset_meta(prepared_dir)
    split_audit = meta.get("grouped_split_audit", {})
    split_sizes = {
        "train": meta.get("n_train"), "validation": meta.get("n_val"), "test": meta.get("n_test")}
    audited_splits = split_audit.get("split", {})
    audit_valid = (
        split_audit.get("split_policy") == "grouped-vector-random-keep-label-conflicts"
        and split_audit.get("conflicting_label_vector_groups_retained") == 2773
        and split_audit.get("unique_vector_label_pairs") == 1_269_840
        and split_audit.get("pairwise_feature_vector_overlap") == {
            "train_val": 0, "train_test": 0, "val_test": 0}
        and all(
            audit_name in audited_splits
            and audited_splits[audit_name].get("pair_rows") == split_sizes[split_name]
            and isinstance(audited_splits[audit_name].get("unique_pairs_by_label"), dict)
            and sum(audited_splits[audit_name]["unique_pairs_by_label"].values()) == split_sizes[split_name]
            and isinstance(audited_splits[audit_name].get("conflicting_label_vector_groups"), int)
            for split_name, audit_name in (("train", "train"), ("validation", "val"), ("test", "test"))
        )
        and sum(audited_splits[name]["conflicting_label_vector_groups"]
                for name in ("train", "val", "test")) == 2773
    )
    if (meta.get("dataset") != "RoEduNet-SIMARGL2021" or meta.get("source_schema") != "public-LABEL"
            or identity.get("source") != SIMARGL_SOURCE or identity.get("source_schema") != "public-LABEL"
            or meta.get("split_policy") != "grouped-vector-random-keep-label-conflicts" or not audit_valid
            or meta.get("split_seed") != 42 or meta.get("seed") != 42
            or meta.get("oversample") != "none" or names != ["Normal", "Denial of Service", "Port Scanning"]
            or normal != 0 or split_sizes != {"train": 761896, "validation": 126985, "test": 380959}):
        raise ValueError("SIMARGL E6 requires the audited grouped-vector public-LABEL E1 split")
    hashes = {name: file_sha256(prepared_dir / name) for name in SIMARGL_ARTIFACTS}
    e1_manifest_path = e1_results / "manifest.json"
    e1_manifest = json.loads(e1_manifest_path.read_text(encoding="utf-8"))
    expected_identity = e1_manifest.get("input_sha256", {}).get("simargl2021")
    if expected_identity != hashes:
        raise ValueError("Prepared SIMARGL inputs do not match the E1 manifest")
    if (e1_manifest.get("models") != ["lgbm", "rf", "ada", "knn", "mlp", "dnn", "svm"]
            or e1_manifest.get("seeds") != SIMARGL_SEEDS
            or e1_manifest.get("options") != {"max_fpr": 0.01, "max_epochs": 30, "patience": 5,
                "sample_seed": 42, "max_train_rows": None, "max_validation_rows": None,
                "max_test_rows": None}):
        raise ValueError("SIMARGL E1 manifest is not the approved full 7-model × 5-seed protocol")
    expected_code = e1_manifest.get("code_sha256", {})
    source_root = Path(__file__).resolve().parent
    snapshot_root = source_root.parent / "docs" / "source-snapshots"
    for name in SIMARGL_E1_CODE:
        expected = expected_code.get(name)
        current = source_root / name
        accepted = current.is_file() and file_sha256(current) == expected
        if not accepted:
            # The handoff keeps exact historical E1 sources under content-addressed
            # snapshots. Accept only a byte-for-byte snapshot match; E6 still refits
            # today's code and requires exact metric/threshold parity below.
            candidates = snapshot_root.glob(f"{Path(name).stem}-*.py")
            accepted = any(file_sha256(path) == expected for path in candidates if path.is_file())
        if not accepted:
            raise ValueError(f"E1 source receipt has no matching current file or verified snapshot: {name}")
    receipts, receipt_hashes = {}, {}
    for seed in seeds:
        path = e1_results / "simargl2021" / "lgbm" / f"seed{seed}.json"
        receipt = json.loads(path.read_text(encoding="utf-8"))
        expected_splits = {
            split: {"original_rows": rows, "evaluated_rows": rows, "sample_seed": 42, "limit": None}
            for split, rows in (("train", split_sizes["train"]),
                                ("validation", split_sizes["validation"]),
                                ("test", split_sizes["test"]))
        }
        if (receipt.get("dataset") != "RoEduNet-SIMARGL2021" or receipt.get("model") != "lgbm"
                or receipt.get("seed") != seed or receipt.get("selection_split") != "validation"
                or receipt.get("data_sha256") != hashes or receipt.get("max_epochs") != 30
                or receipt.get("patience") != 5 or receipt.get("threshold", {}).get("max_fpr") != 0.01
                or receipt.get("splits") != expected_splits):
            raise ValueError(f"SIMARGL E1 receipt does not bind the locked split/protocol: {path}")
        receipts[seed] = receipt
        receipt_hashes[str(seed)] = file_sha256(path)
    return meta, hashes, file_sha256(e1_manifest_path), receipts, receipt_hashes


def stage1_source_fingerprints(dataset):
    hashes = source_fingerprints()
    hashes["e6_stage1_real_neighbors.py"] = file_sha256(Path(__file__))
    hashes["e6_deletion_faithfulness.py"] = file_sha256(Path(__file__).resolve().parent / "e6_deletion_faithfulness.py")
    if dataset == SIMARGL_DATASET:
        for name in ("e6_stage1_simargl_refit.py",
                     *SIMARGL_E1_CODE, "e6_explanation_audit.py", "e6_real_neighbors.py"):
            hashes[name] = file_sha256(Path(__file__).resolve().parent / name)
    return hashes


def rebuild_simargl_models(a):
    """Run the E1 parity refits in a fresh LightGBM-only process before importing Torch."""
    meta, input_hashes, e1_manifest_hash, receipts, receipt_hashes = verify_simargl_inputs(
        a.prepared_dir, a.e1_results, a.model_seeds)
    worker = Path(__file__).resolve().parent / "e6_stage1_simargl_refit.py"
    command = [sys.executable, str(worker), "--prepared-dir", str(a.prepared_dir.resolve()),
               "--e1-results", str(a.e1_results.resolve()), "--out", str(a.stage1_rebuild_dir.resolve()),
               "--model-seeds", *map(str, a.model_seeds)]
    subprocess.run(command, cwd=Path(__file__).resolve().parents[1], check=True)
    manifest_path = a.stage1_rebuild_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_source_hashes = {name: file_sha256(Path(__file__).resolve().parent / name) for name in (
        "e6_stage1_real_neighbors.py", "e6_stage1_simargl_refit.py", "e1_stage1_bench.py",
        "All_models.py", "threshold_audit.py", "e6_explanation_audit.py", "e6_real_neighbors.py")}
    if (manifest.get("dataset") != "RoEduNet-SIMARGL2021"
            or manifest.get("source_schema") != "public-LABEL"
            or manifest.get("split_policy") != meta.get("split_policy")
            or manifest.get("split_seed") != 42
            or manifest.get("class_names") != meta.get("class_names")
            or manifest.get("normal_class") != meta.get("normal_class")
            or manifest.get("model") != "lgbm"
            or manifest.get("input_sha256") != input_hashes or manifest.get("e1_manifest_sha256") != e1_manifest_hash
            or manifest.get("e1_receipt_sha256") != receipt_hashes
            or manifest.get("source_files_sha256") != expected_source_hashes
            or manifest.get("model_seeds") != a.model_seeds):
        raise ValueError("SIMARGL refit manifest differs from current E1 inputs or source")
    return meta, input_hashes, e1_manifest_hash, receipts, receipt_hashes, manifest


def load_simargl_rebuilt_seed(rebuild_dir, seed, inputs, e1_manifest_hash, e1_receipt_hash):
    seed_dir = rebuild_dir / f"seed{seed}"
    receipt = json.loads((seed_dir / "receipt.json").read_text(encoding="utf-8"))
    model_path, val_path, test_path = (seed_dir / name for name in (
        "model.joblib", "p_attack_val.npy", "p_attack_test.npy"))
    if (receipt.get("dataset") != "RoEduNet-SIMARGL2021"
            or receipt.get("seed") != seed or receipt.get("source_schema") != "public-LABEL"
            or receipt.get("input_sha256") != inputs
            or receipt.get("e1_manifest_sha256") != e1_manifest_hash
            or receipt.get("e1_receipt_sha256") != e1_receipt_hash
            or receipt.get("model_sha256") != file_sha256(model_path)
            or receipt.get("p_attack_val_sha256") != file_sha256(val_path)
            or receipt.get("p_attack_test_sha256") != file_sha256(test_path)):
        raise ValueError(f"SIMARGL E1-refit receipt failed for seed {seed}")
    model = __import__("joblib").load(model_path)
    p_val = np.load(val_path, allow_pickle=False)
    p_test = np.load(test_path, allow_pickle=False)
    for values, label in ((p_val, "validation"), (p_test, "test")):
        if values.ndim != 1 or not np.isfinite(values).all() or not ((0 <= values) & (values <= 1)).all():
            raise ValueError(f"Invalid SIMARGL rebuilt {label} scores for seed {seed}")
    return model, p_val, p_test, receipt


def reconstruct_simargl_seed(seed, arrays, expected):
    """Rebuild one E1 Stage 1 model and require exact metric/threshold parity."""
    x_train, x_val, x_test, y_train_raw, y_val_raw, y_test_raw = arrays
    y_train = (np.asarray(y_train_raw) != 0).astype(np.int8)
    y_val = (np.asarray(y_val_raw) != 0).astype(np.int8)
    y_test = (np.asarray(y_test_raw) != 0).astype(np.int8)
    if any(np.unique(y).size != 2 for y in (y_train, y_val, y_test)):
        raise ValueError("SIMARGL E1 split must contain both Normal and Attack")
    random.seed(seed)
    np.random.seed(seed)
    model, model_name, training_info, train_seconds = build_and_train_model(
        "lgbm", x_train, y_train, x_val, y_val, n_classes=2, seed=seed, max_epochs=30, patience=5)
    if model_name != "lgbm":
        raise ValueError(f"Expected LightGBM, received {model_name}")
    p_val = scores(model, model_name, x_val)
    from threshold_audit import select_threshold
    threshold = select_threshold(y_val, p_val, 0.01)
    for key in ("threshold", "val_fpr", "val_fnr", "max_fpr"):
        compare_e1_value(threshold[key], expected["threshold"][key], f"seed{seed}.threshold.{key}")
    if threshold.get("rule") != expected["threshold"].get("rule"):
        raise ValueError(f"SIMARGL E1 threshold rule differs for seed {seed}")
    validation = report_metrics(y_val, p_val, threshold["threshold"])
    test_scores = scores(model, model_name, x_test)
    test = report_metrics(y_test, test_scores, threshold["threshold"])
    for split_name, actual in (("validation", validation), ("test", test)):
        for key in SIMARGL_METRICS:
            compare_e1_value(actual[key], expected[split_name][key], f"seed{seed}.{split_name}.{key}")
    classes = attack_metrics(y_test_raw, ["Normal", "Denial of Service", "Port Scanning"], 0,
                             test_scores, threshold["threshold"])
    validation_classes = attack_metrics(y_val_raw, ["Normal", "Denial of Service", "Port Scanning"], 0,
                                        p_val, threshold["threshold"])
    for split_name, actual_classes in (("validation", validation_classes), ("test", classes)):
        for label, metrics in actual_classes.items():
            for key in ("support", "fn", "fnr", "recall"):
                compare_e1_value(metrics[key], expected[split_name]["attack_classes"][label][key],
                                 f"seed{seed}.{split_name}.attack_classes.{label}.{key}")
    for key in ("best_iteration",):
        compare_e1_value(training_info.get(key), expected["training_info"].get(key),
                         f"seed{seed}.training_info.{key}")
    return model, np.asarray(p_val, dtype=np.float64), np.asarray(test_scores, dtype=np.float64), threshold, {
        "threshold": threshold, "training_info": training_info, "train_seconds": float(train_seconds),
        "validation_metrics": validation, "validation_classes": validation_classes,
        "test_metrics": test, "test_classes": classes,
        "validation_score_sha256": hashlib.sha256(np.asarray(p_val, dtype="<f8").tobytes()).hexdigest(),
        "test_score_sha256": hashlib.sha256(np.asarray(test_scores, dtype="<f8").tobytes()).hexdigest(),
    }


def audit(a):
    simargl_refit = None
    if a.dataset == SIMARGL_DATASET:
        simargl_refit = rebuild_simargl_models(a)
    from lime.lime_tabular import LimeTabularExplainer
    import joblib
    import shap
    import torch

    torch.set_num_threads(1)
    names, normal = load_dataset_meta(a.prepared_dir)
    xt, xv, xe = (pd.read_pickle(a.prepared_dir / f"X_{part}.pkl") for part in ("train", "val", "test"))
    yv, ye = (np.asarray(pd.read_pickle(a.prepared_dir / f"Y_{part}.pkl")) for part in ("val", "test"))
    cols = list(xt.columns)
    if any(list(frame.columns) != cols for frame in (xv, xe)):
        raise ValueError("Prepared frame column mismatch")
    if any(y.shape != (len(frame),) or y.dtype.kind not in "iu" or not ((y >= 0) & (y < len(names))).all()
           for y, frame in ((yv, xv), (ye, xe))):
        raise ValueError("Prepared labels are not aligned integer class IDs")
    meta = json.loads((a.prepared_dir / "meta.json").read_text())
    if meta.get("oversample") != "none":
        raise ValueError("Stage 1 LIME background and neighbors must come from genuine, non-resampled data")
    groups = dataset_groups(a.dataset, meta, xt)
    cat = [i for i, group in enumerate(groups) if len(group) > 1]
    group_names = feature_group_names(a.dataset, cols, groups)

    simargl_receipts = None
    simargl_receipt_hashes = None
    simargl_e1_manifest_hash = None
    simargl_input_hashes = None
    simargl_rebuild_manifest = None
    if a.dataset == SIMARGL_DATASET:
        (_, simargl_input_hashes, simargl_e1_manifest_hash, simargl_receipts,
         simargl_receipt_hashes, simargl_rebuild_manifest) = simargl_refit
        reference_model, reference_val_scores, reference_test_scores, reference_receipt = \
            load_simargl_rebuilt_seed(a.stage1_rebuild_dir, 42, simargl_input_hashes,
                                      simargl_e1_manifest_hash, simargl_receipt_hashes["42"])
        routed_val = reference_val_scores >= reference_receipt["threshold"]["threshold"]
        routed_test = reference_test_scores >= reference_receipt["threshold"]["threshold"]
        threshold = float(reference_receipt["threshold"]["threshold"])
        gate_provenance = {
            "kind": "simargl-public-LABEL-e1-refit-parity",
            "e1_manifest_sha256": simargl_e1_manifest_hash,
            "e1_receipt_sha256": simargl_receipt_hashes["42"],
            "threshold": reference_receipt["threshold"],
            "validation_score_sha256": reference_receipt["e1_parity"]["validation_score_sha256"],
            "test_score_sha256": reference_receipt["e1_parity"]["test_score_sha256"],
        }
    else:
        # The seed-42 gate alone chooses which test alerts enter this descriptive audit.
        routed_val, routed_test, threshold, gate_provenance = gate_ids(a, yv, ye, normal)
    rng = np.random.default_rng(a.sample_seed)
    anchor_ids, strata = sample_routed(ye, routed_test, names, a.per_class, rng)
    if not anchor_ids:
        raise ValueError("No routed test anchors")

    pool_ids = np.flatnonzero(routed_val)
    pool = xv.iloc[pool_ids].to_numpy(dtype=float)
    compact_pool = compact_rows(pool, groups)
    keep = unique_pool(compact_pool)
    pool, compact_pool = pool[keep], compact_pool[keep]
    rng = np.random.default_rng(a.sample_seed + 1)
    order = rng.permutation(len(pool))[:a.pool_cap]
    pool, compact_pool = pool[order], compact_pool[order]

    anchors = xe.iloc[anchor_ids].to_numpy(dtype=float)
    compact_anchors = compact_rows(anchors, groups)
    background = xt.iloc[np.random.default_rng(a.sample_seed + 2).choice(
        len(xt), min(a.background, len(xt)), replace=False)].to_numpy(dtype=float)
    compact_background = compact_rows(background, groups)
    compact_train = compact_rows(xt.to_numpy(dtype=float), groups)
    deletion_reference = training_reference(compact_train, groups)
    scales = train_scale(compact_background)
    knn = [nearest(compact_pool, row, cat, scales, a.neighbors) for row in compact_anchors]
    neighbor_idx = np.stack([row[0] for row in knn])
    neighbors = pool[neighbor_idx]
    true_names = [names[ye[i]] for i in anchor_ids]

    reference_flags = np.asarray(in_training(
        np.vstack([compact_anchors, compact_pool[np.unique(neighbor_idx)]]), xt, groups), dtype=bool)
    unique_neighbors, inv = np.unique(neighbor_idx.ravel(), return_inverse=True)
    neighbor_seen = reference_flags[len(anchors):][inv].reshape(neighbor_idx.shape)
    anchor_seen = reference_flags[:len(anchors)]
    vector_overlap = {
        "anchors_seen_in_train": int(anchor_seen.sum()), "anchors": len(anchors),
        "unique_neighbors_seen_in_train": int(reference_flags[len(anchors):].sum()),
        "unique_neighbors": len(unique_neighbors),
        "neighbor_assignments": int(neighbor_idx.size),
        "novel_sensitivity_anchors": int(((~anchor_seen[:, None]) & (~neighbor_seen)).any(axis=1).sum()),
    }

    seeds = {}
    model_artifacts = {}
    rankings_by_seed = []
    expected_source_hashes = stage1_source_fingerprints(a.dataset)
    for seed in a.model_seeds:
        if a.dataset == SIMARGL_DATASET:
            model, probs_val, probs_test, rebuilt_receipt = load_simargl_rebuilt_seed(
                a.stage1_rebuild_dir, seed, simargl_input_hashes,
                simargl_e1_manifest_hash, simargl_receipt_hashes[str(seed)])
            model_artifacts[str(seed)] = {
                "origin": "refit-from-exact-E1-public-LABEL-split in isolated LightGBM worker; no checkpoint existed",
                "e1_receipt_sha256": simargl_receipt_hashes[str(seed)],
                "input_sha256": simargl_input_hashes,
                "refit_receipt_sha256": file_sha256(a.stage1_rebuild_dir / f"seed{seed}" / "receipt.json"),
                "threshold": rebuilt_receipt["threshold"],
                "parity": rebuilt_receipt["e1_parity"],
            }
        else:
            bundle, stage1_dir = model_path_for(a.core_bundles_root, a.dataset, seed)
            # CIC Core is a thin entrypoint; the shared verifier lives in nsl_core.
            from nsl_core import verify_bundle
            if verify_bundle(bundle, a.dataset) != seed:
                raise ValueError(f"Core bundle does not verify as {a.dataset} seed {seed}")
            verify_score_manifest(a.prepared_dir, stage1_dir)
            model_artifacts[str(seed)] = {
                "bundle_json_sha256": file_sha256(bundle / "bundle.json"),
                "stage1_score_manifest_sha256": file_sha256(stage1_dir / "score_manifest.json"),
                "stage1_model_sha256": file_sha256(stage1_dir / "model.joblib"),
                "stage1_threshold_sha256": file_sha256(stage1_dir / "threshold.json"),
                "stage1_test_scores_sha256": file_sha256(stage1_dir / "p_attack_test.npy"),
            }
            model = joblib.load(stage1_dir / "model.joblib")
            probs_test = np.load(stage1_dir / "p_attack_test.npy", mmap_mode="r", allow_pickle=False)
            if probs_test.shape != (len(xe),) or not np.isfinite(probs_test).all() or not ((0 <= probs_test) & (probs_test <= 1)).all():
                raise ValueError("Invalid Stage 1 test probabilities")
            validate_stage1_schema(model, cols)
        if a.dataset == SIMARGL_DATASET and (
            probs_test.shape != (len(xe),) or probs_val.shape != (len(xv),)
            or not np.isfinite(probs_test).all() or not np.isfinite(probs_val).all()
            or not ((0 <= probs_test) & (probs_test <= 1)).all()
            or not ((0 <= probs_val) & (probs_val <= 1)).all()
        ):
            raise ValueError("Invalid reconstructed SIMARGL Stage 1 probabilities")
        validate_stage1_schema(model, cols)

        def predict(values):
            full = expand_rows(values, groups) if cat else np.asarray(values)
            p = validated_probs(model.predict_proba(pd.DataFrame(full, columns=cols)), len(full), 2)
            return p

        anchor_probs = predict(compact_anchors)[:, 1]
        if not np.allclose(anchor_probs, probs_test[anchor_ids], rtol=1e-7, atol=1e-9):
            raise ValueError("Reloaded Stage 1 model scores disagree with recorded test scores")
        neighbor_probs = predict(compact_pool[neighbor_idx.reshape(-1)]).reshape(len(anchors), a.neighbors, 2)[:, :, 1]

        shap_started = perf_counter()
        with warnings.catch_warnings(record=True) as shap_caught:
            warnings.simplefilter("always")
            tree = shap.TreeExplainer(model.booster_, model_output="raw", feature_perturbation="tree_path_dependent")
            shap_values = tree.shap_values(pd.DataFrame(anchors, columns=cols), check_additivity=True)
            shap_weights, _, _, shap_error = shap_margin_parts(
                shap_values, tree.expected_value,
                model.booster_.predict(pd.DataFrame(anchors, columns=cols), raw_score=True), len(cols))
        shap_warning_counts = defaultdict(int)
        for warning in shap_caught:
            shap_warning_counts[type(warning.message).__name__] += 1
        shap_elapsed_ms = (perf_counter() - shap_started) * 1000
        shap_rankings = [top_groups(group_magnitudes(row, groups), a.top_k) for row in shap_weights]
        score_attack = lambda compact: predict(compact)[:, 1]
        tree_deletion = [deletion_faithfulness(
            compact_anchors[i], shap_rankings[i], deletion_reference, score_attack,
            seed=a.sample_seed + seed * 100003 + int(anchor_ids[i]))
            for i in range(len(anchor_ids))]

        variant = "grouped" if cat else "standard"
        categorical_names = lime_categorical_names(a.dataset, cols, groups, cat)
        explainers = {ls: LimeTabularExplainer(
            compact_background, feature_names=group_names if cat else cols,
            categorical_features=cat or None, categorical_names=categorical_names,
            class_names=["Normal", "Attack"],
            mode="classification", random_state=ls,
        ) for ls in a.lime_seeds}
        records, stability, ranks_by_anchor, warnings_by_type = [], [], [], defaultdict(int)
        lime_deletion = []
        per_class = defaultdict(list)
        for i, row in enumerate(compact_anchors):
            vals, ranks, delete_vals = [], [], []
            for lime_seed, explainer in explainers.items():
                begin = perf_counter()
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    explanation = explainer.explain_instance(
                        row, predict, labels=(1,), num_features=min(a.top_k, len(groups)),
                        num_samples=a.lime_samples,
                    )
                latency = (perf_counter() - begin) * 1000
                for warning in caught:
                    warnings_by_type[type(warning.message).__name__] += 1
                raw_neighbors = compact_pool[neighbor_idx[i]] if cat else neighbors[i]
                local_fit, anchor_fit, weights = surrogate_values(
                    explainer, explanation, 1, row, raw_neighbors)
                contributions = np.abs(weights) if cat else group_magnitudes(weights, groups)
                ranking = top_groups(contributions, a.top_k)
                ranks.append(ranking)
                delete_vals.append(deletion_faithfulness(
                    row, ranking, deletion_reference, score_attack,
                    seed=a.sample_seed + seed * 100003 + int(anchor_ids[i])))
                measured = score_surrogate(local_fit, neighbor_probs[i], anchor_fit, anchor_probs[i])
                measured.update(synthetic_fit_r2=float(explanation.score), latency_ms=latency,
                                tree_shap_agreement_jaccard=jaccard(ranking, shap_rankings[i]))
                vals.append(measured)
            rec = {key: float(np.mean([v[key] for v in vals])) for key in vals[0]}
            records.append(rec)
            per_class[true_names[i]].append(rec)
            lime_deletion.append({key: float(np.mean([item[key] for item in delete_vals]))
                                  for key in delete_vals[0]})
            stability.append(float(np.mean([jaccard(x, y) for x, y in combinations(ranks, 2)])))
            ranks_by_anchor.append(ranks[0])
        rankings_by_seed.append(ranks_by_anchor)
        cross_seed = []
        if len(rankings_by_seed) > 1:
            cross_seed = [jaccard(x, y) for old in rankings_by_seed[:-1]
                          for x, y in zip(old, ranks_by_anchor)]
        seeds[seed] = {
            "method": f"stage1_lime_{variant}",
            "overall": summarize(records),
            "by_true_class": {name: summarize(items) for name, items in per_class.items()},
            "tree_shap_ms_per_anchor": shap_elapsed_ms / len(anchors),
            "max_treeshap_additivity_error": float(shap_error.max()),
            "treeshap_warning_counts": dict(shap_warning_counts),
            "within_model_lime_seed_topk_jaccard": {"n": len(stability), "mean": float(np.mean(stability))},
            "cross_model_seed_topk_jaccard": {"n": len(cross_seed), "mean": float(np.mean(cross_seed)) if cross_seed else None},
            "deletion_faithfulness": {
                "reference": "numeric feature median and grouped one-hot mode computed from all training rows",
                "reference_sha256": hashlib.sha256(deletion_reference.astype("<f8").tobytes()).hexdigest(),
                "random_repeats_per_anchor_and_k": 20,
                "tree_shap": {"overall": summarize(tree_deletion),
                              "by_true_class": {name: summarize([r for r, label in zip(tree_deletion, true_names) if label == name])
                                                for name in names if name in true_names}},
                "lime_mean_over_explainer_seeds_per_anchor": {
                    "overall": summarize(lime_deletion),
                    "by_true_class": {name: summarize([r for r, label in zip(lime_deletion, true_names) if label == name])
                                      for name in names if name in true_names}},
                "interpretation": "feature ablation on real test anchors; hybrid rows are not asserted to be valid network flows",
            },
            "warning_counts": dict(warnings_by_type),
        }
        print(f"{a.dataset}: completed Stage 1 model seed {seed} on {len(anchor_ids)} test alerts", flush=True)

    if expected_source_hashes != stage1_source_fingerprints(a.dataset):
        raise RuntimeError("E6 source changed during execution")
    return {
        "dataset": a.dataset, "schema_version": 2,
        "scope": "Stage 1 LIME on routed test alerts; fidelity evaluated on genuine validation vectors",
        "test_scope": ("official KDDTest+" if a.dataset == "nsl-kdd" else
                       "SIMARGL2021 public-LABEL unique-vector stratified random split after full-archive label-conflict curation; not capture holdout"
                       if a.dataset == SIMARGL_DATASET else "CICIDS2017 randomized row split, not day holdout"),
        "reference_gate_seed": 42, "reference_gate_threshold": threshold,
        "reference_gate_provenance": gate_provenance,
        "anchor_strata": strata, "anchors": len(anchor_ids),
        "validation_routed": int(routed_val.sum()), "validation_pool_distinct": len(compact_pool),
        "neighbors_per_anchor": a.neighbors, "per_anchor_furthest_neighbor_distance": {
            "n": len(knn), "mean": float(np.mean([np.max(dist) for _, dist in knn]))},
        "vector_overlap": vector_overlap, "background_rows": len(background),
        "deletion_reference_rows": int(len(xt)), "deletion_k_values": [1, 3, 5],
        "sample_seed": a.sample_seed, "model_seeds": a.model_seeds,
        "model_artifacts": model_artifacts,
        "lime_seeds": a.lime_seeds, "lime_samples": a.lime_samples,
        "top_k": a.top_k, "models": seeds,
        "prepared_metadata_sha256": file_sha256(a.prepared_dir / "meta.json"),
        **({"prepared_input_sha256": simargl_input_hashes,
            "e1_manifest_sha256": simargl_e1_manifest_hash,
            "e1_receipt_sha256": simargl_receipt_hashes,
            "stage1_rebuild_manifest_sha256": file_sha256(a.stage1_rebuild_dir / "manifest.json")}
           if a.dataset == SIMARGL_DATASET else {}),
        "runner_sha256": file_sha256(Path(__file__)),
        "source_files_sha256": {**expected_source_hashes,
                                 "e6_stage1_real_neighbors.py": file_sha256(Path(__file__)),
                                 "e6_deletion_faithfulness.py": file_sha256(Path(__file__).resolve().parent / "e6_deletion_faithfulness.py")},
        "versions": {p: version(p) for p in ("lime", "pytorch-tabnet", "torch", "numpy", "pandas", "scikit-learn")},
        "limitations": [
            "Stage 1 explains P(Attack); it does not explain the Stage 2 attack subtype.",
            "The same seed-42 gate selects anchors and validation neighbors; this is not an independent capture.",
            "Validation participated in model selection; neighbor results are descriptive, not untouched-holdout evidence.",
            "LIME fits on synthetic perturbations; fidelity is scored on genuine validation vectors.",
            "No causal interpretation, SOC review, or operational SLA is established.",
        ] + (["SIMARGL public-LABEL inherited pre-split full-archive label-conflict curation; this random unique-vector split is not an independent capture."]
             if a.dataset == SIMARGL_DATASET else []),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", required=True, choices=("nsl-kdd", "cicids-2017", SIMARGL_DATASET))
    p.add_argument("--prepared-dir", required=True, type=Path)
    p.add_argument("--stage1-dir", type=Path, help="Reference seed-42 Stage 1 receipt for NSL/CICIDS")
    p.add_argument("--core-bundles-root", type=Path, help="Core bundle root for NSL/CICIDS Stage 1 seeds 42–46")
    p.add_argument("--e1-results", type=Path, help="Locked E1 results directory for SIMARGL public-LABEL")
    p.add_argument("--stage1-rebuild-dir", type=Path,
                   help="New directory for isolated, E1-parity-checked SIMARGL Stage 1 model/score artifacts")
    p.add_argument("--out", required=True, type=Path)
    for name, value in (("per-class", 30), ("neighbors", 24), ("pool-cap", 8192),
                        ("background", 512), ("lime-samples", 500), ("top-k", 5),
                        ("sample-seed", 101)):
        p.add_argument("--" + name, type=int, default=value)
    p.add_argument("--model-seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    p.add_argument("--lime-seeds", type=int, nargs="+", default=[42, 43, 44])
    a = p.parse_args()
    for name in ("prepared_dir", "stage1_dir", "core_bundles_root", "e1_results",
                 "stage1_rebuild_dir", "out"):
        value = getattr(a, name)
        if value is not None:
            setattr(a, name, value.resolve())
    if a.dataset == SIMARGL_DATASET:
        if not a.e1_results or not a.stage1_rebuild_dir:
            p.error("SIMARGL public-LABEL requires --e1-results and --stage1-rebuild-dir")
        if a.model_seeds != SIMARGL_SEEDS or a.lime_seeds != [42, 43, 44] or any((
            a.per_class != 30, a.neighbors != 24, a.pool_cap != 8192, a.background != 512,
            a.lime_samples != 500, a.top_k != 5, a.sample_seed != 101,
        )):
            p.error("SIMARGL E6 parameters are locked: model seeds 42–46, LIME seeds 42–44, 30/class, 24 neighbors, 8192 pool, 512 background, 500 samples, top-5, sample seed 101")
    elif not a.stage1_dir or not a.core_bundles_root:
        p.error("NSL-KDD/CICIDS require --stage1-dir and --core-bundles-root")
    if a.out.exists():
        p.error("Output exists; choose a new path")
    if min(a.per_class, a.neighbors, a.pool_cap, a.background, a.lime_samples, a.top_k) < 1:
        p.error("Sizes must be positive")
    if any(len(set(values)) != len(values) or len(values) < 2 for values in (a.model_seeds, a.lime_seeds)):
        p.error("Need at least two distinct model and LIME seeds")
    initial = stage1_source_fingerprints(a.dataset)
    result = audit(a)
    if initial != stage1_source_fingerprints(a.dataset) or result["runner_sha256"] != initial["e6_stage1_real_neighbors.py"]:
        raise RuntimeError("Audit source changed during execution; discard run")
    atomic_write(a.out, json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"dataset": result["dataset"], "anchors": result["anchors"],
                      "model_seeds": result["model_seeds"], "out": str(a.out)}, sort_keys=True))


if __name__ == "__main__":
    main()
