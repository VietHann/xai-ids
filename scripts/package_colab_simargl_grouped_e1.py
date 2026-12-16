"""Package the receipt-verified grouped SIMARGL2021 split and E1 source for Colab."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile


ROOT = Path(__file__).resolve().parents[1]
PREPARED = ROOT / ".local/runs/simargl2021-public-grouped-vector-v2"
CODE_EXTRA = ("Framework/class_selection.py",)
PARTS = ("meta.json", "X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl",
         "X_test.pkl", "Y_test.pkl", "source-audit.json")
CODE = (
    "Framework/e1_matrix.py", "Framework/e1_stage1_bench.py", "Framework/All_models.py",
    "Framework/experiment_identity.py", "Framework/threshold_audit.py",
)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared", type=Path, default=PREPARED)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    prepared = args.prepared.resolve()
    missing = [name for name in PARTS if not (prepared / name).is_file()]
    if missing:
        parser.error(f"Prepared directory is missing: {missing}")
    meta = json.loads((prepared / "meta.json").read_text(encoding="utf-8"))
    audit = json.loads((prepared / "source-audit.json").read_text(encoding="utf-8"))
    if (meta.get("dataset") != "RoEduNet-SIMARGL2021"
            or meta.get("source_schema") != "public-LABEL"
            or meta.get("split_policy") != "grouped-vector-random-keep-label-conflicts"
            or meta.get("oversample") != "none"
            or audit.get("preprocessing", {}).get("pairwise_feature_vector_overlap") !=
            {"train_val": 0, "train_test": 0, "val_test": 0}):
        parser.error("Prepared data is not the audited grouped SIMARGL public-LABEL split")
    data_hashes = {name: digest(prepared / name) for name in PARTS}
    code_hashes = {}
    for name in (*CODE, *CODE_EXTRA):
        path = ROOT / name
        if not path.is_file() or path.is_symlink():
            parser.error(f"Missing or linked source file: {name}")
        code_hashes[name] = digest(path)
    manifest = {
        "protocol": "simargl2021-grouped-vector-e1-v1",
        "dataset": "RoEduNet-SIMARGL2021",
        "source_schema": "public-LABEL",
        "split_policy": meta["split_policy"],
        "split_seed": meta["split_seed"],
        "data_sha256": data_hashes,
        "code_sha256": code_hashes,
    }
    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = out.with_suffix(out.suffix + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with tarfile.open(out, "w:gz") as archive:
        for name in PARTS:
            source = prepared / name
            if source.is_symlink() or source.stat().st_nlink != 1:
                parser.error(f"Refusing linked or hard-linked data: {name}")
            archive.add(source, arcname=f"prepared/simargl2021/{name}", recursive=False)
        for name in (*CODE, *CODE_EXTRA):
            archive.add(ROOT / name, arcname=name, recursive=False)
        archive.add(manifest_path, arcname="input-manifest.json", recursive=False)
    print(json.dumps({"archive": str(out), "bytes": out.stat().st_size,
                      "manifest": str(manifest_path), "protocol": manifest["protocol"]}, sort_keys=True))


if __name__ == "__main__":
    main()
