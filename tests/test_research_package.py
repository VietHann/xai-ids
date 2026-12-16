import hashlib
from pathlib import Path
import sys
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import package_research_results as package  # noqa: E402


def test_package_embeds_explicit_report_source_and_rebuilds_deterministically(tmp_path):
    repo = Path(__file__).resolve().parents[1]
    aggregate = tmp_path / "aggregate"
    aggregate.mkdir()
    for extension, count in package.EXPECTED_COUNTS.items():
        for index in range(count):
            (aggregate / f"plot-{index:02d}{extension}").write_bytes(f"{extension}-{index}".encode())

    archive, first_hash, counts = package.build_bundle(
        repo, aggregate, tmp_path / "bundle", "9acd94c"
    )
    assert counts == package.EXPECTED_COUNTS
    with zipfile.ZipFile(archive) as bundle:
        readme = bundle.read("README.txt").decode("utf-8")
        assert "report_research.py tại mã 9acd94c" in readme
        assert "report/p0-current-rerun.md" in bundle.namelist()
        assert "report/results/p0-current-v2/per-seed-classes.csv" in bundle.namelist()
        assert bundle.testzip() is None
        for line in bundle.read("MANIFEST.sha256").decode().splitlines():
            expected, name = line.split("  ", 1)
            assert hashlib.sha256(bundle.read(name)).hexdigest() == expected

    _, second_hash, _ = package.build_bundle(repo, aggregate, tmp_path / "bundle", "9acd94c")
    assert first_hash == second_hash


def test_package_cli_requires_report_source_commit(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["package_research_results.py"])
    with pytest.raises(SystemExit) as error:
        package.main()
    assert error.value.code == 2
