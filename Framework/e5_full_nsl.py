"""Census all routed alerts of the verified offline benchmark test split."""
import argparse
from collections import Counter
import gzip
from importlib.metadata import version
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from All_models import load_artifacts, load_dataset_meta
from e3_matched_fpr import load_second, validated_probs
from e5_explain_alerts import atomic_write, detect_rows, explain_rows, validate_stage1_schema
from e6_explanation_audit import stats
from nsl_core import CIC_DATASET, DATASET, cic_sources, paths, verify_bundle
from threshold_audit import file_sha256, verify_score_manifest

N_ROWS = {DATASET: 22544, CIC_DATASET: 277776}
DISPLAY = {DATASET: "NSL-KDD", CIC_DATASET: "CICIDS-2017"}
SCOPES = {DATASET: "all routed alerts from official KDDTest+ at one model seed",
          CIC_DATASET: "all routed alerts from the full prepared CICIDS-2017 row split at one model seed"}
BACKGROUND = 512
TOP_K = 8
LIME_SAMPLES = 500


def write(path, data):
    atomic_write(path, json.dumps(data, indent=2, allow_nan=False) + "\n")


def shard_ranges(n, size):
    if n < 1 or size < 1:
        raise ValueError("Positive row and shard lengths are required")
    return [(i, min(i + size, n)) for i in range(0, n, size)]


