"""One offline LightGBM baseline on the audited forward SIMARGL split."""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import MaxAbsScaler, OneHotEncoder

from public_archive_audit import CLASSES, LABELS, MEMBERS, NUMERIC, POLICY_TRAIN, POLICY_VAL, POLICY_TEST, TOP_FEATURES, write_json
from All_models import build_and_train_model
from threshold_audit import operating_point, select_threshold

PROTO, HASH, LABEL, COUNT = "PROTOCOL_MAP", "_vector_hash", "_label", "_count"
KEY = [HASH, LABEL]


def collapse(frame):
    """Keep first vector/label representative, with exact source-row multiplicity."""
    grouped = frame.groupby(KEY, sort=False)[COUNT].sum().rename(COUNT)
    return frame.drop(columns=COUNT).drop_duplicates(KEY).join(grouped, on=KEY)


def normalize(chunk):
    protocol = chunk[PROTO].fillna("").str.strip()
    mapped = chunk["LABEL"].fillna("").str.strip().map(LABELS)
    x = chunk[NUMERIC].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=np.float32)
    if not np.isfinite(x).all() or protocol.eq("").any() or mapped.isna().any():
        raise ValueError("Input disagrees with audited valid top fields or label mapping")
    frame = pd.DataFrame(x, columns=NUMERIC).mask(x == 0, np.float32(0))
    frame[PROTO] = protocol.to_numpy(dtype=object)
    frame[HASH] = pd.util.hash_pandas_object(frame, index=False).to_numpy()
    frame[LABEL] = mapped.map(dict(zip(CLASSES, range(len(CLASSES))))).to_numpy(dtype=np.int8)
    frame[COUNT] = np.ones(len(frame), dtype=np.int64)
    return frame


def extract_member(z, member, chunk_rows):
    with z.open(member) as stream:
        blocks = [collapse(normalize(c)) for c in pd.read_csv(
            stream, chunksize=chunk_rows, usecols=[*TOP_FEATURES, "LABEL"],
            dtype={"LABEL": "string", PROTO: "string"}, low_memory=False,
        )]
    return collapse(pd.concat(blocks, ignore_index=True)).reset_index(drop=True)


def write_cache(path, frame):
    tmp = path.with_suffix(".tmp.npz")
    np.savez(tmp, features=frame[NUMERIC].to_numpy(dtype=np.float32),
             proto=frame[PROTO].to_numpy(dtype=str), hashes=frame[HASH].to_numpy(dtype=np.uint64),
             labels=frame[LABEL].to_numpy(dtype=np.int8), counts=frame[COUNT].to_numpy(dtype=np.int64))
    tmp.replace(path)


def read_cache(path):
    with np.load(path, allow_pickle=False) as raw:
        frame = pd.DataFrame(raw["features"], columns=NUMERIC)
        frame[PROTO], frame[HASH], frame[LABEL], frame[COUNT] = (
            raw[k] for k in ("proto", "hashes", "labels", "counts"))
    return frame


def validate_member(frame, reference):
    if frame.duplicated(KEY).any() or (frame[COUNT] < 1).any():
        raise ValueError("Invalid unique representatives or multiplicities")
    for i, kind in enumerate(CLASSES):
        counts = frame.loc[frame[LABEL] == i, COUNT]
        if (len(counts) != reference["unique_top_by_class"][kind]
            or counts.sum() != reference["top_usable_by_class"].get(kind, 0)):
            raise ValueError("Reconstructed member does not match audited class totals")
    if frame[COUNT].sum() != reference["n_top_usable"]:
        raise ValueError("Reconstructed member does not match audited source totals")


def make_splits(parts):
    tr = collapse(pd.concat([parts[n] for n in POLICY_TRAIN], ignore_index=True))
    va, te = parts[POLICY_VAL], parts[POLICY_TEST]
    seen = np.unique(tr[HASH])
    va_new = ~np.isin(va[HASH], seen)
    te_new = ~np.isin(te[HASH], np.union1d(seen, va[HASH]))
    return tr, va, te, va_new, te_new


def label_groups(frame):
    distinct = {kind: int(frame[LABEL].eq(i).sum()) for i, kind in enumerate(CLASSES)}
    ambiguous = int((frame.assign(binary=frame[LABEL].ne(0))
                     .groupby(HASH)["binary"].nunique() > 1).sum())
    return {"distinct_pairs_by_class": distinct, "binary_conflict_vectors": ambiguous,
            "source_rows": int(frame[COUNT].sum())}


def transform(train, others):
    scaler = MaxAbsScaler().fit(train[NUMERIC])
    enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=np.float32).fit(train[[PROTO]])
    names = [*NUMERIC, *enc.get_feature_names_out([PROTO])]
    return [
        pd.DataFrame(np.column_stack([scaler.transform(t[NUMERIC]), enc.transform(t[[PROTO]])]), columns=names)
        for t in (train, *others)
    ]


