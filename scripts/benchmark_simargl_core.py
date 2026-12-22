"""Measure SIMARGL Core transform, score, TreeSHAP, and full CSV report costs."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter
from importlib.metadata import version

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))
sys.path.insert(0, str(ROOT / "RoEduNet-SIMARGL2021"))

from e5_explain_alerts import shap_margin_parts  # noqa: E402
from public_archive_audit import NUMERIC  # noqa: E402
from public_forward_stage1 import PROTO, read_cache  # noqa: E402
from simargl_preprocessing import TOP_FEATURES  # noqa: E402
from simargl_core import _load_bundle, _sha256  # noqa: E402


def percentile_summary(seconds, rows):
    values = np.asarray(seconds, dtype=np.float64)
    if values.ndim != 1 or not len(values) or not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError("Benchmark durations must be positive finite values")
    p50, p95 = (float(np.percentile(values, p)) for p in (50, 95))
    return {"runs": len(values), "p50_seconds": p50, "p95_seconds": p95,
            "rows_per_second_at_p50": float(rows / p50)}


def feature_frame(cache_dir, bundle_manifest):
    cache_dir = Path(cache_dir)
    dataset_manifest = json.loads((cache_dir / "manifest.json").read_text(encoding="utf-8"))
    receipts = json.loads((cache_dir / "cache-files.json").read_text(encoding="utf-8"))
    filename = "dataset-part4.csv.npz"
    path = cache_dir / filename
    expected = receipts.get("member_sha256", {}).get("dataset-part4.csv")
    if (dataset_manifest.get("archive_sha256") != bundle_manifest.get("archive_sha256")
            or dataset_manifest.get("source_schema") != "public-LABEL"
            or _sha256(path) != expected):
        raise ValueError("Benchmark cache does not match the bundle archive or cache receipt")
    source = read_cache(path)
    x = source[TOP_FEATURES].copy()
    if list(x.columns) != TOP_FEATURES or not len(x):
        raise ValueError("Expected nonempty part4 public feature rows")
    # Labels and source multiplicities are deliberately excluded from all timed operations.
    return x, int(len(source))


def score_rows(x, scaler, encoder, model, feature_names):
    transformed = pd.DataFrame(
        np.column_stack((scaler.transform(x[NUMERIC]), encoder.transform(x[[PROTO]]))),
        columns=feature_names,
    )
    if not np.isfinite(transformed.to_numpy()).all():
        raise ValueError("Benchmark transform returned non-finite values")
    scores = np.asarray(model.predict_proba(transformed)[:, 1], dtype=np.float64)
    if scores.shape != (len(x),) or not np.isfinite(scores).all():
        raise ValueError("Benchmark model returned invalid scores")
    return transformed, scores


def run(args):
    bundle = Path(args.bundle).resolve()
    out = Path(args.out).resolve()
    if out.exists():
        raise FileExistsError(f"Refusing to overwrite benchmark report: {out}")
    if args.runs < 5 or args.max_explained <= 0:
        raise ValueError("Use at least five score repetitions and explain at least one alert")
    manifest, model, scaler, encoder, feature_names = _load_bundle(bundle)
    x, rows = feature_frame(args.cache_dir, manifest)

    score_times = []
    transformed = scores = None
    for _ in range(args.runs):
        start = perf_counter()
        transformed, scores = score_rows(x, scaler, encoder, model, feature_names)
        score_times.append(perf_counter() - start)
    threshold = float(manifest["threshold"]["threshold"])
    routed = np.flatnonzero(scores >= threshold)
    selected = routed[:args.max_explained]
    if not len(selected):
        raise ValueError("No alert routed on the performance input; cannot measure TreeSHAP")

    import shap
    shap_times, max_additivity_error = [], 0.0
    for _ in range(args.runs):
        start = perf_counter()
        explainer = shap.TreeExplainer(model.booster_, model_output="raw",
                                       feature_perturbation="tree_path_dependent")
        sample = transformed.iloc[selected]
        values = explainer.shap_values(sample)
        margins = model.booster_.predict(sample, raw_score=True)
        _, _, _, errors = shap_margin_parts(values, explainer.expected_value, margins, len(feature_names))
        shap_times.append(perf_counter() - start)
        max_additivity_error = max(max_additivity_error, float(errors.max()))

    args.work_dir.mkdir(parents=True, exist_ok=True)
    input_csv = args.work_dir / "part4-features-only.csv"
    out_json = args.work_dir / "part4-detect.json"
    out_html = args.work_dir / "part4-detect.html"
    if any(path.exists() for path in (input_csv, out_json, out_html)):
        raise FileExistsError("Benchmark work directory contains an existing input or report")
    x.to_csv(input_csv, index=False)
    command = [
        sys.executable, str(ROOT / "Framework/simargl_core.py"), "detect-and-explain",
        "--bundle", str(bundle), "--input-csv", str(input_csv),
        "--out-json", str(out_json), "--out-html", str(out_html),
        "--max-explained", str(args.max_explained), "--no-stage1-lime",  # keeps timings comparable: TreeSHAP only
    ]
    start = perf_counter()
    completed = subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)
    cli_wall_seconds = perf_counter() - start
    cli_summary = json.loads(completed.stdout.strip().splitlines()[-1])
    output = json.loads(out_json.read_text(encoding="utf-8"))
    if output["input_rows"] != rows or output["explained_alerts"] != min(args.max_explained, output["alerts"]):
        raise ValueError("Full CLI report does not reconcile with source row count or explanation cap")

    report = {
        "scope": "SIMARGL2021 public-LABEL part4 distinct feature/label representatives; performance only",
        "labels_used": False,
        "rows": rows,
        "source_archive_sha256": manifest["archive_sha256"],
        "cache_member_sha256": json.loads((args.cache_dir / "cache-files.json").read_text())[
            "member_sha256"]["dataset-part4.csv"],
        "bundle_model_sha256": manifest["model_sha256"],
        "benchmark_script_sha256": _sha256(Path(__file__)),
        "core_code_sha256": _sha256(ROOT / "Framework/simargl_core.py"),
        "runtime": {"python": platform.python_version(), "machine": platform.machine(),
                    "thread_limit_env": {name: __import__("os").environ.get(name) for name in
                                         ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
                    "packages": {name: version(name) for name in
                                 ("numpy", "pandas", "scikit-learn", "lightgbm", "joblib", "shap")}},
        "threshold_fixed_from_validation": threshold,
        "routed_alerts_from_performance_input": int(len(routed)),
        "score_including_transform": percentile_summary(score_times, rows),
        "tree_shap_explained_alerts_per_call": int(len(selected)),
        "tree_shap_with_explainer_construction": percentile_summary(shap_times, len(selected)),
        "max_tree_shap_additivity_error": max_additivity_error,
        "full_cli": {"max_explained": args.max_explained, "wall_seconds": cli_wall_seconds,
                     "score_call_ms": float(cli_summary["inference_ms"]),
                     "rows_per_second_end_to_end": float(rows / cli_wall_seconds),
                     "alerts": int(cli_summary["alerts"]),
                     "explained": int(cli_summary["explained"]),
                     "json_bytes": out_json.stat().st_size, "html_bytes": out_html.stat().st_size},
        "limitations": [
            "The benchmark input consists of distinct vector/label representatives, not row-frequency-weighted traffic.",
            "Part4 is an already-used research split; this is not a fresh quality evaluation.",
            "The timed CSV is a public benchmark feature table, not live packet capture or a declared SOC workload.",
            "Results are descriptive CPU runtime measurements, not a production SLA or capacity guarantee.",
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"rows": rows, "score_p50_s": report["score_including_transform"]["p50_seconds"],
                      "score_p95_s": report["score_including_transform"]["p95_seconds"],
                      "tree_shap_p50_s": report["tree_shap_with_explainer_construction"]["p50_seconds"],
                      "cli_wall_seconds": cli_wall_seconds, "alerts": cli_summary["alerts"],
                      "explained": cli_summary["explained"], "out": str(out)}, allow_nan=False))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--cache-dir", type=Path, required=True)
    p.add_argument("--work-dir", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--runs", type=int, default=5)
    p.add_argument("--max-explained", type=int, default=2)
    args = p.parse_args()
    run(args)


if __name__ == "__main__":
    main()
