"""Conservatively align GeNIS CICFlowMeter rows with capture-level labels."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import math
from pathlib import Path
import platform
import tempfile
import time


TARGET_FEATURES = (
    "Packet Length Std",
    "Total Length of Bwd Packet",
    "Bwd Packet Length Mean",
    "Bwd Packet Length Max",
    "Total Length of Fwd Packet",
    "Packet Length Mean",
    "Packet Length Max",
)
E1_15_TARGET_FEATURES = (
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
E1_15_CFM_COLUMNS = {
    "Total Length of Bwd Packets": "Total Length of Bwd Packet",
    "Destination Port": "Dst Port",
    "Avg Bwd Segment Size": "Bwd Segment Size Avg",
    "Init_Win_bytes_backward": "Bwd Init Win Bytes",
    "Total Length of Fwd Packets": "Total Length of Fwd Packet",
    "Init_Win_bytes_forward": "FWD Init Win Bytes",
    "Max Packet Length": "Packet Length Max",
}
CFM_TIMESTAMP_FORMAT = "%d/%m/%Y %I:%M:%S %p"
TIMESTAMP_ROUNDING_TOLERANCE_SECONDS = 0.51
PCAPNG_MAGIC = bytes.fromhex("0a0d0d0a")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parse_time(value: str) -> float:
    return datetime.strptime(value.strip(), CFM_TIMESTAMP_FORMAT).replace(
        tzinfo=timezone.utc
    ).timestamp()


def _protocol_number(value: str) -> int | None:
    value = value.strip().lower()
    if not value:
        return None
    mapping = {"tcp": 6, "udp": 17, "icmp": 1, "icmpv6": 58}
    return mapping.get(value, int(value) if value.isdigit() else -1)


def read_ground_truth(path: Path, detail_label: str) -> list[dict]:
    windows = []
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        required = {"StartTime", "LastTime", "Proto", "SrcAddr", "Sport",
                    "DstAddr", "Dport", "Label"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("GeNIS ground-truth CSV has an unexpected schema")
        for row in reader:
            if row["Label"].strip() != detail_label:
                continue
            start, end = float(row["StartTime"]), float(row["LastTime"])
            if not math.isfinite(start) or not math.isfinite(end) or end < start:
                raise ValueError(f"Invalid ground-truth window for {detail_label}")
            windows.append({
                "start": start,
                "end": end,
                "protocol": _protocol_number(row["Proto"]),
                "src_ip": row["SrcAddr"].strip(),
                "src_port": int(row["Sport"]) if row["Sport"].strip() else None,
                "dst_ip": row["DstAddr"].strip(),
                "dst_port": int(row["Dport"]) if row["Dport"].strip() else None,
                "label": row["Label"].strip(),
            })
    if not windows:
        raise ValueError(f"No GeNIS ground-truth windows for {detail_label}")
    return windows


def _valid_flow_features(row: dict[str, str], feature_names=TARGET_FEATURES,
                         input_columns=None) -> tuple[dict[str, float] | None, str | None]:
    values = {}
    for name in feature_names:
        try:
            value = float(row[(input_columns or {}).get(name, name)])
        except (KeyError, TypeError, ValueError):
            return None, "invalid_feature"
        if not math.isfinite(value):
            return None, "nonfinite_feature"
        values[name] = value
    try:
        src_ip = str(ipaddress.ip_address(row["Src IP"].strip()))
        dst_ip = str(ipaddress.ip_address(row["Dst IP"].strip()))
        protocol = int(row["Protocol"])
        src_port = int(row["Src Port"])
        dst_port = int(row["Dst Port"])
        start = _parse_time(row["Timestamp"])
        duration = float(row["Flow Duration"]) / 1_000_000.0
    except (KeyError, TypeError, ValueError, OverflowError):
        return None, "invalid_flow_metadata"
    if (protocol not in {1, 6, 17, 58} or not 0 <= src_port <= 65535
            or not 0 <= dst_port <= 65535 or not math.isfinite(duration) or duration < 0):
        return None, "invalid_flow_metadata"
    return {
        **values,
        "_src_ip": src_ip,
        "_dst_ip": dst_ip,
        "_protocol": protocol,
        "_src_port": src_port,
        "_dst_port": dst_port,
        "_start": start,
        "_end": start + duration,
    }, None


def _matching_windows(flow: dict, windows: list[dict]) -> list[dict]:
    tolerance = TIMESTAMP_ROUNDING_TOLERANCE_SECONDS
    return [window for window in windows
            if flow["_src_ip"] == window["src_ip"]
            and flow["_dst_ip"] == window["dst_ip"]
            and (window["protocol"] is None or flow["_protocol"] == window["protocol"])
            and (window["src_port"] is None or flow["_src_port"] == window["src_port"])
            and (window["dst_port"] is None or flow["_dst_port"] == window["dst_port"])
            # Require the entire CFM flow to fall inside one known attack window.
            and flow["_start"] >= window["start"] - tolerance
            and flow["_end"] <= window["end"] + tolerance]


def map_capture_rows(benign_csv: Path, attack_csv: Path,
                     attack_windows: list[dict], *,
                     benign_capture_id: str = "benign-background-activity",
                     attack_capture_id: str = "attack-dos-hulk",
                     feature_names=TARGET_FEATURES,
                     input_columns=None) -> tuple[list[dict], dict]:
    mapped: list[dict] = []
    counts = {
        "benign_input_rows": 0,
        "benign_mapped_rows": 0,
        "benign_excluded_invalid_rows": 0,
        "attack_input_rows": 0,
        "attack_mapped_rows": 0,
        "attack_excluded_invalid_rows": 0,
        "attack_tuple_candidate_rows": 0,
        "attack_outside_or_crossing_window_rows": 0,
        "attack_ambiguous_window_rows": 0,
    }

    for source_path, capture, is_attack in (
        (Path(benign_csv), benign_capture_id, False),
        (Path(attack_csv), attack_capture_id, True),
    ):
        input_key = "attack_input_rows" if is_attack else "benign_input_rows"
        mapped_key = "attack_mapped_rows" if is_attack else "benign_mapped_rows"
        invalid_key = "attack_excluded_invalid_rows" if is_attack else "benign_excluded_invalid_rows"
        with source_path.open(newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            required = { (input_columns or {}).get(name, name) for name in feature_names } | {
                "Src IP", "Src Port", "Dst IP", "Dst Port", "Protocol",
                "Timestamp", "Flow Duration",
            }
            if not reader.fieldnames or not required.issubset(reader.fieldnames):
                raise ValueError(f"Unexpected CICFlowMeter schema in {source_path}")
            for row in reader:
                counts[input_key] += 1
                features, invalid_reason = _valid_flow_features(row, feature_names, input_columns)
                if invalid_reason:
                    counts[invalid_key] += 1
                    continue
                if is_attack:
                    tuple_candidates = [w for w in attack_windows
                        if features["_src_ip"] == w["src_ip"]
                        and features["_dst_ip"] == w["dst_ip"]
                        and (w["protocol"] is None or features["_protocol"] == w["protocol"])
                        and (w["src_port"] is None or features["_src_port"] == w["src_port"])
                        and (w["dst_port"] is None or features["_dst_port"] == w["dst_port"])]
                    if tuple_candidates:
                        counts["attack_tuple_candidate_rows"] += 1
                    matches = _matching_windows(features, tuple_candidates)
                    if not matches:
                        if tuple_candidates:
                            counts["attack_outside_or_crossing_window_rows"] += 1
                        continue
                    if len(matches) != 1:
                        counts["attack_ambiguous_window_rows"] += 1
                        continue
                    detail = matches[0]["label"]
                else:
                    detail = "Benign"
                mapped.append({**{name: features[name] for name in feature_names},
                               "label": "Malicious" if is_attack else "Benign",
                               "detail_label": detail,
                               "capture_id": capture})
                counts[mapped_key] += 1

    if not counts["benign_mapped_rows"] or not counts["attack_mapped_rows"]:
        raise ValueError("Mapped GeNIS sample must contain both benign and attack flows")
    return mapped, counts


def write_csv_new(path: Path, rows: list[dict], feature_names=None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite mapped dataset: {path}")
    with path.open("x", newline="", encoding="utf-8") as stream:
        fields = tuple(feature_names or TARGET_FEATURES)
        writer = csv.DictWriter(stream, fieldnames=[*fields, "label",
                                                    "detail_label", "capture_id"])
        writer.writeheader()
        writer.writerows(rows)


def build_receipt(*, ground_truth: Path, benign_pcap: Path, attack_pcap: Path,
                  benign_csv: Path, attack_csv: Path, mapped_csv: Path,
                  extractor_jar: Path, native_library: Path, counts: dict,
                  elapsed_seconds: float,
                  attack_detail_labels: list[str] | None = None,
                  benign_capture_id: str = "benign-background-activity",
                  attack_capture_id: str = "attack-dos-hulk",
                  feature_names=TARGET_FEATURES) -> dict:
    attack_detail_labels = attack_detail_labels or ["dos-hulk"]
    for path in (benign_pcap, attack_pcap):
        if path.read_bytes()[:4] != PCAPNG_MAGIC:
            raise ValueError(f"Not a PCAPNG input: {path}")
    return {
        "schema_version": 1,
        "status": "completed_supplementary_genis_cfm_join",
        "dataset": "GeNIS: GECAD Network Intrusion Scenarios, Zenodo v1.0.0",
        "doi": "10.5281/zenodo.14919237",
        "license": "CC BY 4.0",
        "scope": "supplementary CICFlowMeter PCAP extraction and conservative label alignment; excluded from E1 denominator",
        "source_files": {
            "ground_truth": {"path": str(ground_truth), "bytes": ground_truth.stat().st_size,
                             "sha256": sha256(ground_truth)},
            "benign_pcapng": {"path": str(benign_pcap), "bytes": benign_pcap.stat().st_size,
                              "sha256": sha256(benign_pcap)},
            "attack_pcapng": {"path": str(attack_pcap), "bytes": attack_pcap.stat().st_size,
                              "sha256": sha256(attack_pcap)},
            "benign_cfm_csv": {"path": str(benign_csv), "bytes": benign_csv.stat().st_size,
                               "sha256": sha256(benign_csv)},
            "attack_cfm_csv": {"path": str(attack_csv), "bytes": attack_csv.stat().st_size,
                               "sha256": sha256(attack_csv)},
        },
        "extractor": {
            "name": "CICFlowMeter 4.0",
            "jar_sha256": sha256(extractor_jar),
            "native_jnetpcap_sha256": sha256(native_library),
            "runtime": "Colab G4 Linux x86_64, OpenJDK 21.0.13.1, libpcap; LightGBM transfer later uses saved source models",
            "cfm_flow_rows": {
                "benign_capture": counts["benign_input_rows"],
                "attack_capture": counts["attack_input_rows"],
            },
        },
        "label_alignment": {
            "protocol": "CICFlowMeter 4.0 canonical flow tuple and second-resolution UTC timestamp",
            "attack_capture_id": attack_capture_id,
            "attack_detail_labels": sorted(set(attack_detail_labels)),
            "benign_capture_id": benign_capture_id,
            "benign_capture_label": "capture-level publisher scenario name",
            "attack_join": "exact ground-truth source IP, destination IP, specified protocol/ports, and full CICFlowMeter flow interval contained inside the publisher attack window",
            "timestamp_rounding_tolerance_seconds": TIMESTAMP_ROUNDING_TOLERANCE_SECONDS,
            "cfm_Label_column_used": False,
            "attack_windows": sum(len(read_ground_truth(ground_truth, label))
                                  for label in attack_detail_labels),
            "counts": counts,
            "mapped_support": {
                "Benign": counts["benign_mapped_rows"],
                "Malicious": counts["attack_mapped_rows"],
            },
            "features": list(feature_names),
            "mapped_csv": {"path": str(mapped_csv), "bytes": mapped_csv.stat().st_size,
                           "sha256": sha256(mapped_csv)},
            "elapsed_seconds": elapsed_seconds,
        },
        "limitations": [
            "Exploratory GeNIS capture transfer selected after data preflight; not preregistered or a confirmatory E1 result.",
            "GeNIS ground-truth windows and capture-level benign scenario names are used; this does not reproduce publisher HERA flow labels one-to-one.",
            "Only fully contained flows on explicitly labeled attack tuple/windows are mapped as attack; other attack-PCAP flows are excluded, not assumed benign.",
            "CICFlowMeter 4.0 features are used, but feature-extractor implementation/version shift from CICIDS-2017 remains a confound.",
            "The saved CICIDS source models were trained on CICIDS-2017 only; no target fitting, threshold tuning, or model selection was performed.",
        ],
        "runtime": {"python": platform.python_version(), "platform": platform.platform()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--benign-pcap", type=Path, required=True)
    parser.add_argument("--attack-pcap", type=Path, required=True)
    parser.add_argument("--benign-csv", type=Path, required=True)
    parser.add_argument("--attack-csv", type=Path, required=True)
    parser.add_argument("--attack-detail-label", action="append", dest="attack_detail_labels")
    parser.add_argument("--e1-15-features", action="store_true",
                        help="map the fifteen CICIDS Stage 1 source features using CFM aliases")
    parser.add_argument("--benign-capture-id", default="benign-background-activity")
    parser.add_argument("--attack-capture-id", default="attack-dos-hulk")
    parser.add_argument("--extractor-jar", type=Path, required=True)
    parser.add_argument("--native-library", type=Path, required=True)
    parser.add_argument("--out-csv", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()
    if args.out_json.exists():
        raise FileExistsError(f"Refusing to overwrite receipt: {args.out_json}")
    start = time.perf_counter()
    attack_detail_labels = args.attack_detail_labels or ["dos-hulk"]
    feature_names = E1_15_TARGET_FEATURES if args.e1_15_features else TARGET_FEATURES
    input_columns = E1_15_CFM_COLUMNS if args.e1_15_features else None
    windows = [window for label in attack_detail_labels
               for window in read_ground_truth(args.ground_truth, label)]
    mapped, counts = map_capture_rows(
        args.benign_csv, args.attack_csv, windows,
        benign_capture_id=args.benign_capture_id,
        attack_capture_id=args.attack_capture_id,
        feature_names=feature_names,
        input_columns=input_columns,
    )
    write_csv_new(args.out_csv, mapped, feature_names)
    receipt = build_receipt(
        ground_truth=args.ground_truth, benign_pcap=args.benign_pcap,
        attack_pcap=args.attack_pcap, benign_csv=args.benign_csv,
        attack_csv=args.attack_csv, mapped_csv=args.out_csv,
        extractor_jar=args.extractor_jar, native_library=args.native_library,
        counts=counts, elapsed_seconds=time.perf_counter() - start,
        attack_detail_labels=attack_detail_labels,
        benign_capture_id=args.benign_capture_id,
        attack_capture_id=args.attack_capture_id,
        feature_names=feature_names,
    )
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")
    print(json.dumps({"counts": counts, "support": receipt["label_alignment"]["mapped_support"],
                      "mapped_sha256": receipt["label_alignment"]["mapped_csv"]["sha256"]},
                     sort_keys=True))


if __name__ == "__main__":
    main()
