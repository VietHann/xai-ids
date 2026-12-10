"""Frozen offline 2017→2018 Stage 1 diagnostic on the CNS2022 improved CSV archives."""
import argparse
import csv
import io
import json
import math
import os
from pathlib import Path
import platform
import tempfile
import time
from zipfile import ZipFile

import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn

from threshold_audit import file_sha256, select_threshold

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "cic_improved_manifest.json"
FEATURES = ["Packet Length Std", "Total Length of Bwd Packet", "Bwd Packet Length Mean",
            "Bwd Packet Length Max", "Total Length of Fwd Packet", "Packet Length Mean",
            "Packet Length Max"]
TRAIN = ("monday.csv", "tuesday.csv", "wednesday.csv", "thursday.csv")
VALID = "friday.csv"
PARAMS = dict(n_estimators=1000, class_weight="balanced", random_state=42,
              verbosity=-1, n_jobs=2, deterministic=True, force_col_wise=True)
SLICES = ("all", "without_attempted", "unseen_in_2017")
COUNTS = ("tn", "fp", "fn", "tp")


def digest(path):
    return file_sha256(path)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def output(path, data):
    """Publish a finished object only; never overwrite an earlier report or lock."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False,
                                     encoding="utf-8") as f:
        tmp = Path(f.name)
        try:
            json.dump(data, f, allow_nan=False, indent=2, sort_keys=True)
            f.write("\n"); f.flush(); os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def recipe():
    return {"version": 1, "features": FEATURES, "seed": 42, "parameters": PARAMS,
            "train": list(TRAIN), "validation": VALID, "validation_budget": 0.01,
            "score_rule": "p >= cutoff; lowest observed eligible validation score",
            "early_stopping_rounds": 50, "metric": "binary_logloss",
            "preprocessing": "raw float64 in manifest order; no scaling/resampling",
            "labels": "BENIGN and attempted are normal; allowlisted others attack",
            "manifest_sha256": digest(MANIFEST), "runner_sha256": digest(Path(__file__)),
            "threshold_code_sha256": digest(HERE / "threshold_audit.py"),
            "versions": {"python": platform.python_version(), "numpy": np.__version__,
                         "pandas": pd.__version__, "sklearn": sklearn.__version__,
                         "lightgbm": lgb.__version__}}


def verify_directory(z, members):
    infos = z.infolist()
    if len(infos) != len(members) or set(z.namelist()) != set(members):
        raise ValueError("ZIP member names/count differ from pinned manifest")
    for i in infos:
        m = members[i.filename]
        if (f"{i.CRC:08x}", i.file_size, i.compress_size) != (
                m["crc32"], m["bytes"], m["compressed_bytes"]):
            raise ValueError(f"ZIP metadata mismatch: {i.filename}")


def frames(z, name, year, spec, chunksize):
    """Yield validated blocks; verify EOF/CRC, row and label counts on exhaustion."""
    m = spec[year][name]
    allowed = spec["labels"][year]
    rows = benign = attempted = 0
    with z.open(name) as stream, io.TextIOWrapper(stream, encoding="utf-8-sig", newline="") as f:
        header = [v.strip() for v in next(csv.reader(f))]
        if header != spec["csv_columns"] or len(header) != len(set(header)):
            raise ValueError(f"Unexpected CSV schema: {name}")
        for block in pd.read_csv(f, names=header, usecols=FEATURES + ["Label", "Attempted Category"],
                                 chunksize=chunksize, float_precision="round_trip"):
            x = block[FEATURES].to_numpy(dtype=np.float64)
            labels = block["Label"].str.strip()
            category = pd.to_numeric(block["Attempted Category"], errors="raise").to_numpy()
            if (not np.isfinite(x).all() or not labels.isin(allowed).all()
                    or not np.isfinite(category).all() or (category < -1).any()
                    or (category != np.floor(category)).any()):
                raise ValueError(f"Unknown label, invalid category or feature: {name}")
            att = category >= 0
            if not np.array_equal(att, labels.str.endswith(" - Attempted").to_numpy()):
                raise ValueError(f"Inconsistent Attempted category: {name}")
            base = labels.eq("BENIGN").to_numpy()
            y = (~(base | att)).astype(np.uint8)
            rows += len(y); benign += int(base.sum()); attempted += int(att.sum())
            yield x, y, att
        if f.read(1):
            raise ValueError(f"Member not consumed: {name}")
    if (rows, benign, attempted) != (m["rows"], m["benign"], m["attempted"]):
        raise ValueError(f"Row/class support differs from manifest: {name}")


def keys(x):
    # Exact seven-dimensional IEEE float64 vectors, not lossy single-column hashes.
    a = np.array(x, dtype="<f8", copy=True, order="C")
    a[a == 0] = 0  # -0 == +0
    return a.view(dtype=np.dtype((np.void, 8 * len(FEATURES)))).ravel()


def source_index(x, y):
    k, inv = np.unique(keys(x), return_inverse=True)
    bits = np.zeros(len(k), dtype=np.uint8)
    np.bitwise_or.at(bits, inv, 1 << y)  # 1=normal, 2=attack, 3=both
    return k, bits


def lookup(k, bits, x):
    q = keys(x)
    i = np.searchsorted(k, q).clip(0, len(k)-1)
    return np.where(k[i] == q, bits[i], 0)


def confusion(y, alert):
    return np.bincount(y.astype(np.intp) * 2 + alert.astype(np.intp), minlength=4)


def metrics(count):
    tn, fp, fn, tp = (int(n) for n in count)
    return dict(zip(COUNTS, (tn, fp, fn, tp)), normal=tn+fp, attack=fn+tp,
                fpr=fp/(tn+fp) if tn+fp else None, fnr=fn/(tp+fn) if tp+fn else None)


def calibrate(archive, bundle, chunksize=65000):
    spec = read(MANIFEST)
    if digest(archive) != spec["train_zip_sha256"]:
        raise ValueError("2017 archive SHA-256 mismatch")
    bundle = Path(bundle)
    if bundle.exists():
        raise FileExistsError(f"Refusing to replace a frozen bundle: {bundle}")
    blocks, targets = [], []
    with ZipFile(archive) as z:
        verify_directory(z, spec["2017"])
        split = 0
        for name in (*TRAIN, VALID):
            for x, y, _ in frames(z, name, "2017", spec, chunksize):
                blocks.append(x); targets.append(y)
                if name != VALID:
                    split += len(y)
    x = np.concatenate(blocks); y = np.concatenate(targets); del blocks, targets
    xt, xv, yt, yv = x[:split], x[split:], y[:split], y[split:]
    if any(set(np.unique(a)) != {0, 1} for a in (yt, yv)):
        raise ValueError("Both classes required on each 2017 partition")
    start = time.perf_counter()
    model = lgb.LGBMClassifier(**PARAMS)
    model.fit(xt, yt, eval_set=[(xv, yv)], eval_metric="binary_logloss",
              callbacks=[lgb.early_stopping(50, verbose=False)])
    k, bits = source_index(x, y)
    # Persist native LightGBM text; calibrate on the same reloaded booster used at test.
    with tempfile.TemporaryDirectory(dir=bundle.parent) as work:
        stage = Path(work) / "bundle"; stage.mkdir()
        model.booster_.save_model(str(stage/"model.txt"), num_iteration=model.best_iteration_)
        booster = lgb.Booster(model_file=str(stage/"model.txt"))
        pv = booster.predict(xv, num_threads=2)
        cutoff = select_threshold(yv, pv, 0.01)
        np.save(stage/"keys.npy", k, allow_pickle=False)
        np.save(stage/"label_bits.npy", bits, allow_pickle=False)
        lock = {"recipe": recipe(), "training_zip_sha256": spec["train_zip_sha256"],
                "input_days": spec["2017"], "best_iteration": int(model.best_iteration_),
                "training_rows": split, "training_attacks": int(yt.sum()),
                "validation_rows": len(yv), "cutoff": cutoff, "fit_and_index_seconds": time.perf_counter()-start,
                "validation": metrics(confusion(yv, pv >= cutoff["threshold"])),
                "source_unique_vectors": len(k), "source_vectors_with_both_labels": int((bits == 3).sum()),
                "files_sha256": {n: digest(stage/n) for n in ("model.txt","keys.npy","label_bits.npy")}}
        output(stage/"lock.json", lock)
        stage.rename(bundle)
    return digest(bundle/"lock.json")


def load_bundle(bundle, expected):
    if digest(bundle/"lock.json") != expected:
        raise ValueError("Freeze digest mismatch")
    data = read(bundle/"lock.json")
    if data["recipe"] != recipe() or set(data["files_sha256"]) != {"model.txt","keys.npy","label_bits.npy"}:
        raise ValueError("Frozen code, manifest, environment or artifact list mismatch")
    for name, sha in data["files_sha256"].items():
        if digest(bundle/name) != sha:
            raise ValueError("Frozen artifact checksum mismatch: "+name)
    return (lgb.Booster(model_file=str(bundle/"model.txt")), data["cutoff"]["threshold"],
            np.load(bundle/"keys.npy", mmap_mode="r", allow_pickle=False),
            np.load(bundle/"label_bits.npy", mmap_mode="r", allow_pickle=False))


def score_day(z, name, spec, fitted, chunksize):
    booster, threshold, k, bits = fitted
    start = time.perf_counter()
    counts = {s: np.zeros(4, dtype=np.int64) for s in SLICES}
    conflict = ambiguous = 0
    for x, y, att in frames(z, name, "2018", spec, chunksize):
        p = np.asarray(booster.predict(x, num_threads=2))
        if p.shape != y.shape or not np.isfinite(p).all() or ((p<0)|(p>1)).any():
            raise ValueError("Invalid model probabilities")
        alert = p >= threshold
        b = lookup(k, bits, x)
        conflict += int(np.count_nonzero((b & (1 << (1-y))) != 0))
        ambiguous += int(np.count_nonzero(b == 3))
        counts["all"] += confusion(y, alert)
        for s, mask in (("without_attempted", ~att), ("unseen_in_2017", b == 0)):
            counts[s] += confusion(y[mask], alert[mask])
    return {"member": name, "crc32": spec["2018"][name]["crc32"], "rows_excluded_primary": 0,
            "seconds": time.perf_counter()-start, "opposite_2017_label_rows": conflict,
            "ambiguous_2017_label_rows": ambiguous, "metrics": {s: metrics(v) for s,v in counts.items()}}


def report(days, expected, spec):
    by_member = {d["member"]: d for d in days}
    if not days or len(by_member) != len(days) or not set(by_member) <= set(spec["2018"]):
        raise ValueError("Empty, duplicate or unexpected scored member")
    for n,d in by_member.items():
        m = spec["2018"][n]
        if (d["crc32"] != m["crc32"] or d["rows_excluded_primary"] != 0
                or not math.isfinite(d["seconds"]) or d["seconds"] < 0
                or set(d["metrics"]) != set(SLICES)):
            raise ValueError("Invalid day provenance or slice metadata")
        for slice_name in SLICES:
            point = d["metrics"][slice_name]
            counts = [point[c] for c in COUNTS]
            if any(type(v) is not int or v < 0 for v in counts) or metrics(counts) != point:
                raise ValueError("Inconsistent confusion counts or derived metrics")
        full, clean, unseen = (d["metrics"][s] for s in SLICES)
        if (full["normal"] != m["benign"] + m["attempted"]
                or full["attack"] != m["rows"] - full["normal"]
                or clean["normal"] != m["benign"] or clean["attack"] != full["attack"]
                or any(sub[c] > full[c] for sub in (clean, unseen) for c in COUNTS)):
            raise ValueError("Scored member/slice support mismatch")
        opposite, both = d["opposite_2017_label_rows"], d["ambiguous_2017_label_rows"]
        if (any(type(v) is not int for v in (opposite, both))
                or not 0 <= both <= opposite <= m["rows"] - unseen["normal"] - unseen["attack"]):
            raise ValueError("Inconsistent cross-source label conflicts")
    micro = {s: metrics([sum(d["metrics"][s][c] for d in days) for c in COUNTS]) for s in SLICES}
    return {"freeze_sha256": expected, "coverage": "full" if set(by_member)==set(spec["2018"]) else "partial",
            "scored_days": len(days), "expected_days": len(spec["2018"]),
            "missing": sorted(set(spec["2018"]) - set(by_member)), "days": list(by_member.values()), "micro": micro}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    train = sub.add_parser("calibrate"); test = sub.add_parser("score"); merge = sub.add_parser("merge")
    for parser in (train,test):
        parser.add_argument("--archive", type=Path, required=True)
        parser.add_argument("--bundle", type=Path, required=True)
        parser.add_argument("--chunksize", type=int, default=65000)
    for parser in (test,merge):
        parser.add_argument("--freeze-sha256", required=True)
        parser.add_argument("--out", required=True, type=Path)
    test.add_argument("--day", help="Exact archive member; omit to score all ten")
    merge.add_argument("reports", nargs="+", type=Path)
    args = p.parse_args()
    if getattr(args,"chunksize",1) < 1:
        p.error("--chunksize must be positive")
    if args.action == "calibrate":
        print(calibrate(args.archive, args.bundle, args.chunksize)); return
    spec = read(MANIFEST)
    if args.action == "score":
        fitted = load_bundle(args.bundle,args.freeze_sha256)
        names = [args.day] if args.day else sorted(spec["2018"])
        if not set(names) <= set(spec["2018"]):
            raise ValueError("Unknown test member")
        with ZipFile(args.archive) as z:
            verify_directory(z, spec["2018"])
            days = [score_day(z, name, spec, fitted, args.chunksize) for name in names]
    else:
        days = []
        for path in args.reports:
            result = read(path)
            if result["freeze_sha256"] != args.freeze_sha256:
                raise ValueError("Cannot pool different frozen configurations")
            days.extend(result["days"])
    out = report(days, args.freeze_sha256, spec)
    output(args.out, out)
    print(f"{out['coverage']}: {out['scored_days']}/{out['expected_days']} days; {args.out}")


if __name__ == "__main__":
    main()
