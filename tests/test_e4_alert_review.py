from pathlib import Path
import sys
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"Framework"))
from e4_alert_review import cutoff_for_review, flag_metrics


def test_cutoff_keeps_ties_and_is_frozen_for_test():
    assert cutoff_for_review([0.1,0.1,0.2,0.8],.25) is None
    cut=cutoff_for_review([0.1,0.1,0.2,0.8],.50)
    assert cut==.1
    r=flag_metrics([.09,.10,.2,.9],[1,0,1,0],[0,1,0,1],["a","b"],cut)
    assert r["precision"]==.5 and r["recall"]==.5
    assert r["precision_enrichment"]==1 and r["alerts"]==4
    assert r["false_alarms_by_assigned_type"]=={"a":2,"b":0}


def test_zero_review_and_no_false_alarm_have_undefined_rates():
    r=flag_metrics([.2],[0],[0],["a"],None)
    assert r["precision"] is None and r["recall"] is None and r["flagged"]==0
    with pytest.raises(ValueError):
        cutoff_for_review([float("nan")],.2)
