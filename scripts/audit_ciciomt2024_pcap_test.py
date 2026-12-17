#!/usr/bin/env python3
"""Create a hash-only inventory of official CICIoMT2024 Wi-Fi/MQTT test PCAPs."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform


EXPECTED_FAMILIES = ("DDoS", "DoS", "Recon", "MQTT", "Spoofing")
PCAP_MAGICS = {
    bytes.fromhex(value) for value in (
        "d4c3b2a1", "a1b2c3d4", "4d3cb2a1", "a1b23c4d", "0a0d0d0a",
    )
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _family(filename: str) -> str:
    stem = Path(filename).name
    lower = stem.casefold()
    if lower.endswith(".pcapng"):
        lower = lower[:-7]
    elif lower.endswith(".pcap"):
        lower = lower[:-5]
    if lower.endswith("_test"):
        lower = lower[:-5]
    if lower in {"benign", "normal"}:
        return "Benign"
    for prefix, family in (
        ("tcp_ip-ddos-", "DDoS"),
        ("tcp_ip-dos-", "DoS"),
        ("recon-", "Recon"),
        ("mqtt-", "MQTT"),
        ("arp_spoofing", "Spoofing"),
    ):
        if lower.startswith(prefix):
            return family
    raise ValueError(f"Unrecognized CICIoMT2024 test capture name: {filename}")


def inventory(root: Path) -> dict:
    root = Path(root).expanduser()
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"PCAP test root must be a real directory: {root}")
    root = root.resolve()
    if "test" not in {part.casefold() for part in root.parts}:
        raise ValueError("Input root must be inside the official test partition")
    if "train" in {part.casefold() for part in root.parts}:
        raise ValueError("Training partition is not an allowed input")

    paths = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Symlink in PCAP test tree: {path.relative_to(root)}")
        if path.is_dir():
            continue
        if not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError(f"Unsafe or special file in PCAP test tree: {path.relative_to(root)}")
        if path.suffix.casefold() in {".pcap", ".pcapng"}:
            paths.append(path)
    if not paths:
        raise ValueError("No PCAP or PCAPNG captures found in the test partition")

    captures = []
    details = {"Benign": 0, **{family: 0 for family in EXPECTED_FAMILIES}}
    seen_names = set()
    for path in paths:
        relative = path.relative_to(root).as_posix()
        if "train" in {part.casefold() for part in Path(relative).parts}:
            raise ValueError(f"Training capture found under the test root: {relative}")
        if path.name.casefold() in seen_names:
            raise ValueError(f"Duplicate capture basename: {path.name}")
        seen_names.add(path.name.casefold())
        if path.stat().st_size < 4:
            raise ValueError(f"Capture is empty or truncated: {relative}")
        with path.open("rb") as stream:
            magic = stream.read(4)
        if magic not in PCAP_MAGICS:
            raise ValueError(f"Unrecognized PCAP/PCAPNG magic: {relative}")
        family = _family(path.name)
        details[family] += 1
        captures.append({
            "relative_path": relative,
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
            "label": "Benign" if family == "Benign" else "Malicious",
            "attack_family": family,
        })

    missing = [family for family, count in details.items() if count == 0]
    if missing:
        raise ValueError("Test PCAP inventory is missing required classes: " + ", ".join(missing))
    return {
        "schema_version": 1,
        "status": "preflighted_official_ciciomt2024_test_pcap_inventory",
        "dataset": "CICIoMT2024 official Wi-Fi/MQTT test PCAP partition",
        "source": "https://www.unb.ca/cic/datasets/iomt-dataset-2024.html",
        "scope": (
            "Hash-only inventory. Capture labels are inferred from the official scenario-specific "
            "PCAP filename. This does not inspect packets, extract features, verify traffic-level "
            "label purity, or score a model."
        ),
        "capture_count": len(captures),
        "capture_counts_by_family": details,
        "captures": captures,
        "runtime": {"python": platform.python_version()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pcap-test-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = inventory(args.pcap_test_root)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite preflight receipt: {args.out}")
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")
    print(json.dumps({"capture_count": result["capture_count"],
                      "capture_counts_by_family": result["capture_counts_by_family"],
                      "out": str(args.out)}, sort_keys=True))


if __name__ == "__main__":
    main()
