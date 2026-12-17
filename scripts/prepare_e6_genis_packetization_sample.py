#!/usr/bin/env python3
"""Extract and packetize every flow in a frozen GeNIS E6 sample manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from e6_packetization import extract_pcapng_tcp_tuple, segment_tcp_payload_pcap


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def prepare_sample(sample_path: Path, output_dir: Path, *, segments_per_payload: int = 2,
                   intersegment_microseconds: int = 1,
                   time_tolerance_seconds: float = 0.51) -> Path:
    sample_path, output_dir = Path(sample_path), Path(output_dir)
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    if sample.get("status") != "selected_before_model_scoring":
        raise ValueError("sample manifest must be frozen before model scoring")
    receipt_path = output_dir / "packet-preparation.json"
    if receipt_path.exists():
        raise FileExistsError(f"Refusing to overwrite packet preparation receipt: {receipt_path}")
    prepared = []
    for case in sample["cases"]:
        tcp_tuple = {key: case["tuple"][key]
                     for key in ("src_ip", "src_port", "dst_ip", "dst_port")}
        original_path = output_dir / "original" / f"{case['case_id']}.pcap"
        variant_path = output_dir / "variant" / f"{case['case_id']}.pcap"
        if original_path.exists() or variant_path.exists():
            raise FileExistsError(f"Refusing to overwrite packet files for {case['case_id']}")
        original = extract_pcapng_tcp_tuple(
            Path(case["capture_file"]), original_path,
            **tcp_tuple,
            start_seconds=float(case["flow_start_seconds"]),
            # CICFlowMeter prints a second-resolution start timestamp. Preserve
            # the complete possible one-second start fraction in the packet slice.
            end_seconds=float(case["flow_end_seconds"]) + 1.0,
            time_tolerance_seconds=time_tolerance_seconds,
        )
        variant = segment_tcp_payload_pcap(
            original_path, variant_path,
            **tcp_tuple,
            segments_per_payload=segments_per_payload,
            intersegment_microseconds=intersegment_microseconds,
        )
        prepared.append({
            "case_id": case["case_id"],
            "label": case["label"],
            "selection_key_sha256": case["selection_key_sha256"],
            "original": {"path": str(original_path), "sha256": _sha256(original_path), **original},
            "variant": {"path": str(variant_path), "sha256": _sha256(variant_path), **variant},
            "source_capture": {"path": case["capture_file"],
                               "sha256": case["capture_sha256"]},
            "tuple": case["tuple"],
            "cfm_start_seconds": case["flow_start_seconds"],
            "cfm_end_seconds": case["flow_end_seconds"],
            "cfm_start_fraction_guard_seconds": 1.0,
            "time_tolerance_seconds": time_tolerance_seconds,
            "label_window": case["label_window"],
        })
    receipt = {
        "schema_version": 1,
        "status": "packet_pairs_prepared_before_model_scoring",
        "sample_manifest": {"path": str(sample_path), "sha256": _sha256(sample_path)},
        "operation": {
            "segments_per_payload": segments_per_payload,
            "intersegment_microseconds": intersegment_microseconds,
            "time_tolerance_seconds": time_tolerance_seconds,
            "variant_role": "paired perturbation score only; never an alert explanation example",
        },
        "cases": prepared,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    return receipt_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--segments-per-payload", type=int, default=2)
    parser.add_argument("--intersegment-microseconds", type=int, default=1)
    parser.add_argument("--time-tolerance-seconds", type=float, default=0.51)
    args = parser.parse_args()
    receipt = prepare_sample(
        args.sample_manifest, args.output_dir,
        segments_per_payload=args.segments_per_payload,
        intersegment_microseconds=args.intersegment_microseconds,
        time_tolerance_seconds=args.time_tolerance_seconds,
    )
    manifest = json.loads(receipt.read_text(encoding="utf-8"))
    print(json.dumps({"receipt": str(receipt), "case_count": len(manifest["cases"]),
                      "original_packets": sum(row["original"]["selected_packets"]
                                               for row in manifest["cases"]),
                      "variant_packets": sum(row["variant"]["output_packets"]
                                              for row in manifest["cases"])}, indent=2))


if __name__ == "__main__":
    main()
