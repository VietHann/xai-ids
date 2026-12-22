"""Check the committed benchmark tables and generate local summary tables and figures."""
import argparse
import csv
import json
from pathlib import Path
from datetime import datetime

import numpy as np
import pandas as pd


SEEDS = {42, 43, 44, 45, 46}
DATASETS = {"nsl-kdd", "cicids-2017"}
MODELS = {"ada", "knn", "mlp", "rf", "dnn", "lgbm", "svm"}
SYSTEMS = {"two_tabnet", "two_lgbm", "single_tabnet", "single_lgbm"}
E5_FULL_FILES = {
    "nsl-kdd": "e5-nsl-full-multiseed.json",
    "cicids-2017": "e5-cicids-full-multiseed.json",
}
E5_STAGE1_FILES = {
    "nsl-kdd": "e5-stage1-multiseed-nsl.json",
    "cicids-2017": "e5-stage1-multiseed-cicids.json",
    "simargl2021-public-LABEL": "e5-stage1-lime/simargl2021-grouped-vector/summary.json",
}
E5_STAGE1_LIME_DIRS = {
    "nsl-kdd": "nsl-kdd",
    "cicids-2017": "cicids-2017",
    "simargl2021-public-LABEL": "simargl2021-grouped-vector",
}
E6_FILES = {
    "nsl-kdd": "e6-nsl-real-neighbors-30-per-class-multiseed.json",
    "cicids-2017": "e6-cicids-real-neighbors-30-per-class-multiseed.json",
}
E6_STAGE1_FILES = {
    "nsl-kdd": "e6-stage1-real-neighbors-nsl.json",
    "cicids-2017": "e6-stage1-real-neighbors-cicids.json",
}
E6_STAGE1_SIMARGL = "simargl2021-public-LABEL"
E6_STAGE1_SIMARGL_SOURCES_V1 = {
    "All_models.py", "e1_stage1_bench.py", "e3_matched_fpr.py", "e5_explain_alerts.py",
    "e6_explanation_audit.py", "e6_real_neighbors.py", "e6_stage1_real_neighbors.py",
    "e6_stage1_simargl_refit.py", "tabnet_model.py", "threshold_audit.py",
}
E6_STAGE1_SIMARGL_SOURCES = E6_STAGE1_SIMARGL_SOURCES_V1 | {"e6_deletion_faithfulness.py"}
E6_STAGE1_RECORDED_SOURCE_HASHES = {
    "All_models.py": (
        ("12839f3247c16dfa235936c6663ae1cb67c068a3e741f15e83bba4f7790181ed",
         "All_models-9094650.py"),
        ("a93d8e21a352dd9a2b66775306b1559e91f3b23f206401b256110697857c6245",
         "All_models-e9a8df6.py"),
        ("861f893abb4b674569952a9df65018952a7366845296bfe5b5920fdee9780757",
         "All_models-f394d44.py"),
    ),
    "e5_explain_alerts.py": (
        ("fa59381844cb94fbb8514bb896a9893acd9da285a1788d0a1706e04325edc70b",
         "e5_explain_alerts-2657a68.py"),
        ("b0eeaa5055d4b0957cb09fbb61453a7e73fe53fb894d61c966716404f901ac00",
         "e5_explain_alerts-17bd38b.py"),
    ),
    "e6_stage1_real_neighbors.py": ("6e795b63e96f21c87fe5587505b1c4be40d86e19352d53d1ea4f84362088e9b3",
                                    "e6_stage1_real_neighbors-37f40bf.py"),
    "e6_explanation_audit.py": (
        ("a19b0956d1f54133511a6e454438089b8ef735b66c5666cd5473bd175d7b692f",
         "e6_explanation_audit-37f40bf.py"),
        ("e45e9abd4ff1dd9cff43b7da284552dae93ef1adabd1271254b16f228da904ce",
         "e6_explanation_audit-grouped-e5-20261218.py"),
    ),
    "tabnet_model.py": (
        ("2ae7adc1e3ef4e3656ee46f93060de1d2cbec971f0e3cc8c86ef5529ed8b3679",
         "tabnet_model-2ae7adc.py"),
    ),
    "e3_matched_fpr.py": ("6fa9fe70c3ad0cb63a1a31ce80abc9d91d91d11c2559a717a0b12b8bb56d985e",
                          "e3_matched_fpr-024de2b.py"),
    "e6_real_neighbors.py": (
        ("643f3c5669f57322c8c4d9d8ac39424248b8d32b42413b521b38a0e91394b922",
         "e6_real_neighbors-20261216-deletion.py"),
        ("0be7ea8dd7cf940a089fd2416ae7300e89c2c81aa25b1c9c1e925172b1818917",
         "e6_real_neighbors-024de2b.py"),
        ("c30568ae5a23a4ed1bb91b619c883fb57f085853d3548a5969e028b5ac284c48",
         "e6_real_neighbors-c30568a.py"),
    ),
    "e6_stage1_real_neighbors.py": (
        ("ee31300c113ed69907e2f89961cb3f270b080fe5ecb4e38cf991bf4bce184acd",
         "e6_stage1_real_neighbors-20261216-deletion.py"),
        ("6e795b63e96f21c87fe5587505b1c4be40d86e19352d53d1ea4f84362088e9b3",
         "e6_stage1_real_neighbors-37f40bf.py"),
        ("f5b1a36b70092ea9871b6586cf951147dc1096f2d899fed29136b5951fb59768",
         "e6_stage1_real_neighbors-grouped-e5-f5b1a36b.py"),
    ),
    "e6_stage1_simargl_refit.py": (
        "3926b1491ea8b174cd76c5104cd99afa255be23284d321aadd2fbd3af0b922dc",
        "e6_stage1_simargl_refit-c507af8.py",
    ),
}
E5_DATASET_NAMES = {
    "nsl-kdd": "NSL-KDD",
    "cicids-2017": "CICIDS-2017",
    "simargl2021-public-LABEL": "RoEduNet-SIMARGL2021",
}


def verify_seed_matrix(frame, group, count):
    groups = frame.groupby(group, sort=True)["seed"]
    if len(groups) != count or any(len(seeds) != len(SEEDS) or set(seeds) != SEEDS for _, seeds in groups):
        raise ValueError(f"Incomplete or duplicate seed matrix for {group}")


def plotting():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    return plt, PercentFormatter


def export_summary(frame, keys, fields, output):
    frame.groupby(keys, sort=True)[fields].agg(["mean", "std"]).to_csv(output)


def known_source_fingerprint(code_root, name, digest):
    """Accept current sources or exact committed snapshots for published receipts."""
    from threshold_audit import file_sha256

    source = code_root / name
    if source.is_file() and file_sha256(source) == digest:
        return True
    recorded = E6_STAGE1_RECORDED_SOURCE_HASHES.get(name)
    if recorded is None:
        return False
    candidates = recorded if isinstance(recorded[0], tuple) else (recorded,)
    for expected_hash, snapshot_name in candidates:
        snapshot = code_root.parent / "docs" / "source-snapshots" / snapshot_name
        if digest == expected_hash and snapshot.is_file() and file_sha256(snapshot) == digest:
            return True
    return False


def benchmark_tables(root, out):
    nsl = pd.read_csv(root / "e1-nsl-full/nsl-full-runs.csv").assign(dataset="nsl-kdd")
    cic = json.loads((root / "e1-cic-uncapped/runs.json").read_text())["runs"]
    rows = [{**{"dataset": "cicids-2017", "model": run["model"], "seed": run["seed"]},
             **{f"{split}_{field}": run[split][field] for split in ("validation", "test")
                for field in ("fpr", "fnr", "f1", "roc_auc", "average_precision")}}
            for run in cic if run["splits"]["test"]["evaluated_rows"] == 277776]
    sim = pd.read_csv(root / "e1-simargl2021-grouped-vector/runs.csv")
    sim["dataset"] = "simargl2021-public-LABEL"
    e1 = pd.concat([nsl, pd.DataFrame(rows), sim], ignore_index=True, sort=False)
    verify_seed_matrix(e1, ["dataset", "model"], 21)
    if set(e1.dataset) != {"nsl-kdd", "cicids-2017", "simargl2021-public-LABEL"} or any(
        set(group.model) != MODELS for _, group in e1.groupby("dataset")
    ):
        raise ValueError("E1 model inventory differs from the protocol")
    e1 = e1[["dataset", "model", "seed"] +
            [f"test_{k}" for k in ("fpr", "fnr", "f1", "roc_auc", "average_precision")]]
    e1.to_csv(out / "e1-test-runs.csv", index=False)
    export_summary(e1, ["dataset", "model"],
                   [f"test_{k}" for k in ("fpr", "fnr", "f1", "roc_auc", "average_precision")],
                   out / "e1-test-summary.csv")

    e2 = pd.read_csv(root / "e2-matched-20261222/e2-matched-classes.csv")
    e2["fnr"] = 1 - e2["recall"]
    if not np.allclose(e2["support"] * e2["fnr"], e2["missed"]):
        raise ValueError("E2 support and missed counts do not match recall")
    verify_seed_matrix(pd.read_csv(root / "e2-matched-20261222/e2-matched-runs.csv"),
                       ["dataset", "model", "resampling"], 8)
    export_summary(e2, ["dataset", "model", "resampling", "class"], ["support", "recall", "f1", "fnr"],
                   out / "e2-test-by-class.csv")

    e3 = pd.read_csv(root / "e3-matched-20261222/metrics.csv").query("split == 'test'")
    verify_seed_matrix(e3, ["dataset", "system"], 8)
    if set(e3.dataset) != DATASETS or any(set(group.system) != SYSTEMS for _, group in e3.groupby("dataset")):
        raise ValueError("E3 system inventory differs from the protocol")
    if not np.allclose(e3.fp / (e3.fp + e3.tn), e3.fpr) or not np.allclose(
        e3.fn / (e3.fn + e3.tp), e3.fnr
    ):
        raise ValueError("E3 confusion counts do not match FPR and FNR")
    classes = pd.read_csv(root / "e3-matched-20261222/classes.csv")
    classes["gate_fnr"] = classes.missed_at_gate / classes.test_support
    rows = []
    for run in json.loads((root / "e3-matched-20261222/audit.json").read_text())["runs"]:
        keys = ["dataset", "seed", "system"]
        fields = {key: run[key] for key in keys}
        support = classes
        for key in keys:
            support = support[support[key] == run[key]]
        labels = support.name.to_list()
        cm = np.asarray(run["test_confusion"])
        if cm.shape != (len(labels), len(labels)) or not np.array_equal(cm.sum(axis=1), support.test_support) or (
            not np.array_equal(cm.diagonal(), support.test_correct)
        ):
            raise ValueError(f"E3 per-class counts do not match confusion matrix: {fields}")
        rows.extend({**fields, "true": truth, "predicted": predicted, "count": int(cm[i, j])}
                    for i, truth in enumerate(labels) for j, predicted in enumerate(labels))
    confusion = pd.DataFrame(rows)
    confusion.to_csv(out / "e3-test-confusions.csv", index=False)
    export_summary(e3, ["dataset", "system"], ["fpr", "fnr", "macro_f1", "mcc"], out / "e3-test-summary.csv")
    export_summary(classes, ["dataset", "system", "name"],
                   ["test_support", "test_recall", "test_f1", "gate_fnr"], out / "e3-test-by-class.csv")
    return confusion, e1


