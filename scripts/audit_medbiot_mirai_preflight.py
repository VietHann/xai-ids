#!/usr/bin/env python3
"""Score-blind schema/support audit for the frozen MedBIoT Mirai lock pair."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

from genis_cfm_join import E1_15_CFM_COLUMNS, E1_15_TARGET_FEATURES, sha256


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "docs/medbiot-mirai-lock-transfer-protocol-20261220.md"
AMENDMENT = ROOT / "docs/medbiot-mirai-lock-transfer-protocol-amendment-20261220.md"
DATA = ROOT / ".local/data/medbiot-mirai-lock-20261220"
RUN = ROOT / ".local/runs/medbiot-mirai-lock-20261220"
CAPTURES = {
    "mirai_leg_lock": {
        "label": "Benign",
        "url": "https://cs.taltech.ee/research/data/medbiot/fine-grained/raw_dataset/normal/mirai_leg_lock.pcap",
        "bytes": 22_084_341,
    },
    "mirai_mal_CC_lock": {
        "label": "Attack",
        "url": "https://cs.taltech.ee/research/data/medbiot/fine-grained/raw_dataset/malware/mirai_mal_CC_lock.pcap",
        "bytes": 41_959_188,
    },
}
BASE_CFM_COLUMNS = {
    "Total Length of Bwd Packets": "Total Length of Bwd Packet",
    "Destination Port": "Dst Port",
    "Avg Bwd Segment Size": "Bwd Segment Size Avg",
    "Init_Win_bytes_backward": "Bwd Init Win Bytes",
    "Total Length of Fwd Packets": "Total Length of Fwd Packet",
    "Init_Win_bytes_forward": "FWD Init Win Bytes",
    "Max Packet Length": "Packet Length Max",
}


def digest_rows(path: Path) -> dict:
    feature_map = {**BASE_CFM_COLUMNS}
    required_columns = [feature_map.get(name, name) for name in E1_15_TARGET_FEATURES]
    total = eligible = invalid = 0
    invalid_examples: dict[str, int] = {}
    unique = set()
    header = None
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames
        if header is None or any(name not in header for name in required_columns):
            missing = sorted(set(required_columns) - set(header or []))
            raise ValueError(f"{path}: missing required CICFlowMeter fields: {missing}")
        for row in reader:
            total += 1
            values = []
            reason = None
            for column in required_columns:
                try:
                    value = float(row[column])
                except (TypeError, ValueError):
                    reason = f"non_numeric:{column}"
                    break
                if not math.isfinite(value):
                    reason = f"non_finite:{column}"
                    break
                values.append(value)
            if reason:
                invalid += 1
                invalid_examples[reason] = invalid_examples.get(reason, 0) + 1
                continue
            eligible += 1
            packed = json.dumps(values, separators=(",", ":"), allow_nan=False).encode()
            unique.add(hashlib.sha256(packed).hexdigest())
    try:
        display_path = str(path.resolve().relative_to(ROOT))
    except ValueError:
        display_path = str(path.resolve())
    return {
        "path": display_path,
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
        "header_columns": len(header or []),
        "header_sha256": hashlib.sha256(",".join(header or []).encode()).hexdigest(),
        "rows": total,
        "eligible_finite_15_feature_rows": eligible,
        "invalid_rows": invalid,
        "invalid_reasons": invalid_examples,
        "unique_15_feature_vectors": len(unique),
        "duplicate_rows_within_capture": eligible - len(unique),
        "feature_order": list(E1_15_TARGET_FEATURES),
        "cfm_columns": required_columns,
    }


def parse_cfm_total(path: Path) -> int | None:
    text = path.read_text(encoding="utf-8", errors="replace")
    matches = re.findall(r"is done\. total ([0-9]+) flows", text)
    return int(matches[-1]) if matches else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/results/e6-medbiot-mirai-lock-preflight-20261220.json")
    args = parser.parse_args()
    failures: list[str] = []
    captures: dict[str, dict] = {}
    for capture_id, source in CAPTURES.items():
        pcap = DATA / f"{capture_id}.pcap"
        cfm_csv = RUN / "cfm-output" / capture_id / f"{capture_id}.pcap_Flow.csv"
        log = RUN / f"{capture_id}-cfm.log"
        if not pcap.is_file() or not cfm_csv.is_file() or not log.is_file():
            failures.append(f"{capture_id}:missing_source_or_extraction_artifact")
            continue
        pcap_bytes = pcap.stat().st_size
        if pcap_bytes != source["bytes"]:
            failures.append(f"{capture_id}:publisher_inventory_byte_count_mismatch")
        details = digest_rows(cfm_csv)
        details.update({
            "label": source["label"],
            "source_url": source["url"],
            "source_pcap_bytes": pcap_bytes,
            "source_pcap_sha256": sha256(pcap),
            "cfm_log": str(log.relative_to(ROOT)),
            "cfm_log_sha256": sha256(log),
            "cfm_logged_total_flows": parse_cfm_total(log),
        })
        if details["eligible_finite_15_feature_rows"] < 20:
            failures.append(f"{capture_id}:fewer_than_20_eligible_rows")
        if details["cfm_logged_total_flows"] != details["rows"] + 1:
            failures.append(f"{capture_id}:cfm_log_count_must_equal_csv_data_rows_plus_header")
        details["cfm_log_includes_csv_header"] = details["cfm_logged_total_flows"] == details["rows"] + 1
        captures[capture_id] = details

    if set(captures) == set(CAPTURES):
        def feature_hashes(csv_path: Path) -> set[str]:
            columns = captures[next(k for k, v in captures.items() if v["path"].endswith(csv_path.name))]["cfm_columns"]
            found = set()
            with csv_path.open(newline="", encoding="utf-8-sig") as stream:
                for row in csv.DictReader(stream):
                    try:
                        values = [float(row[name]) for name in columns]
                    except (TypeError, ValueError):
                        continue
                    if all(math.isfinite(v) for v in values):
                        found.add(hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest())
            return found
        benign = feature_hashes(RUN / "cfm-output/mirai_leg_lock/mirai_leg_lock.pcap_Flow.csv")
        attack = feature_hashes(RUN / "cfm-output/mirai_mal_CC_lock/mirai_mal_CC_lock.pcap_Flow.csv")
        overlap = len(benign & attack)
    else:
        overlap = None

    jar = RUN / "cfm-staging/lib/CICFlowMeter-4.0.jar"
    native = RUN / "cfm-staging/lib/native/libjnetpcap.so"
    image_id = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", "xai-ids:cyberflow-cfm"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    result = {
        "schema_version": 1,
        "status": "preflight_passed_score_blind" if not failures else "preflight_failed_score_blind",
        "scoring_permitted": not failures,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol": {
            "path": str(PROTOCOL.relative_to(ROOT)),
            "sha256": sha256(PROTOCOL),
        },
        "protocol_amendment": {
            "path": str(AMENDMENT.relative_to(ROOT)),
            "sha256": sha256(AMENDMENT),
        },
        "runner": {"path": str(Path(__file__).relative_to(ROOT)), "sha256": sha256(Path(__file__))},
        "dataset": "MedBIoT fine-grained Mirai lock captures",
        "labels": "publisher capture-level benign/attack source labels; no independent per-flow adjudication",
        "feature_names": list(E1_15_TARGET_FEATURES),
        "extractor": {
            "name": "CICFlowMeter 4.0",
            "jar_sha256": sha256(jar),
            "native_library_sha256": sha256(native),
            "java_runtime": (RUN / "java-version.txt").read_text(encoding="utf-8").strip(),
            "container_image": "xai-ids:cyberflow-cfm",
            "container_image_id": image_id,
            "cpu_limit": 2,
            "memory_limit": "7g",
        },
        "captures": captures,
        "cross_capture_duplicate_15_feature_vectors": overlap,
        "score_blind_gate": {
            "minimum_eligible_rows_per_capture": 20,
            "all_required_features_present_and_finite": (
                len(captures) == len(CAPTURES)
                and all(item["invalid_rows"] == 0
                        and item["eligible_finite_15_feature_rows"] >= 20
                        for item in captures.values())
            ),
            "cfm_log_counts_match_csv_rows": all(
                detail.get("cfm_logged_total_flows") == detail.get("rows", 0) + 1
                for detail in captures.values()
            ),
            "failures": failures,
        },
        "score_disposition": "not_scored_preflight_only",
        "limitations": [
            "This is a post-hoc supplemental cross-dataset diagnostic outside E1/E6 denominators.",
            "Publisher labels are assigned at capture/source level, not independently adjudicated per flow.",
            "A benign capture and attack capture are selected as separate files; file-level labels may not represent every flow.",
            "Two captures do not support population-level capture confidence intervals or production validity.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "scoring_permitted": result["scoring_permitted"],
                      "eligible_rows": {k: v.get("eligible_finite_15_feature_rows") for k, v in captures.items()},
                      "overlap": overlap, "out": str(args.out)}, sort_keys=True))


if __name__ == "__main__":
    main()
