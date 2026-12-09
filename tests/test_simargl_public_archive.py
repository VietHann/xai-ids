import csv
import io
from pathlib import Path
import sys
import zipfile

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "RoEduNet-SIMARGL2021"))
from public_archive_audit import AUX, LABELS, MEMBERS, NUMERIC, TOP_FEATURES, compare_sets, measure_member


def mock_archive(path, labels, bad_row=False):
    out = io.StringIO()
    table = csv.writer(out)
    table.writerow([*TOP_FEATURES, *AUX, "LABEL"])
    for i, label in enumerate(labels):
        row = dict.fromkeys(NUMERIC, 0)
        if bad_row and i == len(labels) - 1:
            row[NUMERIC[0]] = "inf"
        table.writerow([*["tcp" if c == "PROTOCOL_MAP" else row[c] for c in TOP_FEATURES],
                        1616660040, 1616660040, i, i, label])
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(MEMBERS[0], out.getvalue())


def test_chunked_aggregate_counts_preserve_labels_and_bad_values(tmp_path):
    n, a = "Normal flow", "XMAS Scan"
    f = tmp_path / "sample.zip"
    mock_archive(f, [n, n, a, a], bad_row=True)
    with zipfile.ZipFile(f) as z:
        result, groups = measure_member(z, MEMBERS[0], 1)
    assert result["raw_rows"] == 4
    assert result["n_top_usable"] == 3
    assert result["raw_label_counts"] == {n: 2, a: 2}
    assert result["numeric_nonfinite_float32"][NUMERIC[0]] == 1
    assert result["identifier_time_aliases"]["flow_id_total"] == {"equal": 4, "joint_valid": 4}
    assert groups["Normal"][1].tolist() == [2]
    assert groups["Port Scanning"][1].tolist() == [1]
    assert groups["Normal"][0].tolist() == groups["Port Scanning"][0].tolist()


def test_unknown_labels_are_not_reassigned_as_normal(tmp_path):
    f = tmp_path / "sample.zip"
    mock_archive(f, ["unmapped"])
    with zipfile.ZipFile(f) as z, pytest.raises(ValueError, match="refusing default Normal"):
        measure_member(z, MEMBERS[0], 1)


def test_seen_vector_is_removed_even_when_class_differs():
    def group(*keys):
        return (np.array(keys, dtype=np.uint64), np.arange(1, len(keys) + 1, dtype=np.int64))
    stats = compare_sets({
        MEMBERS[0]: {"Normal": group(1)}, MEMBERS[1]: {"Normal": group(2)},
        MEMBERS[2]: {"Port Scanning": group(1, 3)}, MEMBERS[3]: {"Normal": group(3, 4)},
    })
    assert stats["validation"]["by_class"]["Port Scanning"]["remaining_unique_same_label_vectors"] == 1
    assert stats["test"]["by_class"]["Normal"] == {
        "unique_same_label_vectors": 2, "raw_rows": 3,
        "unique_vectors_seen_in_earlier_splits": 1, "raw_rows_with_earlier_vector": 1,
        "remaining_unique_same_label_vectors": 1,
    }
