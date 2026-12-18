import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e6_explanation_audit import compact_rows, dataset_groups, expand_rows
from e6_stage1_real_neighbors import (SIMARGL_ARTIFACTS, SIMARGL_E1_CODE, SIMARGL_SEEDS,
                                     SIMARGL_DATASET, compare_e1_value, feature_group_names,
                                     lime_categorical_names,
                                     stage1_source_fingerprints, verify_simargl_inputs)
from e6_stage1_simargl_refit import (prepare_output, preserve_incomplete_seed,
                                    seed_receipt_matches)
from threshold_audit import file_sha256


def simargl_meta(columns):
    return {
        "dataset": "RoEduNet-SIMARGL2021", "source_schema": "public-LABEL",
        "source_identity": {
            "source": "h2020simargl/simargl2021-network-intrusion-detection-dataset",
            "source_schema": "public-LABEL",
        },
        "normal_class": "Normal",
        "class_names": ["Normal", "Denial of Service", "Port Scanning"],
        "oversample": "none", "categorical_columns": ["PROTOCOL_MAP"],
        "feature_names": columns,
    }


def test_simargl_protocol_one_hot_is_one_semantic_categorical_group():
    columns = [f"numeric_{i}" for i in range(11)] + [
        "PROTOCOL_MAP_gre", "PROTOCOL_MAP_icmp", "PROTOCOL_MAP_tcp", "PROTOCOL_MAP_udp"]
    frame = pd.DataFrame(np.zeros((4, 15)), columns=columns)
    frame.iloc[1, 11] = 1
    frame.iloc[2, 12] = 1
    frame.iloc[3, 14] = 1
    groups = dataset_groups("simargl2021-public-LABEL", simargl_meta(columns), frame)
    assert groups == [(j,) for j in range(11)] + [(11, 12, 13, 14)]
    assert lime_categorical_names("simargl2021-public-LABEL", columns, groups, [11]) == {
        11: ["all-zero", "gre", "icmp", "tcp", "udp"]}
    assert feature_group_names("simargl2021-public-LABEL", columns, groups)[-1] == "PROTOCOL_MAP"
    compact = compact_rows(frame.to_numpy(), groups)
    np.testing.assert_array_equal(compact[:, -1], [0, 1, 2, 4])
    np.testing.assert_array_equal(expand_rows(compact, groups), frame.to_numpy())
    with pytest.raises(ValueError, match="one-hot"):
        compact_rows(np.array([[0.] * 11 + [1, 1, 0, 0]]), groups)

    five_level_columns = [f"numeric_{i}" for i in range(11)] + [
        "PROTOCOL_MAP_gre", "PROTOCOL_MAP_icmp", "PROTOCOL_MAP_ipv6-icmp",
        "PROTOCOL_MAP_tcp", "PROTOCOL_MAP_udp"]
    five_level = pd.DataFrame(np.zeros((6, 16)), columns=five_level_columns)
    five_level.iloc[1, 13] = 1
    five_groups = dataset_groups("simargl2021-public-LABEL", simargl_meta(five_level_columns), five_level)
    assert five_groups == [(j,) for j in range(11)] + [(11, 12, 13, 14, 15)]
    assert lime_categorical_names("simargl2021-public-LABEL", five_level_columns, five_groups, [11]) == {
        11: ["all-zero", "gre", "icmp", "ipv6-icmp", "tcp", "udp"]}
    five_compact = compact_rows(five_level.to_numpy(), five_groups)
    np.testing.assert_array_equal(five_compact[:, -1], [0, 3, 0, 0, 0, 0])
    np.testing.assert_array_equal(expand_rows(five_compact, five_groups), five_level.to_numpy())


def write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


