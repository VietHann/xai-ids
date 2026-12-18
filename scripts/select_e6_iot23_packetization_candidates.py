#!/usr/bin/env python3
"""Freeze a deterministic score-blind candidate pool from an IoT-23 v2 capture."""
from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import math
import re
import sys
from pathlib import Path


PROTOCOL_ID = "e6-iot23-capture7-packetization-v1"
CAPTURE_NAME = "CTU-IoT-Malware-Capture-7-1"
POOL_PER_BINARY_CLASS = 100
MAX_DURATION_SECONDS = 120.0


def _split_header_or_row(line: str) -> list[str]:
    fields = line.rstrip("\r\n").split("\t")
    if fields:
        fields[-1:] = re.split(r"\s{2,}", fields[-1])
    return fields


def _tuple_key(row: dict[str, str]) -> tuple[str, int, str, int, str]:
    src, dst = row["id.orig_h"], row["id.resp_h"]
    sport, dport = int(row["id.orig_p"]), int(row["id.resp_p"])
    proto = row["proto"].strip().lower()
    left, right = sorted(((src, sport), (dst, dport)))
    return left[0], left[1], right[0], right[1], proto


def _selection_identity(row: dict[str, str], protocol_id: str = PROTOCOL_ID) -> str:
    tuple_key = _tuple_key(row)
    return "|".join((
        protocol_id,
        *map(str, tuple_key),
        f"{float(row['ts']):.6f}",
        f"{float(row['duration']):.6f}",
        row["label"].strip(),
        row["detailed-label"].strip(),
    ))


