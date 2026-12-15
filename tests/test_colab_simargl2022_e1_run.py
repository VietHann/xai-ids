from io import BytesIO
from pathlib import Path
import sys
import tarfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from colab_simargl2022_e1_run import extract_checked


def test_extract_checked_restores_regular_files_inside_destination(tmp_path):
    archive_path = tmp_path / "input.tar.gz"
    payload = b"verified prepared split"
    with tarfile.open(archive_path, "w:gz") as archive:
        member = tarfile.TarInfo("prepared/meta.json")
        member.size = len(payload)
        archive.addfile(member, BytesIO(payload))

    output = tmp_path / "out"
    extract_checked(archive_path, output)

    assert (output / "prepared/meta.json").read_bytes() == payload


def test_extract_checked_rejects_path_traversal(tmp_path):
    archive_path = tmp_path / "unsafe.tar.gz"
    payload = b"outside"
    with tarfile.open(archive_path, "w:gz") as archive:
        member = tarfile.TarInfo("../escape.txt")
        member.size = len(payload)
        archive.addfile(member, BytesIO(payload))

    with pytest.raises(ValueError, match="Unsafe tar member"):
        extract_checked(archive_path, tmp_path / "out")


def test_extract_checked_rejects_links(tmp_path):
    archive_path = tmp_path / "link.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        member = tarfile.TarInfo("prepared/link")
        member.type = tarfile.SYMTYPE
        member.linkname = "../../outside"
        archive.addfile(member)

    with pytest.raises(ValueError, match="Unsupported tar member"):
        extract_checked(archive_path, tmp_path / "out")
