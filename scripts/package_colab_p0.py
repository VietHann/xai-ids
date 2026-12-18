"""Create a checksum-preserving input tarball for the P0 Colab rerun."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = {
    "nsl-kdd": ROOT / ".local/runs/nsl-seed42/prepared",
    "cicids-2017": ROOT / ".local/runs/cic-seed42/prepared",
    "simargl2021": ROOT / ".local/runs/simargl2021-public-e1-prepared",
}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name, directory in DEFAULTS.items():
        p.add_argument(f"--{name}", type=Path, default=directory)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    datasets = {name: getattr(args, name.replace("-", "_")) for name in DEFAULTS}
    required = ("X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl", "X_test.pkl", "Y_test.pkl", "meta.json")
    payload = {"protocol": "p0-multiclass-current-prepared-v2", "datasets": {}}
    for name, folder in datasets.items():
        folder = folder.resolve()
        missing = [part for part in required if not (folder / part).is_file()]
        if missing:
            p.error(f"{folder}: missing inputs {missing}")
        payload["datasets"][name] = {part: digest(folder / part) for part in required}
    code_files = {"Framework/p0_multiclass_matrix.py": ROOT / "Framework/p0_multiclass_matrix.py",
                  "Framework/All_models.py": ROOT / "Framework/All_models.py",
                  "Framework/experiment_identity.py": ROOT / "Framework/experiment_identity.py",
                  "Framework/class_selection.py": ROOT / "Framework/class_selection.py"}
    payload["code_sha256"] = {name: digest(path) for name, path in code_files.items()}
    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = out.with_suffix(out.suffix + ".manifest.json")
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with tarfile.open(out, "w:gz") as tar:
        for name, folder in datasets.items():
            for part in required:
                source = folder.resolve() / part
                if source.is_symlink():
                    p.error(f"Refusing symlink input: {source}")
                tar.add(source, arcname=f"prepared/{name}/{part}", recursive=False)
        for arcname, source in code_files.items():
            tar.add(source, arcname=arcname, recursive=False)
        tar.add(manifest_path, arcname="input-manifest.json", recursive=False)
    print(f"Input archive: {out} ({out.stat().st_size} bytes)")
    print(f"Input manifest: {manifest_path}")


if __name__ == "__main__":
    main()
