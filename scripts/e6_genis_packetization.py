#!/usr/bin/env python3
"""Extract and re-segment one real GeNIS TCP flow for a paired E6 pilot."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from genis_cfm_join import sha256
from e6_packetization import extract_pcapng_tcp_tuple, segment_tcp_payload_pcap


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pcapng", type=Path, required=True)
    parser.add_argument("--src-ip", required=True)
    parser.add_argument("--src-port", type=int, required=True)
    parser.add_argument("--dst-ip", required=True)
    parser.add_argument("--dst-port", type=int, required=True)
    parser.add_argument("--start-seconds", type=float)
    parser.add_argument("--end-seconds", type=float)
    parser.add_argument("--time-tolerance-seconds", type=float, default=0.0)
    parser.add_argument("--original-pcap", type=Path, required=True)
    parser.add_argument("--variant-pcap", type=Path, required=True)
    parser.add_argument("--segments-per-payload", type=int, default=2)
    parser.add_argument("--intersegment-microseconds", type=int, default=1)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    extraction = extract_pcapng_tcp_tuple(
        args.pcapng, args.original_pcap,
        src_ip=args.src_ip, src_port=args.src_port,
        dst_ip=args.dst_ip, dst_port=args.dst_port,
        start_seconds=args.start_seconds, end_seconds=args.end_seconds,
        time_tolerance_seconds=args.time_tolerance_seconds,
    )
    segmentation = segment_tcp_payload_pcap(
        args.original_pcap, args.variant_pcap,
        src_ip=args.src_ip, src_port=args.src_port,
        dst_ip=args.dst_ip, dst_port=args.dst_port,
        segments_per_payload=args.segments_per_payload,
        intersegment_microseconds=args.intersegment_microseconds,
    )
    receipt = {
        "schema_version": 1,
        "scope": "Paired packet trace preparation for an exploratory GeNIS E6 pilot. Generated variant is a perturbation input only; it is never used as an alert explanation sample.",
        "code_sha256": {
            "packetization_module": sha256(Path("Framework/e6_packetization.py")),
            "runner": sha256(Path(__file__)),
        },
        "tuple": {"src_ip": args.src_ip, "src_port": args.src_port,
                  "dst_ip": args.dst_ip, "dst_port": args.dst_port,
                  "protocol": "TCP"},
        "requested_time_window": {
            "start_seconds": args.start_seconds,
            "end_seconds": args.end_seconds,
            "tolerance_seconds": args.time_tolerance_seconds,
        },
        "source_pcapng": {"path": str(args.pcapng), "sha256": sha256(args.pcapng)},
        "original_pcap": {"path": str(args.original_pcap),
                          "sha256": sha256(args.original_pcap), **extraction},
        "variant_pcap": {"path": str(args.variant_pcap),
                          "sha256": sha256(args.variant_pcap), **segmentation},
        "operation": "Split each nonempty TCP payload into contiguous sequence ranges. Preserve packet order and payload bytes; recompute IP/TCP checksums; set PSH only on the final segment; leave at least the configured inter-segment gap.",
    }
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
