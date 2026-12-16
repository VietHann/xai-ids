"""Prepare the locked CICIDS-2017 source splits for a supplementary CIC-UNSW transfer."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd


FEATURES = [
    ("Packet Length Std", "Packet Length Std"),
    ("Total Length of Bwd Packets", "Total Length of Bwd Packet"),
    ("Bwd Packet Length Mean", "Bwd Packet Length Mean"),
    ("Bwd Packet Length Max", "Bwd Packet Length Max"),
    ("Total Length of Fwd Packets", "Total Length of Fwd Packet"),
    ("Packet Length Mean", "Packet Length Mean"),
    ("Max Packet Length", "Packet Length Max"),
]
SEEDS = [42, 43, 44, 45, 46]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_bundle(bundle: Path) -> dict:
    bundle = Path(bundle)
    meta = json.loads((bundle / "bundle.json").read_text(encoding="utf-8"))
    files = meta.get("files")
    if not isinstance(files, dict) or not files:
        raise ValueError("Missing source bundle file hash inventory")
    for name, expected in files.items():
        path = (bundle / name).resolve()
        if bundle.resolve() not in path.parents or not path.is_file() or sha256(path) != expected:
            raise ValueError(f"CICIDS bundle hash mismatch: {name}")
    return meta


def prepare(bundle: Path, output: Path) -> tuple[Path, Path]:
    bundle, output = Path(bundle), Path(output)
    manifest_path = output.with_suffix(".json")
    if output.exists() or manifest_path.exists():
        raise FileExistsError("Refusing to overwrite frozen CIC-UNSW source artifacts")
    identity = verify_bundle(bundle)
    prepared = bundle / "prepared"
    meta = json.loads((prepared / "meta.json").read_text(encoding="utf-8"))
    names = [source for source, _ in FEATURES]
    if meta.get("dataset") != "CICIDS-2017" or meta.get("normal_class") not in meta.get("class_names", []):
        raise ValueError("Expected the receipt-bound CICIDS-2017 source bundle")
    source_columns = list(meta["feature_names"])
    transform_path = bundle / "cic-transform.json"
    transform = json.loads(transform_path.read_text(encoding="utf-8"))
    if (transform.get("kind") != "maxabs_float32" or transform.get("feature_names") != source_columns
            or len(transform.get("scale", [])) != len(source_columns)):
        raise ValueError("CICIDS source MaxAbs transform does not match its schema")
    col_index = {name: i for i, name in enumerate(source_columns)}
    if any(name not in col_index for name in names):
        raise ValueError("A pre-registered common CICIDS feature is missing")
    scales_all = np.asarray(transform["scale"], dtype=np.float64)
    scales = scales_all[[col_index[name] for name in names]]
    if not np.isfinite(scales).all() or (scales <= 0).any():
        raise ValueError("Invalid source-only MaxAbs scales")

    arrays = {"source_scales": scales}
    hashes = {}
    normal_id = meta["class_names"].index(meta["normal_class"])
    for split in ("train", "val"):
        xp, yp = prepared / f"X_{split}.pkl", prepared / f"Y_{split}.pkl"
        hashes[xp.name], hashes[yp.name] = sha256(xp), sha256(yp)
        x = pd.read_pickle(xp)
        y = np.asarray(pd.read_pickle(yp))
        if list(x.columns) != source_columns or y.shape[0] != len(x):
            raise ValueError(f"CICIDS {split} split schema/alignment mismatch")
        labels = np.argmax(y, axis=1) if y.ndim == 2 else y.astype(np.int64)
        if not np.isin(labels, np.arange(len(meta["class_names"]))).all():
            raise ValueError(f"Unknown CICIDS class index in {split}")
        binary = (labels != normal_id).astype(np.uint8)
        values = x[names].to_numpy(dtype=np.float32, copy=True)
        if not np.isfinite(values).all() or set(np.unique(binary)) != {0, 1}:
            raise ValueError(f"Invalid CICIDS {split} features/labels")
        arrays[f"X_{split}"] = values
        arrays[f"y_{split}"] = binary

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, prefix=f".{output.name}.", delete=False) as stream:
        temp = Path(stream.name)
        try:
            np.savez_compressed(stream, **arrays)
            stream.flush()
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    temp.replace(output)
    manifest = {
        "schema_version": 1,
        "dataset": "CICIDS-2017",
        "source_bundle_sha256": sha256(bundle / "bundle.json"),
        "source_bundle_identity": {key: identity.get(key) for key in ("recipe", "seed", "split_seed")},
        "source_transform_sha256": sha256(transform_path),
        "source_data_sha256": hashes,
        "source_split": "existing seed-42 CICIDS-2017 train/validation only; source test not loaded",
        "normal_class": meta["normal_class"],
        "features": [{"source": src, "target": dst, "source_maxabs_scale": float(scale)}
                     for (src, dst), scale in zip(FEATURES, scales)],
        "seeds": SEEDS,
        "rows": {name: int(len(arrays[f"y_{name}"])) for name in ("train", "val")},
        "attack_rows": {name: int(arrays[f"y_{name}"].sum()) for name in ("train", "val")},
        "source_npz_sha256": sha256(output),
        "model_recipe": {
            "model": "LightGBM binary classifier", "n_estimators": 1000,
            "class_weight": "balanced", "seeds": SEEDS, "n_jobs": 2,
            "deterministic": True, "force_col_wise": True,
            "early_stopping_rounds": 50, "early_stopping_metric": "binary_logloss",
        },
        "threshold_recipe": "Framework.threshold_audit.select_threshold; CICIDS validation FPR <= 0.01; alert if probability >= threshold",
        "target": {
            "name": "CIC-UNSW-NB15 CICFlowMeter_out.csv",
            "official_publisher": "Canadian Institute for Cybersecurity, University of New Brunswick",
            "mirror": "bencorn/CIC-UNSW-NB15 at commit 8b5e371bf1cfb32683a958f62acacc6be19b5c58",
            "scope": "supplementary external transfer diagnostic; not part of E1 denominator",
        },
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return output, manifest_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-bundle", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    npz, manifest = prepare(args.source_bundle, args.output)
    print(json.dumps({"source_npz": str(npz), "source_sha256": sha256(npz),
                      "source_manifest": str(manifest), "source_test_used": False}, indent=2))


if __name__ == "__main__":
    main()
