#!/usr/bin/env python3
"""Generate isolated, deterministic DNS-like benign and burst-test PCAPs.

The captures use documentation-only IP addresses and are never transmitted.
Labels are attached by generator flow key, not inferred from model scores.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import random
import socket
import struct


SRC_IP = "192.0.2.10"
DST_IP = "192.0.2.53"
SRC_MAC = bytes.fromhex("020000000010")
DST_MAC = bytes.fromhex("020000000053")
BASE_TIME = 1_700_000_000


def checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\0"
    words = struct.unpack(f"!{len(data) // 2}H", data)
    total = sum(words)
    total = (total & 0xffff) + (total >> 16)
    total = (total & 0xffff) + (total >> 16)
    return (~total) & 0xffff


def dns_name(name: str) -> bytes:
    return b"".join(bytes([len(part)]) + part.encode("ascii") for part in name.split(".")) + b"\0"


def dns_message(flow_id: str, seq: int, answer: bool) -> bytes:
    ident = (sum(flow_id.encode()) + seq) & 0xffff
    qname = f"q{flow_id}.{seq}.test"
    question = dns_name(qname) + struct.pack("!HH", 1, 1)
    if not answer:
        return struct.pack("!HHHHHH", ident, 0x0100, 1, 0, 0, 0) + question
    resource = b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 60, 4) + bytes((198, 51, 100, 1))
    return struct.pack("!HHHHHH", ident, 0x8180, 1, 1, 0, 0) + question + resource


def udp_packet(src_ip: str, dst_ip: str, sport: int, dport: int, payload: bytes,
               ident: int, reverse: bool = False) -> bytes:
    udp = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0) + payload
    src = socket.inet_aton(src_ip)
    dst = socket.inet_aton(dst_ip)
    ip0 = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), ident & 0xffff,
                      0x4000, 64, 17, 0, src, dst)
    ip_sum = checksum(ip0)
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), ident & 0xffff,
                     0x4000, 64, 17, ip_sum, src, dst)
    eth = DST_MAC + SRC_MAC if reverse else SRC_MAC + DST_MAC
    return eth + b"\x08\x00" + ip + udp


def pcap_record(packet: bytes, timestamp: float) -> bytes:
    seconds = int(timestamp)
    micros = int(round((timestamp - seconds) * 1_000_000))
    if micros >= 1_000_000:
        seconds, micros = seconds + 1, micros - 1_000_000
    return struct.pack("<IIII", seconds, micros, len(packet), len(packet)) + packet


def make_flow(flow_id: str, sport: int, label: str, n_queries: int,
              interval: float, start: float, variant: str) -> list[tuple[float, bytes]]:
    packets = []
    response_delay = min(interval * 0.25, 0.001)
    for i in range(n_queries):
        sent = start + i * interval
        query = dns_message(flow_id, i, answer=False)
        response = dns_message(flow_id, i, answer=True)
        packets.append((sent, udp_packet(SRC_IP, DST_IP, sport, 53, query, i)))
        packets.append((sent + response_delay,
                        udp_packet(DST_IP, SRC_IP, 53, sport, response, i, reverse=True)))
    return packets


def write_capture(path: Path, flows: list[dict]) -> None:
    packets = []
    for flow in flows:
        packets.extend(make_flow(**flow))
    packets.sort(key=lambda item: item[0])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as out:
        out.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
        for timestamp, packet in packets:
            out.write(pcap_record(packet, timestamp))


def build_flows(seed: int, per_class: tuple[int, int, int]) -> tuple[dict[str, list[dict]], list[dict]]:
    rng = random.Random(seed)
    splits: dict[str, list[dict]] = {name: [] for name in ("train", "validation", "test", "perturbed")}
    labels: list[dict] = []
    port_base = {"train": 20000, "validation": 24000, "test": 28000}
    for split, count in zip(("train", "validation", "test"), per_class):
        start_time = float(BASE_TIME + (0 if split == "train" else 10000 if split == "validation" else 20000))
        for label, label_code, sport_offset in (("BENIGN", "benign", 0), ("DNS_BURST", "attack", 2000)):
            for i in range(count):
                flow_id = f"{split}-{label_code}-{i:04d}"
                sport = port_base[split] + sport_offset + i
                if label == "BENIGN":
                    n_queries = rng.randint(4, 8)
                    interval = rng.uniform(0.25, 0.45)
                else:
                    n_queries = 64
                    interval = rng.uniform(0.0044, 0.0050)
                flow = {"flow_id": flow_id, "sport": sport, "label": label,
                        "n_queries": n_queries, "interval": interval,
                        "start": start_time + i * 3.0, "variant": "original"}
                splits[split].append(flow)
                labels.append({"split": split, "flow_id": flow_id, "sport": sport,
                               "label": label, "variant": "original", "n_queries": n_queries,
                               "interval_seconds": f"{interval:.9f}"})
                if split == "test" and label == "DNS_BURST":
                    variants = (("cadence_90pct", 64, interval * 0.90),
                                ("cadence_110pct", 64, interval * 1.10),
                                ("volume_56", 56, interval * 1.10))
                    for vi, (name, n_var, iat_var) in enumerate(variants):
                        var_id = f"{flow_id}-{name}"
                        var_sport = 40000 + i * 3 + vi
                        var_flow = {"flow_id": var_id, "sport": var_sport, "label": label,
                                    "n_queries": n_var, "interval": iat_var,
                                    "start": start_time + 50000 + i * 3.0, "variant": name}
                        splits["perturbed"].append(var_flow)
                        labels.append({"split": "perturbed", "flow_id": var_id,
                                       "sport": var_sport, "label": label, "variant": name,
                                       "n_queries": n_var, "interval_seconds": f"{iat_var:.9f}"})
    return splits, labels


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--per-class", type=int, nargs=3, default=(60, 20, 20),
                        metavar=("TRAIN", "VALIDATION", "TEST"))
    args = parser.parse_args()
    if any(n <= 0 for n in args.per_class):
        parser.error("all split sizes must be positive")
    splits, labels = build_flows(args.seed, tuple(args.per_class))
    for split, flows in splits.items():
        write_capture(args.out_dir / "pcap" / f"{split}.pcap", flows)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / "labels.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(labels[0]))
        writer.writeheader()
        writer.writerows(labels)
    print(f"seed={args.seed}; split_flows=" + ",".join(f"{k}:{len(v)}" for k, v in splits.items()))
    print(f"label_rows={len(labels)}; pcap_dir={args.out_dir / 'pcap'}")


if __name__ == "__main__":
    main()