def cicids_improved_transfer_tables(root, out):
    """Validate the locked 2017-improved → 2018-improved transfer receipt."""
    report = json.loads((root / "cicids-improved-transfer-full.json").read_text())
    manifest = json.loads((Path(__file__).with_name("cic_improved_manifest.json")).read_text())
    expected = manifest["2018"]
    days = report.get("days", [])
    freeze = report.get("freeze_sha256", "")
    if (report.get("coverage") != "full" or report.get("scored_days") != len(expected)
            or report.get("expected_days") != len(expected) or report.get("missing") != []
            or len(freeze) != 64 or any(char not in "0123456789abcdef" for char in freeze)
            or {row.get("member") for row in days} != set(expected)
            or len(days) != len(expected)):
        raise ValueError("CICIDS improved transfer receipt is incomplete or unbound")

    rows = []
    count_fields = ("tn", "fp", "fn", "tp")
    slices = ("all", "without_attempted", "unseen_in_2017")
    for item in sorted(days, key=lambda row: row["member"]):
        member = item["member"]
        source = expected[member]
        if item.get("crc32") != source["crc32"]:
            raise ValueError(f"CICIDS improved transfer CRC differs from source manifest: {member}")
        metrics = item.get("metrics", {})
        if set(metrics) != set(slices):
            raise ValueError(f"CICIDS improved transfer sensitivity inventory mismatch: {member}")
        full = metrics["all"]
        if (full.get("normal") != source["benign"] + source["attempted"]
                or full.get("attack") != source["rows"] - full["normal"]):
            raise ValueError(f"CICIDS improved transfer label support mismatch: {member}")
        day_token = "-".join(Path(member).stem.split("-")[-3:])
        day = datetime.strptime(day_token, "%d-%m-%Y").date().isoformat()
        seconds = item.get("seconds")
        if not isinstance(seconds, (int, float)) or not np.isfinite(seconds) or seconds < 0:
            raise ValueError(f"Invalid CICIDS improved transfer runtime: {member}")
        row = {"cohort": "daily", "date": day, "member": member, "rows": source["rows"],
               "crc32": source["crc32"], "freeze_sha256": freeze,
               "seconds": seconds}
        for slice_name in slices:
            values = metrics[slice_name]
            if any(type(values.get(name)) is not int or values[name] < 0 for name in count_fields):
                raise ValueError(f"Invalid CICIDS improved transfer counts: {member}/{slice_name}")
            if (values["tn"] + values["fp"] != values.get("normal")
                    or values["fn"] + values["tp"] != values.get("attack")):
                raise ValueError(f"CICIDS improved transfer confusion/support mismatch: {member}/{slice_name}")
            fpr = values["fp"] / values["normal"] if values["normal"] else None
            fnr = values["fn"] / values["attack"] if values["attack"] else None
            if ((fpr is None) != (values.get("fpr") is None)
                    or (fpr is not None and not np.isclose(fpr, values["fpr"], rtol=1e-10, atol=1e-12))
                    or (fnr is None) != (values.get("fnr") is None)
                    or (fnr is not None and not np.isclose(fnr, values["fnr"], rtol=1e-10, atol=1e-12))):
                raise ValueError(f"CICIDS improved transfer rate mismatch: {member}/{slice_name}")
            prefix = "" if slice_name == "all" else f"{slice_name}_"
            row.update({f"{prefix}{name}": values.get(name) for name in (*count_fields, "normal", "attack", "fpr", "fnr")})
        clean = metrics["without_attempted"]
        if (clean["normal"] != source["benign"] or clean["attack"] != full["attack"]
                or clean["fn"] != full["fn"] or clean["tp"] != full["tp"]):
            raise ValueError(f"CICIDS improved transfer Attempted sensitivity mismatch: {member}")
        rows.append(row)

    for metric_slice in slices:
        aggregate = report["micro"][metric_slice]
        total_counts = {name: sum(day["metrics"][metric_slice][name] for day in days)
                        for name in count_fields}
        total = {"tn": aggregate["tn"], "fp": aggregate["fp"],
                 "fn": aggregate["fn"], "tp": aggregate["tp"]}
        if total != total_counts:
            raise ValueError(f"CICIDS improved transfer aggregate counts mismatch: {metric_slice}")
        if (aggregate["normal"] != aggregate["tn"] + aggregate["fp"]
                or aggregate["attack"] != aggregate["fn"] + aggregate["tp"]
                or not np.isclose(aggregate["fpr"], aggregate["fp"] / aggregate["normal"], rtol=1e-10)
                or not np.isclose(aggregate["fnr"], aggregate["fn"] / aggregate["attack"], rtol=1e-10)):
            raise ValueError(f"CICIDS improved transfer aggregate rates mismatch: {metric_slice}")
    micro = report["micro"]["all"]
    rows.append({"cohort": "all_days", "date": "", "member": "ALL_10_DAYS", "rows": micro["normal"] + micro["attack"],
                 "crc32": "", "freeze_sha256": freeze, "seconds": sum(row["seconds"] for row in days),
                 **micro,
                 **{f"without_attempted_{key}": value
                    for key, value in report["micro"]["without_attempted"].items()},
                 **{f"unseen_in_2017_{key}": value
                    for key, value in report["micro"]["unseen_in_2017"].items()}})
    frame = pd.DataFrame(rows)
    frame.to_csv(out / "cicids-improved-transfer-daily-and-summary.csv", index=False)
    return frame


