"""Download the pinned UQ archive and run the CIC-ToN-IoT transfer on Colab."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request
import zipfile

ROOT = Path("/content")
REPO = ROOT / "xai-ids-transfer"
sys.path.insert(0, str(REPO / "Framework"))

try:
    import lightgbm  # noqa: F401
except ImportError:
    subprocess.run([sys.executable, "-m", "pip", "install", "lightgbm"], check=True)

from cic_ton_transfer import (  # noqa: E402
    ARCHIVE_BYTES,
    ARCHIVE_SHA256,
    run_transfer,
)


FILE_UUID = "127784c0-ef9d-11ed-a964-b70596e96ad5"
API_URL = f"https://api.rdm.uq.edu.au/datasets/{FILE_UUID}/download"
ARCHIVE = ROOT / "cic-ton-iot-uq-v4.zip"
SOURCE_NPZ = ROOT / "cic-ton-transfer-source.npz"
SOURCE_MANIFEST = ROOT / "cic-ton-transfer-source.json"
RESULT = ROOT / "cic-ton-transfer-result-20261217.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download_archive() -> dict:
    if ARCHIVE.exists():
        raise FileExistsError(f"Refusing to reuse or overwrite prior archive: {ARCHIVE}")
    request = urllib.request.Request(API_URL, headers={"User-Agent": "xai-ids-research/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        metadata = json.load(response)
    if (metadata.get("uuid") != FILE_UUID or metadata.get("accessType") != "OPEN"
            or metadata.get("canDownload") is not True or metadata.get("packagingStatus") != 0):
        raise ValueError("UQ RDM metadata differs from the locked public dataset record")
    url = metadata.get("url")
    if not isinstance(url, str) or not url.startswith(
            "https://uq-rdm-datasets.s3.ap-southeast-2.amazonaws.com/"):
        raise ValueError("Unexpected UQ RDM signed download URL")

    partial = ARCHIVE.with_suffix(".zip.partial")
    if partial.exists():
        raise FileExistsError(f"Refusing to overwrite an earlier partial download: {partial}")
    digest = hashlib.sha256()
    total = 0
    request = urllib.request.Request(url, headers={"User-Agent": "xai-ids-research/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response, partial.open("xb") as output:
            while block := response.read(1024 * 1024):
                output.write(block)
                digest.update(block)
                total += len(block)
            output.flush()
            os.fsync(output.fileno())
        if total != ARCHIVE_BYTES or digest.hexdigest() != ARCHIVE_SHA256:
            raise ValueError("Downloaded UQ archive size or SHA-256 differs from the locked artifact")
        with zipfile.ZipFile(partial) as archive:
            if len(archive.namelist()) != 7:
                raise ValueError("UQ archive member inventory differs from the locked artifact")
        partial.replace(ARCHIVE)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    return {"download_metadata": metadata, "archive_bytes": total,
            "archive_sha256": digest.hexdigest()}


def main() -> None:
    for path in (SOURCE_NPZ, SOURCE_MANIFEST):
        if not path.is_file():
            raise FileNotFoundError(f"Missing uploaded source artifact: {path}")
    if RESULT.exists():
        raise FileExistsError(f"Refusing to overwrite prior transfer result: {RESULT}")

    print(json.dumps({"stage": "download_start", "source_npz_sha256": sha256(SOURCE_NPZ)}), flush=True)
    download_receipt = download_archive()
    print(json.dumps({"stage": "archive_verified", "archive_bytes": download_receipt["archive_bytes"],
                      "archive_sha256": download_receipt["archive_sha256"]}), flush=True)
    metadata_receipt = {
        key: download_receipt["download_metadata"].get(key)
        for key in ("id", "uuid", "packagingStatus", "accessType", "canDownload")
    }
    report = run_transfer(ARCHIVE, SOURCE_NPZ, SOURCE_MANIFEST, RESULT,
                          download_metadata=metadata_receipt)
    print(json.dumps({"stage": "completed", "result": str(RESULT),
                      "mean_sd_across_seeds": report["mean_sd_across_seeds"]}, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
