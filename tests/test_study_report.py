import json
from pathlib import Path
import sys

import pandas as pd
import pytest

FW = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FW))
import study_report
from study_report import SEEDS, build, sha256


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def receipted(path, value):
    write(path, value)
    write(path.with_name(path.name + ".receipt.json"),
          {"report_sha256": sha256(path), "report_bytes": path.stat().st_size})
    return path


def e3(work, dataset="nsl-kdd"):
    for seed in SEEDS:
        for kind, systems in (("single", ("single_tabnet", "single_lgbm")), ("two-lgbm", ("two_lgbm",)),
                              ("two-tabnet", ("two_tabnet",))):
            receipted(work / "reports/e3" / dataset / f"seed{seed}-{kind}.json", {"results": {
                name: {"test": {"gate": {"fpr": .01, "fnr": .2}, "multiclass_macro_f1": seed / 100,
                                "multiclass_mcc": .5, "wrong_attack_type": 3}} for name in systems}})


def e2(root):
    runs = []
    for seed in SEEDS:
        run_dir = root / "nsl-kdd/lgbm_none" / f"seed{seed}"
        metrics = write(run_dir / "runs/lgbm_none" / f"seed{seed}" / "metrics.json", {"seed": seed})
        run = {"dataset": "nsl-kdd", "model": "lgbm", "resampling_method": "none", "seed": seed,
               "files_sha256": {"metrics.json": sha256(metrics)}, "metrics": {"test": {"macro_f1": .7, "mcc": .6}}}
        write(run_dir / "complete.json", run)
        runs.append(run)
    write(root / "manifest.json", {})
    write(root / "summary.json", {"runs": runs, "failures": [], "planned_runs": len(runs)})


def test_report_writes_tables_charts_and_manifest_from_verified_outputs(tmp_path):
    work, out = tmp_path / "study", tmp_path / "study/report"
    e2(tmp_path / "e2")
    e3(work)
    manifest = build(work, tmp_path / "e2", ["e2", "e3"], out)
    table = pd.read_csv(out / "e3.csv")
    assert table["system"].tolist() == ["single_tabnet", "single_lgbm", "two_lgbm", "two_tabnet"]
    assert table["test_macro_f1_mean"].tolist() == pytest.approx([.44] * 4)
    assert table["test_macro_f1_sd"].iloc[0] == pytest.approx(.0158113883)
    assert (out / "e2.png").stat().st_size and "## E3" in (out / "report.md").read_text()
    assert manifest["stages"] == ["e2", "e3"]
    assert all(sha256(out / name) == digest for name, digest in manifest["outputs_sha256"].items())
    assert str(work / "reports/e3/nsl-kdd/seed42-single.json") in manifest["verified_inputs_sha256"]


@pytest.mark.parametrize("damage, message", [
    (lambda work: (work / "reports/e3/nsl-kdd/seed43-single.json").write_text("{}"), "does not match its receipt"),
    (lambda work: (work / "reports/e3/nsl-kdd/seed43-single.json.receipt.json").unlink(), "Missing or linked"),
    (lambda work: (work / "reports/e3/nsl-kdd/seed46-two-lgbm.json").unlink(), "Missing or linked"),
])
def test_report_refuses_changed_unreceipted_or_missing_reports_and_writes_nothing(tmp_path, damage, message):
    work, out = tmp_path / "study", tmp_path / "study/report"
    e3(work)
    damage(work)
    with pytest.raises(ValueError, match=message):
        build(work, tmp_path / "e2", ["e3"], out)
    assert not out.exists()


def test_report_refuses_changed_e2_artifact_and_incomplete_matrix(tmp_path):
    root = tmp_path / "e2"
    e2(root)
    (root / "nsl-kdd/lgbm_none/seed44/runs/lgbm_none/seed44/metrics.json").write_text("{}")
    with pytest.raises(ValueError, match="changed after its receipt"):
        build(tmp_path, root, ["e2"], tmp_path / "out")
    summary = json.loads((root / "summary.json").read_text())
    write(root / "summary.json", {**summary, "planned_runs": 40})
    with pytest.raises(ValueError, match="incomplete"):
        build(tmp_path, root, ["e2"], tmp_path / "out")


def test_report_requires_every_routed_alert_to_be_explained(tmp_path):
    for seed in SEEDS:
        receipted(tmp_path / "e5/nsl-kdd" / f"seed{seed}" / "full-summary.json", {
            "model_seed": seed, "routed": 10, "explained": 9, "lime_r2": {"mean": .1},
            "lime_per_alert_ms": {"mean": 5}, "max_treeshap_additivity_error": 0})
    with pytest.raises(ValueError, match="every routed alert"):
        build(tmp_path, tmp_path / "e2", ["e5"], tmp_path / "out")