def xai_tables(root, out):
    """Validate and export compact E5/E6 tables from published aggregate receipts."""
    e5_seed_rows, e5_class_rows, e5_stage1_rows, shap_rows = [], [], [], []
    expected_seeds = sorted(SEEDS)
    for dataset, filename in E5_FULL_FILES.items():
        report = json.loads((root / filename).read_text())
        details = report["seeds_detail"]
        if (report["dataset"] != E5_DATASET_NAMES[dataset] or report["seeds"] != expected_seeds
                or [row["seed"] for row in details] != expected_seeds):
            raise ValueError(f"E5 full seed inventory mismatch: {dataset}")
        coverage = report["coverage"]
        expected_rows = coverage["rows_per_seed"]
        routed = coverage["routed_alerts_per_seed"]
        explained = coverage["explained_alerts_per_seed"]
        routed_by_seed = (routed if isinstance(routed, dict) else
                          {str(seed): routed for seed in expected_seeds})
        explained_by_seed = (explained if isinstance(explained, dict) else
                             {str(seed): explained for seed in expected_seeds})
        detail_routed = {str(row["seed"]): row["routed"] for row in details}
        detail_explained = {str(row["seed"]): row["explained"] for row in details}
        if (routed_by_seed != detail_routed or explained_by_seed != detail_explained
                or coverage["aggregate_rows"] != expected_rows * len(SEEDS)
                or coverage["aggregate_alerts"] != sum(detail_explained.values())):
            raise ValueError(f"E5 full coverage does not reconcile: {dataset}")
        classes = list(details[0]["per_class_test"])
        across = report["across_seed_summary"]
        metrics = across["per_class_test"]
        class_metric_rows = {label: [] for label in classes}
        for detail in details:
            matrix = np.asarray(detail["test_confusion_matrix"], dtype=np.int64)
            if (matrix.shape != (len(classes), len(classes))
                    or int(matrix.sum()) != expected_rows
                    or not np.array_equal(matrix.sum(axis=1),
                                          [detail["per_class_test"][name]["support"] for name in classes])
                    or detail["routed"] != detail["explained"]
                    or detail["explained"] != explained_by_seed[str(detail["seed"])]):
                raise ValueError(f"E5 confusion, support or alert coverage mismatch: {dataset}/{detail['seed']}")
            for i, label in enumerate(classes):
                source = detail["per_class_test"][label]
                predicted = int(matrix[:, i].sum())
                class_metric_rows[label].append({
                    "support": source["support"], "precision": source["correct"] / predicted if predicted else 0.0,
                    "recall": source["recall"], "f1": source["f1"],
                    "missed_at_gate": source["missed_at_gate"],
                })
            gate = detail["stage1_gate_test"]
            end = detail["end_to_end_test"]
            lime = detail["lime_r2"]
            lime_time = detail["lime_per_alert_ms"]
            e5_seed_rows.append({
                "dataset": dataset, "seed": detail["seed"], "test_rows": detail["input_rows"],
                "routed_alerts": detail["routed"], "explained_alerts": detail["explained"],
                "gate_fpr": gate["fpr"], "gate_fnr": gate["fnr"],
                "end_to_end_macro_f1": end["multiclass_macro_f1"],
                "end_to_end_mcc": end["multiclass_mcc"],
                "lime_r2_mean": lime["mean"], "lime_r2_p50": lime["p50"],
                "lime_r2_p95": lime["p95"], "lime_per_alert_ms_mean": lime_time["mean"],
                "lime_per_alert_ms_p50": lime_time["p50"],
                "lime_per_alert_ms_p95": lime_time["p95"],
                "lime_r2_missing": detail["lime_r2_na"],
                "max_treeshap_additivity_error": detail["max_treeshap_additivity_error"],
            })
        for section, fields in (("stage1_gate_test", ("fpr", "fnr")),
                                ("end_to_end_test", ("multiclass_macro_f1", "multiclass_mcc"))):
            for field in fields:
                values = np.asarray([row[section][field] for row in details], dtype=float)
                summary = across[section][field]
                if (not np.isclose(values.mean(), summary["mean"], rtol=1e-9, atol=1e-12)
                        or not np.isclose(values.std(ddof=1), summary["sample_sd"], rtol=1e-8, atol=1e-12)):
                    raise ValueError(f"E5 across-seed summary mismatch: {dataset}/{section}/{field}")
        if (not report["all_lime_r2_finite"] or any(row["lime_r2_na"] for row in details)
                or not np.isclose(max(row["max_treeshap_additivity_error"] for row in details),
                                  report["max_shap_additivity_error"], rtol=1e-9, atol=1e-15)):
            raise ValueError(f"E5 XAI validity summary mismatch: {dataset}")
        for label in classes:
            per_seed = class_metric_rows[label]
            if len({r["support"] for r in per_seed}) != 1:
                raise ValueError(f"E5 class support changes across seeds: {dataset}/{label}")
            for key in ("precision", "recall", "f1"):
                values = np.asarray([r[key] for r in per_seed], dtype=float)
                stat = metrics[label][key]
                if not (np.isclose(values.mean(), stat["mean"], rtol=1e-9, atol=1e-12)
                        and np.isclose(values.std(ddof=1), stat["sample_sd"], rtol=1e-8, atol=1e-12)):
                    raise ValueError(f"E5 per-class summary mismatch: {dataset}/{label}/{key}")
            missed = [r["missed_at_gate"] for r in per_seed]
            if missed[0] is not None:
                values = np.asarray(missed, dtype=float)
                stat = metrics[label]["missed_at_gate"]
                if (not np.isclose(values.mean(), stat["mean"], rtol=1e-9, atol=1e-12)
                        or not np.isclose(values.std(ddof=1), stat["sample_sd"], rtol=1e-8, atol=1e-12)):
                    raise ValueError(f"E5 gate-miss summary mismatch: {dataset}/{label}")
            e5_class_rows.append({
                "dataset": dataset, "class": label, "support": per_seed[0]["support"],
                "precision_mean": metrics[label]["precision"]["mean"],
                "precision_sd": metrics[label]["precision"]["sample_sd"],
                "recall_mean": metrics[label]["recall"]["mean"],
                "recall_sd": metrics[label]["recall"]["sample_sd"],
                "f1_mean": metrics[label]["f1"]["mean"],
                "f1_sd": metrics[label]["f1"]["sample_sd"],
                "missed_at_gate_mean": (float(np.mean(missed)) if missed[0] is not None else None),
                "missed_at_gate_sd": (float(np.std(missed, ddof=1)) if missed[0] is not None else None),
            })

    for dataset, filename in E5_STAGE1_FILES.items():
        report = json.loads((root / filename).read_text())
        if (report["dataset"] != E5_DATASET_NAMES[dataset] or report["seeds"] != expected_seeds
                or report["seed_count"] != len(SEEDS)):
            raise ValueError(f"E5 Stage 1 seed inventory mismatch: {dataset}")
        explained = report["explained_alerts"]
        global_by_class = report["global_routed_alerts_by_true_class"]
        if set(explained) != set(global_by_class) or any(
            global_by_class[label]["routed_support"] > explained[label]["support"]
            for label in explained
        ):
            raise ValueError(f"E5 Stage 1 routed support exceeds true-class support: {dataset}")
        e5_stage1_rows.append({
            "dataset": dataset, "model": report["model"], "seed_count": report["seed_count"],
            "input_rows": report["input_rows"],
            "explained_alerts_mean": sum(v["mean"] for v in report["explained_alerts"].values()),
            "fpr_mean": report["metrics"]["fpr"]["mean"], "fpr_sd": report["metrics"]["fpr"]["sd"],
            "fnr_mean": report["metrics"]["fnr"]["mean"], "fnr_sd": report["metrics"]["fnr"]["sd"],
            "f1_mean": report["metrics"]["f1"]["mean"], "f1_sd": report["metrics"]["f1"]["sd"],
            "roc_auc_mean": report["metrics"]["roc_auc"]["mean"],
            "average_precision_mean": report["metrics"]["average_precision"]["mean"],
            "tree_shap_ms_per_alert_mean": report["tree_shap_ms_per_alert"]["mean"],
            "tree_shap_ms_per_alert_sd": report["tree_shap_ms_per_alert"]["sd"],
            "max_additivity_error": report["max_additivity_error"],
        })
        for label, result in global_by_class.items():
            ranks = [item["rank_seed42"] for item in result["ranking"]]
            features = [item["feature"] for item in result["ranking"]]
            if len(set(ranks)) != len(ranks) or len(set(features)) != len(features):
                raise ValueError(f"Duplicate E5 Stage 1 feature ranking: {dataset}/{label}")
            for rank in result["ranking"]:
                shap_rows.append({
                    "dataset": dataset, "true_class": label,
                    "routed_support": result["routed_support"], "feature": rank["feature"],
                    "rank_seed42": rank["rank_seed42"],
                    "mean_abs_shap": rank["mean_abs_shap"]["mean"],
                    "mean_abs_shap_sd": rank["mean_abs_shap"]["sd"],
                    "mean_signed_shap": rank["mean_signed_shap"]["mean"],
                    "mean_signed_shap_sd": rank["mean_signed_shap"]["sd"],
                })

    pd.DataFrame(e5_seed_rows).to_csv(out / "e5-full-per-seed.csv", index=False)
    pd.DataFrame(e5_class_rows).to_csv(out / "e5-full-per-class.csv", index=False)
    pd.DataFrame(e5_stage1_rows).to_csv(out / "e5-stage1-summary.csv", index=False)
    pd.DataFrame(shap_rows).to_csv(out / "e5-stage1-global-top-features.csv", index=False)

    e6_overall, e6_classes = [], []
    from threshold_audit import file_sha256
    e6_source_files_v2 = ("e6_real_neighbors.py", "e6_explanation_audit.py", "e3_matched_fpr.py",
                          "e5_explain_alerts.py", "threshold_audit.py", "All_models.py", "tabnet_model.py")
    e6_source_files_v3 = (*e6_source_files_v2, "e6_deletion_faithfulness.py")
    for dataset, filename in E6_FILES.items():
        report = json.loads((root / filename).read_text())
        schema_version = report.get("schema_version")
        e6_source_files = e6_source_files_v2 if schema_version == 2 else e6_source_files_v3
        expected_e6_sources = {name: file_sha256(Path(__file__).resolve().parent / name)
                               for name in e6_source_files}
        if (report["dataset"] != dataset or schema_version not in {2, 3}
                or report["model_seeds"] != expected_seeds or report["anchors"] != sum(
                    row["sampled"] for row in report["anchor_strata"].values()
                ) or set(report.get("source_files_sha256", {})) != set(expected_e6_sources)
                or any(not known_source_fingerprint(Path(__file__).resolve().parent, name, digest)
                       for name, digest in report.get("source_files_sha256", {}).items())
                or report.get("runner_sha256") != report.get("source_files_sha256", {}).get("e6_real_neighbors.py")
                or report.get("donors_per_anchor") != 8
                or report.get("inference_device") not in {"cpu", "cuda"}
                or not report.get("accelerator")):
            raise ValueError(f"E6 real-neighbor provenance or coverage mismatch: {dataset}")
        if schema_version == 3:
            deletion_reference_hash = report.get("deletion_reference_sha256")
            if (report.get("deletion_k_values") != [1, 3, 5]
                    or report.get("deletion_random_repeats") != 20
                    or not isinstance(deletion_reference_hash, str) or len(deletion_reference_hash) != 64):
                raise ValueError(f"E6 deletion protocol/reference fingerprint mismatch: {dataset}")
            for seed in expected_seeds:
                seed_report = report["models"][str(seed)]
                mask_deletion = seed_report.get("mask_deletion_faithfulness", {})
                if (not mask_deletion.get("overall")
                        or set(seed_report.get("mask_deletion_faithfulness", {}).get("by_true_class", {}))
                        != {label for label, row in report["anchor_strata"].items() if row["sampled"]}):
                    raise ValueError(f"E6 mask deletion receipt inventory mismatch: {dataset}/{seed}")
                if any(stat.get("n") != report["anchors"] or not np.isfinite(stat.get("mean", np.nan))
                       for key, stat in mask_deletion["overall"].items()
                       if key.endswith(("top_minus_random_abs_change", "top_minus_random_directed_drop",
                                        "top_abs_change", "random_abs_change", "top_directed_drop",
                                        "random_directed_drop"))):
                    raise ValueError(f"E6 mask deletion support mismatch: {dataset}/{seed}")
                for method, result in seed_report.get("methods", {}).items():
                    deletion = result.get("deletion_faithfulness", {}).get(
                        "lime_mean_over_explainer_seeds_per_anchor", {})
                    if (not deletion.get("overall")
                            or set(deletion.get("by_true_class", {}))
                            != {label for label, row in report["anchor_strata"].items() if row["sampled"]}):
                        raise ValueError(f"E6 LIME deletion receipt inventory mismatch: {dataset}/{seed}/{method}")
                    lime_overall = deletion["overall"]
                    if any(stat.get("n") != report["anchors"] or not np.isfinite(stat.get("mean", np.nan))
                           for key, stat in lime_overall.items()
                           if key.endswith(("top_minus_random_abs_change", "top_minus_random_directed_drop",
                                            "top_abs_change", "random_abs_change", "top_directed_drop",
                                            "random_directed_drop"))):
                        raise ValueError(f"E6 LIME deletion support mismatch: {dataset}/{seed}/{method}")
        model_keys = {str(seed) for seed in expected_seeds}
        if set(report.get("models", {})) != model_keys:
            raise ValueError(f"E6 model seed inventory mismatch: {dataset}")
        stage2_hashes = report.get("stage2_sha256", {})
        expected_model_files = {"model.zip", "model.json", "label_map.json", "test_proba.npy"}
        if set(stage2_hashes) != model_keys or any(
            set(stage2_hashes[seed]) != expected_model_files
            or any(not isinstance(digest, str) or len(digest) != 64
                   for digest in stage2_hashes[seed].values())
            for seed in model_keys
        ):
            raise ValueError(f"E6 stage 2 artifact fingerprints are incomplete: {dataset}")
        expected_methods = set(report["models"][str(expected_seeds[0])]["methods"])
        if not expected_methods or any(
            set(report["models"][seed]["methods"]) != expected_methods for seed in model_keys
        ):
            raise ValueError(f"E6 method inventory mismatch: {dataset}")
        for seed in model_keys:
            for method, result in report["models"][seed]["methods"].items():
                if set(result["overall"]) != set(__import__("e6_real_neighbors").FIELDS):
                    raise ValueError(f"E6 metric inventory mismatch: {dataset}/{seed}/{method}")
                if any(stat.get("n") != report["anchors"] or not np.isfinite(stat.get("mean", np.nan))
                       for stat in result["overall"].values()):
                    raise ValueError(f"E6 metric support mismatch: {dataset}/{seed}/{method}")
        for method in expected_methods:
            per_seed = [report["models"][str(seed)]["methods"][method] for seed in expected_seeds]
            metrics = {key: [row["overall"][key]["mean"] for row in per_seed]
                       for key in per_seed[0]["overall"]}
            metrics["within_model_lime_seed_topk_jaccard"] = [
                row["within_model_lime_seed_topk_jaccard"]["mean"] for row in per_seed
            ]
            for metric, values in metrics.items():
                vals = np.asarray(values, dtype=float)
                e6_overall.append({
                    "dataset": dataset, "method": method, "anchors": report["anchors"],
                    "model_seed_count": len(expected_seeds), "metric": metric,
                    "mean_across_model_seeds": float(vals.mean()),
                    "sample_sd_across_model_seeds": float(vals.std(ddof=1)),
                    "min_model_seed_mean": float(vals.min()), "max_model_seed_mean": float(vals.max()),
                })
            for label, strata in report["anchor_strata"].items():
                if strata["sampled"] == 0:
                    continue
                for metric in per_seed[0]["by_true_class"][label]:
                    vals = np.asarray([row["by_true_class"][label][metric]["mean"] for row in per_seed],
                                      dtype=float)
                    e6_classes.append({
                        "dataset": dataset, "method": method, "true_class": label,
                        "anchors": strata["sampled"], "routed_support": strata["routed"],
                        "metric": metric, "mean_across_model_seeds": float(vals.mean()),
                        "sample_sd_across_model_seeds": float(vals.std(ddof=1)),
                        "min_model_seed_mean": float(vals.min()), "max_model_seed_mean": float(vals.max()),
                    })
        if schema_version == 3:
            deletion_methods = [("tabnet_mask_deletion", [report["models"][str(seed)][
                "mask_deletion_faithfulness"] for seed in expected_seeds])]
            for method in sorted(expected_methods):
                deletion_methods.append((f"lime_{method}_deletion", [
                    report["models"][str(seed)]["methods"][method]["deletion_faithfulness"][
                        "lime_mean_over_explainer_seeds_per_anchor"] for seed in expected_seeds]))
            for deletion_method, per_seed in deletion_methods:
                expected_classes = {label for label, row in report["anchor_strata"].items() if row["sampled"]}
                if any(set(item.get("by_true_class", {})) != expected_classes for item in per_seed):
                    raise ValueError(f"E6 deletion class inventory mismatch: {dataset}/{deletion_method}")
                metrics = set.intersection(*[
                    {key for key in item["overall"] if key.endswith((
                        "top_minus_random_abs_change", "top_minus_random_directed_drop",
                        "top_abs_change", "random_abs_change", "top_directed_drop", "random_directed_drop"))}
                    for item in per_seed
                ])
                for metric in sorted(metrics):
                    stats = [item["overall"][metric] for item in per_seed]
                    if any(stat.get("n") != report["anchors"] for stat in stats):
                        raise ValueError(f"E6 deletion support mismatch: {dataset}/{deletion_method}/{metric}")
                    values = np.asarray([stat["mean"] for stat in stats], dtype=float)
                    e6_overall.append({
                        "dataset": dataset, "method": deletion_method, "anchors": report["anchors"],
                        "model_seed_count": len(expected_seeds), "metric": metric,
                        "mean_across_model_seeds": float(values.mean()),
                        "sample_sd_across_model_seeds": float(values.std(ddof=1)),
                        "min_model_seed_mean": float(values.min()), "max_model_seed_mean": float(values.max()),
                    })
                for label, strata in report["anchor_strata"].items():
                    if strata["sampled"] == 0:
                        continue
                    class_metrics = set.intersection(*[
                        {key for key in item["by_true_class"][label] if key.endswith((
                            "top_minus_random_abs_change", "top_minus_random_directed_drop",
                            "top_abs_change", "random_abs_change", "top_directed_drop", "random_directed_drop"))}
                        for item in per_seed
                    ])
                    for metric in sorted(class_metrics):
                        stats = [item["by_true_class"][label][metric] for item in per_seed]
                        if any(stat.get("n") != strata["sampled"] for stat in stats):
                            raise ValueError(f"E6 deletion class support mismatch: {dataset}/{label}/{metric}")
                        values = np.asarray([stat["mean"] for stat in stats], dtype=float)
                        e6_classes.append({
                            "dataset": dataset, "method": deletion_method, "true_class": label,
                            "anchors": strata["sampled"], "routed_support": strata["routed"],
                            "metric": metric, "mean_across_model_seeds": float(values.mean()),
                            "sample_sd_across_model_seeds": float(values.std(ddof=1)),
                            "min_model_seed_mean": float(values.min()), "max_model_seed_mean": float(values.max()),
                        })
    overall = pd.DataFrame(e6_overall)
    overall_order = sorted(overall.index, key=lambda i: (*e6_dataset_method_key(
        overall.at[i, "dataset"], overall.at[i, "method"]), overall.at[i, "metric"]))
    overall = overall.loc[overall_order].reset_index(drop=True)
    classes = pd.DataFrame(e6_classes)
    class_order = sorted(classes.index, key=lambda i: (*e6_dataset_method_key(
        classes.at[i, "dataset"], classes.at[i, "method"]),
        classes.at[i, "true_class"], classes.at[i, "metric"]))
    classes = classes.loc[class_order].reset_index(drop=True)
    overall.to_csv(out / "e6-real-neighbor-overall.csv", index=False)
    classes.to_csv(out / "e6-real-neighbor-by-class.csv", index=False)
    return pd.DataFrame(e5_class_rows), overall


