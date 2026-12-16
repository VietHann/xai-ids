#!/usr/bin/env python3
"""Train and audit a separate packet-generated E6 controlled testbed."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
import sklearn
from sklearn.metrics import average_precision_score, roc_auc_score


SEEDS = (42, 43, 44, 45, 46)
EXCLUDED_COLUMNS = {"Flow ID", "Src IP", "Src Port", "Dst IP", "Timestamp", "Label"}
TIME_FEATURE_TOKENS = ("duration", "iat", "packets/s", "bytes/s", "active", "idle")
PARAMS = {
    "n_estimators": 160, "learning_rate": 0.04, "num_leaves": 7,
    "max_depth": 3, "min_child_samples": 5, "verbosity": -1,
    "n_jobs": 2, "deterministic": True, "force_col_wise": True,
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def array_sha256(array: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(array, dtype="<f8").tobytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig", float_precision="round_trip")


def assemble(root: Path, labels: pd.DataFrame, split: str,
             feature_columns: list[str]) -> tuple[pd.DataFrame, np.ndarray, pd.DataFrame]:
    raw = read_csv(root / "flows" / f"{split}.pcap_Flow.csv")
    label_rows = labels[labels["split"] == split].copy()
    raw["Src Port"] = pd.to_numeric(raw["Src Port"], errors="raise").astype(int)
    label_rows["sport"] = pd.to_numeric(label_rows["sport"], errors="raise").astype(int)
    if raw["Src Port"].duplicated().any() or label_rows["sport"].duplicated().any():
        raise ValueError(f"Non-unique source port flow key in {split}")
    merged = raw.merge(label_rows, left_on="Src Port", right_on="sport", how="outer",
                       validate="one_to_one", indicator=True)
    if not (merged["_merge"] == "both").all():
        raise ValueError(f"Flow/label coverage mismatch in {split}: {merged['_merge'].value_counts().to_dict()}")
    if not merged["label"].isin(("BENIGN", "DNS_BURST")).all():
        raise ValueError(f"Unexpected generator label in {split}")
    merged = merged.sort_values("sport", kind="stable").reset_index(drop=True)
    x = merged[feature_columns].apply(pd.to_numeric, errors="raise").astype(np.float64)
    if not np.isfinite(x.to_numpy()).all():
        raise ValueError(f"Non-finite extracted flow feature in {split}")
    y = merged["label"].eq("DNS_BURST").to_numpy(dtype=np.int8)
    return x, y, merged


def operating_point(y: np.ndarray, p: np.ndarray, threshold: float) -> dict:
    y = np.asarray(y, dtype=np.int8)
    alert = np.asarray(p) >= threshold
    benign, attack = y == 0, y == 1
    fp = int(np.count_nonzero(alert & benign))
    fn = int(np.count_nonzero(~alert & attack))
    tn, tp = int(benign.sum()) - fp, int(attack.sum()) - fn
    n_benign, n_attack = int(benign.sum()), int(attack.sum())
    return {"n_benign": n_benign, "n_attack": n_attack,
            "tn": tn, "fp": fp, "fn": fn, "tp": tp,
            "fpr": fp / n_benign if n_benign else None,
            "fnr": fn / n_attack if n_attack else None,
            "recall": tp / n_attack if n_attack else None}


def select_threshold(y: np.ndarray, p: np.ndarray, budget: float = 0.01) -> dict:
    """Validation-only threshold with the same >= and lowest eligible ROC rule."""
    from sklearn.metrics import roc_curve
    fpr, tpr, thresholds = roc_curve(y, p, drop_intermediate=False)
    eligible = np.flatnonzero((fpr <= budget) & np.isfinite(thresholds))
    if not len(eligible):
        return {"threshold": 2.0, "rule": "no_alert_within_budget", "val_fpr": 0.0,
                "val_fnr": 1.0, "budget": budget}
    i = eligible[np.argmin(thresholds[eligible])]
    return {"threshold": float(thresholds[i]), "rule": "min_threshold_within_max_fpr",
            "val_fpr": float(fpr[i]), "val_fnr": float(1 - tpr[i]), "budget": budget}


def shap_values_probability(model, x_train: pd.DataFrame, x_test: pd.DataFrame):
    explainer = shap.TreeExplainer(model, data=x_train,
                                   feature_perturbation="interventional",
                                   model_output="probability")
    values = explainer.shap_values(x_test, check_additivity=True)
    if isinstance(values, list):
        values = values[-1]
    values = np.asarray(values, dtype=np.float64)
    expected = float(np.asarray(explainer.expected_value).reshape(-1)[-1])
    return values, expected


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path,
                        default=Path(os.environ.get("E6_TESTBED_ROOT", ".local/runs/e6-packet-testbed-20261216")))
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--budget", type=float, default=0.01)
    # `colab exec -f` uses the live IPython kernel's `-f kernel-*.json` argv.
    argv = sys.argv[1:]
    if (len(argv) == 2 and argv[0] == "-f"
            and Path(argv[1]).name.startswith("kernel-")
            and Path(argv[1]).suffix == ".json"):
        argv = []
    args = parser.parse_args(argv)
    root = args.root.resolve()
    out = (args.out or root / "result.json").resolve()
    manifest = read_json(root / "manifest.json")
    labels = read_csv(root / "labels.csv")
    train_path = root / "flows" / "train.pcap_Flow.csv"
    train_raw = read_csv(train_path)
    feature_columns = [c for c in train_raw.columns if c not in EXCLUDED_COLUMNS | {"Protocol"}]
    if "Dst Port" not in feature_columns or len(feature_columns) < 70:
        raise ValueError(f"Unexpected CICFlowMeter feature schema: {len(feature_columns)} columns")
    train_x, train_y, train_join = assemble(root, labels, "train", feature_columns)
    val_x, val_y, val_join = assemble(root, labels, "validation", feature_columns)
    test_x, test_y, test_join = assemble(root, labels, "test", feature_columns)
    pert_x, pert_y, pert_join = assemble(root, labels, "perturbed", feature_columns)
    if not np.array_equal(np.unique(train_y), np.array([0, 1])):
        raise ValueError("Training split must include both classes")
    benign_bg = train_x.loc[train_y == 0].sample(n=50, random_state=101)
    attack_bg = train_x.loc[train_y == 1].sample(n=50, random_state=101)
    background = pd.concat([benign_bg, attack_bg]).sort_index()

    # Every perturbation maps to a held-out attack anchor and keeps its generator label.
    test_by_id = {row["flow_id"]: int(row["sport"]) for _, row in test_join.iterrows()}
    test_ports = set(test_by_id.values())
    pairs = []
    for _, row in pert_join.iterrows():
        root_id, sep, variant = str(row["flow_id"]).rpartition("-")
        if not sep or root_id not in test_by_id or int(row["sport"]) in test_ports:
            raise ValueError(f"Perturbation has no distinct held-out anchor: {row['flow_id']}")
        anchor = test_join[test_join["flow_id"] == root_id]
        if len(anchor) != 1 or anchor.iloc[0]["label"] != row["label"] or row["label"] != "DNS_BURST":
            raise ValueError(f"Perturbation label/anchor invariant failed: {row['flow_id']}")
        pairs.append((root_id, str(row["variant"]), row))

    file_list = [root / "labels.csv", *sorted((root / "flows").glob("*.csv"))]
    pcap_hashes = {name: item["sha256"] for name, item in manifest["files"].items()
                   if name.startswith("pcap/") and name.endswith(".pcap")}
    flow_hashes = {str(p.relative_to(root)): sha256(p) for p in file_list}
    run_results = []
    for seed in (42, 43, 44, 45, 46):
        start = time.perf_counter()
        model = lgb.LGBMClassifier(**PARAMS, random_state=seed)
        model.fit(train_x, train_y)
        train_seconds = time.perf_counter() - start
        val_p = model.predict_proba(val_x)[:, 1]
        selected = select_threshold(val_y, val_p, args.budget)
        test_p = model.predict_proba(test_x)[:, 1]
        variants_p = model.predict_proba(pert_x)[:, 1]
        test_metrics = operating_point(test_y, test_p, selected["threshold"])
        variant_metrics = operating_point(pert_y, variants_p, selected["threshold"])

        shap_start = time.perf_counter()
        shap_matrix, expected = shap_values_probability(model, background, test_x)
        shap_seconds = time.perf_counter() - shap_start
        additivity = np.max(np.abs(expected + shap_matrix.sum(axis=1) - test_p))
        mean_abs = np.mean(np.abs(shap_matrix[test_y == 1]), axis=0)
        order = np.argsort(-mean_abs)
        top = [{"feature": feature_columns[i], "mean_abs_shap": float(mean_abs[i]),
                "rank": rank + 1,
                "group": "temporal_rate" if any(token in feature_columns[i].lower()
                                                   for token in TIME_FEATURE_TOKENS) else "other"}
               for rank, i in enumerate(order[:10])]
        temporal = np.array([any(token in name.lower() for token in TIME_FEATURE_TOKENS)
                             for name in feature_columns])
        total_abs = np.sum(np.abs(shap_matrix[test_y == 1]), axis=1)
        temporal_share = np.divide(
            np.sum(np.abs(shap_matrix[test_y == 1])[:, temporal], axis=1), total_abs,
            out=np.zeros_like(total_abs), where=total_abs > 0)

        # Pair observed feature scores with packet-generated, label-preserving variants.
        test_score = dict(zip(test_join["flow_id"].astype(str), test_p.tolist()))
        test_idx = {str(fid): i for i, fid in enumerate(test_join["flow_id"].astype(str))}
        delta_by_variant = {}
        for root_id, variant_name, row in pairs:
            idx = int(pert_join.index[pert_join["flow_id"].astype(str) == str(row["flow_id"])][0])
            # merged frame preserves row order after the one-to-one outer join.
            original_score = test_score[root_id]
            variant_score = float(variants_p[idx])
            delta_by_variant.setdefault(variant_name, []).append(variant_score - original_score)

        run_results.append({
            "seed": seed, "train_seconds": train_seconds, "tree_shap_seconds": shap_seconds,
            "threshold": selected, "test": test_metrics,
            "test_roc_auc": float(roc_auc_score(test_y, test_p)),
            "test_average_precision": float(average_precision_score(test_y, test_p)),
            "perturbed": variant_metrics,
            "variant_score_delta": {name: {"n": len(values),
                "mean": float(np.mean(values)), "mean_absolute": float(np.mean(np.abs(values))),
                "p05": float(np.quantile(values, 0.05)), "p50": float(np.quantile(values, 0.50)),
                "p95": float(np.quantile(values, 0.95))}
                for name, values in sorted(delta_by_variant.items())},
            "attack_test_temporal_shap_share_mean": float(np.mean(temporal_share)),
            "attack_test_top_features": top, "shap_additivity_max_abs": float(additivity),
            "prediction_range": {"test_min": float(test_p.min()), "test_max": float(test_p.max()),
                                 "perturbed_min": float(variants_p.min()), "perturbed_max": float(variants_p.max())},
        })

    try:
        import torch
        cuda_available = bool(torch.cuda.is_available())
        accelerator = torch.cuda.get_device_name(0) if cuda_available else "CPU"
    except Exception:
        cuda_available, accelerator = False, "unknown"
    data = {
        "protocol": "controlled_packet_testbed_e6_v1",
        "scope_note": "Separate, generator-labeled DNS-like benign versus query-burst testbed. Not CICIDS-2017, not an E1 denominator, not a capture-independent deployment result.",
        "generation": {"seed": 42, "attack_definition": "at least 50 valid DNS queries in one UDP 5-tuple within 0.32 s; perturbations preserve this scenario label",
                       "benign_definition": "4-8 valid DNS query/response pairs per UDP 5-tuple at 0.25-0.45 s cadence",
                       "src_ip": "192.0.2.10", "dst_ip": "192.0.2.53", "traffic_sent": False,
                       "label_source": "generator flow manifest, joined one-to-one by source port; CICFlowMeter Label field ignored",
                       "per_class_train_validation_test": [60, 20, 20],
                       "test_perturbations_per_attack": ["cadence_90pct", "cadence_110pct", "volume_56"],
                       "pcap_sha256": pcap_hashes, "flow_csv_sha256": flow_hashes,
                       "labels_sha256": sha256(root / "labels.csv"),
                       "local_manifest_sha256": sha256(root / "manifest.json"),
                       "generator_sha256": manifest["generator_sha256"]},
        "extractor": {"name": "CICFlowMeter", "commit": "98a5ebad0df579cc8b43eedd3421b3ae87699901",
                      "flows": {split: int(len(x)) for split, x in (("train", train_x), ("validation", val_x), ("test", test_x), ("perturbed", pert_x))},
                      "feature_count": len(feature_columns), "features": feature_columns,
                      "flow_label_join": "one-to-one by source port within each PCAP; no unmatched rows"},
        "model": {"name": "LightGBM binary", "seeds": list(SEEDS), "parameters": PARAMS,
                  "threshold_selection": "1% empirical validation FPR, same <= and >= conventions as Stage 1",
                  "tree_shap_background": {"source": "training flows only", "count": len(background),
                                           "sampling": "50 per class, random_state=101",
                                           "sha256_float64_c_order": array_sha256(background.to_numpy())}},
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
                    "lightgbm": lgb.__version__, "shap": shap.__version__,
                    "colab_cuda_available": cuda_available, "colab_gpu": accelerator,
                    "model_execution": "LightGBM and TreeSHAP on Colab CPU",
                    "runner_sha256": os.environ.get("E6_RUNNER_SHA256")},
        "runs": run_results,
        "limitations": ["controlled generated testbed; two synthetic scenarios and one endpoint pair",
                        "small supports (20 per class); do not generalize to CICIDS/SIMARGL/production",
                        "packet operations have scenario-invariant labels by generator rule, not by an analyst adjudication",
                        "TreeSHAP rankings and score shifts are local mechanistic diagnostics, not causal or SOC utility evidence"],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(out), "runs": len(run_results), "flow_counts": data["extractor"]["flows"],
                      "features": len(feature_columns), "test_fnr_mean": float(np.mean([r["test"]["fnr"] for r in run_results])),
                      "perturbed_fnr_mean": float(np.mean([r["perturbed"]["fnr"] for r in run_results]))}, sort_keys=True))


if __name__ == "__main__":
    main()