def write_alerts(path, alerts, start, prefix):
    """Write one JSON line per alert with test-split row numbers; return the fields that bind the file."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as stream:
        for alert in alerts:
            row = start + alert["input_row_index"]
            record = {**alert, "alert_id": f"{prefix}-row{row}", "input_row_index": row}
            stream.write((json.dumps(record, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8"))
    tmp.replace(path)
    return {"file": path.name, "sha256": file_sha256(path), "alerts": len(alerts)}


def verify_alerts(work, result):
    saved = result.get("alerts_file")
    if (not saved or saved["alerts"] != result["routed"] or not (work / saved["file"]).is_file()
            or file_sha256(work / saved["file"]) != saved["sha256"]):
        raise ValueError(f"Saved alert explanations are missing or changed for shard {result['start']}")


def validate_shard(report, start, stop, expected):
    invalid = report["lime_r2_na"]
    if (report["start"] != start or report["stop"] != stop or report["routed"] != expected
        or report["explained"] != expected or len(report["lime_ms_sorted"]) != expected
        or invalid < 0 or len(report["lime_r2_sorted"]) + invalid != expected
        or sum(report["predicted_class_counts"].values()) != expected
        or not np.isfinite(report["lime_r2_sorted"]).all() or not np.isfinite(report["lime_ms_sorted"]).all()
        or any(v < 0 for v in report["lime_ms_sorted"])):
        raise ValueError("Shard coverage or measurements do not reconcile")


def collect_summary(reports, manifest):
    counts = Counter()
    times, r2, n_alerts, n_rows, n_na = [], [], 0, 0, 0
    worst = 0.
    elapsed = 0.
    for row in reports:
        if row["start"] != n_rows:
            raise ValueError("Shard ranges are not contiguous")
        validate_shard(row, n_rows, row["stop"], row["routed"])
        n_rows = row["stop"]
        n_alerts += row["routed"]
        n_na += row["lime_r2_na"]
        worst = max(worst, row["max_shap_error"])
        times.extend(row["lime_ms_sorted"])
        r2.extend(row["lime_r2_sorted"])
        counts.update(row["predicted_class_counts"])
        elapsed += row["measured_seconds"]
    if n_rows != manifest["rows"] or n_alerts != manifest["routed"]:
        raise ValueError("Incomplete coverage; no full-run report will be created")
    dataset = manifest.get("dataset", DATASET)
    return {"dataset":DISPLAY[dataset], "scope":SCOPES[dataset],
            "model_seed":manifest["seed"], "threshold":manifest["threshold"],
            "input_rows":n_rows, "not_alerted":n_rows - n_alerts, "routed":n_alerts, "explained":n_alerts,
            "predicted_attack_class_counts": dict(counts), "shards":len(reports), "shard_rows":manifest["shard_rows"],
            "background_rows":BACKGROUND,"top_k":TOP_K,"lime_samples_per_alert":LIME_SAMPLES,
            "lime_r2":stats(r2), "lime_r2_na":n_na, "lime_per_alert_ms":stats(times),
            "measured_shard_seconds":elapsed,"max_treeshap_additivity_error":worst,
            "threads":manifest["threads"],"versions":manifest["versions"],
            **({"per_alert_explanations": [row["alerts_file"] for row in reports]} if manifest.get("save_alerts") else {})}


def validate_sources(args, dataset, expected):
    if dataset == DATASET:
        if file_sha256(args.official_test) != expected["test"]:
            raise ValueError("Official test source does not match the NSL bundle")
    elif cic_sources(args.raw_dir) != expected:
        raise ValueError("Eight CICIDS source CSVs do not match the bundle")


def run(args, dataset=DATASET):
    import joblib

    bundle = args.bundle.resolve()
    seed = verify_bundle(bundle, dataset)
    source = json.loads((bundle / "bundle.json").read_text())
    validate_sources(args, dataset, source["source_sha256"])
    b = paths(bundle, seed, dataset)
    verify_score_manifest(b["prepared"], b["stage1"])
    names, normal = load_dataset_meta(b["prepared"])
    train, _, test, _, _, _ = load_artifacts(b["prepared"])
    if len(test) != N_ROWS[dataset] or len(train) < BACKGROUND or list(train) != list(test):
        raise ValueError("Expected full benchmark test split and genuine training background")
    meta = json.loads((b["prepared"] / "meta.json").read_text())
    if meta.get("dataset") != DISPLAY[dataset] or meta.get("oversample") != "none":
        raise ValueError("Expected genuine benchmark train data")
    threshold = float(json.loads((b["stage1"] / "threshold.json").read_text())["threshold"])
    scores = np.load(b["stage1"] / "p_attack_test.npy", allow_pickle=False)
    gate = joblib.load(b["stage1"] / "model.joblib")  # verified local model only
    validate_stage1_schema(gate, list(test))
    actual = validated_probs(gate.predict_proba(test), len(test), 2)[:, 1]
    expected_routing = scores >= threshold
    if not np.allclose(scores, actual, atol=1e-10, rtol=1e-7) or not np.array_equal(expected_routing, actual >= threshold):
        raise ValueError("Bundle scores or gate decisions do not match the verified test split")
    attacks_ids = [i for i in range(len(names)) if i != normal]
    attacks = [names[i] for i in attacks_ids]
    manifest = {
        "dataset":dataset,"bundle_sha256":file_sha256(bundle/"bundle.json"), "seed":seed, "threshold":threshold,
        "rows":len(test),"routed":int(expected_routing.sum()),"source_sha256":source["source_sha256"],
        "shard_rows":args.shard_rows,"threads":args.threads,"background":BACKGROUND,
        "top_k":TOP_K,"lime_samples":LIME_SAMPLES,
        "versions":{k:version(k) for k in ("lightgbm","numpy","pandas","torch","shap","lime","pytorch-tabnet","scikit-learn")},
        "code_sha256":{n:file_sha256(Path(__file__).with_name(n)) for n in
                       ("e5_full_nsl.py","e5_explain_alerts.py","e3_matched_fpr.py","tabnet_model.py")},
    }
    if args.save_alerts:
        manifest["save_alerts"] = True
        manifest["code_sha256"].update({n: file_sha256(Path(__file__).with_name(n))
                                        for n in ("stage1_lime.py", "alert_narrative.py", "e6_explanation_audit.py")})
    meta_path = args.work / "manifest.json"
    if meta_path.exists():
        if json.loads(meta_path.read_text()) != manifest:
            raise ValueError("Resume refused: bundle, settings or runtime changed")
    else:
        write(meta_path, manifest)
    stage2 = None

    def get_stage2():
        nonlocal stage2
        if stage2 is None:
            stage2, _ = load_second(b["experiment"]/dataset, seed, "tabnet", "kmeans_smote",
                                    names, attacks_ids, legacy_bundle=bundle)
        return stage2

    start_clock = perf_counter()
    background = train.sample(n=BACKGROUND, random_state=seed)
    reports = []
    for start, stop in shard_ranges(len(test), args.shard_rows):
        checkpoint = args.work / f"shard-{start:05d}.json"
        expected = expected_routing[start:stop]
        if checkpoint.exists():
            result = json.loads(checkpoint.read_text())
        else:
            if args.max_seconds and perf_counter() - start_clock >= args.max_seconds:
                print(f"Paused at {start}/{len(test)} rows; rerun the same command to resume", flush=True)
                return
            begin = perf_counter()
            block = test.iloc[start:stop]
            alerts, flagged, model, _ = detect_rows(block, [str(i) for i in range(len(block))],
                                                    gate, get_stage2, attacks, threshold)
            if [r["input_row_index"] for r in alerts] != np.flatnonzero(expected).tolist():
                raise ValueError("Shard routing diverged from frozen decisions")
            ms = []
            if alerts:
                explain_rows(alerts, flagged, gate, model, attacks, background, len(alerts),
                             TOP_K, LIME_SAMPLES, seed + start, lime_elapsed_ms=ms)
            scores_r2, shap_errors = [], []
            na = 0
            for alert in alerts:
                exp = alert["explanation"]
                if exp["status"] != "explained" or exp["stage2_lime"]["target_class"] != alert["predicted_attack_class"]:
                    raise ValueError("Missing explanation or wrong target")
                err = exp["stage1_tree_shap"]["additivity_error"]
                shap_errors.append(err)
                r2 = exp["stage2_lime"]["surrogate_r2"]
                if r2 is None:
                    na += 1
                else:
                    scores_r2.append(r2)
            saved = {}
            if args.save_alerts:
                from alert_narrative import add_analyst_notes
                from e6_explanation_audit import dataset_groups
                from stage1_lime import add_stage1_lime
                add_stage1_lime(alerts, flagged, gate, background, len(alerts), TOP_K, LIME_SAMPLES, seed + start,
                                groups=dataset_groups(dataset, meta, train))
                add_analyst_notes(alerts, dataset, len(alerts))
                saved["alerts_file"] = write_alerts(args.work / f"alerts-{start:06d}.jsonl.gz", alerts, start,
                                                    f"{dataset}-test-seed{seed}")
            # Alert payloads leave this process only through --save-alerts. Independent sorted metric values keep percentiles exact
            # without retaining row IDs, row order, top features, or paired per-alert metrics.
            result = {"start":start,"stop":stop,"routed":len(alerts),"explained":len(shap_errors),
                      "predicted_class_counts":dict(Counter(a["predicted_attack_class"] for a in alerts)),
                      "lime_r2_na":na,"lime_r2_sorted":sorted(scores_r2),"lime_ms_sorted":sorted(ms),
                      "max_shap_error":max(shap_errors, default=0.),"measured_seconds":perf_counter()-begin, **saved}
            validate_shard(result, start, stop, int(expected.sum()))
            write(checkpoint, result)
            print(f"Rows {stop}/{len(test)}; last shard {len(alerts)} alerts", flush=True)
        validate_shard(result, start, stop, int(expected.sum()))
        if args.save_alerts:
            verify_alerts(args.work, result)
        reports.append(result)
    write(args.work / "full-summary.json", collect_summary(reports, manifest))


def main(dataset=DATASET):
    import fcntl
    import os
    from threadpoolctl import threadpool_limits

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True)
    if dataset == DATASET:
        p.add_argument("--official-test", type=Path, required=True)
    else:
        p.add_argument("--raw-dir", type=Path, required=True, help="Original eight CICIDS-2017 source CSVs")
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--shard-rows", type=int, default=256 if dataset == DATASET else 2048)
    p.add_argument("--threads", type=int, default=2)
    p.add_argument("--max-seconds", type=int, default=0, help="Pause between shards; 0 is unlimited")
    p.add_argument("--save-alerts", action="store_true",
                   help="Keep the full explanation of every alert, with Stage 1 LIME and the analyst note")
    a = p.parse_args()
    if min(a.shard_rows, a.threads) < 1 or a.max_seconds < 0 or a.work.resolve().is_relative_to(a.bundle.resolve()):
        p.error("Invalid limits or work directory inside model bundle")
    for var in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","LOKY_MAX_CPU_COUNT"):
        os.environ[var] = str(a.threads)
    a.work.mkdir(parents=True,exist_ok=True)
    with (a.work/"run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            p.error("Another census owns this work directory")
        with threadpool_limits(limits=a.threads):
            run(a, dataset)


if __name__ == "__main__":
    main()