def e5_stage1_lime_tables(root, out):
    """Validate and export E5 Stage 1 LIME seed and true-class receipts."""
    import hashlib

    expected_seeds = sorted(SEEDS)
    seed_rows, class_rows = [], []
    summary_rows = []
    fields = {
        "r2_mean": ("r2", "mean"), "r2_p50": ("r2", "p50"),
        "r2_p95": ("r2", "p95"), "lime_ms_mean": ("latency_ms", "mean"),
        "lime_ms_p50": ("latency_ms", "p50"), "lime_ms_p95": ("latency_ms", "p95"),
    }
    metric_fields = ("fpr", "fnr", "f1", "roc_auc", "average_precision")
    for dataset, directory in E5_STAGE1_LIME_DIRS.items():
        dataset_root = root / "e5-stage1-lime" / directory
        manifest = json.loads((dataset_root / "manifest.json").read_text())
        aggregate = json.loads((dataset_root / "summary.json").read_text())
        receipts = json.loads((dataset_root / "seed-receipts.json").read_text())
        manifest_digest = hashlib.sha256(
            json.dumps(manifest, sort_keys=True, allow_nan=False).encode()
        ).hexdigest()
        if (aggregate.get("dataset") != E5_DATASET_NAMES[dataset]
                or aggregate.get("seeds") != expected_seeds
                or aggregate.get("seed_count") != len(expected_seeds)
                or manifest.get("seeds") != expected_seeds
                or receipts.get("dataset") != aggregate.get("dataset")
                or aggregate.get("manifest_sha256") != manifest_digest
                or receipts.get("manifest_sha256") != manifest_digest
                or receipts.get("seeds", []) != sorted(receipts.get("seeds", []),
                                                       key=lambda row: row.get("seed", -1))):
            raise ValueError(f"E5 Stage 1 LIME manifest or seed inventory mismatch: {dataset}")
        if dataset == "simargl2021-public-LABEL":
            if manifest.get("source_schema") != "public-LABEL" or aggregate.get("source_schema") != "public-LABEL":
                raise ValueError("SIMARGL Stage 1 LIME must use the public-LABEL source")
        elif aggregate.get("source_schema") not in (None, "public-LABEL"):
            raise ValueError(f"Unexpected source schema for {dataset}")

        rows = receipts["seeds"]
        if [row.get("seed") for row in rows] != expected_seeds:
            raise ValueError(f"E5 Stage 1 LIME seed receipts are incomplete: {dataset}")
        if len({row.get("alerts_sha256") for row in rows}) != len(rows):
            raise ValueError(f"E5 Stage 1 LIME alert hashes are duplicated: {dataset}")

        by_metric = {name: [] for name in fields}
        detection = {name: [] for name in metric_fields}
        maximum_additivity = 0.0
        total_alerts = 0
        class_support = {}
        for row in rows:
            seed = row["seed"]
            coverage = row.get("class_coverage", {})
            lime = row.get("stage1_lime", {})
            threshold = row.get("threshold", {})
            if (row.get("manifest_sha256") != manifest_digest
                    or row.get("input_rows") != aggregate.get("input_rows")
                    or row.get("alerts") != row.get("explained_alerts", row.get("alerts"))
                    or row.get("unexplained_alerts") != 0
                    or row.get("selection_split") != "validation"
                    or threshold.get("max_fpr") != manifest.get("max_fpr")
                    or threshold.get("rule") != "min_threshold_within_max_fpr"
                    or not (0 <= threshold.get("threshold", -1) <= 1)
                    or threshold.get("val_fpr", threshold.get("max_fpr", 1) + 1) > threshold.get("max_fpr", 1) + 1e-12
                    or not isinstance(row.get("alerts_sha256"), str)
                    or len(row["alerts_sha256"]) != 64
                    or lime.get("target") != "P(Attack)"
                    or lime.get("background_rows") != manifest.get("background_rows")
                    or lime.get("lime_samples_per_alert") != manifest.get("lime_samples")
                    or not coverage or sum(item["routed"] for item in coverage.values()) != row["alerts"]):
                raise ValueError(f"E5 Stage 1 LIME receipt/coverage mismatch: {dataset}/{seed}")
            additivity = float(row["tree_shap_additivity_error_max"])
            if not np.isfinite(additivity) or additivity < 0:
                raise ValueError(f"Invalid TreeSHAP additivity error: {dataset}/{seed}")
            maximum_additivity = max(maximum_additivity, additivity)
            total_alerts += int(row["alerts"])
            for name, (section, stat) in fields.items():
                distribution = lime.get(section, {})
                value = distribution.get(stat)
                if (not isinstance(value, (int, float)) or not np.isfinite(value)
                        or distribution.get("count") != row["alerts"]):
                    raise ValueError(f"Invalid Stage 1 LIME {name}: {dataset}/{seed}")
                by_metric[name].append(float(value))
            for name in metric_fields:
                value = row.get("test_metrics", {}).get(name)
                if not isinstance(value, (int, float)) or not np.isfinite(value):
                    raise ValueError(f"Invalid Stage 1 detection metric: {dataset}/{seed}/{name}")
                detection[name].append(float(value))

            seed_rows.append({
                "dataset": dataset, "seed": seed, "input_rows": row["input_rows"],
                "alerts": row["alerts"],
                "explained_alerts": row.get("explained_alerts", row["alerts"]),
                "selection_split": row["selection_split"],
                "threshold": threshold["threshold"], "threshold_rule": threshold["rule"],
                "max_validation_fpr": threshold["max_fpr"],
                "validation_fpr": threshold["val_fpr"], "validation_fnr": threshold["val_fnr"],
                **{name: row["test_metrics"].get(name) for name in metric_fields},
                **{name: row["stage1_lime"][section][stat]
                   for name, (section, stat) in fields.items()},
                "tree_shap_ms_per_alert": row["tree_shap_ms_per_alert"],
                "tree_shap_additivity_error_max": additivity,
                "alerts_sha256": row["alerts_sha256"],
                "manifest_sha256": manifest_digest,
            })

            class_lime = lime.get("r2_by_true_class", {})
            if set(class_lime) != set(coverage):
                raise ValueError(f"Stage 1 LIME class inventory differs from gate coverage: {dataset}/{seed}")
            for label, class_result in class_lime.items():
                if label not in class_support:
                    class_support[label] = coverage[label]["support"]
                if (coverage[label]["support"] != class_support[label]
                        or class_result.get("count") != coverage[label]["routed"]):
                    raise ValueError(f"Stage 1 LIME class support mismatch: {dataset}/{seed}/{label}")
                class_rows.append({
                    "dataset": dataset, "seed": seed, "true_class": label,
                    "test_support": coverage[label]["support"],
                    "routed_support": coverage[label]["routed"],
                    "r2_mean": class_result["mean"], "r2_p50": class_result["p50"],
                    "r2_p95": class_result["p95"],
                })

        if total_alerts != sum(row["alerts"] for row in rows):
            raise ValueError(f"Stage 1 LIME total alerts do not reconcile: {dataset}")
        if aggregate.get("max_additivity_error") != maximum_additivity:
            raise ValueError(f"Stage 1 LIME aggregate additivity mismatch: {dataset}")
        explained_summary = aggregate.get("explained_alerts", {})
        if set(explained_summary) != set(class_support):
            raise ValueError(f"Stage 1 LIME aggregate class inventory mismatch: {dataset}")
        for label, support in class_support.items():
            if explained_summary[label].get("support") != support:
                raise ValueError(f"Stage 1 LIME aggregate test support mismatch: {dataset}/{label}")
            routed_mean = float(np.mean([row["class_coverage"][label]["routed"] for row in rows]))
            if not np.isclose(routed_mean, explained_summary[label]["mean"], rtol=1e-10, atol=1e-12):
                raise ValueError(f"Stage 1 LIME aggregate routed support mismatch: {dataset}/{label}")

        lime_summary = aggregate["stage1_lime"]
        summary_fields = (
            ("r2_mean", "r2_mean_by_seed", "r2_mean_across_seeds"),
            ("r2_p50", "r2_p50_by_seed", "r2_p50_mean_across_seeds"),
            ("lime_ms_mean", "latency_ms_mean_by_seed", "lime_ms_mean_across_seeds"),
            ("lime_ms_p50", "latency_ms_p50_by_seed", "lime_ms_p50_mean_across_seeds"),
        )
        summary_row = {
            "dataset": dataset, "seed_count": len(rows), "input_rows_per_seed": aggregate["input_rows"],
            "alerts_total": total_alerts, "alerts_mean_per_seed": total_alerts / len(rows),
            "alerts_sd_per_seed": float(np.std([row["alerts"] for row in rows], ddof=1)),
            "max_tree_shap_additivity_error": maximum_additivity,
            "manifest_sha256": manifest_digest,
        }
        for metric in metric_fields:
            values = detection[metric]
            stat = aggregate["metrics"][metric]
            if (not np.isclose(np.mean(values), stat["mean"], rtol=1e-9, atol=1e-12)
                    or not np.isclose(np.std(values, ddof=1), stat["sd"], rtol=1e-8, atol=1e-12)):
                raise ValueError(f"Stage 1 LIME aggregate detection metric mismatch: {dataset}/{metric}")
            summary_row[f"test_{metric}_mean"] = stat["mean"]
            summary_row[f"test_{metric}_sd"] = stat["sd"]
        for output_name, aggregate_name, column_name in summary_fields:
            values = by_metric[output_name]
            stat = lime_summary[aggregate_name]
            if (not np.isclose(np.mean(values), stat["mean"], rtol=1e-9, atol=1e-12)
                    or not np.isclose(np.std(values, ddof=1), stat["sd"], rtol=1e-8, atol=1e-12)):
                raise ValueError(f"Stage 1 LIME aggregate metric mismatch: {dataset}/{output_name}")
            summary_row[column_name] = stat["mean"]
            summary_row[f"{column_name}_sd"] = stat["sd"]
        summary_row["tree_shap_ms_mean_across_seeds"] = aggregate["tree_shap_ms_per_alert"]["mean"]
        summary_row["tree_shap_ms_sd_across_seeds"] = aggregate["tree_shap_ms_per_alert"]["sd"]
        shap_times = [row["tree_shap_ms_per_alert"] for row in rows]
        if (not np.isclose(np.mean(shap_times), summary_row["tree_shap_ms_mean_across_seeds"],
                           rtol=1e-9, atol=1e-12)
                or not np.isclose(np.std(shap_times, ddof=1), summary_row["tree_shap_ms_sd_across_seeds"],
                                  rtol=1e-8, atol=1e-12)):
            raise ValueError(f"Stage 1 TreeSHAP latency aggregate mismatch: {dataset}")
        summary_rows.append(summary_row)

    seed_frame = pd.DataFrame(seed_rows)
    class_seed_frame = pd.DataFrame(class_rows)
    class_summary_rows = []
    class_metrics = ("routed_support", "r2_mean", "r2_p50", "r2_p95")
    for (dataset, label), group in class_seed_frame.groupby(["dataset", "true_class"], sort=True):
        if sorted(group["seed"].tolist()) != expected_seeds:
            raise ValueError(f"Stage 1 LIME class seed inventory is incomplete: {dataset}/{label}")
        if group["test_support"].nunique() != 1:
            raise ValueError(f"Stage 1 LIME class support differs across seeds: {dataset}/{label}")
        summary = {
            "dataset": dataset, "true_class": label,
            "test_support": int(group["test_support"].iloc[0]),
            "seed_count": len(group),
        }
        for metric in class_metrics:
            values = group[metric].astype(float)
            if not np.isfinite(values).all():
                raise ValueError(f"Invalid Stage 1 LIME class metric: {dataset}/{label}/{metric}")
            summary[f"{metric}_mean_across_seeds"] = float(values.mean())
            summary[f"{metric}_sd_across_seeds"] = float(values.std(ddof=1))
        class_summary_rows.append(summary)
    class_frame = pd.DataFrame(class_summary_rows)
    summary_frame = pd.DataFrame(summary_rows)
    seed_frame.to_csv(out / "e5-stage1-lime-per-seed.csv", index=False)
    class_seed_frame.to_csv(out / "e5-stage1-lime-by-class-per-seed.csv", index=False)
    class_frame.to_csv(out / "e5-stage1-lime-by-class.csv", index=False)
    summary_frame.to_csv(out / "e5-stage1-lime-summary.csv", index=False)
    return summary_frame, seed_frame, class_frame


