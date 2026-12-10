from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e5_full_nsl import collect_summary, shard_ranges, validate_shard


def row(start, stop, r2, na=0):
    n = len(r2) + na
    return {"start":start,"stop":stop,"routed":n,"explained":n,"predicted_class_counts":{"A":n},
            "lime_r2_na":na,"lime_r2_sorted":r2,"lime_ms_sorted":[25.] * n,
            "max_shap_error":1e-12,"measured_seconds":.1}


def test_shards_cover_short_last_segment():
    assert shard_ranges(10,4)==[(0,4),(4,8),(8,10)]
    with pytest.raises(ValueError):
        shard_ranges(10,0)


def test_summary_checks_global_coverage_and_handles_na():
    one, two = row(0,4,[.2,.3]), row(4,6,[.1],na=1)
    m={"rows":6,"routed":4,"seed":42,"threshold":.1,"threads":2,"versions":{},"shard_rows":4}
    s=collect_summary([one,two],m)
    assert s["not_alerted"]==2 and s["explained"]==4 and s["lime_r2_na"]==1
    assert s["lime_r2"]["p50"]==.2 and s["lime_per_alert_ms"]["n"]==4
    with pytest.raises(ValueError, match="Incomplete"):
        collect_summary([one],m)
    with pytest.raises(ValueError, match="contiguous"):
        collect_summary([one,one],m)
    with pytest.raises(ValueError, match="reconcile"):
        validate_shard(two,4,6,1)