def test_simargl_e1_refit_resume_reuses_only_matching_seed_and_preserves_partial(tmp_path):
    out = prepare_output(tmp_path / "refit", {
        "input_sha256": {"meta.json": "input-hash"},
        "e1_manifest_sha256": "manifest-hash",
        "e1_receipt_sha256": {"42": "receipt-hash"},
    })
    seed_dir = out / "seed42"
    seed_dir.mkdir()
    model, val, test = (seed_dir / name for name in (
        "model.joblib", "p_attack_val.npy", "p_attack_test.npy"))
    model.write_bytes(b"model")
    val.write_bytes(b"validation scores")
    test.write_bytes(b"test scores")
    receipt = {
        "dataset": "RoEduNet-SIMARGL2021", "source_schema": "public-LABEL", "seed": 42,
        "input_sha256": {"meta.json": "input-hash"},
        "e1_manifest_sha256": "manifest-hash", "e1_receipt_sha256": "receipt-hash",
        "model_sha256": file_sha256(model), "p_attack_val_sha256": file_sha256(val),
        "p_attack_test_sha256": file_sha256(test),
    }
    write_json(seed_dir / "receipt.json", receipt)
    assert seed_receipt_matches(seed_dir, 42, json.loads((out / "manifest.json").read_text()))
    test.write_bytes(b"tampered scores")
    assert not seed_receipt_matches(seed_dir, 42, json.loads((out / "manifest.json").read_text()))
    with pytest.raises(ValueError, match="identity differs"):
        prepare_output(out, {"different": "run"})

    partial = out / "seed43"
    partial.mkdir()
    (partial / "interrupted.tmp").write_bytes(b"partial")
    preserve_incomplete_seed(partial)
    assert not partial.exists()
    archived = list((out / ".recovery").glob("seed43-*"))
    assert len(archived) == 1
    assert (archived[0] / "interrupted.tmp").read_bytes() == b"partial"


def test_simargl_input_receipts_bind_exact_e1_split_and_current_training_code(tmp_path):
    prepared = tmp_path / "prepared"
    e1_results = tmp_path / "e1"
    prepared.mkdir()
    for name in SIMARGL_ARTIFACTS:
        (prepared / name).write_bytes(name.encode())
    meta = {
        **simargl_meta([f"f{i}" for i in range(15)]),
        "seed": 42, "split_seed": 42,
        "split_policy": "grouped-vector-random-keep-label-conflicts",
        "n_train": 761896, "n_val": 126985, "n_test": 380959,
        "grouped_split_audit": {
            "split_policy": "grouped-vector-random-keep-label-conflicts",
            "conflicting_label_vector_groups_retained": 2773,
            "unique_vector_label_pairs": 1269840,
            "pairwise_feature_vector_overlap": {"train_val": 0, "train_test": 0, "val_test": 0},
            "split": {
                "train": {"pair_rows": 761896, "unique_pairs_by_label": {"Normal": 690000, "DoS": 71000, "Port Scanning": 896}, "conflicting_label_vector_groups": 1661},
                "val": {"pair_rows": 126985, "unique_pairs_by_label": {"Normal": 115099, "DoS": 11766, "Port Scanning": 120}, "conflicting_label_vector_groups": 277},
                "test": {"pair_rows": 380959, "unique_pairs_by_label": {"Normal": 345102, "DoS": 35442, "Port Scanning": 415}, "conflicting_label_vector_groups": 835},
            },
        },
    }
    write_json(prepared / "meta.json", meta)
    hashes = {name: file_sha256(prepared / name) for name in SIMARGL_ARTIFACTS}
    e1_results.mkdir()
    e1_manifest = {
        "models": ["lgbm", "rf", "ada", "knn", "mlp", "dnn", "svm"],
        "seeds": SIMARGL_SEEDS,
        "options": {"max_fpr": 0.01, "max_epochs": 30, "patience": 5, "sample_seed": 42,
                    "max_train_rows": None, "max_validation_rows": None, "max_test_rows": None},
        "input_sha256": {"simargl2021": hashes},
        "code_sha256": {name: file_sha256(Path(__file__).resolve().parents[1] / "Framework" / name)
                         for name in SIMARGL_E1_CODE},
    }
    write_json(e1_results / "manifest.json", e1_manifest)
    run_dir = e1_results / "simargl2021" / "lgbm"
    run_dir.mkdir(parents=True)
    splits = {
        "train": {"original_rows": 761896, "evaluated_rows": 761896, "sample_seed": 42, "limit": None},
        "validation": {"original_rows": 126985, "evaluated_rows": 126985, "sample_seed": 42, "limit": None},
        "test": {"original_rows": 380959, "evaluated_rows": 380959, "sample_seed": 42, "limit": None},
    }
    for seed in SIMARGL_SEEDS:
        write_json(run_dir / f"seed{seed}.json", {
            "dataset": "RoEduNet-SIMARGL2021", "model": "lgbm", "seed": seed,
            "selection_split": "validation", "data_sha256": hashes,
            "max_epochs": 30, "patience": 5, "threshold": {"max_fpr": 0.01}, "splits": splits,
        })

    meta_out, input_hashes, manifest_hash, receipts, receipt_hashes = verify_simargl_inputs(
        prepared, e1_results, SIMARGL_SEEDS)
    assert meta_out["source_schema"] == "public-LABEL"
    assert input_hashes == hashes
    assert len(manifest_hash) == 64
    assert set(receipts) == set(SIMARGL_SEEDS)
    assert all(len(value) == 64 for value in receipt_hashes.values())

    # The locked E1 archive predates the current All_models.py. Its exact
    # content-addressed snapshot is an acceptable provenance match; the later
    # refit still has to pass the independent E1 metric/threshold parity gate.
    old_all_models = Path(__file__).resolve().parents[1] / "docs" / "source-snapshots" / "All_models-f394d44.py"
    e1_manifest["code_sha256"]["All_models.py"] = file_sha256(old_all_models)
    write_json(e1_results / "manifest.json", e1_manifest)
    verify_simargl_inputs(prepared, e1_results, SIMARGL_SEEDS)

    meta["grouped_split_audit"]["pairwise_feature_vector_overlap"]["train_test"] = 1
    write_json(prepared / "meta.json", meta)
    with pytest.raises(ValueError, match="grouped-vector"):
        verify_simargl_inputs(prepared, e1_results, SIMARGL_SEEDS)
    meta["grouped_split_audit"]["pairwise_feature_vector_overlap"]["train_test"] = 0
    write_json(prepared / "meta.json", meta)

    (prepared / "X_test.pkl").write_bytes(b"changed")
    with pytest.raises(ValueError, match="match the E1 manifest"):
        verify_simargl_inputs(prepared, e1_results, SIMARGL_SEEDS)


