"""Compare alert availability and completion time on the same trusted flow CSV."""
import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter, sleep

from e5_explain_alerts import write_json
from threshold_audit import file_sha256


def decisions(report):
    return (
        report["input_sha256"], report["model_files"], report["stage1_threshold"], report["review_policy"],
        {key: value for key, value in report["counts"].items() if key != "explained"},
        [{key: value for key, value in alert.items() if key != "explanation"} for alert in report["alerts"]],
    )


def measure(entry, args, limit, folder):
    alerts = folder / "detections.json"
    final = folder / "report.json"
    cmd = [
        sys.executable, str(entry), "detect-and-explain",
        "--bundle", str(args.bundle), "--input-csv", str(args.input_csv),
        "--out-json", str(final), "--out-html", str(folder / "report.html"),
        "--detections-json", str(alerts), "--threads", str(args.threads), "--max-explained", str(limit),
    ]
    if args.use_alert_id:
        cmd.append("--use-alert-id")
    with (folder / "execution.log").open("w+") as log:
        started = perf_counter()
        with subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT) as child:
            while not alerts.exists() and child.poll() is None:
                sleep(0.01)
            published = perf_counter()
            if child.wait() != 0:
                log.seek(0)
                raise RuntimeError(f"Detection command failed:\n{log.read()[-4000:]}")
            completed = perf_counter()
    initial = json.loads(alerts.read_text())
    report = json.loads(final.read_text())
    if initial["report_phase"] != "detections" or initial["counts"]["explained"] != 0:
        raise ValueError("Invalid initial detection report")
    if decisions(initial) != decisions(report):
        raise ValueError("Decisions differ between detection and explanation reports")
    pending = sum(alert["explanation"]["status"] == "pending" for alert in initial["alerts"])
    expected = min(limit, initial["counts"]["alerts"])
    if pending != expected or report["counts"]["explained"] != expected:
        raise ValueError("Published and completed explanation counts do not match")
    return {
        "launch_to_detections_ms": (published - started) * 1000,
        "launch_to_complete_ms": (completed - started) * 1000,
        "post_publication_ms": (completed - published) * 1000,
        "stage_timings_ms": report["timings_ms"],
        "explained": expected,
    }, initial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("nsl-kdd", "cicids-2017"), required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--input-csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--max-explained", type=int, default=20)
    parser.add_argument("--use-alert-id", action="store_true")
    args = parser.parse_args()
    if min(args.threads, args.repeats, args.max_explained) < 1:
        parser.error("Threads, repeats and explanation limit must be positive")
    if args.out.resolve().is_relative_to(args.bundle.resolve()) or args.out.resolve() == args.input_csv.resolve():
        parser.error("Output must be separate from the bundle and input CSV")
    entry = Path(__file__).with_name("nsl_core.py" if args.dataset == "nsl-kdd" else "cic_core.py")
    cases = {"detect_only": [], "publish_then_explain": []}
    limits = {"detect_only": 0, "publish_then_explain": args.max_explained}
    reference = None
    for i in range(args.repeats):
        order = list(cases)
        if i % 2:
            order.reverse()
        for name in order:
            with TemporaryDirectory(prefix="xai-timing-") as folder:
                result, report = measure(entry, args, limits[name], Path(folder))
            if reference is None:
                reference = report
                if reference["counts"]["alerts"] == 0:
                    raise ValueError("Use a real CSV with at least one routed alert to benchmark explanations")
            elif decisions(report) != decisions(reference):
                raise ValueError("Decisions changed across repetitions or conditions")
            cases[name].append(result)
    rows = reference["counts"]["rows"]
    for results in cases.values():
        for result in results:
            result["rows_per_second_to_publication"] = rows * 1000 / result["launch_to_detections_ms"]
    write_json(args.out, {
        "dataset": args.dataset, "bundle_sha256": file_sha256(args.bundle / "bundle.json"),
        "input_sha256": reference["input_sha256"], "seed": reference["seed"],
        "rows": rows, "alerts": reference["counts"]["alerts"],
        "repeats": args.repeats, "threads": args.threads, "platform": platform.platform(),
        "python": platform.python_version(), "publication_poll_ms": 10,
        "runs": cases,
        "scope": "New local process per batch, including verification, loading and report I/O; sequential requests.",
    })


if __name__ == "__main__":
    main()
