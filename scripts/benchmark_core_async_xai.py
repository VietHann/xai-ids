#!/usr/bin/env python3
"""Measure Core detection-only latency with and without an active XAI worker.

This is an operational benchmark, not a model-quality experiment. Repeating a
small CSV makes a controllable workload but does not create independent data.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time


REPO = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("XAI_WORK_DIR", REPO / ".local/runs")).resolve()
DECISION_FIELDS = ("alert_id", "input_row_index", "stage1_attack_score", "stage1_threshold",
                   "predicted_attack_class", "stage2_class_index", "stage2_top_score",
                   "low_stage2_confidence")


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def container_path(path):
    path = Path(path).resolve()
    try:
        relative = path.relative_to(WORK)
    except ValueError as exc:
        raise ValueError(f"Path must be under XAI_WORK_DIR ({WORK}): {path}") from exc
    return f"/work/{relative.as_posix()}"


def repeat_csv(source, target, multiplier):
    with Path(source).open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream, strict=True))
    if not rows or not rows[0] or len(rows[0]) != len(set(rows[0])):
        raise ValueError("Input needs a CSV header with unique columns")
    if any(len(row) != len(rows[0]) for row in rows[1:]):
        raise ValueError("Input contains a row with the wrong number of columns")
    if len(rows) < 2 or multiplier < 1:
        raise ValueError("Input needs at least one data row and multiplier >= 1")
    with Path(target).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(rows[0])
        for _ in range(multiplier):
            writer.writerows(rows[1:])
    return {"columns": len(rows[0]), "source_rows": len(rows) - 1,
            "multiplier": multiplier, "rows": (len(rows) - 1) * multiplier}


def run_case(label, bundle, input_csv, output_dir, max_explained, async_xai=False):
    tag = f"{label}"
    out_json = output_dir / f"{tag}-report.json"
    out_html = output_dir / f"{tag}-report.html"
    decisions = output_dir / f"{tag}-decisions.json"
    status = output_dir / f"{tag}-job.json"
    command = ["scripts/local.sh", "run", "python", "Framework/nsl_core.py", "detect-and-explain",
               "--bundle", container_path(bundle), "--input-csv", container_path(input_csv),
               "--out-json", container_path(out_json), "--out-html", container_path(out_html),
               "--detections-json", container_path(decisions), "--max-explained", str(max_explained)]
    if async_xai:
        command.extend(["--async-xai", "--job-status-json", container_path(status)])
    log = output_dir / f"{tag}.log"
    started = time.perf_counter()
    with log.open("w", encoding="utf-8") as stream:
        result = subprocess.run(command, cwd=REPO, stdout=stream, stderr=subprocess.STDOUT,
                                text=True, check=False)
    elapsed = time.perf_counter() - started
    if result.returncode:
        raise RuntimeError(f"{tag} exited {result.returncode}; see {log}")
    return {"label": label, "elapsed_seconds": elapsed, "command": command,
            "log": str(log), "detections_json": str(decisions), "report_json": str(out_json),
            "report_html": str(out_html), "status_json": str(status) if async_xai else None}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def wait_completed(path, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        receipt = read_json(path)
        if receipt.get("state") != "running":
            return receipt
        time.sleep(0.2)
    raise TimeoutError(f"Async XAI did not finish in {timeout}s: {path}")


def decision_rows(path):
    report = read_json(path)
    return [{field: alert.get(field) for field in DECISION_FIELDS} for alert in report["alerts"]]


def percentile(values, pct):
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def summarize(values):
    return {"n": len(values), "median_seconds": statistics.median(values),
            "p95_seconds": percentile(values, 0.95), "min_seconds": min(values),
            "max_seconds": max(values)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--input-csv", required=True, type=Path,
                        help="Small valid unlabeled Core CSV; must be under XAI_WORK_DIR")
    parser.add_argument("--output-dir", required=True, type=Path,
                        help="New directory under XAI_WORK_DIR")
    parser.add_argument("--repeat", type=int, default=100,
                        help="Repeat the source's data rows to create a fixed systems workload")
    parser.add_argument("--repetitions", type=int, default=3,
                        help="Idle and concurrent detection-only runs")
    parser.add_argument("--explain-limit", type=int, default=100,
                        help="Number of alerts to explain in async and synchronous runs")
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()
    if args.repetitions < 1 or args.explain_limit < 1 or args.repeat < 1:
        parser.error("repeat, repetitions and explain-limit must be positive")
    bundle, source = args.bundle.resolve(), args.input_csv.resolve()
    container_path(bundle)
    container_path(source)
    output_dir = args.output_dir.resolve()
    container_path(output_dir.parent)
    if output_dir.exists():
        parser.error(f"Output directory already exists: {output_dir}")
    output_dir.mkdir(parents=True)
    workload = output_dir / "workload.csv"
    workload_meta = repeat_csv(source, workload, args.repeat)

    idle = []
    for index in range(args.repetitions):
        idle.append(run_case(f"idle-{index+1}", bundle, workload, output_dir, 0))

    async_case = run_case("async", bundle, workload, output_dir, args.explain_limit, async_xai=True)
    receipt_path = Path(async_case["status_json"])
    async_receipt = read_json(receipt_path)
    if async_receipt.get("phase") != "explanations" or async_receipt.get("state") != "running":
        raise RuntimeError("Async wrapper returned without leaving an active explanations phase")

    concurrent = []
    for index in range(args.repetitions):
        observed_before = read_json(receipt_path)
        if observed_before.get("state") != "running" or observed_before.get("phase") != "explanations":
            raise RuntimeError("XAI worker completed before all concurrent detection runs started")
        row = run_case(f"concurrent-{index+1}", bundle, workload, output_dir, 0)
        observed_after = read_json(receipt_path)
        row["xai_state_at_start"] = observed_before["state"]
        row["xai_state_at_end"] = observed_after["state"]
        concurrent.append(row)
    final_receipt = wait_completed(receipt_path, args.timeout)
    if final_receipt.get("state") != "completed":
        raise RuntimeError(f"Async worker ended as {final_receipt.get('state')}: {final_receipt.get('error')}")

    synchronous = run_case("synchronous", bundle, workload, output_dir, args.explain_limit)
    expected_rows = decision_rows(idle[0]["detections_json"])
    parity = {"idle": all(decision_rows(row["detections_json"]) == expected_rows for row in idle),
              "concurrent": all(decision_rows(row["detections_json"]) == expected_rows for row in concurrent),
              "async": decision_rows(async_case["detections_json"]) == expected_rows,
              "synchronous": decision_rows(synchronous["detections_json"]) == expected_rows}
    if not all(parity.values()):
        raise RuntimeError(f"Detection decisions changed between benchmark modes: {parity}")

    idle_times = [row["elapsed_seconds"] for row in idle]
    concurrent_times = [row["elapsed_seconds"] for row in concurrent]
    result = {
        "schema_version": 1, "created_at": utc_now(), "dataset": "nsl-kdd", "seed": 42,
        "bundle_sha256": sha256(bundle / "bundle.json"), "source_csv_sha256": sha256(source),
        "workload_csv_sha256": sha256(workload), "workload": workload_meta,
        "input_is_repeated_demo_data": True,
        "environment": {"threads": os.environ.get("XAI_THREADS", "2"),
                        "memory": os.environ.get("XAI_MEMORY", "7g"),
                        "image": os.environ.get("XAI_IMAGE", "xai-ids:core")},
        "parity": parity,
        "idle_detection_only": {"runs": idle, "summary": summarize(idle_times)},
        "async_detection_ready": async_case,
        "active_xai_receipt": final_receipt,
        "concurrent_detection_only": {"runs": concurrent, "summary": summarize(concurrent_times)},
        "synchronous_detect_and_xai": synchronous,
        "concurrent_vs_idle_median_ratio": statistics.median(concurrent_times) / statistics.median(idle_times),
        "interpretation": "Repeated demo rows are a controlled systems load only; these timings do not estimate IDS accuracy or independent-data throughput.",
    }
    result_path = output_dir / "benchmark.json"
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                           encoding="utf-8")
    print(json.dumps({"result": str(result_path), "idle": result["idle_detection_only"]["summary"],
                      "concurrent": result["concurrent_detection_only"]["summary"],
                      "async_detection_ready_seconds": async_case["elapsed_seconds"],
                      "synchronous_full_seconds": synchronous["elapsed_seconds"],
                      "concurrent_vs_idle_median_ratio": result["concurrent_vs_idle_median_ratio"],
                      "parity": parity}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
