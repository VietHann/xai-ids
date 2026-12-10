"""Fail-closed identities for the primary E1/E2 matrix recipes (not every exploratory run)."""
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
}


def check_dataset(alias, folder):
    if alias not in DATASETS:
        raise ValueError(f"Unknown experiment dataset alias: {alias}")
    canonical, classes = DATASETS[alias]
    meta = json.loads((Path(folder) / "meta.json").read_text(encoding="utf-8"))
    if alias == "simargl2021":
        malware = meta.get("include_malware", False)
        if type(malware) is not bool:
            raise ValueError("SIMARGL metadata requires boolean include_malware")
        if malware:
            classes += ("Malware",)
    if (meta.get("dataset") != canonical or meta.get("class_names") != list(classes)
            or meta.get("normal_class") != classes[0] or meta.get("oversample") != "none"):
        raise ValueError(f"Dataset identity mismatch for --{alias}: expected {canonical}, "
                         f"ordered {list(classes)}, normal={classes[0]} and oversample=none.")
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
