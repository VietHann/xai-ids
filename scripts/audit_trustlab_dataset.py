#!/usr/bin/env python3
"""Integrity and schema audit for the pinned TRUST Lab dataset release."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import subprocess
import tempfile
import zipfile


COMMIT = "c207488ba85804d74ff82413122e9762b7a4c529"
FEATURE_MAP = {
    "Packet Length Std": "Pkt Len Std",
    "Total Length of Bwd Packet": "TotLen Bwd Pkts",
    "Bwd Packet Length Mean": "Bwd Pkt Len Mean",
    "Bwd Packet Length Max": "Bwd Pkt Len Max",
    "Total Length of Fwd Packet": "TotLen Fwd Pkts",
    "Packet Length Mean": "Pkt Len Mean",
    "Packet Length Max": "Pkt Len Max",
}
USED_CATEGORIES = {
    "API", "Benign", "Bruteforce", "BufferOverflow", "C2Beaconing", "DDoS",
    "DNS", "DoS", "Evasion", "Exfiltration", "Exploitation", "MITM",
    "PortScan", "Slowloris", "TLSSSL", "WebBased",
}
EXPECTED_LABELS = {
    "API": "api", "Benign": "benign", "Bruteforce": "bruteforce",
    "BufferOverflow": "bufferoverflow", "C2Beaconing": "c2beac",
    "DDoS": "ddos", "DNS": "dns", "DoS": "dos", "Evasion": "evasion",
    "Exfiltration": "exfiltracion", "Exploitation": "explotacion",
    "MITM": "mitm", "PortScan": "portscan", "Slowloris": "slowloris",
    "TLSSSL": "tlsssl", "WebBased": "webbased",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha(path: Path) -> str:
    size = path.stat().st_size
    h = hashlib.sha1()
    h.update(f"blob {size}\0".encode())
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv_stream(stream, category: str) -> dict:
    text = io.TextIOWrapper(stream, encoding="utf-8-sig", newline="")
    reader = csv.reader(text)
    header = [value.strip() for value in next(reader)]
    if len(header) != len(set(header)):
        raise ValueError(f"Duplicate column name in {category}")
    required = set(FEATURE_MAP.values()) | {"Label"}
    missing = sorted(required - set(header))
    if missing:
        raise ValueError(f"Required columns missing in {category}: {missing}")
    indexes = [header.index(FEATURE_MAP[name]) for name in FEATURE_MAP]
    label_index = header.index("Label")
    rows = 0
    width_counts: dict[str, int] = {}
    invalid_selected = {name: 0 for name in FEATURE_MAP}
    labels: dict[str, int] = {}
    malformed = 0
    for row in reader:
        if not row:
            continue
        rows += 1
        width = str(len(row))
        width_counts[width] = width_counts.get(width, 0) + 1
        if len(row) != len(header):
            malformed += 1
            continue
        label = row[label_index].strip()
        labels[label] = labels.get(label, 0) + 1
        for source_name, index in zip(FEATURE_MAP, indexes):
            try:
                value = float(row[index])
                if not math.isfinite(value):
                    invalid_selected[source_name] += 1
            except ValueError:
                invalid_selected[source_name] += 1
    return {
        "header_fields": len(header),
        "header": header,
        "selected_feature_headers": [FEATURE_MAP[name] for name in FEATURE_MAP],
        "rows": rows,
        "row_width_counts": width_counts,
        "malformed_rows": malformed,
        "labels": dict(sorted(labels.items())),
        "selected_feature_nonfinite": invalid_selected,
    }


def audit_category(repo: Path, category: str) -> dict:
    root = repo / "Datasets" / category
    if category == "PortScan":
        path = root / "PortScan_recovered.csv.zip"
        data_files = [path]
        if not path.is_file():
            raise FileNotFoundError(path)
        with zipfile.ZipFile(path) as archive:
            bad_member = archive.testzip()
            if bad_member:
                raise ValueError(f"Corrupt ZIP member: {bad_member}")
            csv_members = [
                name for name in archive.namelist()
                if name.endswith(".csv") and not name.startswith("__MACOSX/")
            ]
            if csv_members != ["PortScan_recovered.csv"]:
                raise ValueError(f"Unexpected recovered PortScan members: {csv_members}")
            with archive.open(csv_members[0]) as stream:
                parsed = read_csv_stream(stream, category)
    else:
        data_files = sorted(root.glob("*.csv.gz*"))
        if not data_files:
            raise FileNotFoundError(f"No gzip CSV parts for {category}")
        # The repository splits some gzip streams at arbitrary byte boundaries.
        # Rejoin them in a temporary file, then consume the stream to EOF for CRC.
        with tempfile.TemporaryFile(mode="w+b") as packed:
            for path in data_files:
                with path.open("rb") as source:
                    while True:
                        chunk = source.read(1024 * 1024)
                        if not chunk:
                            break
                        packed.write(chunk)
            packed.seek(0)
            with gzip.GzipFile(fileobj=packed, mode="rb") as stream:
                parsed = read_csv_stream(stream, category)

    hashes = []
    for path in data_files:
        expected = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", f"HEAD:{path.relative_to(repo)}"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        actual = git_blob_sha(path)
        if actual != expected:
            raise ValueError(f"Git blob mismatch for {path}: {actual} != {expected}")
        hashes.append({
            "path": str(path.relative_to(repo)),
            "bytes": path.stat().st_size,
            "git_blob_sha1": actual,
            "sha256": sha256_file(path),
        })
    label_values = {label.casefold() for label in parsed["labels"]}
    return {
        "category": category,
        "expected_label_normalized": EXPECTED_LABELS[category],
        "label_matches_category": label_values == {EXPECTED_LABELS[category]},
        "files": hashes,
        **parsed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    head = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if head != COMMIT:
        raise ValueError(f"Expected TRUST Lab commit {COMMIT}, found {head}")
    categories = sorted(
        path.name for path in (repo / "Datasets").iterdir()
        if path.is_dir() and path.name in USED_CATEGORIES
    )
    if set(categories) != USED_CATEGORIES:
        raise ValueError(f"Expected 16 dataset categories, found {categories}")
    reports = [audit_category(repo, category) for category in categories]
    headers = {tuple(report["header"]) for report in reports}
    result = {
        "source": "trustlabupct/trustlab_dataset",
        "commit": COMMIT,
        "license_reference": "CC BY 4.0 per dataset DOI metadata; research use",
        "features": FEATURE_MAP,
        "category_count": len(categories),
        "common_header_count": len(headers) == 1,
        "selected_feature_schema_consistent": all(
            report["selected_feature_headers"] == reports[0]["selected_feature_headers"]
            for report in reports
        ),
        "all_files_have_expected_single_class_labels": all(
            report["label_matches_category"] for report in reports
        ),
        "all_selected_features_finite": all(
            not any(report["selected_feature_nonfinite"].values())
            for report in reports
        ),
        "categories": reports,
        "total_rows": sum(report["rows"] for report in reports),
        "interpretation": (
            "Input integrity/schema audit only; no model was fit, calibrated, or scored. "
            "PortScan uses the author's recovered ZIP member; the canonical gzip is "
            "excluded because its published copy is truncated."
        ),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "commit": COMMIT,
        "categories": len(categories),
        "total_rows": result["total_rows"],
        "common_header_count": result["common_header_count"],
        "out": str(args.out.resolve()),
    }, indent=2))


if __name__ == "__main__":
    main()
