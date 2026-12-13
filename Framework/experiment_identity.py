"""Fail-closed identities for the primary E1/E2 matrix recipes (not every exploratory run)."""
import hashlib
import json
import os
import tempfile
from pathlib import Path

# Exactly the order used by the three supported preprocessors; ids are semantically significant.
DATASETS = {
    "nsl-kdd": ("NSL-KDD", ("Normal", "DoS", "Probe", "R2L", "U2R")),
    "cicids-2017": ("CICIDS-2017", ("BENIGN", "DoS/DDoS", "PortScan", "Brute Force",
                                     "Web Attack", "Bot", "Infiltration")),
    "simargl2021": ("RoEduNet-SIMARGL2021", ("Normal", "Denial of Service", "Port Scanning")),
    "simargl2022": ("SIMARGL2022", ("Normal", "Denial of Service", "Port Scanning")),
}

SIMARGL2022_INVENTORY = Path(__file__).resolve().parents[1] / "docs/results/simargl2022-sensor-inventory.json"
SIMARGL2022_CAPTURE_DAYS = {
    "train": [f"2022-03-{day}" for day in range(15, 19)],
    "val": ["2022-03-19"],
    "test": ["2022-03-20"],
}


def simargl2022_inventory(include_malware=False):
    payload = SIMARGL2022_INVENTORY.read_bytes()
    manifest = json.loads(payload)
    members = {name: member for name, member in manifest["members"].items()
               if include_malware or member["alert"] != "Malware"}
    identity = {key: manifest[key] for key in ("source", "dataset_id", "dataset_version", "archive_sha256")}
    identity["inventory_sha256"] = hashlib.sha256(payload).hexdigest()
    identity["source_files_sha256"] = {name: member["sha256"] for name, member in members.items()}
    return identity, members


def check_dataset(alias, folder):
    if alias not in DATASETS:
        raise ValueError(f"Unknown experiment dataset alias: {alias}")
    canonical, classes = DATASETS[alias]
    meta = json.loads((Path(folder) / "meta.json").read_text(encoding="utf-8"))
    if alias in ("simargl2021", "simargl2022"):
        malware = meta.get("include_malware", False)
        if type(malware) is not bool:
            raise ValueError("SIMARGL metadata requires boolean include_malware")
        if malware:
            classes += ("Malware",)
    if (meta.get("dataset") != canonical or meta.get("class_names") != list(classes)
            or meta.get("normal_class") != classes[0] or meta.get("oversample") != "none"):
        raise ValueError(f"Dataset identity mismatch for --{alias}: expected {canonical}, "
                         f"ordered {list(classes)}, normal={classes[0]} and oversample=none.")
    if alias == "simargl2022":
        expected, _ = simargl2022_inventory(malware)
        if meta.get("source_identity") != expected:
            raise ValueError("SIMARGL2022 source identity mismatch")
        policy = meta.get("split_policy")
        if policy not in ("stratified-row", "capture-day-strict") or (
            policy == "capture-day-strict" and (malware or meta.get("capture_days") != SIMARGL2022_CAPTURE_DAYS)
        ):
            raise ValueError("SIMARGL2022 split identity mismatch")
    return meta

def controlled(root, path):
    """Reject pre-existing aliases/special files in managed experiment outputs."""
    base, dest = Path(root).absolute(), Path(path).absolute()
    rel = dest.relative_to(base)
    if ".." in rel.parts or base.is_symlink():
        raise ValueError(f"Unsafe experiment output path: {dest}")
    cur = base
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"Linked experiment output path: {cur}")
        if cur.exists() and not cur.is_dir() and (not cur.is_file() or cur.stat().st_nlink != 1):
            raise ValueError(f"Unsafe experiment output file: {cur}")
    return path


def atomic_text(path, text, root=None):
    """Same-directory exclusive temp, never open/truncate a pre-existing temp path."""
    path = Path(path)
    controlled(root if root is not None else path.parent,path)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",newline="",dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)