def test_e1_parity_comparison_is_strict_and_supports_nan_free_exact_integer_counts():
    compare_e1_value(0.1234567890123, 0.1234567890123, "metric")
    compare_e1_value(299, 299, "support")
    with pytest.raises(ValueError, match="parity failure"):
        compare_e1_value(0.123, 0.124, "metric")
    with pytest.raises(ValueError, match="parity failure"):
        compare_e1_value(298, 299, "support")


def test_report_ingests_simargl_e6_receipt_and_exports_seed_and_class_csv(tmp_path):
    import report_research

    historical_refit = Path(__file__).resolve().parents[1] / "docs/source-snapshots/e6_stage1_simargl_refit-c507af8.py"
    historical_hash = "3926b1491ea8b174cd76c5104cd99afa255be23284d321aadd2fbd3af0b922dc"
    assert file_sha256(historical_refit) == historical_hash
    assert report_research.known_source_fingerprint(
        Path(__file__).resolve().parents[1] / "Framework", "e6_stage1_simargl_refit.py", historical_hash)

    source_hashes = stage1_source_fingerprints(SIMARGL_DATASET)
    input_hashes = {name: hashlib.sha256(name.encode()).hexdigest() for name in SIMARGL_ARTIFACTS}
    receipt_hashes = {str(seed): hashlib.sha256(f"e1-{seed}".encode()).hexdigest() for seed in SIMARGL_SEEDS}
    strata = {
        "Normal": {"routed": 2963, "sampled": 30},
        "Denial of Service": {"routed": 34897, "sampled": 30},
        "Port Scanning": {"routed": 297, "sampled": 30},
    }
    metric_names = ("mae", "constant_mae", "advantage", "synthetic_fit_r2",
                    "tree_shap_agreement_jaccard", "out_of_bounds_rate", "latency_ms")
    result = {
        "dataset": SIMARGL_DATASET, "schema_version": 2, "model_seeds": SIMARGL_SEEDS,
        "deletion_k_values": [1, 3, 5],
        "lime_seeds": [42, 43, 44], "anchors": 90, "anchor_strata": strata,
        "reference_gate_seed": 42,
        "reference_gate_provenance": {"kind": "simargl-public-LABEL-e1-refit-parity",
                                      "e1_manifest_sha256": hashlib.sha256(b"e1-manifest").hexdigest()},
        "test_scope": "SIMARGL2021 public-LABEL unique-vector random split; not capture holdout",
        "e1_manifest_sha256": hashlib.sha256(b"e1-manifest").hexdigest(),
        "e1_receipt_sha256": receipt_hashes,
        "prepared_input_sha256": input_hashes,
        "stage1_rebuild_manifest_sha256": hashlib.sha256(b"refit-manifest").hexdigest(),
        "runner_sha256": source_hashes["e6_stage1_real_neighbors.py"],
        "source_files_sha256": source_hashes,
        "validation_routed": 12740, "validation_pool_distinct": 8192,
        "neighbors_per_anchor": 24,
        "model_artifacts": {}, "models": {},
    }
    for seed in SIMARGL_SEEDS:
        result["model_artifacts"][str(seed)] = {
            "origin": "refit-from-exact-E1-public-LABEL-split in isolated LightGBM worker; no checkpoint existed",
            "e1_receipt_sha256": receipt_hashes[str(seed)], "input_sha256": input_hashes,
            "refit_receipt_sha256": hashlib.sha256(f"refit-{seed}".encode()).hexdigest(),
            "threshold": {"threshold": 0.0018}, "parity": {"test_metrics": {"fpr": 0.01}},
        }
        overall = {metric: {"n": 90, "mean": 0.1, "median": 0.1, "p95": 0.1} for metric in metric_names}
        by_class = {
            label: {metric: {"n": 30, "mean": 0.1, "median": 0.1, "p95": 0.1}
                    for metric in metric_names}
            for label in strata
        }
        result["models"][str(seed)] = {
            "method": "stage1_lime_grouped", "overall": overall, "by_true_class": by_class,
            "within_model_lime_seed_topk_jaccard": {"mean": 0.5},
            "cross_model_seed_topk_jaccard": {"mean": 0.4},
            "tree_shap_ms_per_anchor": 0.02, "max_treeshap_additivity_error": 1e-14,
            "treeshap_warning_counts": {},
                "deletion_faithfulness": {
                    "random_repeats_per_anchor_and_k": 20,
                    "tree_shap": {
                        "overall": {"k1_top_minus_random_abs_change": {"n": 90, "mean": 0.1, "median": 0.1, "p95": 0.1}},
                        "by_true_class": {label: {"k1_top_minus_random_abs_change": {"n": 30, "mean": 0.1, "median": 0.1, "p95": 0.1}}
                                          for label in strata},
                    },
                    "lime_mean_over_explainer_seeds_per_anchor": {
                        "overall": {"k1_top_minus_random_abs_change": {"n": 90, "mean": 0.1, "median": 0.1, "p95": 0.1}},
                        "by_true_class": {label: {"k1_top_minus_random_abs_change": {"n": 30, "mean": 0.1, "median": 0.1, "p95": 0.1}}
                                          for label in strata},
                    },
                },
        }
    receipt_path = tmp_path / "simargl-e6.json"
    write_json(receipt_path, result)
    manifest_dir = tmp_path / "e1-simargl2021-grouped-vector"
    manifest_dir.mkdir()
    (manifest_dir / "manifest.json").write_bytes(b"e1-manifest")
    output = tmp_path / "report"
    output.mkdir()
    overall, classes = report_research.e6_stage1_tables(
        tmp_path, {SIMARGL_DATASET: receipt_path}, output)
    assert set(overall.dataset) == {SIMARGL_DATASET}
    assert set(classes.true_class) == set(strata)
    assert (output / "e6-stage1-real-neighbor-per-seed.csv").is_file()
    assert (output / "e6-stage1-real-neighbor-by-class.csv").is_file()
    assert (output / "e6-stage1-real-neighbor-overall.csv").is_file()

    result["source_files_sha256"].pop("e6_stage1_simargl_refit.py")
    altered = tmp_path / "simargl-e6-missing-refit-fingerprint.json"
    write_json(altered, result)
    with pytest.raises(ValueError, match="source/split/E1 receipt binding"):
        report_research.e6_stage1_tables(tmp_path, {SIMARGL_DATASET: altered}, output)