def weighted_metrics(y, score, threshold, weights):
    """Match full-source confusion counts without expanding repeated vectors."""
    y, score, w = np.asarray(y), np.asarray(score), np.asarray(weights)
    if (y.ndim != 1 or score.shape != y.shape or w.shape != y.shape
        or set(np.unique(y)) != {0, 1} or not np.isfinite(score).all() or (w <= 0).any()
        or not np.issubdtype(w.dtype, np.integer)):
        raise ValueError("Invalid inputs for weighted test metrics")
    pred = score >= threshold
    fp = int(w[(y == 0) & pred].sum())
    fn = int(w[(y == 1) & ~pred].sum())
    tn = int(w[(y == 0) & ~pred].sum())
    tp = int(w[(y == 1) & pred].sum())
    return {"fp": fp, "fn": fn, "tn": tn, "tp": tp, "alerts": fp + tp,
            "fpr": fp / (fp + tn), "fnr": fn / (fn + tp), "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn), "f1": 2*tp / (2*tp + fp + fn),
            "roc_auc": float(roc_auc_score(y, score, sample_weight=w)),
            "average_precision": float(average_precision_score(y, score, sample_weight=w))}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--audit", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True, help="Private vector checkpoints; never publish")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--chunk-rows", type=int, default=250_000)
    p.add_argument("--reference-report", type=Path, help="Verified baseline report for XAI parity")
    p.add_argument("--explain-dir", type=Path, help="Optional private Stage 1 explanation reports")
    a = p.parse_args()
    if (a.reference_report is None) != (a.explain_dir is None):
        p.error("--reference-report and --explain-dir must be given together")
    if a.reference_report and a.reference_report.resolve() == a.out.resolve():
        p.error("Output must not overwrite the verified baseline")
    if a.chunk_rows <= 0:
        p.error("Chunk size must be positive")
    with a.archive.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    audit = json.loads(a.audit.read_text())
    if audit["provenance"]["archive_sha256"] != sha or audit["mapping"] != LABELS or audit["top_features"] != TOP_FEATURES:
        p.error("Archive or schema differs from audited inputs")
    provenance = {"archive_sha256": sha, "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  "chunk_rows": a.chunk_rows, "versions": {k: version(k) for k in
                    ("numpy", "pandas", "scikit-learn", "lightgbm")}}
    a.work.mkdir(parents=True, exist_ok=True)
    manifest = a.work / "manifest.json"
    if manifest.exists():
        if json.loads(manifest.read_text()) != provenance:
            p.error("Private vector checkpoint provenance differs")
    else:
        write_json(manifest, provenance)
    parts = {}
    with zipfile.ZipFile(a.archive) as z:
        for member in MEMBERS:
            cache = a.work / f"{member}.npz"
            if cache.exists():
                parts[member] = read_cache(cache)
            else:
                print(f"Reconstructing {member}", flush=True)
                parts[member] = extract_member(z, member, a.chunk_rows)
                validate_member(parts[member], audit["parts"][member])
                write_cache(cache, parts[member])
            validate_member(parts[member], audit["parts"][member])
            print(f"{member}: {len(parts[member]):,} unique labeled vectors", flush=True)
    tr, va, te, va_new, te_new = make_splits(parts)
    for split, data, mask in (("validation", va, va_new), ("test", te, te_new)):
        for i, kind in enumerate(CLASSES):
            n = int((mask & data[LABEL].eq(i).to_numpy()).sum())
            if n != audit["forward_file_split"][split]["by_class"][kind]["remaining_unique_same_label_vectors"]:
                raise ValueError("Strict holdout does not match audited overlap counts")
    strict_val, strict_test = va[va_new], te[te_new]
    xtr, xv, xt = transform(tr, (strict_val, te))
    ytr, yv, yt = (df[LABEL].ne(0).to_numpy(dtype=np.int8) for df in (tr, strict_val, te))
    if any(set(np.unique(y)) != {0, 1} for y in (ytr, yv, yt[te_new])):
        raise ValueError("Both binary classes are required in each strict split")
    model, name, info, seconds = build_and_train_model("lgbm", xtr, ytr, xv, yv, n_classes=2, seed=42)
    if name != "lgbm" or list(model.classes_) != [0, 1]:
        raise ValueError("Unexpected Stage 1 model or class order")
    pv = model.predict_proba(xv)[:, 1]
    threshold = select_threshold(yv, pv, 0.01)
    t = threshold["threshold"]
    pt = model.predict_proba(xt)[:, 1]
    strict_metrics = weighted_metrics(yt[te_new], pt[te_new], t, np.ones(int(te_new.sum()), dtype=np.int64))
    weighted = weighted_metrics(yt, pt, t, te[COUNT].to_numpy())
    assert sum(weighted[k] for k in ("tp", "tn", "fp", "fn")) == audit["parts"][POLICY_TEST]["n_top_usable"]
    report = {
        "provenance": provenance, "seed": 42, "training": info, "train_seconds": seconds,
        "selection_split": "strict_validation_part3", "train_days": list(POLICY_TRAIN),
        "validation_member": POLICY_VAL, "test_member": POLICY_TEST, "derived_features": list(xtr.columns),
        "support": {"train":label_groups(tr), "validation_strict":label_groups(strict_val),
                    "test_strict":label_groups(strict_test), "test_all":label_groups(te)},
        "threshold": threshold, "validation_strict": operating_point(yv, pv, t),
        "test_strict": strict_metrics, "test_all_distinct": weighted_metrics(yt, pt, t, np.ones(len(te), dtype=np.int64)),
        "test_weighted_source": weighted,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(a.out, report)
    if a.explain_dir:
        from public_forward_xai import check_parity, explain_routed
        check_parity(report, json.loads(a.reference_report.read_text()))
        explain_routed(model, xtr, xt.iloc[np.flatnonzero(te_new)], yt[te_new], pt[te_new],
                       t, report, a.explain_dir)
    print(json.dumps({"validation":report["validation_strict"], "test":strict_metrics, "weighted":weighted}))


if __name__ == "__main__":
    main()
