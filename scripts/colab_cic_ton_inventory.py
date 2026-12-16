"""Inventory-only audit for the verified UQ CIC-ToN-IoT archive; performs no model scoring."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

CSV = Path("/content/cic-ton-iot.csv")
EXPECTED_CSV_SHA256 = "545ce5ea0554c4dd7998df8bf2e84cd5a4139a4bff8af8b0f3b6a459d50610ba"
FEATURES = ["Pkt Len Std", "TotLen Bwd Pkts", "Bwd Pkt Len Mean", "Bwd Pkt Len Max",
            "TotLen Fwd Pkts", "Pkt Len Mean", "Pkt Len Max"]
KNOWN = {name.casefold(): name for name in
         ("Benign", "Backdoor", "DoS", "DDoS", "Injection", "MITM", "Password", "Ransomware", "Scanning", "XSS")}

digest = hashlib.sha256()
with CSV.open("rb") as stream:
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)

rows = benign = attack = 0
counts: dict[str, int] = {}
unknown: set[str] = set()
for chunk in pd.read_csv(CSV, usecols=FEATURES + ["Label", "Attack"], chunksize=100000,
                         float_precision="round_trip"):
    raw = chunk["Attack"].astype(str).str.strip().to_numpy()
    canonical = np.asarray([KNOWN.get(label.casefold(), label) for label in raw], dtype=object)
    labels = pd.to_numeric(chunk["Label"], errors="raise").to_numpy()
    if not np.isfinite(labels).all() or not np.isin(labels, [0, 1]).all():
        raise ValueError("Invalid numeric Label values")
    binary = labels.astype(np.uint8)
    if not np.array_equal(binary, (np.char.lower(canonical.astype(str)) != "benign").astype(np.uint8)):
        raise ValueError("Label and Attack disagree")
    values = chunk[FEATURES].apply(pd.to_numeric, errors="raise").to_numpy(dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError("Non-finite pre-registered features")
    names, amounts = np.unique(canonical, return_counts=True)
    for name, amount in zip(names.tolist(), amounts.tolist()):
        if name not in KNOWN.values():
            unknown.add(name)
        counts[name] = counts.get(name, 0) + int(amount)
    rows += len(chunk)
    benign += int((binary == 0).sum())
    attack += int((binary == 1).sum())

result = {"rows": rows, "benign": benign, "attack": attack, "class_counts": counts,
          "unknown_labels": sorted(unknown), "csv_sha256": digest.hexdigest(),
          "inventory_only_no_model_scores": True}
print(json.dumps(result, indent=2, sort_keys=True))
if unknown:
    raise ValueError(f"Unknown CIC-ToN-IoT labels: {sorted(unknown)}")
if digest.hexdigest() != EXPECTED_CSV_SHA256:
    raise ValueError("Extracted CIC-ToN-IoT CSV hash differs from the locked preflight receipt")
