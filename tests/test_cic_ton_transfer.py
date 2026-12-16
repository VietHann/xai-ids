import csv
import hashlib
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
import cic_ton_transfer as transfer  # noqa: E402


FEATURES = list(transfer.FEATURE_MAP.values())


def make_archive(path, labels=("Benign", "XSS"), numeric=(0, 1)):
    columns = FEATURES + ["Label", "Attack"] + [f"unused_{i}" for i in range(76)]
    assert len(columns) == 85
    rows = []
    for index, (label, y) in enumerate(zip(labels, numeric)):
        rows.append([float(index + 1)] * len(FEATURES) + [y, label] + [""] * 76)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)
    member = "dataset/data.csv"
    archive_path = path.with_suffix(".zip")
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(path, member)
    return archive_path, member, path.read_bytes()


def patch_inventory(monkeypatch, archive, member, csv_bytes, labels):
    with zipfile.ZipFile(archive) as bundle:
        info = bundle.getinfo(member)
    counts = {name: labels.count(name) for name in dict.fromkeys(labels)}
    monkeypatch.setattr(transfer, "ARCHIVE_BYTES", archive.stat().st_size)
    monkeypatch.setattr(transfer, "ARCHIVE_SHA256", transfer.file_sha256(archive))
    monkeypatch.setattr(transfer, "CSV_MEMBER", member)
    monkeypatch.setattr(transfer, "CSV_BYTES", len(csv_bytes))
    monkeypatch.setattr(transfer, "CSV_CRC32", f"{info.CRC:08x}")
    monkeypatch.setattr(transfer, "CSV_SHA1", hashlib.sha1(csv_bytes).hexdigest())
    monkeypatch.setattr(transfer, "CSV_SHA256", hashlib.sha256(csv_bytes).hexdigest())
    monkeypatch.setattr(transfer, "CLASS_COUNTS", counts)
    monkeypatch.setattr(transfer, "LABELS_BY_FOLDED", {name.casefold(): name for name in counts})
    monkeypatch.setattr(transfer, "TARGET_ROWS", len(labels))


def test_read_target_checks_archive_schema_labels_and_train_scales(tmp_path, monkeypatch):
    csv_path = tmp_path / "target.csv"
    archive, member, content = make_archive(csv_path)
    patch_inventory(monkeypatch, archive, member, content, ["Benign", "XSS"])

    target = transfer.read_target(archive, np.asarray([2.0] * len(FEATURES)))

    assert target["rows"] == 2
    assert target["class_counts"] == {"Benign": 1, "XSS": 1}
    assert target["y"].tolist() == [0, 1]
    assert target["classes"].tolist() == ["Benign", "XSS"]
    assert np.allclose(target["X"], np.asarray([[0.5] * 7, [1.0] * 7], dtype=np.float32))
    assert target["provenance"]["archive_sha256"] == transfer.file_sha256(archive)


def test_read_target_rejects_label_family_mismatch(tmp_path, monkeypatch):
    csv_path = tmp_path / "target.csv"
    archive, member, content = make_archive(csv_path, labels=("Benign", "XSS"), numeric=(0, 0))
    patch_inventory(monkeypatch, archive, member, content, ["Benign", "XSS"])

    with pytest.raises(ValueError, match="disagrees"):
        transfer.read_target(archive, np.ones(len(FEATURES)))