def _read_zeek_rows(path: Path):
    fields = None
    with Path(path).open("r", encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if line.startswith("#fields\t"):
                fields = _split_header_or_row(line[len("#fields\t"):])
                break
        if fields is None:
            raise ValueError("Zeek log has no #fields header")
        # IoT-23 v2 logs use `detailedlabel`; older CTU exports use
        # `det_label`; fixtures and some exports use `detailed-label`.
        fields = ["detailed-label" if field in {"detailedlabel", "det_label"} else field
                  for field in fields]
        required = {"ts", "id.orig_h", "id.orig_p", "id.resp_h", "id.resp_p",
                    "proto", "duration", "orig_bytes", "resp_bytes", "label",
                    "detailed-label"}
        if not required.issubset(fields):
            raise ValueError(f"Zeek log is missing fields: {sorted(required - set(fields))}")
        for line_number, line in enumerate(stream, start=1):
            if not line.strip() or line.startswith("#"):
                continue
            values = _split_header_or_row(line)
            if len(values) != len(fields):
                raise ValueError(
                    f"Zeek row {line_number} has {len(values)} values for {len(fields)} fields"
                )
            yield dict(zip(fields, values))


def select_candidate_pool(zeek_log: Path, *, pool_size: int = POOL_PER_BINARY_CLASS,
                          protocol_id: str = PROTOCOL_ID,
                          capture_name: str = CAPTURE_NAME) -> dict:
    if pool_size < 20:
        raise ValueError("candidate pool must hold at least the 20-flow sample per class")
    heaps: dict[str, list[tuple[int, int, dict]]] = {"Normal": [], "Attack": []}
    counts = {
        "rows_total": 0,
        "rows_labeled": 0,
        "rows_tcp": 0,
        "rows_positive_bytes": 0,
        "rows_duration_eligible": 0,
        "rows_binary_normal": 0,
        "rows_binary_attack": 0,
    }
    # Keep only the first hash-ordered pool_size rows per class in memory.
    # IoT-23 v2 logs can contain millions of rows; retaining every eligible
    # Python dictionary would need several times the log size in RAM.
    serial = 0
    for row in _read_zeek_rows(zeek_log):
        counts["rows_total"] += 1
        coarse = row["label"].strip()
        detailed = row["detailed-label"].strip()
        if coarse not in {"Benign", "Malicious"}:
            continue
        counts["rows_labeled"] += 1
        if row["proto"].strip().lower() != "tcp":
            continue
        counts["rows_tcp"] += 1
        try:
            start, duration = float(row["ts"]), float(row["duration"])
            orig_bytes = int(row["orig_bytes"]) if row["orig_bytes"] not in {"-", ""} else 0
            resp_bytes = int(row["resp_bytes"]) if row["resp_bytes"] not in {"-", ""} else 0
            tuple_key = _tuple_key(row)
        except (TypeError, ValueError, OverflowError):
            continue
        if not all(math.isfinite(x) for x in (start, duration)):
            continue
        if orig_bytes + resp_bytes <= 0:
            continue
        counts["rows_positive_bytes"] += 1
        if not 0 < duration <= MAX_DURATION_SECONDS:
            continue
        counts["rows_duration_eligible"] += 1
        binary = "Normal" if coarse == "Benign" else "Attack"
        counts["rows_binary_normal" if binary == "Normal" else "rows_binary_attack"] += 1
        identity = _selection_identity(row, protocol_id)
        key_hash = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        candidate = {
            "selection_key_sha256": key_hash,
            "binary_label": binary,
            "publisher_label": coarse,
            "detailed_label": detailed,
            "tuple": {
                "src_ip": row["id.orig_h"], "src_port": int(row["id.orig_p"]),
                "dst_ip": row["id.resp_h"], "dst_port": int(row["id.resp_p"]),
                "protocol": "TCP",
            },
            "flow_start_seconds": start,
            "flow_duration_seconds": duration,
            "orig_bytes": orig_bytes,
            "resp_bytes": resp_bytes,
            "zeek_uid": row["uid"],
        }
        serial += 1
        hash_int = int(key_hash, 16)
        heap = heaps[binary]
        item = (-hash_int, serial, (tuple_key, candidate))
        if len(heap) < pool_size:
            heapq.heappush(heap, item)
        elif hash_int < -heap[0][0]:
            heapq.heapreplace(heap, item)

    # The candidate pool is defined first by the frozen hash ordering; reject
    # overlapping tuple/time candidates inside that pool without backfilling.
    candidates = [
        (tuple_key, binary, candidate)
        for binary, heap in heaps.items()
        for _neg_hash, _serial, (tuple_key, candidate) in heap
    ]
    by_tuple: dict[tuple[str, int, str, int, str], list[dict]] = {}
    for tuple_key, _binary, candidate in candidates:
        by_tuple.setdefault(tuple_key, []).append(candidate)
    ambiguous_candidate_ids: set[str] = set()
    for rows in by_tuple.values():
        rows.sort(key=lambda row: row["flow_start_seconds"])
        component_end = -math.inf
        component_ids: list[str] = []
        for row in rows:
            start = row["flow_start_seconds"] - 1.01
            end = row["flow_start_seconds"] + row["flow_duration_seconds"] + 1.51
            if component_ids and start < component_end:
                component_ids.append(row["selection_key_sha256"])
                component_end = max(component_end, end)
                continue
            if len(component_ids) > 1:
                ambiguous_candidate_ids.update(component_ids)
            component_end = end
            component_ids = [row["selection_key_sha256"]]
        if len(component_ids) > 1:
            ambiguous_candidate_ids.update(component_ids)
    duplicate_rows = sum(
        1 for _tuple_key, _binary, candidate in candidates
        if candidate["selection_key_sha256"] in ambiguous_candidate_ids
    )
    pools = {}
    for binary, heap in heaps.items():
        rows = [entry[2][1] for entry in heap
                if entry[2][1]["selection_key_sha256"] not in ambiguous_candidate_ids]
        rows.sort(key=lambda row: row["selection_key_sha256"])
        pools[binary] = rows
    status = (
        "candidate_pool_frozen_before_model_scoring"
        if min(map(len, pools.values())) >= 20
        else "preflight_failed_insufficient_candidate_support"
    )
    return {
        "schema_version": 1,
        "status": status,
        "protocol_id": protocol_id,
        "dataset": capture_name,
        "source": {"zeek_log": str(zeek_log), "sha256": _sha256(zeek_log)},
        "selection_rule": (
            "TCP, positive orig_bytes+resp_bytes, duration in (0,120]s; Normal iff coarse label is Benign, "
            "otherwise Attack; retain detailed-label; SHA-256 order over protocol id, canonical tuple, "
            "timestamp/duration to microseconds, and coarse/detailed labels; take the first pool_size per "
            "class, then exclude overlapping same-tuple extraction windows inside that pool without backfill. "
            "No scores or model predictions are read."
        ),
        "pool_size_per_binary_class": pool_size,
        "counts": {**counts, "ambiguous_tuple_time_candidates_excluded": duplicate_rows},
        "candidates_by_binary_label": pools,
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zeek-log", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol-id", default=PROTOCOL_ID)
    parser.add_argument("--capture-name", default=CAPTURE_NAME)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite candidate manifest: {args.output}")
    manifest = select_candidate_pool(args.zeek_log, protocol_id=args.protocol_id,
                                     capture_name=args.capture_name)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(json.dumps({"output": str(args.output), "counts": manifest["counts"],
                      "status": manifest["status"],
                      "pool_sizes": {key: len(value) for key, value in
                                     manifest["candidates_by_binary_label"].items()}}, indent=2))
    if manifest["status"] != "candidate_pool_frozen_before_model_scoring":
        sys.exit(2)


if __name__ == "__main__":
    main()