def test_table_cells_keep_mean_and_sd_together():
    text = study_report.markdown_table(pd.DataFrame({"dataset": ["x"], "f1_mean": [.5], "f1_sd": [.1],
                                                     "routed_mean": [float("nan")]}))
    assert text.splitlines()[0] == "| dataset | f1 | routed |"
    assert text.splitlines()[2] == "| x | 0.5 ± 0.1 | n/a |"


def test_report_refuses_stages_that_cover_different_datasets(tmp_path):
    e2(tmp_path / "e2")
    e3(tmp_path)
    e3(tmp_path, "cicids-2017")
    with pytest.raises(ValueError, match="Missing E2: cicids-2017"):
        build(tmp_path, tmp_path / "e2", ["e2", "e3"], tmp_path / "out")
    partial = build(tmp_path, tmp_path / "e2", ["e2", "e3"], tmp_path / "partial", allow_partial=True)
    assert partial["missing"] == {"e2": ["cicids-2017"]}
    assert "**Incomplete study.** Missing E2: cicids-2017." in (tmp_path / "partial/report.md").read_text()
    with pytest.raises(ValueError, match="Missing E3: other"):
        build(tmp_path, tmp_path / "e2", ["e3"], tmp_path / "out", {"e3": ["nsl-kdd", "other"]})
    assert build(tmp_path, tmp_path / "e2", ["e3"], tmp_path / "out")["datasets"] == {
        "e3": ["cicids-2017", "nsl-kdd"]}


def test_coverage_checks_e1_e5_and_both_e6_parts():
    frame = lambda *names: pd.DataFrame({"dataset": names})
    e6 = pd.DataFrame({"dataset": ["nsl-kdd", "simargl2021-public-LABEL"], "stage": ["Stage 2", "Stage 1"]})
    tables = {"e1": frame("nsl-kdd", "simargl2021"), "e5": frame("simargl2021-public-LABEL"), "e6": e6}
    found = study_report.coverage_of(tables)
    assert found["e6-stage1"] == ["simargl2021"] and found["e6-stage2"] == ["nsl-kdd"]
    assert study_report.coverage_gaps(found) == {"e5": ["nsl-kdd"], "e6-stage1": ["nsl-kdd"]}
    assert study_report.coverage_gaps(found, {"e1": ["nsl-kdd"], "e5": ["simargl2021"]}) == {}


def test_report_requires_every_planned_e1_model(tmp_path):
    write(tmp_path / "e1/manifest.json", {"models": ["lgbm", "rf"]})
    row = {"dataset": "nsl-kdd", "model": "lgbm", "seed_count": 5}
    pd.DataFrame([row]).to_csv(tmp_path / "e1/summary.csv", index=False)
    with pytest.raises(ValueError, match="lacks planned models: \\['rf'\\]"):
        build(tmp_path, tmp_path / "e2", ["e1"], tmp_path / "out")


def test_report_checks_saved_alert_explanations(tmp_path):
    for seed in SEEDS:
        folder = tmp_path / "e5/nsl-kdd" / f"seed{seed}"
        alerts = write(folder / "alerts-000000.jsonl.gz", seed)
        receipted(folder / "full-summary.json", {
            "model_seed": seed, "routed": 2, "explained": 2, "lime_r2": {"mean": .1},
            "lime_per_alert_ms": {"mean": 5}, "max_treeshap_additivity_error": 0,
            "per_alert_explanations": [{"file": alerts.name, "sha256": sha256(alerts), "alerts": 2}]})
    assert build(tmp_path, tmp_path / "e2", ["e5"], tmp_path / "out")
    write(tmp_path / "e5/nsl-kdd/seed44/alerts-000000.jsonl.gz", "changed")
    with pytest.raises(ValueError, match="changed after the summary"):
        build(tmp_path, tmp_path / "e2", ["e5"], tmp_path / "out")


def test_report_states_when_e2_used_tuned_settings(tmp_path):
    root = tmp_path / "e2"
    e2(root)
    assert build(tmp_path, root, ["e2"], tmp_path / "plain")["tuned_e2_settings"] == {}
    assert "Tuned E2 settings" not in (tmp_path / "plain/report.md").read_text()
    write(root / "manifest.json", {"datasets": {"nsl-kdd": {"tabnet_config": {"params": {}}}, "cicids-2017": {}}})
    assert build(tmp_path, root, ["e2"], tmp_path / "tuned")["tuned_e2_settings"] == {"nsl-kdd": ["tabnet_config"]}
    assert "Tuned E2 settings" in (tmp_path / "tuned/report.md").read_text()
