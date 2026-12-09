"""Stream an archived public NetFlow benchmark and report only aggregate diagnostics."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd

from simargl_preprocessing import TOP_FEATURES

MEMBERS = tuple(f"dataset-part{i}.csv" for i in range(1, 5))
LABELS = {
    "Normal flow": "Normal",
    "Denial of Service R-U-Dead-Yet": "Denial of Service",
    "Denial of Service Slowloris": "Denial of Service",
    "SYN Scan - aggressive": "Port Scanning",
    "XMAS Scan": "Port Scanning",
    "NULL Scan": "Port Scanning",
    "FIN Scan": "Port Scanning",
    "UDP Scan": "Port Scanning",
}
CLASSES = tuple(dict.fromkeys(LABELS.values()))
NUMERIC = [c for c in TOP_FEATURES if c != "PROTOCOL_MAP"]
AUX = ["FLOW_START_SEC", "FIRST_SWITCHED", "FLOW_ID", "TOTAL_FLOWS_EXP"]
POLICY_TRAIN, POLICY_VAL, POLICY_TEST = MEMBERS[:2], MEMBERS[2], MEMBERS[3]


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def date_range(t):
    if t is None:
        return None
    return [pd.Timestamp(int(x), unit="s", tz="UTC").date().isoformat() for x in t]


def merge_counts(parts):
    """Aggregate multiplicity per compact 64-bit fingerprint."""
    if not parts:
        return np.empty(0, dtype=np.uint64), np.empty(0, dtype=np.int64)
    h, n = (np.concatenate(a) for a in zip(*parts))
    keys, inv = np.unique(h, return_inverse=True)
    return keys, np.bincount(inv, weights=n).astype(np.int64)


def measure_member(z, member, chunk_rows):
    with z.open(member) as raw:
        header = next(csv.reader([raw.readline().decode("utf-8-sig")]))
    cols = [*TOP_FEATURES, *AUX, "LABEL"]
    if len(set(header)) != len(header) or not set(cols) <= set(header):
        raise ValueError(f"Missing or duplicate schema columns in {member}")
    raw_labels, proto, nonfinite, na_numeric = (Counter() for _ in range(4))
    good_labels = Counter()
    time_range, time_days, times_invalid = None, Counter(), 0
    aliases = {name: {"joint_valid": 0, "equal": 0} for name in ("flow_id_total", "start_first")}
    slices = {kind: [] for kind in CLASSES}
    rows = clean_rows = proto_missing = 0
    with z.open(member) as raw:
        for chunk in pd.read_csv(raw, usecols=cols, chunksize=chunk_rows,
                                 dtype={"LABEL": "string", "PROTOCOL_MAP": "string"}, low_memory=False):
            rows += len(chunk)
            labels = chunk["LABEL"].fillna("<missing>").str.strip()
            raw_labels.update(labels.value_counts().to_dict())
            mapped = labels.map(LABELS)
            if mapped.isna().any():
                raise ValueError(f"Unmapped or missing raw label in {member}; refusing default Normal")
            protocol = chunk["PROTOCOL_MAP"].fillna("").str.strip()
            proto_missing += int(protocol.eq("").sum())
            proto.update(protocol[protocol.ne("")].value_counts().to_dict())
            num = chunk[NUMERIC].apply(pd.to_numeric, errors="coerce")
            na_numeric.update({c: int(num[c].isna().sum()) for c in NUMERIC})
            with np.errstate(over="ignore", invalid="ignore"):
                x = num.to_numpy(dtype=np.float32)
            finite = np.isfinite(x)
            nonfinite.update(dict(zip(NUMERIC, (~finite).sum(axis=0).tolist())))
            good = finite.all(axis=1) & protocol.ne("").to_numpy()
            clean_rows += int(good.sum())
            good_labels.update(mapped[good].value_counts().to_dict())
            t = pd.to_numeric(chunk["FLOW_START_SEC"], errors="coerce").to_numpy(dtype=np.float64)
            time_ok = np.isfinite(t) & (t >= 946684800) & (t < 4102444800) & (t == np.floor(t))
            times_invalid += int((~time_ok).sum())
            if time_ok.any():
                v = t[time_ok].astype(np.int64)
                lo, hi = int(v.min()), int(v.max())
                time_range = [lo, hi] if time_range is None else [min(lo, time_range[0]), max(hi, time_range[1])]
                days, cnt = np.unique(v // 86400, return_counts=True)
                time_days.update(dict(zip(days.tolist(), cnt.tolist())))
            for tag, a, b in (("flow_id_total", "FLOW_ID", "TOTAL_FLOWS_EXP"),
                              ("start_first", "FLOW_START_SEC", "FIRST_SWITCHED")):
                lhs = pd.to_numeric(chunk[a], errors="coerce").to_numpy(dtype=np.float64)
                rhs = pd.to_numeric(chunk[b], errors="coerce").to_numpy(dtype=np.float64)
                joint = np.isfinite(lhs) & np.isfinite(rhs)
                aliases[tag]["joint_valid"] += int(joint.sum())
                aliases[tag]["equal"] += int((joint & (lhs == rhs)).sum())
            vectors = pd.DataFrame(x[good], columns=NUMERIC)
            # Positive and negative IEEE zero are numerically the same input.
            vectors = vectors.mask(vectors.eq(0), np.float32(0))
            vectors["PROTOCOL_MAP"] = protocol[good].to_numpy(dtype=object)
            fingerprint = pd.util.hash_pandas_object(vectors, index=False).to_numpy()
            kept_labels = mapped[good].to_numpy()
            for kind in CLASSES:
                h = fingerprint[kept_labels == kind]
                if h.size:
                    slices[kind].append(np.unique(h, return_counts=True))
    if rows != sum(raw_labels.values()) or clean_rows != sum(good_labels.values()):
        raise ValueError("Row accounting does not reconcile")
    merged = {kind: merge_counts(parts) for kind, parts in slices.items()}
    stats = {
        "header": header, "raw_rows": rows, "raw_label_counts": dict(raw_labels),
        "n_top_usable": clean_rows, "top_usable_by_class": dict(good_labels),
        "numeric_missing_or_non_numeric": dict(na_numeric), "numeric_nonfinite_float32": dict(nonfinite),
        "protocol_missing": proto_missing, "protocol_counts": dict(proto), "flow_start_invalid": times_invalid,
        "flow_start_utc_range": date_range(time_range),
        "flow_start_utc_days": {date_range([d * 86400])[0]: n for d, n in sorted(time_days.items())},
        "identifier_time_aliases": aliases,
        "unique_top_by_class": {kind: len(v[0]) for kind, v in merged.items()},
    }
    return stats, merged


def compare_sets(parts):
    # New vector membership is label-blind, as required to avoid the same model input crossing splits.
    all_vectors = {member: np.unique(np.concatenate([v[0] for v in groups.values()]))
                   for member, groups in parts.items()}
    answers = {}
    seen = np.union1d(*(all_vectors[name] for name in POLICY_TRAIN))
    for split, member in (("validation", POLICY_VAL), ("test", POLICY_TEST)):
        per_class = {}
        for kind, (hashes, counts) in parts[member].items():
            overlap = np.isin(hashes, seen)
            per_class[kind] = {
                "unique_same_label_vectors": len(hashes), "raw_rows": int(counts.sum()),
                "unique_vectors_seen_in_earlier_splits": int(overlap.sum()),
                "raw_rows_with_earlier_vector": int(counts[overlap].sum()),
                "remaining_unique_same_label_vectors": int((~overlap).sum()),
            }
        answers[split] = {"member": member, "by_class": per_class}
        seen = np.union1d(seen, all_vectors[member])
    return {"train_members": list(POLICY_TRAIN),
            "validation": answers["validation"], "test": answers["test"]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--work", required=True, type=Path, help="Local checkpoints; never publish vector fingerprints")
    p.add_argument("--chunk-rows", type=int, default=250_000)
    a = p.parse_args()
    if a.chunk_rows <= 0:
        p.error("--chunk-rows must be positive")
    with a.archive.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    provenance = {"archive_sha256": sha, "chunk_rows": a.chunk_rows, "pandas": pd.__version__,
                  "numpy": np.__version__, "audit_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    a.work.mkdir(parents=True, exist_ok=True)
    manifest = a.work / "manifest.json"
    if manifest.exists():
        if json.loads(manifest.read_text(encoding="utf-8")) != provenance:
            p.error("Checkpoint input or scanner fingerprint differs")
    else:
        write_json(manifest, provenance)
    reports, parts = {}, {}
    with zipfile.ZipFile(a.archive) as z:
        if sorted(n for n in z.namelist() if n.lower().endswith(".csv")) != list(MEMBERS):
            p.error("Expected exactly four named CSV members")
        for member in MEMBERS:
            marker = a.work / f"{member}.json"
            data = a.work / f"{member}.npz"
            if marker.exists():
                stats = json.loads(marker.read_text(encoding="utf-8"))
                with np.load(data, allow_pickle=False) as f:
                    group = {k: (f[f"h{i}"], f[f"n{i}"]) for i, k in enumerate(CLASSES)}
            else:
                print(f"Scanning {member}", flush=True)
                stats, group = measure_member(z, member, a.chunk_rows)
                tmp = data.with_suffix(".tmp.npz")
                np.savez(tmp, **{f"{a}{i}": arr for i, kind in enumerate(CLASSES)
                                 for a, arr in zip(("h", "n"), group[kind])})
                tmp.replace(data)
                write_json(marker, stats)
            reports[member], parts[member] = stats, group
            print(f"{member}: {stats['raw_rows']:,} rows, {stats['n_top_usable']:,} usable", flush=True)
    if any(r["header"] != reports[MEMBERS[0]]["header"] for r in reports.values()):
        p.error("Archive members differ in ordered schema")
    all_rows = sum(r["raw_rows"] for r in reports.values())
    a.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(a.out, {"provenance": provenance, "raw_rows": all_rows, "top_features": TOP_FEATURES,
                       "mapping": LABELS, "parts": reports, "forward_file_split": compare_sets(parts)})


if __name__ == "__main__":
    main()
