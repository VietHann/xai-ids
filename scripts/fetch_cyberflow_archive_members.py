#!/usr/bin/env python3
"""Fetch selected members from the public CyberFlowIoT ZIP using HTTP ranges.

The archive is ~18 GB, so downloading it wholesale is unnecessary. Only named
members are written to disk. Each output is CRC-checked by zipfile and receives
a SHA-256 receipt. The range reader keeps a small aligned-block cache.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import urllib.request
import zipfile


class HttpRangeReader:
    def __init__(self, url: str, block_size: int = 8 << 20):
        self.url = url
        self.block_size = block_size
        self.position = 0
        self._blocks: dict[int, bytes] = {}
        request = urllib.request.Request(url, headers={"Range": "bytes=0-0"})
        with urllib.request.urlopen(request, timeout=90) as response:
            content_range = response.headers.get("Content-Range", "")
            match = re.fullmatch(r"bytes 0-0/(\d+)", content_range)
            if response.status != 206 or not match or len(response.read()) != 1:
                raise OSError("Archive host did not honor the initial byte range")
            self.size = int(match.group(1))

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = 0) -> int:
        if whence == 0:
            position = offset
        elif whence == 1:
            position = self.position + offset
        elif whence == 2:
            position = self.size + offset
        else:
            raise ValueError("Invalid seek origin")
        if position < 0:
            raise ValueError("Negative seek position")
        self.position = position
        return position

    def _get_block(self, number: int) -> bytes:
        if number in self._blocks:
            return self._blocks[number]
        start = number * self.block_size
        end = min(self.size, start + self.block_size) - 1
        request = urllib.request.Request(
            self.url, headers={"Range": f"bytes={start}-{end}"}
        )
        with urllib.request.urlopen(request, timeout=180) as response:
            expected = f"bytes {start}-{end}/{self.size}"
            if response.status != 206 or response.headers.get("Content-Range") != expected:
                raise OSError(f"Archive host returned an invalid range for block {number}")
            data = response.read()
        if len(data) != end - start + 1:
            raise OSError(f"Truncated archive range for block {number}")
        self._blocks[number] = data
        # Keep at most two adjacent blocks so sequential member reads stay fast.
        for stale in sorted(self._blocks)[:-2]:
            del self._blocks[stale]
        return data

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            size = self.size - self.position
        size = min(size, max(0, self.size - self.position))
        chunks: list[bytes] = []
        while size:
            number, offset = divmod(self.position, self.block_size)
            block = self._get_block(number)
            count = min(size, len(block) - offset)
            if count <= 0:
                break
            chunks.append(block[offset:offset + count])
            self.position += count
            size -= count
        return b"".join(chunks)

    def close(self) -> None:
        self._blocks.clear()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--members", nargs="+")
    parser.add_argument("--list-matching", nargs="+")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    if bool(args.members) == bool(args.list_matching):
        parser.error("provide exactly one of --members or --list-matching")
    if args.members and args.receipt is None:
        parser.error("--receipt is required with --members")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    reader = HttpRangeReader(args.url)
    outputs = {}
    with zipfile.ZipFile(reader) as archive:
        if args.list_matching:
            names = [info.filename for info in archive.infolist()
                     if all(part.lower() in info.filename.lower()
                            for part in args.list_matching)]
            print(json.dumps({"archive_bytes": reader.size, "matches": names}, indent=2))
            return 0
        for name in args.members:
            info = archive.getinfo(name)
            target = args.out_dir / Path(name).name
            temporary = target.with_suffix(target.suffix + ".part")
            with archive.open(info) as source, temporary.open("wb") as destination:
                while block := source.read(1 << 20):
                    destination.write(block)
            temporary.replace(target)
            outputs[name] = {
                "bytes": target.stat().st_size,
                "crc32": f"{info.CRC:08x}",
                "sha256": sha256(target),
                "output": str(target),
            }
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps({
        "archive_url": args.url,
        "archive_bytes": reader.size,
        "members": outputs,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"archive_bytes": reader.size, "members": outputs}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
