from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from verify_simargl_grouped_e1 import verify  # noqa: E402


def test_grouped_simargl_e1_artifacts_and_aggregates_are_consistent():
    repo = Path(__file__).resolve().parents[1]
    result = verify(repo / "docs/results/e1-simargl2021-grouped-vector")

    assert result["status"] == "verified"
    assert result["complete_runs"] == 35
    assert result["test_pairs"] == 380_959
    assert result["conflicting_vector_groups_retained"] == 2_773
    assert result["summary_rows"] == 7
    assert result["class_rows"] == 28
