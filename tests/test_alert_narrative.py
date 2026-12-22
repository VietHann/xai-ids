from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from alert_narrative import CLASSES, FEATURES, add_analyst_notes, analyst_note, describe_feature
from e5_explain_alerts import render_html
from experiment_identity import DATASETS


def alert(**changes):
    top = lambda *items: {"top_features": [{"feature": n, "transformed_value": 1.0, "weight": w} for n, w in items]}
    value = {"alert_id": "a", "predicted_attack_class": "R2L", "stage1_attack_score": .9, "stage1_threshold": .1,
             "low_stage2_confidence": True, "stage2_class_probabilities": {"DoS": .3, "R2L": .6, "U2R": .1},
             "explanation": {"status": "explained", "stage1_tree_shap": top(("hot", 2.0), ("src_bytes", -1.0), ("land", 0.0)),
                             "stage2_masks": top(("service_ftp", .7))}}
    value.update(changes)
    return value


def test_note_restates_scores_and_directions_from_the_alert():
    note = analyst_note(alert(), "nsl-kdd")
    assert "R2L first (60.0%), ahead of DoS (30.0%)" in note["assessment"]
    assert "confirm it manually" in note["assessment"]
    assert note["stage2_margin_to_second_class"] == pytest.approx(.3)
    assert [(i["feature"], i["effect"]) for i in note["why_flagged"]] == [
        ("hot", "raises the Attack score"), ("src_bytes", "lowers the Attack score")]
    assert note["why_this_type"][0]["meaning"] == "destination service is ftp"
    assert note["suggested_checks"] and any("not validated" in text for text in note["caveats"])


def test_note_refuses_inconsistent_or_unexplained_alerts():
    with pytest.raises(ValueError, match="disagrees"):
        analyst_note(alert(predicted_attack_class="DoS"), "nsl-kdd")
    with pytest.raises(ValueError, match="explained alert"):
        analyst_note(alert(explanation={"status": "not_explained_limit"}), "nsl-kdd")


def test_reference_text_covers_every_study_attack_class():
    for dataset in FEATURES:
        assert set(DATASETS[dataset][1][1:]) <= set(CLASSES)
    assert describe_feature("cicids-2017", "unknown column") == "no description available"


def test_only_explained_alerts_get_a_note_and_html_escapes_it():
    rows = [alert(), alert(alert_id="b", explanation={"status": "not_explained_limit"})]
    rows[0]["explanation"]["stage1_tree_shap"]["top_features"][0]["feature"] = "<img src=x>"
    rows[0]["explanation"]["stage2_lime"] = {"terms": [], "surrogate_r2": .1}
    add_analyst_notes(rows, "nsl-kdd", 1)
    assert "analyst_note" in rows[0]["explanation"] and "analyst_note" not in rows[1]["explanation"]
    page = render_html({"counts": {"alerts": 2}, "alerts": rows}, 20)
    assert "Analyst note" in page and "R2L 0.600" in page and "<img" not in page
