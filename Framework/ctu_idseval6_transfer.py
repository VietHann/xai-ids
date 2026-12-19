#!/usr/bin/env python3
"""Audit and score a frozen CICIDS Stage 1 model on CTU-IDSEVAL-6."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score


REPO = Path(__file__).resolve().parents[1]
FEATURES = (
    "Packet Length Std",
    "Total Length of Bwd Packets",
    "Subflow Bwd Bytes",
    "Destination Port",
    "Packet Length Variance",
    "Bwd Packet Length Mean",
    "Avg Bwd Segment Size",
    "Bwd Packet Length Max",
    "Init_Win_bytes_backward",
    "Total Length of Fwd Packets",
    "Subflow Fwd Bytes",
    "Init_Win_bytes_forward",
    "Average Packet Size",
    "Packet Length Mean",
    "Max Packet Length",
)
CFM_COLUMNS = {
    "Total Length of Bwd Packets": "Total Length of Bwd Packet",
    "Destination Port": "Dst Port",
    "Avg Bwd Segment Size": "Bwd Segment Size Avg",
    "Init_Win_bytes_backward": "Bwd Init Win Bytes",
    "Total Length of Fwd Packets": "Total Length of Fwd Packet",
    "Init_Win_bytes_forward": "FWD Init Win Bytes",
    "Max Packet Length": "Packet Length Max",
}
CFM_TIME_FORMAT = "%d/%m/%Y %I:%M:%S %p"
TIME_TOLERANCE_SECONDS = 1.001
CAPTURE_IDS = (
    "ctu-idseval-6-benign-user-traffic-1",
    "ctu-idseval-6-malicious-malware-1",
    "ctu-idseval-6-malicious-malware-2",
    "ctu-idseval-6-malicious-portscan-1",
    "ctu-idseval-6-malicious-portscan-2",
    "ctu-idseval-6-malicious-portscan-3",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical_ip(value: str) -> str:
    return ipaddress.ip_address(value.strip()).compressed.lower()


def _port(value: str) -> int:
    value = value.strip()
    return 0 if value in {"", "-"} else int(value)


def _protocol_number(proto: str, ip_proto: str = "") -> int:
    known = {"tcp": 6, "udp": 17, "icmp": 1, "icmp6": 58, "icmpv6": 58}
    value = proto.strip().lower()
    if value in known:
        return known[value]
    if value.isdigit():
        return int(value)
    if ip_proto.strip().isdigit():
        return int(ip_proto)
    return -1


def _tuple_key(src_ip: str, src_port: str, dst_ip: str, dst_port: str,
               proto: str, ip_proto: str = "") -> tuple:
    protocol = _protocol_number(proto, ip_proto)
    if protocol < 0:
        raise ValueError("unsupported_protocol")
    a = (_canonical_ip(src_ip), _port(src_port))
    b = (_canonical_ip(dst_ip), _port(dst_port))
    return protocol, min(a, b), max(a, b)


def _time_interval(start: float, duration: str | float | None) -> tuple[float, float]:
    if duration is None or str(duration).strip() in {"", "-"}:
        seconds = 0.0
    else:
        seconds = float(duration)
    if not (math.isfinite(start) and math.isfinite(seconds) and seconds >= 0):
        raise ValueError("invalid_time_interval")
    return start, start + seconds


def _cfm_row(row: dict[str, str]) -> tuple[tuple, float, float, list[float]]:
    values = []
    for feature in FEATURES:
        value = float(row[CFM_COLUMNS.get(feature, feature)])
        if not math.isfinite(value):
            raise ValueError("nonfinite_feature")
        values.append(value)
    key = _tuple_key(row["Src IP"], row["Src Port"], row["Dst IP"],
                     row["Dst Port"], row["Protocol"])
    timestamp = datetime.strptime(row["Timestamp"].strip(), CFM_TIME_FORMAT)
    start = timestamp.replace(tzinfo=timezone.utc).timestamp()
    start, end = _time_interval(start, float(row["Flow Duration"]) / 1_000_000.0)
    return key, start, end, values


def _load_zeek(path: Path) -> tuple[list[dict], dict]:
    fields = None
    rows = []
    labels = Counter()
    details = Counter()
    malformed = 0
    blank_lines = 0
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if not line.strip():
                blank_lines += 1
                continue
            if line.startswith("#fields\t"):
                fields = line.rstrip("\n").split("\t")[1:]
                continue
            if not line or line.startswith("#"):
                continue
            if fields is None:
                raise ValueError(f"Zeek log has data before #fields: {path}")
            values = line.rstrip("\n").split("\t")
            if len(values) != len(fields):
                malformed += 1
                continue
            row = dict(zip(fields, values))
            if row.get("label") not in {"Benign", "Malicious", "Background"}:
                raise ValueError(f"Unexpected publisher label {row.get('label')!r} in {path}")
            if not row.get("detailedlabel", "").strip():
                raise ValueError(f"Empty detailedlabel in {path}")
            try:
                key = _tuple_key(
                    row["id.orig_h"], row["id.orig_p"],
                    row["id.resp_h"], row["id.resp_p"],
                    row["proto"], row.get("ip_proto", ""),
                )
                start = float(row["ts"])
                interval = _time_interval(start, row.get("duration"))
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                malformed += 1
                continue
            labels[row["label"]] += 1
            details[(row["label"], row["detailedlabel"])] += 1
            rows.append({
                "key": key, "start": interval[0], "end": interval[1],
                "label": row["label"], "detail": row["detailedlabel"],
                "uid": row.get("uid", ""),
            })
    if fields is None:
        raise ValueError(f"Zeek #fields header is missing: {path}")
    if malformed:
        raise ValueError(f"Zeek rows could not be parsed ({malformed}): {path}")
    if not rows:
        raise ValueError(f"Zeek log contains no flow rows: {path}")
    return rows, {
        "fields": fields,
        "rows": len(rows),
        "label_counts": dict(sorted(labels.items())),
        "detailed_label_counts": {
            f"{label}|{detail}": count
            for (label, detail), count in sorted(details.items())
        },
        "malformed_rows": malformed,
        "blank_lines": blank_lines,
    }


def _overlaps(a_start: float, a_end: float, b_start: float, b_end: float) -> bool:
    return a_end + TIME_TOLERANCE_SECONDS >= b_start and a_start - TIME_TOLERANCE_SECONDS <= b_end


def _source_models() -> tuple[list[dict], dict]:
    sys.path[:0] = [str(REPO / "Framework"), str(REPO / "scripts")]
    from score_genis_e1_15_transfer import load_source_models
    from genis_cfm_join import sha256 as shared_sha256

    models = load_source_models()
    if [name for name in FEATURES] != list(__import__("genis_cfm_join").E1_15_TARGET_FEATURES):
        raise ValueError("CTU feature list differs from the frozen CICIDS E1 feature list")
    transform_path = Path(".local/runs/cic-seed42/cic-transform.json")
    bundle_path = Path(".local/runs/cic-seed42/bundle.json")
    transform = json.loads(transform_path.read_text(encoding="utf-8"))
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    if bundle.get("files", {}).get("cic-transform.json") != shared_sha256(transform_path):
        raise ValueError("CICIDS source transform is not bound by its source bundle")
    if transform.get("feature_names") != list(FEATURES):
        raise ValueError("CICIDS source transform feature order differs from E1")
    scales = np.asarray(transform.get("scale"), dtype=np.float64)
    if scales.shape != (len(FEATURES),) or not np.isfinite(scales).all() or (scales <= 0).any():
        raise ValueError("CICIDS source-only MaxAbs scales are invalid")
    items = []
    for model in models:
        items.append({
            "seed": model["seed"],
            "model_sha256": model["model_sha256"],
            "source_bundle_sha256": model["source_bundle_sha256"],
            "source_receipt_sha256": model["source_receipt_sha256"],
            "source_score_manifest_sha256": model["source_score_manifest_sha256"],
            "threshold": model["threshold"],
            "best_iteration": model["best_iteration"],
        })
    if tuple(item["seed"] for item in items) != (42, 43, 44, 45, 46):
        raise ValueError("Expected the five frozen CICIDS E1 seeds 42–46")
    return models, {
        "dataset": "CICIDS-2017 E1 Stage 1 LightGBM",
        "features": list(FEATURES),
        "models": items,
        "transform_sha256": shared_sha256(transform_path),
        "source_bundle_sha256": shared_sha256(bundle_path),
        "source_extractor_version": "unknown/unbound in the source model manifest",
    }


def _verify_target_files(inventory_path: Path, data_root: Path,
                         cfm_root: Path) -> tuple[dict, dict]:
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    expected_captures = sorted(CAPTURE_IDS)
    if sorted(inventory.get("capture_ids", [])) != expected_captures:
        raise ValueError("Target inventory capture IDs differ from the locked six-capture scope")
    archive_root = inventory_path.parent
    archive_source = Path(".local/data/ctu-idseval6/archives")
    archive_hashes = {}
    for name, entry in inventory["archives"].items():
        path = archive_source / name
        if path.is_file():
            actual = sha256(path)
            if actual != entry["sha256"]:
                raise ValueError(f"Target archive SHA-256 differs from inventory: {name}")
            archive_hashes[name] = actual
        for member in entry.get("members", []):
            path = data_root / member["path"]
            if not path.is_file() or path.stat().st_size != member["size_bytes"] or sha256(path) != member["sha256"]:
                raise ValueError(f"Extracted target member differs from inventory: {member['path']}")
    file_hashes = {}
    for capture in expected_captures:
        cfm_files = sorted((cfm_root / capture).glob("*.csv"))
        zeek = data_root / "zeek" / f"{capture}.conn-labeled.log"
        pcap = data_root / "pcap" / f"{capture}.pcap"
        config = data_root / "labels" / f"{capture}.labels.config"
        if len(cfm_files) != 1 or not zeek.is_file() or not pcap.is_file() or not config.is_file():
            raise ValueError(f"Missing/ambiguous CFM, PCAP, label config, or Zeek file for {capture}")
        file_hashes[capture] = {
            "pcap_sha256": sha256(pcap),
            "zeek_sha256": sha256(zeek),
            "label_config_sha256": sha256(config),
            "cfm_csv_sha256": sha256(cfm_files[0]),
            "cfm_csv_bytes": cfm_files[0].stat().st_size,
        }
    extractor_hash_path = Path(".local/runs/ctu-idseval6-stage1-transfer/extractor-hashes.txt")
    if not extractor_hash_path.is_file():
        raise ValueError("CICFlowMeter executable hashes are missing")
    jar_hash, native_hash = [line.split()[0] for line in extractor_hash_path.read_text().splitlines()]
    java_version = Path(".local/runs/ctu-idseval6-stage1-transfer/java-version.txt")
    if not java_version.is_file():
        raise ValueError("Java runtime identity is missing")
    return inventory, {
        "archive_sha256": archive_hashes,
        "members": file_hashes,
        "cfm_jar_sha256": jar_hash,
        "cfm_native_sha256": native_hash,
        "cfm_version": "4.0",
        "java_version": java_version.read_text().strip().splitlines()[0],
    }


def audit_join(data_root: Path, cfm_root: Path, inventory_path: Path,
               protocol_path: Path, amendment_path: Path, amendment2_path: Path,
               mapped_csv: Path, output_json: Path) -> dict:
    inventory, target_identity = _verify_target_files(inventory_path, data_root, cfm_root)
    models, source_identity = _source_models()
    del models
    zeek_by_capture = {}
    zeek_audits = {}
    for capture in CAPTURE_IDS:
        path = data_root / "zeek" / f"{capture}.conn-labeled.log"
        rows, audit = _load_zeek(path)
        index = defaultdict(list)
        for row_index, row in enumerate(rows):
            index[row["key"]].append((row_index, row))
        zeek_by_capture[capture] = (rows, index)
        zeek_audits[capture] = {**audit, "sha256": sha256(path)}

    mapped_csv.parent.mkdir(parents=True, exist_ok=True)
    stats = {}
    headers = None
    with mapped_csv.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=[*FEATURES, "label", "detailed_label", "capture_id"])
        writer.writeheader()
        for capture in CAPTURE_IDS:
            rows, index = zeek_by_capture[capture]
            zeek_labels = Counter(row["label"] for row in rows)
            cfm_file = next((cfm_root / capture).glob("*.csv"))
            with cfm_file.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                required = {CFM_COLUMNS.get(name, name) for name in FEATURES} | {
                    "Src IP", "Src Port", "Dst IP", "Dst Port", "Protocol", "Timestamp", "Flow Duration",
                }
                if not reader.fieldnames or not required.issubset(reader.fieldnames):
                    raise ValueError(f"CICFlowMeter schema is missing locked features for {capture}")
                if headers is None:
                    headers = list(reader.fieldnames)
                elif headers != list(reader.fieldnames):
                    raise ValueError("CICFlowMeter schema changed across capture files")
                capture_stats = {
                    "cfm_input_rows": 0,
                    "cfm_invalid_rows": 0,
                    "cfm_no_tuple_time_match_rows": 0,
                    "cfm_ambiguous_match_rows": 0,
                    "cfm_label_conflict_rows": 0,
                    "cfm_consistent_multirow_matches": 0,
                    "cfm_candidate_rows_before_reuse_filter": 0,
                    "zeek_rows_reused_by_multiple_cfm_rows": 0,
                    "cfm_rows_removed_for_reused_zeek_rows": 0,
                    "mapped_rows": 0,
                    "mapped_label_counts": Counter(),
                    "mapped_detailed_label_counts": Counter(),
                    "formula_check_rows": 0,
                    "formula_check_failures": Counter(),
                    "excluded_zeek_label_counts": {
                        label: count for label, count in zeek_labels.items() if label == "Background"
                    },
                }
                candidates = []
                usage = Counter()
                for cfm_index, raw in enumerate(reader):
                    capture_stats["cfm_input_rows"] += 1
                    try:
                        key, cfm_start, cfm_end, values = _cfm_row(raw)
                    except (KeyError, TypeError, ValueError, OverflowError):
                        capture_stats["cfm_invalid_rows"] += 1
                        continue
                    if values[3] < 0:
                        capture_stats["cfm_invalid_rows"] += 1
                        continue
                    # Algebraic checks detect gross feature/schema mismatches; they do not prove
                    # exact parity with the unbound CICIDS source extractor.
                    checks = {
                        "std_squared_vs_variance": math.isclose(values[0] ** 2, values[4], rel_tol=1e-5, abs_tol=1e-5),
                        "backward_mean_vs_segment_average": math.isclose(values[5], values[6], rel_tol=1e-5, abs_tol=1e-5),
                        "packet_length_mean_not_above_max": values[13] <= values[14] + 1e-5,
                    }
                    capture_stats["formula_check_rows"] += 1
                    for name, passed in checks.items():
                        if not passed:
                            capture_stats["formula_check_failures"][name] += 1
                    tuple_candidates = index.get(key, ())
                    matches = [
                        (row_index, row) for row_index, row in tuple_candidates
                        if _overlaps(cfm_start, cfm_end, row["start"], row["end"])
                    ]
                    if not matches:
                        capture_stats["cfm_no_tuple_time_match_rows"] += 1
                        continue
                    if len(matches) > 1:
                        capture_stats["cfm_ambiguous_match_rows"] += 1
                        if len({(row["label"], row["detail"]) for _, row in matches}) > 1:
                            capture_stats["cfm_label_conflict_rows"] += 1
                            continue
                        capture_stats["cfm_consistent_multirow_matches"] += 1
                    row_indices = tuple(row_index for row_index, _row in matches)
                    label = matches[0][1]
                    capture_stats["cfm_candidate_rows_before_reuse_filter"] += 1
                    for row_index in row_indices:
                        usage[row_index] += 1
                    candidates.append((cfm_index, values, row_indices, label))
                reused_rows = {row_index for row_index, count in usage.items() if count > 1}
                capture_stats["zeek_rows_reused_by_multiple_cfm_rows"] = len(reused_rows)
                for _cfm_index, values, row_indices, label in candidates:
                    if any(row_index in reused_rows for row_index in row_indices):
                        capture_stats["cfm_rows_removed_for_reused_zeek_rows"] += 1
                        continue
                    record = {feature: repr(float(value)) for feature, value in zip(FEATURES, values)}
                    record.update({"label": label["label"], "detailed_label": label["detail"], "capture_id": capture})
                    writer.writerow(record)
                    capture_stats["mapped_rows"] += 1
                    capture_stats["mapped_label_counts"][label["label"]] += 1
                    capture_stats["mapped_detailed_label_counts"][(label["label"], label["detail"])] += 1
                capture_stats["mapped_label_counts"] = dict(sorted(capture_stats["mapped_label_counts"].items()))
                capture_stats["mapped_detailed_label_counts"] = {
                    f"{label}|{detail}": count
                    for (label, detail), count in sorted(capture_stats["mapped_detailed_label_counts"].items())
                }
                capture_stats["formula_check_failures"] = dict(sorted(capture_stats["formula_check_failures"].items()))
                stats[capture] = capture_stats

    binary_support = Counter()
    for item in stats.values():
        binary_support["Normal"] += item["mapped_label_counts"].get("Benign", 0)
        binary_support["Attack"] += item["mapped_label_counts"].get("Malicious", 0)
        binary_support["Background"] += item["mapped_label_counts"].get("Background", 0)
    eligible = binary_support["Normal"] >= 20 and binary_support["Attack"] >= 20
    fatal_reasons = []
    if not eligible:
        fatal_reasons.append("insufficient_joined_binary_support")
    if any(item["cfm_label_conflict_rows"] for item in stats.values()):
        fatal_reasons.append("publisher_label_conflict_in_join_candidates")
    for capture, item in stats.items():
        if item["formula_check_rows"] == 0:
            fatal_reasons.append(f"no_valid_cfm_feature_rows:{capture}")
        if any(item["formula_check_failures"].values()):
            fatal_reasons.append(f"target_feature_invariant_failure:{capture}")
    eligible = not fatal_reasons
    result = {
        "schema_version": 1,
        "dataset": "CTU-IDSEVAL-6 Zenodo 21027042 v1",
        "status": "eligible_for_frozen_scoring" if eligible else "stop_before_scoring",
        "protocol": str(protocol_path),
        "protocol_sha256": sha256(protocol_path),
        "amendment": str(amendment_path),
        "amendment_sha256": sha256(amendment_path),
        "amendment_2": str(amendment2_path),
        "amendment_2_sha256": sha256(amendment2_path),
        "runner_sha256": sha256(Path(__file__)),
        "target_inventory_sha256": sha256(inventory_path),
        "target_identity": target_identity,
        "source_identity": source_identity,
        "capture_order": list(CAPTURE_IDS),
        "zeek_capture_audits": zeek_audits,
        "feature_invariants": {
            "checked": ["std_squared_vs_variance", "backward_mean_vs_segment_average", "packet_length_mean_not_above_max"],
            "tolerance": {"rtol": 1e-5, "atol": 1e-5},
            "note": "Invariants detect gross feature/schema mismatches; they do not prove exact source extractor parity.",
        },
        "matching_policy": {"bidirectional_5tuple": True, "interval_overlap_seconds": TIME_TOLERANCE_SECONDS,
                            "publisher_row_reuse_removed": True, "ambiguous_candidate_rows_removed": True},
        "per_capture": stats,
        "mapped_binary_support": dict(sorted(binary_support.items())),
        "mapped_csv": {"path": str(mapped_csv), "bytes": mapped_csv.stat().st_size, "sha256": sha256(mapped_csv)},
        "fatal_reasons": fatal_reasons,
        "target_scores_read": False,
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return result


def _metrics(labels: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    pred = scores >= threshold
    benign, attack = labels == 0, labels == 1
    tn = int(np.count_nonzero(benign & ~pred))
    fp = int(np.count_nonzero(benign & pred))
    fn = int(np.count_nonzero(attack & ~pred))
    tp = int(np.count_nonzero(attack & pred))
    n0, n1 = int(benign.sum()), int(attack.sum())
    return {
        "normal_support": n0, "attack_support": n1,
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "fpr": fp / n0 if n0 else None,
        "fnr": fn / n1 if n1 else None,
        "recall": tp / n1 if n1 else None,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "roc_auc": float(roc_auc_score(labels, scores)) if n0 and n1 else None,
        "average_precision": float(average_precision_score(labels, scores)) if n0 and n1 else None,
    }


def score_target(mapped_csv: Path, preflight_path: Path, protocol_path: Path,
                 amendment_path: Path, amendment2_path: Path, output_json: Path) -> dict:
    preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
    if preflight.get("status") != "eligible_for_frozen_scoring" or preflight.get("target_scores_read") is not False:
        raise ValueError("Score-blind gate did not authorize frozen scoring")
    if (preflight.get("protocol_sha256") != sha256(protocol_path)
            or preflight.get("amendment_sha256") != sha256(amendment_path)
            or preflight.get("amendment_2_sha256") != sha256(amendment2_path)):
        raise ValueError("Locked protocol/amendment differs from the score-blind receipt")
    if preflight.get("runner_sha256") != sha256(Path(__file__)):
        raise ValueError("Scoring runner differs from the score-blind audit runner")
    if preflight.get("mapped_csv", {}).get("sha256") != sha256(mapped_csv):
        raise ValueError("Mapped target rows differ from the score-blind receipt")
    models, source_identity = _source_models()
    if source_identity != preflight.get("source_identity"):
        raise ValueError("Source E1 models/transform differ from score-blind verification")
    transform = json.loads(Path(".local/runs/cic-seed42/cic-transform.json").read_text(encoding="utf-8"))
    scales = np.asarray(transform["scale"], dtype=np.float32)
    xs, ys, captures, details = [], [], [], []
    with mapped_csv.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != [*FEATURES, "label", "detailed_label", "capture_id"]:
            raise ValueError("Mapped target schema differs from the audited receipt")
        for row in reader:
            if row["label"] == "Background":
                continue
            if row["label"] not in {"Benign", "Malicious"}:
                raise ValueError(f"Unexpected label in mapped target: {row['label']!r}")
            values = np.asarray([float(row[name]) for name in FEATURES], dtype=np.float32)
            if not np.isfinite(values).all():
                raise ValueError("Mapped target contains a non-finite feature")
            xs.append(values)
            ys.append(1 if row["label"] == "Malicious" else 0)
            captures.append(row["capture_id"])
            details.append(row["detailed_label"])
    X = np.asarray(xs, dtype=np.float32) / scales
    y = np.asarray(ys, dtype=np.uint8)
    capture_ids = np.asarray(captures, dtype=object)
    detail_labels = np.asarray(details, dtype=object)
    if X.shape != (len(y), len(FEATURES)) or len(y) == 0 or set(np.unique(y)) != {0, 1} or not np.isfinite(X).all():
        raise ValueError("Mapped target shape/support is invalid after frozen label policy")
    if len(y) != sum(preflight["mapped_binary_support"][key] for key in ("Normal", "Attack")):
        raise ValueError("Mapped binary support changed after score-blind audit")
    result = {
        "schema_version": 1,
        "status": "completed_cross_dataset_cross_extractor_stage1_transfer",
        "dataset": "CTU-IDSEVAL-6 Zenodo 21027042 v1",
        "primary_e1_denominator_changed": False,
        "protocol_sha256": sha256(protocol_path),
        "amendment_sha256": sha256(amendment_path),
        "amendment_2_sha256": sha256(amendment2_path),
        "preflight_sha256": sha256(preflight_path),
        "mapped_csv_sha256": sha256(mapped_csv),
        "runner_sha256": sha256(Path(__file__)),
        "target_identity": preflight["target_identity"],
        "source_identity": source_identity,
        "label_policy": {"Normal": "publisher Benign", "Attack": "publisher Malicious",
                         "excluded": "publisher Background"},
        "target_support": dict(preflight["mapped_binary_support"]),
        "seeds": [],
        "per_capture": {},
        "row_level_predictions_saved": False,
    }
    per_capture_indices = {capture: np.flatnonzero(capture_ids == capture) for capture in CAPTURE_IDS}
    for source in models:
        model = source["model"]
        started = time.perf_counter()
        prediction = np.asarray(model.predict_proba(X)[:, 1], dtype=np.float64)
        elapsed = time.perf_counter() - started
        if prediction.shape != (len(y),) or not np.isfinite(prediction).all():
            raise ValueError(f"Seed {source['seed']}: invalid scores")
        item = {
            "seed": source["seed"],
            "threshold": source["threshold"],
            "best_iteration": source["best_iteration"],
            "model_sha256": source["model_sha256"],
            "source_receipt_sha256": source["source_receipt_sha256"],
            "source_bundle_sha256": source["source_bundle_sha256"],
            "source_score_manifest_sha256": source["source_score_manifest_sha256"],
            "inference_seconds": elapsed,
            "inference_rows_per_second": len(y) / elapsed if elapsed else None,
            **_metrics(y, prediction, source["threshold"]),
        }
        result["seeds"].append(item)
        for capture in CAPTURE_IDS:
            indices = per_capture_indices[capture]
            cap_y, cap_scores = y[indices], prediction[indices]
            metrics = _metrics(cap_y, cap_scores, source["threshold"]) if len(indices) else None
            if capture not in result["per_capture"]:
                result["per_capture"][capture] = {"support": len(indices), "per_seed": []}
            result["per_capture"][capture]["per_seed"].append({"seed": source["seed"], **(metrics or {})})
        by_detail = {}
        high_labels = np.where(y == 0, "Benign", "Malicious")
        for label_detail in sorted({(label, detail) for label, detail in zip(high_labels, detail_labels)}):
            label_name, detail = label_detail
            mask = (high_labels == label_name) & (detail_labels == detail)
            detail_y = y[mask]
            if np.all(detail_y == 0):
                errors = int(np.count_nonzero(prediction[mask] >= source["threshold"]))
                key = f"Benign|{detail}"
                by_detail[key] = {"class": "Normal", "support": int(mask.sum()), "false_positive": errors,
                                 "fpr": errors / int(mask.sum())}
            elif np.all(detail_y == 1):
                errors = int(np.count_nonzero(prediction[mask] < source["threshold"]))
                key = f"Malicious|{detail}"
                by_detail[key] = {"class": "Attack", "support": int(mask.sum()), "false_negative": errors,
                                 "fnr": errors / int(mask.sum())}
        item["per_detailed_label"] = by_detail
    for metric in ("fpr", "fnr", "recall", "precision", "f1", "roc_auc", "average_precision"):
        values = [item[metric] for item in result["seeds"] if item[metric] is not None]
        result.setdefault("mean_sd_across_model_seeds", {})[metric] = {
            "mean": statistics.fmean(values),
            "sd_sample": statistics.stdev(values) if len(values) > 1 else 0.0,
        }
    for capture in CAPTURE_IDS:
        rows = result["per_capture"][capture]["per_seed"]
        for metric in ("fpr", "fnr", "recall", "precision", "f1", "roc_auc", "average_precision"):
            values = [row[metric] for row in rows if row.get(metric) is not None]
            result["per_capture"][capture].setdefault("mean_sd_across_model_seeds", {})[metric] = {
                "mean": statistics.fmean(values) if values else None,
                "sd_sample": statistics.stdev(values) if len(values) > 1 else (0.0 if values else None),
            }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit-join", help="Hash-verify and strictly join CFM to Zeek labels without scoring")
    audit.add_argument("--data-root", type=Path, required=True)
    audit.add_argument("--cfm-root", type=Path, required=True)
    audit.add_argument("--inventory", type=Path, required=True)
    audit.add_argument("--protocol", type=Path, required=True)
    audit.add_argument("--amendment", type=Path, required=True)
    audit.add_argument("--amendment-2", type=Path, required=True)
    audit.add_argument("--mapped-csv", type=Path, required=True)
    audit.add_argument("--out", type=Path, required=True)
    score = sub.add_parser("score", help="Score only a hash-bound eligible preflight using frozen E1 models")
    score.add_argument("--mapped-csv", type=Path, required=True)
    score.add_argument("--preflight", type=Path, required=True)
    score.add_argument("--protocol", type=Path, required=True)
    score.add_argument("--amendment", type=Path, required=True)
    score.add_argument("--amendment-2", type=Path, required=True)
    score.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "audit-join":
        result = audit_join(args.data_root, args.cfm_root, args.inventory, args.protocol,
                            args.amendment, args.amendment_2, args.mapped_csv, args.out)
        print(result["status"], result["mapped_binary_support"], result["fatal_reasons"])
        if result["status"] != "eligible_for_frozen_scoring":
            raise SystemExit(2)
    else:
        result = score_target(args.mapped_csv, args.preflight, args.protocol, args.amendment,
                              args.amendment_2, args.out)
        print(result["status"], result["mean_sd_across_model_seeds"])


if __name__ == "__main__":
    main()
