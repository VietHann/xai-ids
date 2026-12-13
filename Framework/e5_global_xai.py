"""Aggregate explanations by reference class on a verified Core test split."""
import argparse
import json
import os
import pickle
from pathlib import Path
from time import perf_counter

import numpy as np

from All_models import load_dataset_meta
from e3_matched_fpr import load_second, validated_probs
from e5_explain_alerts import shap_margin_parts, validate_stage1_schema, write_json
from nsl_core import CIC_DATASET, DATASET, paths, verify_bundle
from threshold_audit import file_sha256, verify_score_manifest

# Arreche et al. (2024), Tables 11–12, in published rank order.
# Keep individual NSL one-hot columns because the paper ranks them separately.
REFERENCES = {
    DATASET: {
        "Normal": ["dst_host_srv_count", "src_bytes", "dst_host_same_src_port_rate", "service_http", "hot"],
        "DoS": ["dst_host_serror_rate", "diff_srv_rate", "flag_S0", "serror_rate", "same_srv_rate"],
        "Probe": ["dst_host_serror_rate", "dst_host_same_src_port_rate", "dst_host_same_srv_rate", "src_bytes", "dst_bytes"],
        "R2L": ["count", "dst_host_same_src_port_rate", "dst_bytes", "hot", "dst_host_count"],
        "U2R": ["dst_host_count", "dst_host_srv_count", "dst_host_same_src_port_rate", "hot", "count"],
    },
    CIC_DATASET: {
        "BENIGN": ["Destination Port", "Bwd Packet Length Mean", "Total Length of Bwd Packets",
                   "Packet Length Std", "Init_Win_bytes_forward"],
        "DoS/DDoS": ["Destination Port", "Packet Length Std", "Init_Win_bytes_backward",
                     "Total Length of Bwd Packets", "Bwd Packet Length Max"],
        "PortScan": ["Packet Length Mean", "Init_Win_bytes_forward", "Packet Length Std",
                     "Total Length of Fwd Packets", "Average Packet Size"],
        "Bot": ["Destination Port", "Init_Win_bytes_backward", "Init_Win_bytes_forward",
                "Packet Length Std", "Packet Length Mean"],
        "Web Attack": ["Destination Port", "Init_Win_bytes_backward", "Init_Win_bytes_forward",
                       "Bwd Packet Length Mean", "Packet Length Std"],
        "Brute Force": ["Destination Port", "Init_Win_bytes_backward", "Init_Win_bytes_forward",
                        "Total Length of Fwd Packets", "Total Length of Bwd Packets"],
        "Infiltration": ["Destination Port", "Init_Win_bytes_backward", "Init_Win_bytes_forward",
                         "Bwd Packet Length Mean", "Total Length of Fwd Packets"],
    },
}


def note_reference(dataset, label, features, ranked):
    reference = REFERENCES[dataset].get(label)
    if reference is None:
        return None
    eligible = [name for name in reference if name in features]
    overlap = [name for name in ranked if name in eligible]
    return {
        "reference_top5": reference, "available_reference_features": eligible,
        "unavailable_reference_features": [name for name in reference if name not in features],
        "overlap": overlap, "jaccard_on_available_features": (
            len(overlap) / len(set(ranked) | set(eligible)) if ranked and eligible else None
        ),
    }


class Rankings:
    def __init__(self, names, features):
        self.names = names
        self.features = features
        self.count = np.zeros(len(names), dtype=np.int64)
        self.magnitude = np.zeros((len(names), len(features)), dtype=np.float64)
        self.signed = np.zeros_like(self.magnitude)

    def update(self, values, labels):
        if values.shape != (len(labels), len(self.features)) or not np.isfinite(values).all():
            raise ValueError("Invalid attribution matrix")
        for index in np.unique(labels):
            rows = values[labels == index]
            self.count[index] += len(rows)
            self.magnitude[index] += np.abs(rows).sum(axis=0)
            self.signed[index] += rows.sum(axis=0)

    def summary(self, dataset, signed):
        result = {}
        for i, name in enumerate(self.names):
            count = int(self.count[i])
            order = np.argsort(-self.magnitude[i], kind="stable")
            rows = [
                {"feature": self.features[j], "mean_abs": float(self.magnitude[i, j] / count),
                 **({"mean_signed": float(self.signed[i, j] / count)} if signed else {})}
                for j in order if count
            ]
            top = [row["feature"] for row in rows if row["mean_abs"] > 0][:5]
            result[name] = {
                "support": count, "ranking": rows, "reference": note_reference(dataset, name, self.features, top),
            }
        return result


