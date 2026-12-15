from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from benchmark_simargl_core import percentile_summary  # noqa: E402


def test_percentile_summary_reports_reproducible_batch_throughput():
    result = percentile_summary([1.0, 2.0, 3.0, 4.0, 5.0], 1000)
    assert result == {
        "runs": 5, "p50_seconds": 3.0, "p95_seconds": 4.8,
        "rows_per_second_at_p50": pytest.approx(1000 / 3),
    }


@pytest.mark.parametrize("values", [[], [0.0], [-0.1], [float("nan")]])
def test_percentile_summary_rejects_invalid_durations(values):
    with pytest.raises(ValueError, match="positive finite"):
        percentile_summary(values, 10)
