#!/usr/bin/env python3
"""Create a Scapy read/write control without changing GeNIS packet records."""
from __future__ import annotations

import argparse
from pathlib import Path

from scapy.utils import PcapReader, PcapWriter


def roundtrip_directory(input_dir: Path, output_dir: Path) -> int:
    inputs = sorted(Path(input_dir).glob("*.pcap"))
    if not inputs:
        raise ValueError(f"no PCAP files found in {input_dir}")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for source in inputs:
        destination = output_dir / source.name
        with PcapReader(str(source)) as reader, PcapWriter(
            str(destination), linktype=1, sync=True
        ) as writer:
            for packet in reader:
                writer.write(packet)
    return len(inputs)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    count = roundtrip_directory(args.input_dir, args.output_dir)
    print(f"roundtripped {count} PCAP files without packet mutation")


if __name__ == "__main__":
    main()
