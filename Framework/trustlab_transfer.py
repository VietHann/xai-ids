"""Score a frozen CICIDS2017 Stage 1 model on the pinned TRUST Lab corpus."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import platform
import tempfile
import time
import zipfile

import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import average_precision_score, roc_auc_score

from cic_improved_transfer import (
    FEATURES,
    confusion,
    load_bundle,
    metrics,
    output,
    recipe,
)


TRUST_COMMIT = "c207488ba85804d74ff82413122e9762b7a4c529"
TARGET_FEATURES = {
    "Packet Length Std": "Pkt Len Std",
    "Total Length of Bwd Packet": "TotLen Bwd Pkts",
    "Bwd Packet Length Mean": "Bwd Pkt Len Mean",
    "Bwd Packet Length Max": "Bwd Pkt Len Max",
    "Total Length of Fwd Packet": "TotLen Fwd Pkts",
    "Packet Length Mean": "Pkt Len Mean",
    "Packet Length Max": "Pkt Len Max",
}
EXPECTED_CATEGORIES = {
    "API", "Benign", "Bruteforce", "BufferOverflow", "C2Beaconing", "DDoS",
    "DNS", "DoS", "Evasion", "Exfiltration", "Exploitation", "MITM",
    "PortScan", "Slowloris", "TLSSSL", "WebBased",
}
LABELS = {
    "API": "api", "Benign": "benign", "Bruteforce": "bruteforce",
    "BufferOverflow": "bufferoverflow", "C2Beaconing": "c2beac",
    "DDoS": "ddos", "DNS": "dns", "DoS": "dos", "Evasion": "evasion",
    "Exfiltration": "exfiltracion", "Exploitation": "explotacion",
    "MITM": "mitm", "PortScan": "portscan", "Slowloris": "slowloris",
    "TLSSSL": "tlsssl", "WebBased": "webbased",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha(path: Path) -> str:
    h = hashlib.sha1()
    size = path.stat().st_size
    h.update(f"blob {size}\0".encode())
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_preflight(manifest: dict) -> None:
    if manifest.get("commit") != TRUST_COMMIT:
        raise ValueError("TRUST Lab commit mismatch")
    if manifest.get("category_count") != 16 or manifest.get("total_rows") != 4_501_678:
        raise ValueError("TRUST Lab category or row inventory mismatch")
    if not manifest.get("selected_feature_schema_consistent"):
        raise ValueError("Registered seven-feature schema is not consistent")
    if not manifest.get("all_files_have_expected_single_class_labels"):
        raise ValueError("Target labels do not match the single-class files")
    if not manifest.get("all_selected_features_finite"):
        raise ValueError("Target contains non-finite registered features")
    categories = manifest.get("categories", [])
    if {x.get("category") for x in categories} != EXPECTED_CATEGORIES:
        raise ValueError("Missing, duplicate, or unexpected target categories")
    for category in categories:
        if not category.get("label_matches_category"):
            raise ValueError(f"In-file label mismatch for {category['category']}")
        expected = LABELS[category["category"]]
        if {name.casefold() for name in category.get("labels", {})} != {expected}:
            raise ValueError(f"Unexpected in-file labels for {category['category']}")
        if category.get("malformed_rows") != 0:
            raise ValueError(f"Malformed row in {category['category']}")
        if any(category.get("selected_feature_nonfinite", {}).values()):
            raise ValueError(f"Non-finite feature in {category['category']}")


def verified_files(category: dict, data_root: Path) -> list[Path]:
    paths = []
    for entry in category["files"]:
        path = data_root / entry["path"]
        if not path.is_file() or path.stat().st_size != entry["bytes"]:
            raise ValueError(f"Missing or changed TRUST Lab input: {entry['path']}")
        if sha256_file(path) != entry["sha256"] or git_blob_sha(path) != entry["git_blob_sha1"]:
            raise ValueError(f"TRUST Lab input hash mismatch: {entry['path']}")
        paths.append(path)
    return paths


def target_text_stream(category: str, paths: list[Path]):
    """Yield a text stream; concatenated shards are one gzip member."""
    if category == "PortScan":
        archive = zipfile.ZipFile(paths[0])
        bad = archive.testzip()
        if bad:
            archive.close()
            raise ValueError(f"Corrupt PortScan ZIP member: {bad}")
        members = [
            name for name in archive.namelist()
            if name.endswith(".csv") and not name.startswith("__MACOSX/")
        ]
        if members != ["PortScan_recovered.csv"]:
            archive.close()
            raise ValueError(f"Unexpected PortScan recovered member: {members}")
        raw = archive.open(members[0])
        return archive, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")

    packed = tempfile.TemporaryFile(mode="w+b")
    for path in paths:
        with path.open("rb") as part:
            while True:
                block = part.read(1024 * 1024)
                if not block:
                    break
                packed.write(block)
    packed.seek(0)
    compressed = gzip.GzipFile(fileobj=packed, mode="rb")
    text = io.TextIOWrapper(compressed, encoding="utf-8-sig", newline="")
    return packed, text


def binary_metrics(counts: np.ndarray, y: np.ndarray, probabilities: np.ndarray) -> dict:
    result = metrics(counts)
    tn, fp, fn, tp = (int(counts[i]) for i in range(4))
    result.update({
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        "specificity": tn / (tn + fp) if tn + fp else None,
        "roc_auc": float(roc_auc_score(y, probabilities)) if len(np.unique(y)) == 2 else None,
        "average_precision": float(average_precision_score(y, probabilities))
        if len(np.unique(y)) == 2 else None,
    })
    return result


def score(
    *, bundle: Path, freeze_sha256: str, manifest_path: Path,
    data_root: Path, out: Path, chunksize: int = 65000,
) -> dict:
    if chunksize < 1:
        raise ValueError("chunksize must be positive")
    manifest_path = manifest_path.resolve()
    data_root = data_root.resolve()
    preflight = json.loads(manifest_path.read_text(encoding="utf-8"))
    validate_preflight(preflight)
    audit_sha256 = sha256_file(manifest_path)
    model, threshold, source_keys, source_label_bits = load_bundle(bundle, freeze_sha256)
    source_lock = json.loads((bundle / "lock.json").read_text(encoding="utf-8"))
    if source_lock["recipe"] != recipe():
        raise ValueError("Frozen source recipe differs from this runner environment")
    if source_lock["recipe"]["features"] != FEATURES:
        raise ValueError("Frozen source feature order mismatch")

    model_seconds = 0.0
    start = time.perf_counter()
    rows_by_category = {}
    counts_by_category = {}
    opposite_by_category = {}
    ambiguous_by_category = {}
    probability_blocks = []
    target_blocks = []
    class_blocks = []
    unseen_blocks = []
    for category_record in preflight["categories"]:
        category = category_record["category"]
        y_category = np.uint8(category != "Benign")
        paths = verified_files(category_record, data_root)
        owner, text = target_text_stream(category, paths)
        expected_rows = int(category_record["rows"])
        mapped_names = [TARGET_FEATURES[name] for name in FEATURES]
        rows = 0
        counts = np.zeros(4, dtype=np.int64)
        opposite = ambiguous = 0
        try:
            header = [value.strip() for value in next(csv.reader(text))]
            if len(header) != len(set(header)):
                raise ValueError(f"Duplicate columns in {category}")
            if not set(mapped_names + ["Label"]) <= set(header):
                raise ValueError(f"Target feature header mismatch in {category}")
            for frame in pd.read_csv(
                text, names=header, usecols=mapped_names + ["Label"],
                chunksize=chunksize, float_precision="round_trip",
            ):
                labels = frame["Label"].astype("string").str.strip().str.casefold()
                if not labels.eq(LABELS[category]).all():
                    raise ValueError(f"In-file label changed during scoring: {category}")
                x = frame[mapped_names].to_numpy(dtype=np.float64)
                if x.ndim != 2 or x.shape[1] != len(FEATURES) or not np.isfinite(x).all():
                    raise ValueError(f"Invalid registered features in {category}")
                y = np.full(len(x), y_category, dtype=np.uint8)
                begin = time.perf_counter()
                probabilities = np.asarray(model.predict(x, num_threads=2), dtype=np.float64)
                model_seconds += time.perf_counter() - begin
                if (probabilities.shape != y.shape or not np.isfinite(probabilities).all()
                        or ((probabilities < 0) | (probabilities > 1)).any()):
                    raise ValueError(f"Invalid probabilities for {category}")
                alert = probabilities >= threshold
                counts += confusion(y, alert)
                # Query the frozen source's exact seven-feature identity index.
                from cic_improved_transfer import lookup
                source_bits = lookup(source_keys, source_label_bits, x)
                opposite += int(np.count_nonzero((source_bits & (1 << (1 - y))) != 0))
                ambiguous += int(np.count_nonzero(source_bits == 3))
                probability_blocks.append(probabilities)
                target_blocks.append(y)
                class_blocks.append(np.full(len(y), category, dtype=object))
                unseen_blocks.append(source_bits == 0)
                rows += len(y)
        finally:
            text.close()
            owner.close()
        if rows != expected_rows:
            raise ValueError(f"Row count changed for {category}: {rows} != {expected_rows}")
        rows_by_category[category] = rows
        counts_by_category[category] = counts
        opposite_by_category[category] = opposite
        ambiguous_by_category[category] = ambiguous

    probabilities = np.concatenate(probability_blocks)
    y = np.concatenate(target_blocks)
    classes = np.concatenate(class_blocks)
    unseen = np.concatenate(unseen_blocks)
    primary_counts = np.sum(np.stack(list(counts_by_category.values())), axis=0)
    primary = binary_metrics(primary_counts, y, probabilities)
    unseen_counts = confusion(y[unseen], probabilities[unseen] >= threshold)
    class_reports = {}
    for category, category_counts in counts_by_category.items():
        mask = classes == category
        unseen_mask = mask & unseen
        unseen_class_counts = confusion(
            y[unseen_mask], probabilities[unseen_mask] >= threshold
        )
        class_reports[category] = {
            "rows": rows_by_category[category],
            "normal_support": int(category_counts[0] + category_counts[1]),
            "attack_support": int(category_counts[2] + category_counts[3]),
            "metrics": binary_metrics(category_counts, y[mask], probabilities[mask]),
            "exact_unseen_source_vector_rows": int(unseen_mask.sum()),
            "exact_unseen_source_vector_metrics": binary_metrics(
                unseen_class_counts, y[unseen_mask], probabilities[unseen_mask]
            ),
            "opposite_source_label_vector_rows": opposite_by_category[category],
            "ambiguous_source_label_vector_rows": ambiguous_by_category[category],
        }

    elapsed = time.perf_counter() - start
    out_obj = {
        "dataset": "TRUST Lab",
        "source": {
            "repository": "trustlabupct/trustlab_dataset",
            "commit": TRUST_COMMIT,
            "input_manifest_sha256": audit_sha256,
            "model_lock_sha256": freeze_sha256,
            "scorer_sha256": sha256_file(Path(__file__).resolve()),
            "source_features": FEATURES,
            "target_features": mapped_names,
            "target_feature_mapping": TARGET_FEATURES,
            "source_cutoff": threshold,
            "target_labels_used_for_fit_or_threshold": False,
        },
        "protocol": {
            "normal_category": "Benign",
            "attack_categories": sorted(EXPECTED_CATEGORIES - {"Benign"}),
            "score_rule": "p >= frozen CICIDS2017 validation threshold",
            "rows_excluded_primary": 0,
            "no_resampling_or_target_tuning": True,
        },
        "inventory": {
            "categories": len(rows_by_category),
            "rows": int(len(y)),
            "normal": int((y == 0).sum()),
            "attack": int((y == 1).sum()),
            "by_category": class_reports,
        },
        "primary_micro": primary,
        "timing": {
            "read_and_score_seconds": elapsed,
            "model_inference_seconds": model_seconds,
            "rows_per_second_read_and_score": len(y) / elapsed if elapsed else None,
            "rows_per_second_model_only": len(y) / model_seconds if model_seconds else None,
            "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                        "pandas": pd.__version__, "sklearn": sklearn.__version__},
        },
        "sensitivity": {
            "exact_unseen_rows": int(unseen.sum()),
            "exact_unseen_metrics": binary_metrics(
                unseen_counts, y[unseen], probabilities[unseen]
            ),
            "note": (
                "Exact seven-feature vectors absent from the CICIDS2017 source index; "
                "this is a vector-overlap sensitivity analysis, not proof of session independence."
            ),
        },
        "interpretation": (
            "Single external Stage 1 transfer result. Rows within target session files are correlated. "
            "This does not validate a live IDS, Stage 2 mapping, or full feature/extractor equivalence."
        ),
    }
    output(out, out_obj)
    return out_obj


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("score", choices=["score"])
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--preflight", required=True, type=Path)
    parser.add_argument("--data-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--chunksize", type=int, default=65000)
    args = parser.parse_args()
    result = score(
        bundle=args.bundle, freeze_sha256=args.freeze_sha256,
        manifest_path=args.preflight, data_root=args.data_root,
        out=args.out, chunksize=args.chunksize,
    )
    print(json.dumps({
        "out": str(args.out.resolve()),
        "rows": result["inventory"]["rows"],
        "micro": result["primary_micro"],
        "timing": result["timing"],
    }, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
