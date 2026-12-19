"""Frozen SIMARGL2021 Core Stage 1 transfer to the SIMARGL2022 v1 sensor."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import zipfile

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

REPO = Path(__file__).resolve().parents[1]
DEFAULT_INVENTORY_PATH = REPO / "docs/results/simargl2022-sensor-inventory.json"
NUMERIC = [
    "FLOW_DURATION_MILLISECONDS", "TCP_FLAGS", "TCP_WIN_MAX_IN", "TCP_WIN_MAX_OUT",
    "TCP_WIN_MIN_IN", "TCP_WIN_MIN_OUT", "TCP_WIN_MSS_IN", "TCP_WIN_SCALE_IN",
    "TCP_WIN_SCALE_OUT", "SRC_TOS", "DST_TOS",
]
PROTO = "PROTOCOL_MAP"
RAW_FEATURES = [PROTO, *NUMERIC]
ALERTS = {
    "normal": "None",
    "dos": "Denial of Service",
    "portscanning": "Port Scanning",
    "malware": "Malware",
}


def sha256_stream(stream) -> str:
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return sha256_stream(stream)


def metrics(y_true: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    predicted = scores >= threshold
    attack = y_true == 1
    normal = ~attack
    tp = int(np.count_nonzero(predicted & attack))
    fn = int(np.count_nonzero(~predicted & attack))
    fp = int(np.count_nonzero(predicted & normal))
    tn = int(np.count_nonzero(~predicted & normal))
    return {
        "rows": int(len(y_true)), "normal_support": int(normal.sum()),
        "attack_support": int(attack.sum()), "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "fpr": fp / int(normal.sum()) if normal.any() else None,
        "fnr": fn / int(attack.sum()) if attack.any() else None,
        "recall": tp / int(attack.sum()) if attack.any() else None,
    }


def verify_source(archive_path: Path, bundle_dir: Path, inventory: dict):
    if sha256_file(archive_path) != inventory["archive_sha256"]:
        raise ValueError("SIMARGL2022 archive SHA-256 differs from the audited v1 source")
    with zipfile.ZipFile(archive_path) as archive:
        entries = {item.filename: item for item in archive.infolist() if not item.is_dir()}
        if set(entries) != set(inventory["members"]):
            raise ValueError("SIMARGL2022 archive member inventory differs")
        for name, expected in inventory["members"].items():
            info = entries[name]
            if info.file_size != expected["bytes"] or info.CRC != int(expected["crc32"], 16):
                raise ValueError(f"SIMARGL2022 member size/CRC differs: {name}")
            with archive.open(name) as member:
                digest = sha256_stream(member)
            if digest != expected["sha256"]:
                raise ValueError(f"SIMARGL2022 member SHA-256 differs: {name}")

    manifest_path = bundle_dir / "bundle.json"
    model_path = bundle_dir / "model.joblib"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (manifest.get("dataset") != "SIMARGL2021 public v1"
            or manifest.get("source_schema") != "public-LABEL"
            or manifest.get("archive_sha256") != "489dae3e6cae1851aa44fd56621d2e65e5742d22c9d32abbd52c7dc1e81d5d40"
            or manifest.get("numeric_features") != NUMERIC
            or manifest.get("protocol_feature") != PROTO
            or manifest.get("input_features") != RAW_FEATURES):
        raise ValueError("Source bundle is not the frozen SIMARGL2021 public-LABEL Core bundle")
    model_sha = sha256_file(model_path)
    if model_sha != manifest.get("model_sha256"):
        raise ValueError("SIMARGL2021 source model SHA-256 differs from its bundle manifest")
    threshold = manifest.get("threshold", {}).get("threshold")
    if not isinstance(threshold, (int, float)) or not np.isfinite(threshold):
        raise ValueError("Source bundle has no finite validation-selected threshold")
    payload = joblib.load(model_path)
    model, scaler, encoder = payload["model"], payload["scaler"], payload["encoder"]
    model_features = payload["model_features"]
    model_names = model.booster_.feature_name()
    if list(model.classes_) != [0, 1] or list(model_features) != list(model_names):
        raise ValueError("Source model classes or transformed feature order differ")
    if encoder.handle_unknown != "ignore" or list(scaler.feature_names_in_) != NUMERIC:
        raise ValueError("Source fitted preprocessing differs from the recorded feature contract")
    return manifest, model_sha, float(threshold), model, scaler, encoder, model_features


def score_archive(archive_path: Path, model, scaler, encoder, model_features: list[str],
                  threshold: float, inventory: dict, chunk_rows: int) -> dict:
    outputs: dict[str, dict[str, list[np.ndarray]]] = {}
    class_counts: dict[str, int] = {}
    unknown_protocol_rows = 0
    numeric_dtypes = {name: np.float32 for name in NUMERIC}
    source_protocols = set(map(str, encoder.categories_[0]))
    with zipfile.ZipFile(archive_path) as archive:
        for name, expected in sorted(inventory["members"].items()):
            member_class = expected["alert"]
            if member_class not in set(ALERTS.values()):
                raise ValueError(f"Unexpected publisher ALERT label in inventory: {name}")
            counts = {"y": [], "scores": []}
            source_rows = 0
            with archive.open(name) as member:
                chunks = pd.read_csv(
                    member, usecols=RAW_FEATURES + ["ALERT"],
                    dtype={**numeric_dtypes, PROTO: "string"},
                    converters={"ALERT": str}, keep_default_na=False,
                    chunksize=chunk_rows, on_bad_lines="error",
                )
                for frame in chunks:
                    if not frame["ALERT"].eq(member_class).all():
                        raise ValueError(f"Publisher ALERT values disagree with inventory: {name}")
                    protocol = frame[PROTO].str.strip()
                    if protocol.eq("").any():
                        raise ValueError(f"Empty PROTOCOL_MAP values in {name}")
                    values = frame[NUMERIC].to_numpy(dtype=np.float32, copy=False)
                    if not np.isfinite(values).all():
                        raise ValueError(f"Non-finite numeric source features in {name}")
                    unknown_protocol_rows += int((~protocol.isin(source_protocols)).sum())
                    raw_x = pd.DataFrame(values, columns=NUMERIC)
                    raw_x[PROTO] = protocol.to_numpy(dtype=object)
                    transformed = pd.DataFrame(
                        np.column_stack((scaler.transform(raw_x[NUMERIC]),
                                         encoder.transform(raw_x[[PROTO]]))),
                        columns=model_features,
                    )
                    if not np.isfinite(transformed.to_numpy(copy=False)).all():
                        raise ValueError(f"Source transform produced non-finite features in {name}")
                    scores = model.predict_proba(transformed)[:, 1].astype(np.float32, copy=False)
                    y = np.full(len(frame), int(member_class != "None"), dtype=np.uint8)
                    counts["y"].append(y)
                    counts["scores"].append(scores)
                    source_rows += len(frame)
            if source_rows != expected["rows"]:
                raise ValueError(f"SIMARGL2022 row count differs from inventory for {name}")
            class_counts[member_class] = class_counts.get(member_class, 0) + source_rows
            outputs[name] = counts

    all_y, all_scores = [], []
    by_class: dict[str, dict[str, list[np.ndarray]]] = {}
    by_day: dict[str, dict[str, list[np.ndarray]]] = {}
    per_capture = {}
    for name, chunks in outputs.items():
        y = np.concatenate(chunks["y"])
        scores = np.concatenate(chunks["scores"])
        label = inventory["members"][name]["alert"]
        day = inventory["members"][name]["capture_day"]
        per_capture[name] = {"capture_day": day, "alert": label,
                             **metrics(y, scores, threshold)}
        all_y.append(y)
        all_scores.append(scores)
        by_class.setdefault(label, {"y": [], "scores": []})
        by_class[label]["y"].append(y)
        by_class[label]["scores"].append(scores)
        by_day.setdefault(day, {"y": [], "scores": []})
        by_day[day]["y"].append(y)
        by_day[day]["scores"].append(scores)

    y_all = np.concatenate(all_y)
    scores_all = np.concatenate(all_scores)
    class_metrics = {}
    for label, chunks in by_class.items():
        y = np.concatenate(chunks["y"])
        scores = np.concatenate(chunks["scores"])
        alert_rows = int(np.count_nonzero(scores >= threshold))
        class_metrics[label] = {
            "support": int(len(y)), "alert_rows": alert_rows,
            "normal_false_alarms": alert_rows if label == "None" else None,
            "false_alarm_rate": alert_rows / len(y) if label == "None" and len(y) else None,
            "attack_detected": alert_rows if label != "None" else None,
            "attack_missed": int(len(y) - alert_rows) if label != "None" else None,
            "attack_recall": alert_rows / len(y) if label != "None" and len(y) else None,
            "mean_score": float(scores.mean()),
        }
    day_metrics = {}
    for day, chunks in sorted(by_day.items()):
        y = np.concatenate(chunks["y"])
        scores = np.concatenate(chunks["scores"])
        day_metrics[day] = metrics(y, scores, threshold)
        day_metrics[day]["roc_auc"] = float(roc_auc_score(y, scores)) if np.unique(y).size == 2 else None
    total = metrics(y_all, scores_all, threshold)
    total["roc_auc"] = float(roc_auc_score(y_all, scores_all))
    return {
        "rows": total["rows"], "class_support_rows": class_counts,
        "source_row_weighted": total, "by_publisher_alert": class_metrics,
        "by_capture_day": day_metrics, "by_capture_file": per_capture,
        "unknown_protocol_rows_encoded_all_zero": unknown_protocol_rows,
        "note": "Rows are publisher source rows; repeated vectors are not independent observations.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--source-bundle", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY_PATH)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--chunk-rows", type=int, default=250_000)
    args = parser.parse_args()
    if args.chunk_rows <= 0:
        parser.error("--chunk-rows must be positive")
    inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
    source, model_sha, threshold, model, scaler, encoder, features = verify_source(
        args.archive, args.source_bundle, inventory)
    result = score_archive(args.archive, model, scaler, encoder, features, threshold,
                           inventory, args.chunk_rows)
    receipt = {
        "protocol": "simargl2021-core-to-simargl2022-v1-posthoc-v1",
        "source_dataset": "SIMARGL2021 public v1 LABEL",
        "target_dataset": "SIMARGL2022 sensor v1 ALERT",
        "target_archive_sha256": inventory["archive_sha256"],
        "target_inventory_sha256": sha256_file(args.inventory),
        "target_members": {
            name: {key: member[key] for key in ("bytes", "sha256", "rows", "alert", "capture_day")}
            for name, member in sorted(inventory["members"].items())
        },
        "source_bundle": {
            "model_sha256": model_sha, "bundle_manifest_sha256": sha256_file(args.source_bundle / "bundle.json"),
            "threshold": threshold, "selection_split": source["selection_split"],
            "source_archive_sha256": source["archive_sha256"],
        },
        "runtime": {
            "python": sys.version, "platform": platform.platform(),
            "packages": {name: importlib.metadata.version(name) for name in
                         ("numpy", "pandas", "scikit-learn", "scipy", "lightgbm", "joblib")},
        },
        "evaluation": result,
        "limitations": [
            "Post-hoc exploratory transfer; the SIMARGL2022 archive and labels were used in prior work in this repository.",
            "No target scaler, encoder, model, threshold, or feature selection is fit or tuned.",
            "SIMARGL2021 is a different sensor version and label schema; this result does not replace the primary SIMARGL2021 E1 denominator.",
            "Publisher source-row metrics include repeated and conflicting feature vectors and are not independent-capture confidence intervals.",
            "This is a Stage 1 binary alert transfer only; it does not test attack-family classification, XAI, live traffic, or an SLA.",
        ],
        "runner_sha256": sha256_file(Path(__file__)),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temp = args.out.with_name(args.out.name + ".tmp")
    temp.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(args.out)
    print(json.dumps({"out": str(args.out), "evaluation": result["source_row_weighted"],
                      "class_support_rows": result["class_support_rows"]}, indent=2), flush=True)


if __name__ == "__main__":
    main()
