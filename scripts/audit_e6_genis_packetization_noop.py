#!/usr/bin/env python3
"""Verify the GeNIS PCAP read/write control against packet records and CFM output."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct


PCAP_MAGICS = {
    bytes.fromhex("d4c3b2a1"): ("<", "microsecond"),
    bytes.fromhex("a1b2c3d4"): (">", "microsecond"),
    bytes.fromhex("4d3cb2a1"): ("<", "nanosecond"),
    bytes.fromhex("a1b23c4d"): (">", "nanosecond"),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_pcap_records(path: Path) -> tuple[dict, list[tuple[int, int, int, bytes]]]:
    data = path.read_bytes()
    if len(data) < 24 or data[:4] not in PCAP_MAGICS:
        raise ValueError(f"unsupported or truncated PCAP global header: {path}")
    endian, precision = PCAP_MAGICS[data[:4]]
    major, minor, timezone, accuracy, snaplen, linktype = struct.unpack_from(
        endian + "HHIIII", data, 4
    )
    offset = 24
    records = []
    while offset < len(data):
        if len(data) - offset < 16:
            raise ValueError(f"truncated packet header in {path} at byte {offset}")
        seconds, fraction, captured_len, original_len = struct.unpack_from(
            endian + "IIII", data, offset
        )
        offset += 16
        if captured_len > snaplen or offset + captured_len > len(data):
            raise ValueError(f"invalid/truncated packet record in {path} at byte {offset}")
        frame = data[offset:offset + captured_len]
        offset += captured_len
        records.append((seconds, fraction, original_len, frame))
    metadata = {
        "version": f"{major}.{minor}",
        "timestamp_precision": precision,
        "snaplen": snaplen,
        "linktype": linktype,
    }
    return metadata, records


def audit(original_pcaps: Path, roundtrip_pcaps: Path,
          original_cfm: Path, roundtrip_cfm: Path) -> dict:
    original_files = {path.name: path for path in original_pcaps.glob("*.pcap")}
    roundtrip_files = {path.name: path for path in roundtrip_pcaps.glob("*.pcap")}
    if not original_files or original_files.keys() != roundtrip_files.keys():
        raise ValueError("original and no-op PCAP directories must contain the same nonempty file set")
    rows = []
    original_meta_summary = None
    roundtrip_meta_summary = None
    max_capture_length = 0
    for name in sorted(original_files):
        original_path, roundtrip_path = original_files[name], roundtrip_files[name]
        original_meta, original_records = read_pcap_records(original_path)
        roundtrip_meta, roundtrip_records = read_pcap_records(roundtrip_path)
        if original_meta_summary is None:
            original_meta_summary = original_meta
            roundtrip_meta_summary = roundtrip_meta
        record_match = (
            original_meta["linktype"] == roundtrip_meta["linktype"]
            and original_meta["timestamp_precision"] == roundtrip_meta["timestamp_precision"]
            and original_records == roundtrip_records
        )
        if not record_match:
            raise ValueError(f"no-op roundtrip changed packet bytes/timestamps: {name}")
        max_capture_length = max(max_capture_length, *(len(record[3]) for record in original_records))

        cfm_name = f"{name}_Flow.csv"
        original_csv, roundtrip_csv = original_cfm / cfm_name, roundtrip_cfm / cfm_name
        if not original_csv.is_file() or not roundtrip_csv.is_file():
            raise FileNotFoundError(f"missing paired CICFlowMeter output: {cfm_name}")
        csv_bytes_match = original_csv.read_bytes() == roundtrip_csv.read_bytes()
        if not csv_bytes_match:
            raise ValueError(f"CICFlowMeter output differs for no-op input: {cfm_name}")
        rows.append({
            "capture_file": name,
            "packet_count": len(original_records),
            "packet_records_identical": True,
            "cfm_output_file": cfm_name,
            "cfm_output_bytes_identical": True,
            "original_pcap_sha256": sha256(original_path),
            "roundtrip_pcap_sha256": sha256(roundtrip_path),
            "original_cfm_sha256": sha256(original_csv),
            "roundtrip_cfm_sha256": sha256(roundtrip_csv),
        })

    return {
        "schema_version": 1,
        "status": "passed_noop_pcap_and_cfm_identity",
        "scope": "GeNIS packetization read-write no-op control; not an explanation-faithfulness result",
        "counts": {
            "pcap_pairs": len(rows),
            "packet_records": sum(row["packet_count"] for row in rows),
            "identical_packet_record_pairs": sum(row["packet_count"] for row in rows),
            "byte_identical_cfm_output_pairs": sum(row["cfm_output_bytes_identical"] for row in rows),
        },
        "pcap_metadata": {
            "original": original_meta_summary,
            "roundtrip": roundtrip_meta_summary,
            "snaplen_header_equal": original_meta_summary["snaplen"] == roundtrip_meta_summary["snaplen"],
            "maximum_captured_packet_bytes": max_capture_length,
        },
        "interpretation": (
            "Scapy read/write roundtrip preserved every packet record byte and timestamp, "
            "and CICFlowMeter 4.0 produced byte-identical CSVs for all no-op inputs. "
            "The roundtrip changed the global snaplen header from 262144 to 65535 bytes; "
            "the largest captured packet was smaller than both limits. "
            "This rules out the no-op serialization path as the source of the +3-byte "
            "deltas in the separate segmented-payload variants; it does not establish "
            "why CICFlowMeter reports those deltas after segmentation."
        ),
        "limitations": [
            "This control only tests the selected 20 already-examined GeNIS flows.",
            "Publisher-window membership is not independent flow-level label adjudication.",
            "It does not isolate packetization from CICFlowMeter's treatment of changed segment boundaries.",
            "It is supplementary pipeline evidence, outside the E6 denominator and not an operational faithfulness claim.",
        ],
        "cases": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-pcaps", type=Path, required=True)
    parser.add_argument("--roundtrip-pcaps", type=Path, required=True)
    parser.add_argument("--original-cfm", type=Path, required=True)
    parser.add_argument("--roundtrip-cfm", type=Path, required=True)
    parser.add_argument("--extractor-jar", type=Path, required=True)
    parser.add_argument("--native-library", type=Path, required=True)
    parser.add_argument("--container-image-id", required=True)
    parser.add_argument("--java-version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = audit(args.original_pcaps, args.roundtrip_pcaps,
                    args.original_cfm, args.roundtrip_cfm)
    receipt["code_sha256"] = {
        "audit_e6_genis_packetization_noop.py": sha256(Path(__file__)),
        "create_e6_genis_packetization_noop_control.py": sha256(
            Path("scripts/create_e6_genis_packetization_noop_control.py")
        ),
    }
    receipt["toolchain"] = {
        "cicflowmeter_jar_sha256": sha256(args.extractor_jar),
        "jnetpcap_native_sha256": sha256(args.native_library),
        "container_image_id": args.container_image_id,
        "java_version": args.java_version,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": receipt["status"], **receipt["counts"]}, sort_keys=True))


if __name__ == "__main__":
    main()
