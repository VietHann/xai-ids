#!/usr/bin/env python3
"""Extract and freeze a label-only IoT-23 v2 packetization sample."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))

from e6_iot23_classic_pcap import extract_candidate_pcaps  # noqa: E402
from genis_cfm_join import (  # noqa: E402
    E1_15_CFM_COLUMNS,
    E1_15_TARGET_FEATURES,
    _valid_flow_features,
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_one_cfm_row(path: Path, candidate: dict) -> tuple[dict, dict]:
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 1:
        raise ValueError(f"expected exactly one CICFlowMeter row; found {len(rows)}")
    flow, invalid = _valid_flow_features(rows[0], E1_15_TARGET_FEATURES,
                                         E1_15_CFM_COLUMNS)
    if invalid:
        raise ValueError(invalid)
    t = candidate["tuple"]
    observed = (flow["_src_ip"], flow["_src_port"], flow["_dst_ip"],
                flow["_dst_port"], flow["_protocol"])
    expected = (t["src_ip"], int(t["src_port"]), t["dst_ip"],
                int(t["dst_port"]), 6)
    if observed != expected:
        raise ValueError("directional TCP tuple does not match Zeek initiator tuple")
    start = float(candidate["flow_start_seconds"])
    end = start + float(candidate["flow_duration_seconds"])
    if not (start - 1.01 <= flow["_start"] <= start + 1.0
            and flow["_end"] >= start - 1.01
            and flow["_end"] <= end + 1.51):
        raise ValueError("CICFlowMeter interval is outside the frozen Zeek flow window")
    features = {name: flow[name] for name in E1_15_TARGET_FEATURES}
    return rows[0], {"features": features, "cfm_start_seconds": flow["_start"],
                     "cfm_end_seconds": flow["_end"]}


def freeze_sample(*, candidate_manifest: Path, capture: Path,
                  candidate_pcap_dir: Path, original_cfm_dir: Path,
                  extraction_receipt: Path, output_manifest: Path,
                  per_class: int = 20) -> tuple[dict, dict]:
    candidate_manifest, capture = Path(candidate_manifest), Path(capture)
    candidate_pcap_dir, original_cfm_dir = Path(candidate_pcap_dir), Path(original_cfm_dir)
    extraction_receipt, output_manifest = Path(extraction_receipt), Path(output_manifest)
    if extraction_receipt.exists() or output_manifest.exists():
        raise FileExistsError("refusing to overwrite E6 extraction receipt or sample manifest")
    candidate_doc = json.loads(candidate_manifest.read_text(encoding="utf-8"))
    if candidate_doc.get("status") != "candidate_pool_frozen_before_model_scoring":
        raise ValueError("candidate pool failed preflight or was not frozen")
    candidate_manifest_hash = sha256(candidate_manifest)
    capture_hash = sha256(capture)
    source = candidate_doc["source"]
    if source.get("sha256") != sha256(Path(source["zeek_log"])):
        raise ValueError("candidate pool Zeek log hash mismatch")

    candidates = [row for binary in ("Normal", "Attack")
                  for row in candidate_doc["candidates_by_binary_label"][binary]]
    extraction = extract_candidate_pcaps(capture, candidate_pcap_dir, candidates)
    extraction.update({
        "schema_version": 1,
        "protocol_id": candidate_doc["protocol_id"],
        "candidate_manifest_sha256": candidate_manifest_hash,
        "capture_sha256": capture_hash,
        "selector_sha256": sha256(ROOT / "scripts/select_e6_iot23_packetization_candidates.py"),
        "status": "candidate_pcaps_extracted_before_model_scoring",
    })
    extraction_receipt.parent.mkdir(parents=True, exist_ok=True)
    extraction_receipt.write_text(json.dumps(extraction, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")

    candidates_by_id = {row["selection_key_sha256"]: row for row in candidates}
    valid: dict[str, list[dict]] = {"Normal": [], "Attack": []}
    exclusions: dict[str, dict[str, int]] = {"Normal": {}, "Attack": {}}
    for binary in ("Normal", "Attack"):
        for candidate in candidate_doc["candidates_by_binary_label"][binary]:
            cid = candidate["selection_key_sha256"]
            stats = extraction["candidates"][cid]
            reason = None
            if stats["selected_packets"] < 2:
                reason = "empty_or_single_packet_extraction"
            elif stats["tcp_payload_packets"] == 0:
                reason = "no_tcp_application_payload"
            cfm_path = original_cfm_dir / f"{cid}.pcap_Flow.csv"
            if reason is None and not cfm_path.is_file():
                reason = "missing_cicflowmeter_output"
            if reason is None:
                try:
                    source_row, joined = _read_one_cfm_row(cfm_path, candidate)
                except (ValueError, csv.Error) as exc:
                    reason = f"cfm_join:{exc}"
            if reason is not None:
                exclusions[binary][reason] = exclusions[binary].get(reason, 0) + 1
                continue
            valid[binary].append({
                "case_id": f"{binary}-{len(valid[binary]) + 1:02d}",
                "binary_label": binary,
                "publisher_label": candidate["publisher_label"],
                "detailed_label": candidate["detailed_label"],
                "selection_key_sha256": cid,
                "tuple": candidate["tuple"],
                "flow_start_seconds": candidate["flow_start_seconds"],
                "flow_duration_seconds": candidate["flow_duration_seconds"],
                "zeek_uid": candidate["zeek_uid"],
                "orig_bytes": candidate["orig_bytes"],
                "resp_bytes": candidate["resp_bytes"],
                "extracted_original_pcap": stats["path"],
                "extracted_original_pcap_sha256": sha256(Path(stats["path"])),
                "packet_counts": {key: stats[key] for key in
                                  ("selected_packets", "tcp_payload_packets", "payload_bytes")},
                "original_cfm_csv": str(cfm_path),
                "original_cfm_csv_sha256": sha256(cfm_path),
                "original_cfm_features": joined["features"],
                "original_cfm_interval": {key: joined[key] for key in
                                           ("cfm_start_seconds", "cfm_end_seconds")},
                "cfm_label_column_ignored": source_row.get("Label"),
            })

    cases = []
    for binary in ("Normal", "Attack"):
        if len(valid[binary]) < per_class:
            status = "preflight_failed_insufficient_valid_flow_support"
        cases.extend(valid[binary][:per_class])
    if len(valid["Normal"]) >= per_class and len(valid["Attack"]) >= per_class:
        status = "selected_before_model_scoring"
    sample = {
        "schema_version": 1,
        "status": status,
        "protocol_id": candidate_doc["protocol_id"],
        "dataset": candidate_doc["dataset"],
        "candidate_manifest": {"path": str(candidate_manifest),
                               "sha256": candidate_manifest_hash},
        "extraction_receipt": {"path": str(extraction_receipt),
                               "sha256": sha256(extraction_receipt)},
        "inputs": {"capture_pcap": str(capture), "capture_sha256": capture_hash,
                   "zeek_log": source["zeek_log"], "zeek_log_sha256": source["sha256"]},
        "selection_rule": (
            f"first {per_class} hash-ordered candidates per class that have a nonempty, unambiguous "
            "strict tuple/time extraction, TCP application payload, and exactly one valid CICFlowMeter 4.0 row; "
            "no scores or model predictions read"
        ),
        "counts": {"valid_original_flows_by_class":
                   {name: len(rows) for name, rows in valid.items()},
                   "selected_flows_by_class":
                   {name: min(per_class, len(rows)) for name, rows in valid.items()},
                   "required_per_class": per_class,
                   "exclusions_by_class": exclusions},
        "no_model_scores_accessed": True,
        "cases": cases,
    }
    output_manifest.parent.mkdir(parents=True, exist_ok=True)
    output_manifest.write_text(json.dumps(sample, indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
    return extraction, sample


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-manifest", type=Path, required=True)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--candidate-pcap-dir", type=Path, required=True)
    parser.add_argument("--original-cfm-dir", type=Path, required=True)
    parser.add_argument("--extraction-receipt", type=Path, required=True)
    parser.add_argument("--output-manifest", type=Path, required=True)
    parser.add_argument("--per-class", type=int, default=20)
    args = parser.parse_args()
    extraction, sample = freeze_sample(
        candidate_manifest=args.candidate_manifest, capture=args.capture,
        candidate_pcap_dir=args.candidate_pcap_dir,
        original_cfm_dir=args.original_cfm_dir,
        extraction_receipt=args.extraction_receipt,
        output_manifest=args.output_manifest, per_class=args.per_class,
    )
    print(json.dumps({"status": sample["status"], "counts": sample["counts"],
                      "extracted_candidates": len(extraction["candidates"]),
                      "manifest": str(args.output_manifest)}, indent=2))


if __name__ == "__main__":
    main()
