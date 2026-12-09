"""Regression coverage for matched whole-epoch budgets."""
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from e2_budget_matrix import epoch_plan


@pytest.mark.parametrize("plain,balanced", [(52767,165336),(46379,264222)])
def test_primary_data_budgets_match(plain,balanced):
    p=epoch_plan(plain,balanced,1600)
    n,b=[p[k]["max_updates"] for k in ("none","balanced")]
    assert min(n,b)>=1400 and max(n,b)<=1600
    assert abs(n-b)/max(n,b)<=0.02
    assert p["none"]["epochs"]>p["balanced"]["epochs"]


def test_unachievable_cap_fails_instead_of_comparing_different_budgets():
    with pytest.raises(ValueError,match="No comparable"):
        epoch_plan(52767,165336,100)