def audit(args):
    import joblib
    import pandas as pd
    import shap

    root = args.bundle.resolve()
    dataset = args.dataset
    seed = verify_bundle(root, dataset)
    p = paths(root, seed, dataset)
    verify_score_manifest(p["prepared"], p["stage1"])
    names, normal = load_dataset_meta(p["prepared"])
    meta = json.loads((p["prepared"] / "meta.json").read_text())
    test = pd.read_pickle(p["prepared"] / "X_test.pkl")
    with (p["prepared"] / "Y_test.pkl").open("rb") as f:
        labels = np.asarray(pickle.load(f))
    features = meta["feature_names"]
    if meta.get("oversample") != "none" or list(test) != features or (
        labels.shape != (len(test),) or not np.isin(labels, np.arange(len(names))).all()
    ):
        raise ValueError("Expected real benchmark rows with aligned metadata and labels")
    labels = labels.astype(np.int64)
    model = joblib.load(p["stage1"] / "model.joblib")
    validate_stage1_schema(model, features)
    threshold = float(json.loads((p["stage1"] / "threshold.json").read_text())["threshold"])
    saved_scores = np.load(p["stage1"] / "p_attack_test.npy", allow_pickle=False)
    if saved_scores.shape != labels.shape:
        raise ValueError("Saved test scores are not aligned with labels")
    # The explicit interventional explainer fails additivity on rare extreme
    # NSL rows. Tree path covers summarize training observations and preserve
    # an exact raw-margin decomposition for every audited row.
    tree = shap.TreeExplainer(model.booster_, model_output="raw",
                             feature_perturbation="tree_path_dependent")
    attack_ids = [i for i in range(len(names)) if i != normal]
    attack_names = [names[i] for i in attack_ids]
    stage1, stage1_alert = (Rankings(names, features) for _ in range(2))
    stage2_truth, stage2_pred = Rankings(names, features), Rankings(attack_names, features)
    second = None
    begin = perf_counter()
    max_error = 0.0
    for start in range(0, len(test), args.batch_rows):
        stop = start + args.batch_rows
        x, y = test.iloc[start:stop], labels[start:stop]
        scores = validated_probs(model.predict_proba(x), len(x), 2)[:, 1]
        routed = scores >= threshold
        if not np.allclose(scores, saved_scores[start:stop], rtol=1e-7, atol=1e-10) or not np.array_equal(
            routed, saved_scores[start:stop] >= threshold
        ):
            raise ValueError("The verified model does not reproduce the saved gate on the test split")
        values, _, _, error = shap_margin_parts(
            tree.shap_values(x, check_additivity=True), tree.expected_value,
            model.booster_.predict(x, raw_score=True), len(features),
        )
        max_error = max(max_error, float(error.max()))
        stage1.update(values, y)
        stage1_alert.update(values[routed], y[routed])
        if routed.any():
            if second is None:
                second, _ = load_second(
                    p["experiment"] / dataset, seed, "tabnet", "kmeans_smote", names, attack_ids,
                    legacy_bundle=root,
                )
            flagged = x.iloc[routed]
            q = validated_probs(second.predict_proba(flagged), len(flagged), len(attack_names))
            masks = np.asarray(second.explain_masks(flagged), dtype=np.float64)
            if masks.shape != flagged.shape or (masks < 0).any() or not np.all(
                np.isclose(masks.sum(axis=1), 1.0) | np.isclose(masks.sum(axis=1), 0.0)
            ):
                raise ValueError("Invalid TabNet selection masks")
            stage2_truth.update(masks, y[routed])
            stage2_pred.update(masks, q.argmax(axis=1))
    return {
        "dataset": dataset, "model_seed": seed, "bundle_sha256": file_sha256(root / "bundle.json"),
        "threshold": threshold, "rows": len(test), "routed": int(stage1_alert.count.sum()),
        "stage1_method": "Tree-path-dependent TreeSHAP on Attack raw margin",
        "stage1_background": "LightGBM training cover along each tree path",
        "stage2_method": "Unsigned TabNet selection masks on routed rows",
        "max_stage1_additivity_error": max_error, "batch_audit_seconds": perf_counter() - begin,
        "reference": "Arreche et al. (2024), DOI 10.3390/app14104170, Tables 11–12. Descriptive rank overlap.",
        "stage1_all_by_true_class": stage1.summary(dataset, signed=True),
        "stage1_routed_by_true_class": stage1_alert.summary(dataset, signed=True),
        "stage2_routed_by_true_class": stage2_truth.summary(dataset, signed=False),
        "stage2_routed_by_predicted_class": stage2_pred.summary(dataset, signed=False),
    }


def main():
    from threadpoolctl import threadpool_limits

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=(DATASET, CIC_DATASET), required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--batch-rows", type=int, default=2048)
    args = parser.parse_args()
    if min(args.threads, args.batch_rows) < 1:
        parser.error("Use positive thread and batch counts")
    if args.out.resolve().is_relative_to(args.bundle.resolve()):
        parser.error("Output must be separate from the bundle")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "LOKY_MAX_CPU_COUNT"):
        os.environ[key] = str(args.threads)
    with threadpool_limits(limits=args.threads):
        write_json(args.out, audit(args))


if __name__ == "__main__":
    main()
