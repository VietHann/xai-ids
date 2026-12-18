#!/usr/bin/env python3
"""Create score-blind TCP packetization variants for a frozen IoT-23 sample."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))

from e6_packetization import segment_tcp_payload_pcap  # noqa: E402
from genis_cfm_join import sha256  # noqa: E402


def prepare_variants(*, sample_manifest: Path, output_dir: Path,
                     segments_per_payload: int = 2,
                     intersegment_microseconds: int = 1) -> dict:
    sample_manifest, output_dir = Path(sample_manifest), Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"refusing to overwrite packetization output: {output_dir}")
    sample = json.loads(sample_manifest.read_text(encoding="utf-8"))
    if (sample.get("status") != "selected_before_model_scoring"
            or sample.get("no_model_scores_accessed") is not True):
        raise ValueError("sample must be frozen before model scoring")
    if len(sample.get("cases", [])) != 40:
        raise ValueError("the frozen protocol requires 20 Normal and 20 Attack cases")
    source_cases = {"Normal": 0, "Attack": 0}
    output_dir.mkdir(parents=True, exist_ok=True)
    variants = []
    failures = []
    for case in sample["cases"]:
        label = case["binary_label"]
        if label not in source_cases:
            raise ValueError(f"unexpected binary label: {label}")
        source_cases[label] += 1
        original = Path(case["extracted_original_pcap"])
        if sha256(original) != case["extracted_original_pcap_sha256"]:
            raise ValueError(f"original candidate PCAP hash mismatch: {case['case_id']}")
        tuple_data = case["tuple"]
        variant_path = output_dir / f"{case['case_id']}.pcap"
        try:
            operation = segment_tcp_payload_pcap(
                original, variant_path,
                src_ip=tuple_data["src_ip"], src_port=int(tuple_data["src_port"]),
                dst_ip=tuple_data["dst_ip"], dst_port=int(tuple_data["dst_port"]),
                segments_per_payload=segments_per_payload,
                intersegment_microseconds=intersegment_microseconds,
            )
        except ValueError as exc:
            failures.append({"case_id": case["case_id"], "binary_label": label,
                             "reason": str(exc)})
            continue
        variants.append({
            "case_id": case["case_id"], "binary_label": label,
            "publisher_label": case["publisher_label"],
            "detailed_label": case["detailed_label"],
            "selection_key_sha256": case["selection_key_sha256"],
            "original_pcap": str(original),
            "original_pcap_sha256": sha256(original),
            "variant_pcap": str(variant_path),
            "variant_pcap_sha256": sha256(variant_path),
            "tuple": tuple_data,
            "flow_start_seconds": case["flow_start_seconds"],
            "flow_duration_seconds": case["flow_duration_seconds"],
            "packetization": operation,
        })
    if source_cases != {"Normal": 20, "Attack": 20}:
        raise ValueError(f"sample class support changed: {source_cases}")
    return {
        "schema_version": 1,
        "status": ("packetization_variants_prepared_before_model_scoring"
                   if not failures else "packetization_variants_partial_before_model_scoring"),
        "protocol_id": sample["protocol_id"],
        "sample_manifest": {"path": str(sample_manifest),
                            "sha256": sha256(sample_manifest)},
        "operation": {
            "segments_per_payload": segments_per_payload,
            "intersegment_microseconds": intersegment_microseconds,
            "description": (
                "Split each nonempty TCP application payload into contiguous sequence ranges; "
                "preserve five-tuple, packet order and directional application-byte streams; "
                "recompute IP/TCP checksums; clear PSH on non-final segments; add the configured gap."
            ),
        },
        "source_code_sha256": {
            "packetizer": sha256(ROOT / "Framework/e6_packetization.py"),
            "runner": sha256(Path(__file__)),
        },
        "support": source_cases,
        "model_scores_accessed": False,
        "variants": variants,
        "failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--segments-per-payload", type=int, default=2)
    parser.add_argument("--intersegment-microseconds", type=int, default=1)
    args = parser.parse_args()
    if args.receipt.exists():
        raise FileExistsError(f"refusing to overwrite packetization receipt: {args.receipt}")
    receipt = prepare_variants(
        sample_manifest=args.sample_manifest, output_dir=args.output_dir,
        segments_per_payload=args.segments_per_payload,
        intersegment_microseconds=args.intersegment_microseconds,
    )
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    print(json.dumps({"status": receipt["status"], "support": receipt["support"],
                      "variants": len(receipt["variants"]),
                      "receipt": str(args.receipt)}, indent=2))


if __name__ == "__main__":
    main()
