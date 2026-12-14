import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import benchmark_core_async_xai as benchmark


def test_repeat_csv_preserves_schema_and_row_order(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text("a,b\n1,x\n2,y\n")
    target = tmp_path / "repeated.csv"
    info = benchmark.repeat_csv(source, target, 2)
    with target.open(newline="") as stream:
        rows = list(csv.reader(stream))
    assert info == {"columns": 2, "source_rows": 2, "multiplier": 2, "rows": 4}
    assert rows == [["a", "b"], ["1", "x"], ["2", "y"], ["1", "x"], ["2", "y"]]


def test_benchmark_percentile_uses_interpolated_quantile():
    assert benchmark.percentile([1.0, 2.0, 3.0, 4.0, 5.0], 0.95) == 4.8
