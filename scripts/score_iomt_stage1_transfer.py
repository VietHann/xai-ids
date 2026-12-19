#!/usr/bin/env python3
"""Score frozen CICIDS Stage 1 models on all predeclared IoMT PCAP captures.

No flow-level labels are inferred from capture names. The output reports only
capture-level alert fractions and score distributions, as required by the
frozen IoMT transfer protocol when a unique row-level label join is absent.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import statistics
import sys
import time

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Framework"))
sys.path.insert(1, str(REPO_ROOT / "scripts"))

from genis_cfm_join import E1_15_CFM_COLUMNS, E1_15_TARGET_FEATURES, sha256
from audit_iomt_cfm_output import pcap_linktypes
from score_genis_e1_15_transfer import load_source_models


PROTOCOL_PATH = Path("docs/iomt-trafficdata-transfer-protocol-v3.md")
DEFAULT_SOURCE_MANIFEST = Path("docs/results/iomt-trafficdata-source-manifest.json")
DEFAULT_INPUT_DIR = Path(".local/data/iomt-trafficdata-v1/captures")
DEFAULT_PREPARED_INPUT_DIR = Path(".local/data/iomt-trafficdata-v3/raw-ip-captures")
DEFAULT_OUTPUT_DIR = Path(".local/data/iomt-trafficdata-v3/colab-results/out-v3")
DEFAULT_LOG = Path(
    ".local/data/iomt-trafficdata-v3/colab-results/cfm-extraction-v3.log"
)
DEFAULT_TRANSFORM = Path(".local/runs/cic-seed42/cic-transform.json")
DEFAULT_TRANSFORM_BUNDLE = Path(".local/runs/cic-seed42/bundle.json")
DEFAULT_CFM_DIR = Path(
    ".local/runs/iot23-v2-capture21-20261218/cfm/CICFlowMeter-4.0"
)
DEFAULT_EXTRACTION_AUDIT = Path(
    "docs/results/iomt-trafficdata-cfm-extraction-audit-v3-20261219.json"
)
DEFAULT_OUT = Path(".local/runs/iomt-trafficdata-v3-stage1-transfer-20261219.json")


def _finite_rows(path: Path, expected_columns: list[str]) -> tuple[np.ndarray, dict, list[str]]:
    """Read the frozen 15 features, rejecting malformed rows without labels."""
    values: list[list[float]] = []
    counts = {"rows": 0, "scored_rows": 0, "rejected_rows": 0,
              "rejected_non_numeric": 0, "rejected_nonfinite": 0,
              "rejected_missing": 0, "rejected_unsupported_protocol": 0}
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames
        if not header or len(header) != len(set(header)):
            raise ValueError(f"Missing or duplicate CSV columns: {path}")
        missing = sorted((set(expected_columns) | {"Protocol"}) - set(header))
        if missing:
            raise ValueError(f"CSV lacks required CICFlowMeter features {missing}: {path}")
        for row in reader:
            counts["rows"] += 1
            vector: list[float] = []
            try:
                protocol = int((row.get("Protocol") or "").strip())
            except ValueError:
                protocol = 0
            reason = ("rejected_unsupported_protocol"
                      if not 1 <= protocol <= 255 else None)
            for name in expected_columns:
                if reason:
                    break
                raw = row.get(name)
                if raw is None or not raw.strip():
                    reason = "rejected_missing"
                    break
                try:
                    value = float(raw)
                except (TypeError, ValueError):
                    reason = "rejected_non_numeric"
                    break
                if not math.isfinite(value):
                    reason = "rejected_nonfinite"
                    break
                vector.append(value)
            if reason:
                counts["rejected_rows"] += 1
                counts[reason] += 1
                continue
            values.append(vector)
            counts["scored_rows"] += 1
    if not values:
        raise ValueError(f"No finite rows with the frozen feature schema: {path}")
    return np.asarray(values, dtype=np.float32), counts, header


def _distribution(values: np.ndarray) -> dict:
    x = np.asarray(values, dtype=np.float64)
    if x.size == 0 or not np.isfinite(x).all():
        raise ValueError("Cannot summarize an empty or non-finite score array")
    return {
        "mean": float(np.mean(x)),
        "sd_population": float(np.std(x, ddof=0)),
        "minimum": float(np.min(x)),
        "p05": float(np.quantile(x, 0.05)),
        "median": float(np.quantile(x, 0.50)),
        "p95": float(np.quantile(x, 0.95)),
        "maximum": float(np.max(x)),
    }


def score_all(*, source_manifest_path: Path, input_dir: Path, output_dir: Path,
              extraction_log_path: Path, transform_path: Path,
              transform_bundle_path: Path, cfm_dir: Path,
              extraction_audit_path: Path,
              prepared_input_dir: Path | None = None,
              protocol_path: Path = PROTOCOL_PATH) -> dict:
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    protocol_digest = sha256(protocol_path)
    extraction_audit = json.loads(extraction_audit_path.read_text(encoding="utf-8"))
    if (extraction_audit.get("status") != "preflight_passed"
            or extraction_audit.get("scoring_permitted") is not True):
        raise ValueError("Score-blind CICFlowMeter extraction audit did not pass")
    if extraction_audit.get("protocol_sha256") != protocol_digest:
        raise ValueError("Extraction audit is not bound to the selected transfer protocol")
    if extraction_audit.get("source_manifest_sha256") != sha256(source_manifest_path):
        raise ValueError("Extraction audit is not bound to the selected source manifest")
    audit_schema_version = extraction_audit.get("schema_version")
    expected_linktype = {1: 1, 2: 101}.get(audit_schema_version)
    if expected_linktype is None:
        raise ValueError(f"Unsupported extraction-audit schema version: {audit_schema_version}")
    prepared_input_dir = prepared_input_dir or input_dir
    transform = json.loads(transform_path.read_text(encoding="utf-8"))
    bundle = json.loads(transform_bundle_path.read_text(encoding="utf-8"))
    if (bundle.get("files", {}).get("cic-transform.json") != sha256(transform_path)
            or transform.get("feature_names") != list(E1_15_TARGET_FEATURES)):
        raise ValueError("CICIDS train-only transform is not hash-bound or feature aligned")
    scales = np.asarray(transform.get("scale"), dtype=np.float32)
    if (scales.shape != (len(E1_15_TARGET_FEATURES),)
            or not np.isfinite(scales).all() or (scales <= 0).any()):
        raise ValueError("Invalid frozen CICIDS source max-absolute scales")

    expected_members = source_manifest.get("members", [])
    if len(expected_members) != 10:
        raise ValueError("IoMT source manifest must contain all ten declared IP captures")
    expected_by_name = {Path(m["name"]).name: m for m in expected_members}
    actual_pcaps = {p.name for p in input_dir.glob("*.pcap")}
    if actual_pcaps != set(expected_by_name):
        raise ValueError("Local IP PCAP inventory differs from the frozen source manifest")
    actual_prepared = {p.name for p in prepared_input_dir.glob("*.pcap")}
    if actual_prepared != set(expected_by_name):
        raise ValueError("Prepared PCAP inventory differs from the frozen source manifest")
    actual_csvs = {p.name for p in output_dir.glob("*_Flow.csv")}
    expected_csvs = {f"{name}_Flow.csv" for name in expected_by_name}
    if actual_csvs != expected_csvs:
        raise ValueError("CICFlowMeter output inventory is incomplete or contains extras")

    alias_columns = {name: E1_15_CFM_COLUMNS.get(name, name)
                     for name in E1_15_TARGET_FEATURES}
    # Complete every score-blind target preflight before loading a prediction
    # path: inventory, raw hashes, headers, semantics, all rows, and log markers.
    extraction_log = extraction_log_path.read_text(encoding="utf-8", errors="replace")
    if "Completed!" not in extraction_log or "OutOfMemoryError" in extraction_log:
        raise ValueError("CICFlowMeter completion log does not show a clean full run")
    preflight = []
    common_header = None
    audit_captures = {item.get("capture_id"): item
                      for item in extraction_audit.get("captures", [])}
    if set(audit_captures) != {name.removesuffix(".pcap") for name in expected_by_name}:
        raise ValueError("Extraction audit does not cover the exact ten target captures")
    for capture_name in sorted(expected_by_name):
        member = expected_by_name[capture_name]
        source_pcap = input_dir / capture_name
        pcap = prepared_input_dir / capture_name
        csv_path = output_dir / f"{capture_name}_Flow.csv"
        linktypes = pcap_linktypes(pcap)
        if not linktypes or any(linktype != expected_linktype for linktype in linktypes):
            raise ValueError(
                f"Unexpected prepared PCAP linktype for extraction audit v{audit_schema_version}: "
                f"{capture_name} {linktypes}"
            )
        if (source_pcap.stat().st_size != int(member["uncompressed_bytes"])
                or sha256(source_pcap) != member["sha256"]):
            raise ValueError(f"Original PCAP source size/hash mismatch: {capture_name}")
        audited = audit_captures[capture_name.removesuffix(".pcap")]
        prepared_hash_key = "prepared_pcap_sha256" if audit_schema_version == 2 else "pcap_sha256"
        output_hash_key = "csv_sha256" if audit_schema_version == 2 else "csv_sha256"
        if (audited.get(prepared_hash_key) != sha256(pcap)
                or audited.get(output_hash_key) != sha256(csv_path)):
            raise ValueError(f"Prepared PCAP or CFM output differs from score-blind audit: {capture_name}")
        raw, row_counts, header = _finite_rows(csv_path, list(alias_columns.values()))
        if common_header is None:
            common_header = header
        elif header != common_header:
            raise ValueError(f"CICFlowMeter output header/order changed: {capture_name}")
        log_marker = f"{capture_name} is done. total "
        log_line = next((line.strip() for line in extraction_log.replace("\r", "\n").splitlines()
                         if log_marker in line), None)
        if log_line is None:
            raise ValueError(f"Extraction log lacks completed capture marker: {capture_name}")
        preflight.append({
            "capture_name": capture_name,
            "member": member,
            "csv_path": csv_path,
            "raw": raw,
            "row_counts": row_counts,
            "log_line": log_line,
            "header": header,
        })

    # This validates all five model hashes, score arrays, E1 thresholds, feature
    # order, best iterations, and replayed source validation/test metrics.
    source_models = load_source_models()
    captures = []
    for target in preflight:
        capture_name = target["capture_name"]
        member = target["member"]
        csv_path = target["csv_path"]
        raw = target["raw"]
        row_counts = target["row_counts"]
        log_line = target["log_line"]
        started = time.perf_counter()
        per_seed = []
        for source in source_models:
            x = raw / scales
            if not np.isfinite(x).all():
                raise ValueError("Source-scaled IoMT target matrix is non-finite")
            predict_started = time.perf_counter()
            probabilities = np.asarray(
                source["model"].predict_proba(x)[:, 1], dtype=np.float64
            )
            inference_seconds = time.perf_counter() - predict_started
            if (probabilities.shape != (len(raw),)
                    or not np.isfinite(probabilities).all()):
                raise ValueError(f"Seed {source['seed']}: non-finite IoMT scores")
            alerts = probabilities >= float(source["threshold"])
            per_seed.append({
                "seed": int(source["seed"]),
                "threshold_frozen_from_source_validation": float(source["threshold"]),
                "model_sha256": source["model_sha256"],
                "source_e1_receipt_sha256": source["source_receipt_sha256"],
                "source_bundle_sha256": source["source_bundle_sha256"],
                "source_score_manifest_sha256": source["source_score_manifest_sha256"],
                "best_iteration": int(source["best_iteration"]),
                "alert_count": int(np.count_nonzero(alerts)),
                "alert_fraction": float(np.mean(alerts)),
                "score_distribution": _distribution(probabilities),
                "inference_seconds": inference_seconds,
            })
        fractions = [row["alert_fraction"] for row in per_seed]
        score_elapsed = time.perf_counter() - started
        captures.append({
            "capture_id": capture_name.removesuffix(".pcap"),
            "publisher_scenario": capture_name.removesuffix(".pcap"),
            "pcap_sha256": member["sha256"],
            "pcap_bytes": int(member["uncompressed_bytes"]),
            "prepared_pcap_sha256": sha256(pcap),
            "prepared_linktypes": linktypes,
            "pcap_crc32": member["verified_zip_crc32"],
            "cfm_csv_sha256": sha256(csv_path),
            "cfm_csv_bytes": csv_path.stat().st_size,
            "cfm_flow_count_log": log_line,
            "feature_order": list(E1_15_TARGET_FEATURES),
            "cfm_feature_columns": list(alias_columns.values()),
            "row_counts": row_counts,
            "per_seed": per_seed,
            "alert_fraction_across_model_seeds": {
                "mean": statistics.fmean(fractions),
                "sd_sample": statistics.stdev(fractions),
            },
            "scoring_seconds_all_five_models": score_elapsed,
        })

    return {
        "schema_version": audit_schema_version,
        "protocol_version": extraction_audit.get("protocol_version", "v1"),
        "status": "completed_exploratory_capture_level_external_transfer",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "primary_denominator_changed": False,
        "source_dataset": "CICIDS-2017",
        "target_dataset": source_manifest["dataset"],
        "target_version": "v1.0.0",
        "target_license": source_manifest["archive_license"],
        "scope": (
            "Supplementary, predeclared Stage 1 transfer on all ten IP captures. "
            "No row-level labels were inferred from capture names; the publisher "
            "IP-flow table has no unique timestamp/capture join. Only per-capture "
            "alert fractions and score distributions are reported."
        ),
        "protocol_sha256": protocol_digest,
        "extraction_audit_sha256": sha256(extraction_audit_path),
        "source_manifest_sha256": sha256(source_manifest_path),
        "source_archive": {
            "bytes": int(source_manifest["archive_bytes"]),
            "publisher_md5": source_manifest["archive_published_md5"],
            "retrieval": source_manifest["retrieval"],
            "archive_fully_downloaded_for_this_run": False,
        },
        "extractor": {
            "name": "CICFlowMeter 4.0",
            "jar_sha256": sha256(cfm_dir / "lib/CICFlowMeter-4.0.jar"),
            "native_library_sha256": sha256(cfm_dir / "lib/native/libjnetpcap.so"),
            "java_runtime": "Temurin OpenJDK 8u452",
            "flow_timeout_seconds": 120,
            "activity_timeout_seconds": 5,
            "ipv4": True,
            "ipv6": False,
            "remote_environment": "Google Colab CPU high-RAM (50 GiB), 36 GiB max Java heap",
            "log_sha256": sha256(extraction_log_path),
            "score_blind_extraction_audit_sha256": sha256(extraction_audit_path),
            "all_ten_capture_completion_markers_present": True,
            "prepared_pcap_linktype": expected_linktype,
            "conversion_receipt_sha256": extraction_audit.get("conversion_receipt_sha256"),
        },
        "source_models": [
            {key: source[key] for key in (
                "seed", "source_receipt_sha256", "source_bundle_sha256",
                "source_score_manifest_sha256", "model_sha256", "threshold",
                "best_iteration",
            )} for source in source_models
        ],
        "source_transform": {
            "sha256": sha256(transform_path),
            "bundle_sha256": sha256(transform_bundle_path),
            "fit_scope": "CICIDS-2017 training rows only",
            "scaler": "saved source-only max-absolute scales; unchanged",
        },
        "feature_order": list(E1_15_TARGET_FEATURES),
        "features_reordered_from_cfm_columns": alias_columns,
        "label_join": {
            "status": "not_performed_no_unique_publisher_flow_capture_timestamp_key",
            "per_flow_ground_truth_used": False,
            "classification_metrics_emitted": False,
        },
        "captures": captures,
        "limits": [
            "One publisher Normal capture limits false-alarm generalization.",
            "Attack capture names describe scenarios; individual flows may include background/benign activity.",
            "No row-level labels, FPR, FNR, recall, precision, AUC, or pooled flow-level classification metrics are valid here.",
            "Publisher ground truth is not independently human-adjudicated.",
            "CICFlowMeter 4.0 re-extraction differs from the CICIDS-2017 source feature extraction implementation.",
            "Captures are the independent target units; rows and model seeds are not target-population replicates.",
            "This supplemental transfer does not alter the SIMARGL2021 LABEL primary denominator or establish holdout, E6 structural faithfulness, SOC review, live IDS, or SLA acceptance.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path, default=DEFAULT_SOURCE_MANIFEST)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--prepared-input-dir", type=Path,
                        default=DEFAULT_PREPARED_INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--extraction-log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--transform", type=Path, default=DEFAULT_TRANSFORM)
    parser.add_argument("--transform-bundle", type=Path, default=DEFAULT_TRANSFORM_BUNDLE)
    parser.add_argument("--cfm-dir", type=Path, default=DEFAULT_CFM_DIR)
    parser.add_argument("--extraction-audit", type=Path, default=DEFAULT_EXTRACTION_AUDIT)
    parser.add_argument("--protocol", type=Path, default=PROTOCOL_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    result = score_all(
        source_manifest_path=args.source_manifest,
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        extraction_log_path=args.extraction_log,
        transform_path=args.transform,
        transform_bundle_path=args.transform_bundle,
        cfm_dir=args.cfm_dir,
        extraction_audit_path=args.extraction_audit,
        prepared_input_dir=args.prepared_input_dir,
        protocol_path=args.protocol,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "capture_count": len(result["captures"]),
        "out": str(args.out),
        "sha256": sha256(args.out),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