def draw_e5_stage1_lime(summary, seeds, out):
    """Plot the five seed-level LIME fit and runtime measurements."""
    plt, _ = plotting()
    labels = {
        "nsl-kdd": "NSL-KDD",
        "cicids-2017": "CICIDS-2017",
        "simargl2021-public-LABEL": "SIMARGL2021\npublic LABEL",
    }
    colors = {
        "nsl-kdd": "#3568a8",
        "cicids-2017": "#d17c16",
        "simargl2021-public-LABEL": "#38845b",
    }
    datasets = list(labels)
    seed_offsets = np.linspace(-0.12, 0.12, len(SEEDS))
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.5), layout="constrained")
    panels = (
        (axes[0], "r2_mean", "r2_mean_across_seeds", "r2_mean_across_seeds_sd",
         "Local surrogate fit", "LIME R², mean across alerts per seed"),
        (axes[1], "lime_ms_mean", "lime_ms_mean_across_seeds", "lime_ms_mean_across_seeds_sd",
         "Per-alert explanation time", "Milliseconds per alert, mean per seed"),
    )
    for ax, seed_metric, mean_metric, sd_metric, title, ylabel in panels:
        means, errors = [], []
        for index, dataset in enumerate(datasets):
            record = summary.loc[summary.dataset == dataset].iloc[0]
            per_seed = seeds.loc[seeds.dataset == dataset].sort_values("seed")
            if len(per_seed) != len(SEEDS) or set(per_seed.seed) != SEEDS:
                raise ValueError(f"Cannot plot incomplete Stage 1 LIME seed series: {dataset}")
            ax.scatter(index + seed_offsets, per_seed[seed_metric].to_numpy(), s=36,
                       color=colors[dataset], edgecolor="white", linewidth=0.6,
                       zorder=3, label="Seed 42–46" if index == 0 else None)
            means.append(record[mean_metric])
            errors.append(record[sd_metric])
        ax.errorbar(range(len(datasets)), means, yerr=errors, fmt="D", color="#222222",
                    markersize=5.5, capsize=4, linewidth=1.4, zorder=4,
                    label="Mean ± SD across seeds")
        ax.set_xticks(range(len(datasets)), [labels[dataset] for dataset in datasets])
        ax.set_title(title, fontsize=12, pad=10)
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", color="#dddddd", linewidth=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.margins(x=0.18)
    axes[0].set_ylim(0, 0.6)
    axes[1].set_ylim(bottom=0)
    axes[1].legend(frameon=False, loc="upper right", fontsize=8)
    fig.suptitle("E5 Stage 1 LIME — five seeds per dataset", fontsize=14,
                 fontweight="bold")
    fig.savefig(out / "lime-r2-latency.png", dpi=300, bbox_inches="tight")
    fig.savefig(out / "lime-r2-latency.svg", bbox_inches="tight")
    plt.close(fig)


