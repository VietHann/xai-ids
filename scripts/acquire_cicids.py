"""Acquire the archived CICIDS-2017 MachineLearningCVE flow CSV release."""
import argparse
import hashlib
import json
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
REVISION = "811c007f08d693a8a8b4226c197c138391806ce6"
MIRROR = "https://huggingface.co/datasets/bencorn/CICIDS2017"
ARCHIVE = "MachineLearningCSV.zip"
SHA256 = "c3f26274b36c837ccf28ffd2dbf4582941c30b3ee70a635c6e5b2f87c4727928"
NAMES = {
    "Wednesday-workingHours", "Tuesday-WorkingHours", "Monday-WorkingHours",
    "Thursday-WorkingHours-Morning-WebAttacks", "Thursday-WorkingHours-Afternoon-Infilteration",
    "Friday-WorkingHours-Morning", "Friday-WorkingHours-Afternoon-PortScan",
    "Friday-WorkingHours-Afternoon-DDos",
}


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def acquire(directory, supplied):
    directory.mkdir(parents=True, exist_ok=True)
    archive = supplied or directory / ARCHIVE
    with TemporaryDirectory(dir=directory, prefix=".acquire-") as work:
        staging = Path(work)
        if not archive.exists() and supplied is None:
            downloaded = staging / ARCHIVE
            with urlopen(f"{MIRROR}/resolve/{REVISION}/csvs/{ARCHIVE}", timeout=90) as remote, downloaded.open("xb") as out:
                copyfileobj(remote, out)
            if digest(downloaded) != SHA256:
                raise ValueError("Downloaded archive does not match the pinned revision")
            downloaded.rename(archive)
        if digest(archive) != SHA256:
            raise ValueError(f"SHA-256 mismatch: {archive}")
        with ZipFile(archive) as zipped:
            entries = [i for i in zipped.infolist() if not i.is_dir()]
            expected = {f"MachineLearningCVE/{name}.pcap_ISCX.csv" for name in NAMES}
            if len(entries) != len(expected) or {i.filename for i in entries} != expected:
                raise ValueError("Unexpected CICIDS-2017 member inventory")
            members = {}
            for entry in sorted(entries, key=lambda i: i.filename):
                name = Path(entry.filename).name
                dest = directory / name
                candidate = staging / name
                # Reading to EOF also runs the ZIP member CRC check.
                with zipped.open(entry) as incoming, candidate.open("xb") as outgoing:
                    copyfileobj(incoming, outgoing)
                checksum = digest(candidate)
                if dest.exists():
                    if digest(dest) != checksum:
                        raise ValueError(f"Existing CSV differs from the pinned archive: {dest}")
                else:
                    candidate.rename(dest)
                members[name] = {"bytes": entry.file_size, "crc32": f"{entry.CRC:08x}", "sha256": checksum}
        manifest = {
            "source": f"{MIRROR}/tree/{REVISION}/csvs", "archive_sha256": SHA256, "members": members,
        }
        report = staging / "source.json"
        report.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        report.replace(directory / report.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=ROOT / ".local/data/cicids-2017")
    parser.add_argument("--archive", type=Path, help="Reuse this already downloaded archive")
    args = parser.parse_args()
    try:
        acquire(args.directory, args.archive)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Verified eight CICIDS-2017 CSVs in {args.directory}")


if __name__ == "__main__":
    main()
