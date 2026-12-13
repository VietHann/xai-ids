"""Fetch or validate the full NSL-KDD files used by the recorded CPU reproduction."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

REPO = Path(__file__).resolve().parents[1]
MIRROR = "https://raw.githubusercontent.com/defcom17/NSL_KDD/27bbbdf5c5cccf9970b8b6037a0f19dc09c5a0a9"
FILES = {
    "KDDTrain+.txt": (125973, "1b86d2f957b33082081bba410fe129b475efebcc13c9014c3f447c8271aadf95"),
    "KDDTest+.txt": (22544, "fa46b0935342616aa83b7c2578db355b6a7aaabbc492248172c7a1e8b7ab8f84"),
}


def validate(path, rows, digest):
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024**2), b""):
            checksum.update(block)
    if checksum.hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch: {path}")
    count = 0
    with path.open(encoding="ascii", newline="") as source:
        for count, row in enumerate(csv.reader(source), 1):
            if len(row) != 43:
                raise ValueError(f"Expected 43 fields in {path}, row {count}")
    if count != rows:
        raise ValueError(f"Expected {rows} rows in {path}, found {count}")


def acquire(directory, name, rows, digest):
    target = directory / name
    if target.exists():
        validate(target, rows, digest)
        return "verified existing"
    bundled = REPO / "Framework" / name
    use_bundled = bundled.is_file()
    url = f"{MIRROR}/{name.replace('+', '%2B')}"
    with NamedTemporaryFile(dir=directory, prefix=f".{name}.", delete=False) as temporary:
        download = Path(temporary.name)
        try:
            source = bundled.open("rb") if use_bundled else urlopen(url, timeout=60)
            with source:
                copyfileobj(source, temporary)
            temporary.close()
            validate(download, rows, digest)
            try:
                os.link(download, target)
            except FileExistsError:
                validate(target, rows, digest)
                return "verified existing"
        finally:
            download.unlink(missing_ok=True)
    return f"copied {bundled}" if use_bundled else f"downloaded {url}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=REPO / ".local/data/nsl-kdd")
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    try:
        for name, (rows, digest) in FILES.items():
            source = acquire(args.directory, name, rows, digest)
            print(f"{args.directory / name}: {source}; {rows} rows, SHA-256 {digest}")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