def draw_cicids_improved_transfer(frame, out):
    """Plot per-day FPR/FNR for the separately locked 2017→2018 diagnostic."""
    plt, _ = plotting()
    daily = frame.loc[frame.cohort == "daily"].copy()
    daily["date"] = pd.to_datetime(daily["date"])
    daily = daily.sort_values("date")
    if len(daily) != 10 or daily.date.nunique() != 10:
        raise ValueError("CICIDS improved transfer plot requires all ten distinct days")
    x = np.arange(len(daily))
    labels = daily.date.dt.strftime("%d/%m").tolist()
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.3), layout="constrained")
    panels = (
        (axes[0], daily.fpr.to_numpy() * 100, "False positive rate (%)", "#3568a8"),
        (axes[1], daily.fnr.to_numpy() * 100, "False negative rate (%)", "#b34545"),
    )
    for ax, values, ylabel, color in panels:
        ax.plot(x, values, marker="o", markersize=5, linewidth=1.6, color=color)
        ax.set_xticks(x, labels, rotation=45, ha="right")
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", color="#dddddd", linewidth=.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylim(bottom=0, top=max(0.1, float(daily.fpr.max() * 100) * 1.15))
    axes[1].set_ylim(0, 105)
    fig.suptitle("CICIDS2017 improved → CICIDS2018 improved · 7 features · seed 42",
                 fontsize=13, fontweight="bold")
    fig.savefig(out / "cicids-cross-source-transfer.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def e6_stage1_tables(root, paths, out):
    """Validate and export Stage 1 real-neighbor LIME fidelity receipts."""
    from threshold_audit import file_sha256

    seed_rows, class_rows, deletion_seed_rows = [], [], []
    expected_seeds = sorted(SEEDS)
    code_root = Path(__file__).resolve().parent
    for dataset in sorted(paths):
        if dataset not in {*E6_STAGE1_FILES, E6_STAGE1_SIMARGL}:
            raise ValueError(f"Unsupported Stage 1 E6 dataset: {dataset}")
        path = paths.get(dataset)
        if path is None:
            raise ValueError(f"Missing Stage 1 E6 receipt path: {dataset}")
        report = json.loads(Path(path).read_text())
        schema_version = report.get("schema_version")
        if (report.get("dataset") != dataset or schema_version not in {1, 2}
                or report.get("model_seeds") != expected_seeds
                or report.get("anchors") != sum(row["sampled"] for row in report["anchor_strata"].values())
                or report.get("reference_gate_seed") != 42
                or report.get("lime_seeds") != [42, 43, 44]):
            raise ValueError(f"Stage 1 E6 receipt inventory or scope mismatch: {dataset}")
        source_hashes = report.get("source_files_sha256", {})
        if report.get("runner_sha256") != source_hashes.get("e6_stage1_real_neighbors.py"):
            raise ValueError(f"Stage 1 E6 runner fingerprint mismatch: {dataset}")
        for name, digest in source_hashes.items():
            if not known_source_fingerprint(code_root, name, digest):
                raise ValueError(f"Stage 1 E6 source fingerprint mismatch: {dataset}/{name}")
        if set(report["models"]) != {str(seed) for seed in expected_seeds}:
            raise ValueError(f"Stage 1 E6 model seed inventory mismatch: {dataset}")
        if schema_version == 2 and report.get("deletion_k_values") != [1, 3, 5]:
            raise ValueError(f"Stage 1 E6 deletion protocol mismatch: {dataset}")
        artifact_keys = {"bundle_json_sha256", "stage1_score_manifest_sha256", "stage1_model_sha256",
                         "stage1_threshold_sha256", "stage1_test_scores_sha256"}
        model_artifacts = report.get("model_artifacts", {})
        if set(model_artifacts) != {str(seed) for seed in expected_seeds}:
            raise ValueError(f"Stage 1 E6 model seed receipts are incomplete: {dataset}")
        if dataset == E6_STAGE1_SIMARGL:
            expected_e1_manifest = Path(root) / "e1-simargl2021-grouped-vector" / "manifest.json"
            if (not expected_e1_manifest.is_file()
                    or report.get("e1_manifest_sha256") != file_sha256(expected_e1_manifest)):
                raise ValueError(
                    "SIMARGL Stage 1 E6 receipt does not match the primary grouped-vector E1 manifest"
                )
            input_hashes = report.get("prepared_input_sha256", {})
            receipt_hashes = report.get("e1_receipt_sha256", {})
            expected_simargl_sources = (E6_STAGE1_SIMARGL_SOURCES_V1 if schema_version == 1
                                        else E6_STAGE1_SIMARGL_SOURCES)
            if (set(source_hashes) != expected_simargl_sources
                    or "public-LABEL" not in report.get("test_scope", "")
                    or report.get("reference_gate_provenance", {}).get("kind") != "simargl-public-LABEL-e1-refit-parity"
                    or report.get("reference_gate_provenance", {}).get("e1_manifest_sha256") != report.get("e1_manifest_sha256")
                    or set(input_hashes) != {"meta.json", "X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl",
                                             "X_test.pkl", "Y_test.pkl"}
                    or set(receipt_hashes) != {str(seed) for seed in expected_seeds}
                    or not all(isinstance(value, str) and len(value) == 64 for value in input_hashes.values())
                    or not all(isinstance(value, str) and len(value) == 64 for value in receipt_hashes.values())
                    or not isinstance(report.get("e1_manifest_sha256"), str)
                    or len(report["e1_manifest_sha256"]) != 64
                    or not isinstance(report.get("stage1_rebuild_manifest_sha256"), str)
                    or len(report["stage1_rebuild_manifest_sha256"]) != 64):
                raise ValueError("SIMARGL Stage 1 E6 source/split/E1 receipt binding is incomplete")
            for seed in expected_seeds:
                artifact = model_artifacts[str(seed)]
                if (artifact.get("origin") != "refit-from-exact-E1-public-LABEL-split in isolated LightGBM worker; no checkpoint existed"
                        or artifact.get("input_sha256") != input_hashes
                        or artifact.get("e1_receipt_sha256") != receipt_hashes[str(seed)]
                        or not isinstance(artifact.get("refit_receipt_sha256"), str)
                        or len(artifact["refit_receipt_sha256"]) != 64):
                    raise ValueError(f"SIMARGL E1-refit model receipt is incomplete: seed {seed}")
        elif any(
            set(model_artifacts[str(seed)]) != artifact_keys or
            any(not isinstance(value, str) or len(value) != 64 for value in model_artifacts[str(seed)].values())
            for seed in expected_seeds
        ):
            raise ValueError(f"Stage 1 E6 model artifact fingerprints are incomplete: {dataset}")
        methods = {report["models"][str(seed)]["method"] for seed in expected_seeds}
        if len(methods) != 1:
            raise ValueError(f"Stage 1 E6 explanation method changes across seeds: {dataset}")
        for seed in expected_seeds:
            model = report["models"][str(seed)]
            overall = model["overall"]
            if any(overall[key]["n"] != report["anchors"] for key in
                   ("mae", "constant_mae", "advantage", "synthetic_fit_r2", "tree_shap_agreement_jaccard",
                    "out_of_bounds_rate", "latency_ms")):
                raise ValueError(f"Stage 1 E6 overall sample support mismatch: {dataset}/{seed}")
            seed_rows.append({
                "dataset": dataset, "seed": seed, "method": model["method"],
                "anchors": report["anchors"], "routed_validation_rows": report["validation_routed"],
                "validation_pool_distinct": report["validation_pool_distinct"],
                "neighbors_per_anchor": report["neighbors_per_anchor"],
                **{metric: overall[metric]["mean"] for metric in overall},
                "lime_seed_topk_jaccard": model["within_model_lime_seed_topk_jaccard"]["mean"],
                "cross_model_seed_topk_jaccard": model["cross_model_seed_topk_jaccard"]["mean"],
                "tree_shap_ms_per_anchor": model["tree_shap_ms_per_anchor"],
                "max_treeshap_additivity_error": model["max_treeshap_additivity_error"],
                "treeshap_warning_counts": json.dumps(model["treeshap_warning_counts"], sort_keys=True),
            })
            if schema_version == 2:
                deletion = model.get("deletion_faithfulness", {})
                for method, key in (("tree_shap_deletion", "tree_shap"),
                                    ("lime_deletion", "lime_mean_over_explainer_seeds_per_anchor")):
                    section = deletion.get(key, {})
                    overall_deletion = section.get("overall", {})
                    by_class_deletion = section.get("by_true_class", {})
                    expected_classes = {name for name, strata in report["anchor_strata"].items()
                                        if strata["sampled"]}
                    if (not overall_deletion or set(by_class_deletion) != expected_classes
                            or deletion.get("random_repeats_per_anchor_and_k") != 20):
                        raise ValueError(f"Stage 1 E6 deletion receipt mismatch: {dataset}/{seed}/{key}")
                    for metric, stat in overall_deletion.items():
                        if not metric.endswith(("top_minus_random_abs_change",
                                                "top_minus_random_directed_drop",
                                                "top_abs_change", "random_abs_change",
                                                "top_directed_drop", "random_directed_drop")):
                            continue
                        if stat.get("n") != report["anchors"] or not np.isfinite(stat.get("mean", np.nan)):
                            raise ValueError(f"Stage 1 E6 deletion support mismatch: {dataset}/{seed}/{metric}")
                        deletion_seed_rows.append({"dataset": dataset, "method": method, "seed": seed,
                                                   "metric": metric, "mean": stat["mean"]})
                    for label, strata in report["anchor_strata"].items():
                        if not strata["sampled"]:
                            continue
                        for metric, stat in by_class_deletion[label].items():
                            if not metric.endswith(("top_minus_random_abs_change",
                                                    "top_minus_random_directed_drop",
                                                    "top_abs_change", "random_abs_change",
                                                    "top_directed_drop", "random_directed_drop")):
                                continue
                            if stat.get("n") != strata["sampled"] or not np.isfinite(stat.get("mean", np.nan)):
                                raise ValueError(f"Stage 1 E6 deletion class support mismatch: {dataset}/{seed}/{label}/{metric}")
                            class_rows.append({"dataset": dataset, "seed": seed, "true_class": label,
                                               "anchors": strata["sampled"],
                                               "routed_test_support": strata["routed"],
                                               "metric": f"{method}_{metric}", "mean": stat["mean"],
                                               "median": stat.get("median"), "p95": stat.get("p95")})
            if set(model["by_true_class"]) != {name for name, row in report["anchor_strata"].items()
                                                 if row["sampled"]}:
                raise ValueError(f"Stage 1 E6 class inventory mismatch: {dataset}/{seed}")
            for label, strata in report["anchor_strata"].items():
                if not strata["sampled"]:
                    continue
                metrics = model["by_true_class"][label]
                if metrics["advantage"]["n"] != strata["sampled"]:
                    raise ValueError(f"Stage 1 E6 per-class support mismatch: {dataset}/{seed}/{label}")
                for metric, summary in metrics.items():
                    class_rows.append({
                        "dataset": dataset, "seed": seed, "true_class": label,
                        "anchors": strata["sampled"], "routed_test_support": strata["routed"],
                        "metric": metric, "mean": summary["mean"], "median": summary["median"],
                        "p95": summary["p95"],
                    })

    seeds = pd.DataFrame(seed_rows)
    classes = pd.DataFrame(class_rows)
    seeds.to_csv(out / "e6-stage1-real-neighbor-per-seed.csv", index=False)
    classes.to_csv(out / "e6-stage1-real-neighbor-by-class.csv", index=False)
    metrics = ["mae", "constant_mae", "advantage", "synthetic_fit_r2", "tree_shap_agreement_jaccard",
               "out_of_bounds_rate", "latency_ms", "lime_seed_topk_jaccard", "cross_model_seed_topk_jaccard",
               "tree_shap_ms_per_anchor", "max_treeshap_additivity_error"]
    summary_rows = []
    for (dataset, method), group in seeds.groupby(["dataset", "method"], sort=True):
        for metric in metrics:
            values = group[metric].dropna().to_numpy(dtype=float)
            summary_rows.append({"dataset": dataset, "method": method, "metric": metric,
                                 "model_seed_count": len(values),
                                 "mean_across_model_seeds": float(values.mean()) if len(values) else None,
                                 "sample_sd_across_model_seeds": float(values.std(ddof=1)) if len(values) > 1 else None,
                                 "min_model_seed_mean": float(values.min()), "max_model_seed_mean": float(values.max())})
    if deletion_seed_rows:
        deletion_frame = pd.DataFrame(deletion_seed_rows)
        for (dataset, method, metric), group in deletion_frame.groupby(
                ["dataset", "method", "metric"], sort=True):
            values = group["mean"].to_numpy(dtype=float)
            summary_rows.append({"dataset": dataset, "method": method, "metric": metric,
                                 "model_seed_count": len(values),
                                 "mean_across_model_seeds": float(values.mean()),
                                 "sample_sd_across_model_seeds": float(values.std(ddof=1)) if len(values) > 1 else None,
                                 "min_model_seed_mean": float(values.min()),
                                 "max_model_seed_mean": float(values.max())})
    overall = pd.DataFrame(summary_rows)
    overall.to_csv(out / "e6-stage1-real-neighbor-overall.csv", index=False)
    return overall, classes


def draw_e4(root, out):
    plt, PercentFormatter = plotting()
    sweep = pd.read_csv(root / "e4-review-20261222/rare-gate-sweep.csv").query("split == 'test'")
    if not np.allclose(sweep.missed / sweep.support, sweep.fnr):
        raise ValueError("E4 support, misses and FNR do not reconcile")
    rows = sweep.groupby(["dataset", "class", "max_validation_fpr"], as_index=False).agg(
        test_fpr=("fpr", "mean"), class_fnr=("fnr", "mean"), fnr_sd=("fnr", "std"), support=("support", "first"),
    )
    rows.to_csv(out / "e4-test-gate-sweep.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    for ax, (dataset, data) in zip(axes, rows.groupby("dataset")):
        for label, group in data.groupby("class"):
            group = group.sort_values("max_validation_fpr")
            ax.plot(group.test_fpr, group.class_fnr, marker="o", label=f"{label} (n={group.support.iloc[0]})")
        ax.set(title=dataset, xlabel="Observed test false positive rate", ylabel="Test gate false negative rate")
        ax.xaxis.set_major_formatter(PercentFormatter(1))
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.legend(fontsize=8)
    fig.suptitle("Stage 1 trade-off across validation-selected thresholds · mean of five seeds")
    fig.savefig(out / "e4-gate-tradeoff.png", dpi=170)
    plt.close(fig)


def draw_e1(frame, out):
    plt, PercentFormatter = plotting()
    fig, axes = plt.subplots(1, 3, figsize=(15, 5), layout="constrained")
    for ax, (dataset, data) in zip(axes, frame.groupby("dataset", sort=True)):
        means = data.groupby("model", sort=True)[["test_fpr", "test_fnr"]].mean()
        for model, row in means.iterrows():
            ax.scatter(row.test_fpr, row.test_fnr, label=model)
        ax.set(title=dataset, xlabel="Test FPR", ylabel="Test FNR")
        ax.xaxis.set_major_formatter(PercentFormatter(1))
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.grid(alpha=.25)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncols=len(labels), title="Model")
    fig.suptitle("E1 · test FPR/FNR means over five seeds · threshold selected on validation")
    fig.savefig(out / "e1-test-fpr-fnr.png", dpi=170)
    plt.close(fig)


def draw_e5(e5_classes, out):
    plt, _ = plotting()
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    for ax, (dataset, data) in zip(axes, e5_classes.groupby("dataset", sort=True)):
        labels = data["class"].to_list()
        x = np.arange(len(labels))
        ax.bar(x, data["f1_mean"], yerr=data["f1_sd"], capsize=3)
        ax.set(title=dataset, ylabel="End-to-end test F1", ylim=(0, 1))
        ax.set_xticks(x, labels, rotation=40, ha="right", fontsize=8)
        ax.grid(axis="y", alpha=.25)
    fig.suptitle("E5 · end-to-end F1 by true class · mean ± SD over five seeds")
    fig.savefig(out / "e5-end-to-end-class-f1.png", dpi=170)
    plt.close(fig)


def draw_e6(e6_overall, out):
    plt, _ = plotting()
    rows = e6_overall[e6_overall.metric.isin(["mae", "constant_mae"])]
    groups = ordered_dataset_method_pairs(rows)
    x = np.arange(len(groups))
    width = .34
    fig, ax = plt.subplots(figsize=(10, 5), layout="constrained")
    for i, metric in enumerate(("mae", "constant_mae")):
        values, errors = [], []
        for dataset, method in groups:
            row = rows[(rows.dataset == dataset) & (rows.method == method) & (rows.metric == metric)].iloc[0]
            values.append(row.mean_across_model_seeds)
            errors.append(row.sample_sd_across_model_seeds)
        ax.bar(x + (i - .5) * width, values, width, yerr=errors, capsize=3,
               label="LIME MAE" if metric == "mae" else "Constant-at-anchor baseline MAE")
    ax.set_xticks(x, [f"{d}\n{m}" for d, m in groups])
    ax.set_ylabel("Mean absolute probability error")
    ax.set_ylim(bottom=0)
    ax.legend()
    ax.grid(axis="y", alpha=.25)
    ax.set_title("E6 · real-neighbor fidelity · mean ± SD across model seeds")
    fig.savefig(out / "e6-real-neighbor-mae.png", dpi=170)
    plt.close(fig)

    donor_rows = e6_overall[e6_overall.metric.isin(["donor_top_abs_change", "donor_random_abs_change"])]
    if not donor_rows.empty:
        groups = ordered_dataset_method_pairs(donor_rows)
        x = np.arange(len(groups))
        fig, ax = plt.subplots(figsize=(10, 5), layout="constrained")
        width = .34
        for i, metric in enumerate(("donor_top_abs_change", "donor_random_abs_change")):
            values, errors = [], []
            for group in groups:
                row = donor_rows[(donor_rows.dataset == group[0]) & (donor_rows.method == group[1]) &
                                 (donor_rows.metric == metric)].iloc[0]
                values.append(row.mean_across_model_seeds)
                errors.append(row.sample_sd_across_model_seeds)
            ax.bar(x + (i - .5) * width, values, width, yerr=errors, capsize=3,
                   label="LIME top features" if metric == "donor_top_abs_change" else "Random feature groups")
        ax.set_xticks(x, [f"{d}\n{m}" for d, m in groups])
        ax.set_ylabel("Mean absolute target probability change")
        ax.set_ylim(bottom=0)
        ax.legend()
        ax.grid(axis="y", alpha=.25)
        ax.set_title("E6 · donor-substitution stress test · mean ± SD across model seeds")
        fig.savefig(out / "e6-real-neighbor-donor-effect.png", dpi=170)
        plt.close(fig)


def ordered_dataset_method_pairs(frame):
    """Return plot groups in stable dataset/method order, independent of receipt row order."""
    return sorted(set(frame[["dataset", "method"]].itertuples(index=False, name=None)),
                  key=lambda pair: e6_dataset_method_key(*pair))


def e6_dataset_method_key(dataset, method):
    dataset_order = {"nsl-kdd": 0, "cicids-2017": 1, "simargl2021-public-LABEL": 2}
    method_order = {"grouped": 0, "standard": 1}
    return (dataset_order.get(dataset, len(dataset_order)), method_order.get(method, len(method_order)),
            dataset, method)


def draw_e6_stage1(overall, classes, out):
    plt, _ = plotting()
    rows = overall[overall.metric.isin(["mae", "constant_mae"])]
    groups = list(rows[["dataset", "method"]].drop_duplicates().itertuples(index=False, name=None))
    x = np.arange(len(groups))
    width = .34
    fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
    for i, metric in enumerate(("mae", "constant_mae")):
        selected = rows[rows.metric == metric].set_index(["dataset", "method"])
        values = [selected.loc[group, "mean_across_model_seeds"] for group in groups]
        errors = [selected.loc[group, "sample_sd_across_model_seeds"] for group in groups]
        ax.bar(x + (i - .5) * width, values, width, yerr=errors, capsize=3,
               label="LIME MAE on real neighbors" if metric == "mae" else "Constant-at-anchor baseline MAE")
    ax.set_xticks(x, [f"{d}\n{m}" for d, m in groups])
    ax.set_ylabel("Mean absolute P(Attack) error")
    ax.set_ylim(bottom=0)
    ax.legend()
    ax.grid(axis="y", alpha=.25)
    ax.set_title("E6 Stage 1 · fidelity on genuine validation neighbors · mean ± SD across model seeds")
    fig.savefig(out / "e6-stage1-real-neighbor-mae.png", dpi=170)
    plt.close(fig)

    fig, axes = plt.subplots(1, len(classes.dataset.unique()), figsize=(13, 5), layout="constrained")
    if len(classes.dataset.unique()) == 1:
        axes = [axes]
    for ax, (dataset, data) in zip(axes, classes.groupby("dataset", sort=True)):
        data = data[data.metric == "advantage"].drop_duplicates(["true_class", "seed"])
        summary = data.groupby("true_class", sort=False).mean(numeric_only=True)
        spread = data.groupby("true_class", sort=False).std(numeric_only=True)
        labels = summary.index.to_list()
        x = np.arange(len(labels))
        ax.bar(x, summary["mean"], yerr=spread["mean"], capsize=3)
        ax.axhline(0, color="black", linewidth=1)
        ax.set_xticks(x, labels, rotation=40, ha="right", fontsize=8)
        ax.set(title=dataset, ylabel="Constant MAE − LIME MAE")
        ax.grid(axis="y", alpha=.25)
    fig.suptitle("E6 Stage 1 · LIME advantage by true class · support shown in CSV")
    fig.savefig(out / "e6-stage1-real-neighbor-class-advantage.png", dpi=170)
    plt.close(fig)


def draw_confusions(confusion, out):
    plt, PercentFormatter = plotting()
    for dataset, data in confusion.groupby("dataset"):
        fig, axes = plt.subplots(2, 2, figsize=(11, 9), layout="constrained")
        labels = data["true"].drop_duplicates().to_list()
        for ax, (system, system_data) in zip(axes.flat, data.groupby("system")):
            support = system_data.groupby(["seed", "true"])["count"].transform("sum")
            matrix = (system_data.assign(rate=system_data["count"] / support)
                      .groupby(["true", "predicted"])["rate"].mean().unstack().reindex(index=labels, columns=labels))
            heatmap = ax.imshow(matrix, vmin=0, vmax=1, cmap="Blues")
            ax.set_xticks(range(len(labels)), labels, rotation=40, ha="right", fontsize=8)
            ax.set_yticks(range(len(labels)), labels, fontsize=8)
            ax.set(title=system, xlabel="Predicted class", ylabel="True class")
            for (i, j), value in np.ndenumerate(matrix.to_numpy()):
                ax.text(j, i, format(value, ".0%"), ha="center", va="center", fontsize=8,
                        color="white" if value > .55 else "black")
        fig.colorbar(heatmap, ax=axes, format=PercentFormatter(1), label="Share of true class")
        fig.suptitle(f"{dataset} · E3 test confusion by true class · mean of five seeds")
        fig.savefig(out / f"e3-confusion-{dataset}.png", dpi=170)
        plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, default=Path(__file__).resolve().parents[1] / "docs/results")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--e6-stage1-nsl", type=Path)
    p.add_argument("--e6-stage1-cicids", type=Path)
    p.add_argument("--e6-stage1-simargl", type=Path,
                   help="Optional E6 Stage 1 receipt for SIMARGL2021 public-LABEL E1 split")
    a = p.parse_args()
    if a.out.resolve().is_relative_to(a.archive.resolve()):
        p.error("Use a separate output directory for generated reports")
    a.out.mkdir(parents=True, exist_ok=False)
    confusion, e1 = benchmark_tables(a.archive, a.out)
    cicids_transfer = cicids_improved_transfer_tables(a.archive, a.out)
    e5_classes, e6_overall = xai_tables(a.archive, a.out)
    e5_lime_summary, e5_lime_seeds, _ = e5_stage1_lime_tables(a.archive, a.out)
    draw_confusions(confusion, a.out)
    draw_cicids_improved_transfer(cicids_transfer, a.out)
    draw_e4(a.archive, a.out)
    draw_e1(e1, a.out)
    draw_e5(e5_classes, a.out)
    draw_e5_stage1_lime(e5_lime_summary, e5_lime_seeds, a.out)
    draw_e6(e6_overall, a.out)
    supplied = (a.e6_stage1_nsl, a.e6_stage1_cicids)
    if any(supplied) and not all(supplied):
        p.error("Provide both --e6-stage1-nsl and --e6-stage1-cicids")
    stage1_paths = {}
    if all(supplied):
        stage1_paths.update({"nsl-kdd": a.e6_stage1_nsl, "cicids-2017": a.e6_stage1_cicids})
    if a.e6_stage1_simargl:
        stage1_paths[E6_STAGE1_SIMARGL] = a.e6_stage1_simargl
    if stage1_paths:
        e6_stage1_overall, e6_stage1_classes = e6_stage1_tables(a.archive, stage1_paths, a.out)
        draw_e6_stage1(e6_stage1_overall, e6_stage1_classes, a.out)


if __name__ == "__main__":
    main()
