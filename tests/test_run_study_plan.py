from argparse import Namespace
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_study


def args(tmp_path, core_bundles_root=None):
    return Namespace(
        nsl_kdd=tmp_path / "prepared-nsl", cicids_2017=tmp_path / "prepared-cic",
        simargl2021=None, nsl_bundle=None, nsl_test=None, cic_bundle=None, cic_raw=None,
        stages=["e6"], threads=2, work=tmp_path / "study",
        e2_root=tmp_path / "e2", e3_root=tmp_path / "e3",
        core_bundles_root=core_bundles_root,
    )


def test_e6_plan_adds_stage1_and_stage2_jobs_when_core_bundles_are_available(tmp_path):
    root = tmp_path / "core"
    jobs, inputs = run_study.study_plan(args(tmp_path, root))
    stage1 = [job for job in jobs if "e6_stage1_real_neighbors.py" in job.argv[1]]
    stage2 = [job for job in jobs if "e6_real_neighbors.py" in job.argv[1]]
    assert len(stage1) == len(stage2) == 2
    assert all("--core-bundles-root" in job.argv for job in stage1)
    assert any(root / "nsl-seed42/bundle.json" == path for path in inputs)
    assert any(root / "cic-seed46/bundle.json" == path for path in inputs)
    assert all(job.report is not None and "e6-stage1" in str(job.report) for job in stage1)


def test_e6_plan_keeps_stage2_only_when_core_bundles_are_not_provided(tmp_path):
    jobs, _ = run_study.study_plan(args(tmp_path))
    assert sum("e6_stage1_real_neighbors.py" in job.argv[1] for job in jobs) == 0
    assert sum("e6_real_neighbors.py" in job.argv[1] for job in jobs) == 2


def test_simargl_study_plan_adds_stage1_e6_after_e1(tmp_path):
    value = args(tmp_path)
    value.stages = ["e1", "e6"]
    value.nsl_kdd = value.cicids_2017 = None
    value.simargl2021 = tmp_path / "simargl-prepared"
    jobs, _ = run_study.study_plan(value)
    e1_index = next(i for i, job in enumerate(jobs) if "e1_matrix.py" in job.argv[1])
    simargl_e6_index = next(i for i, job in enumerate(jobs)
                            if "e6_stage1_real_neighbors.py" in job.argv[1])
    job = jobs[simargl_e6_index]
    assert e1_index < simargl_e6_index
    assert "simargl2021-public-LABEL" in job.argv
    assert "--e1-results" in job.argv and str(value.work / "e1") in job.argv
    assert job.report == value.work / "reports/e6-stage1/simargl2021-public-LABEL.json"


def test_simargl_e5_plan_uses_approved_e1_receipts(tmp_path):
    value = args(tmp_path)
    value.stages = ["e1", "e5"]
    value.nsl_kdd = value.cicids_2017 = None
    value.simargl2021 = tmp_path / "simargl-prepared"
    jobs, _ = run_study.study_plan(value)
    e1_index = next(i for i, job in enumerate(jobs) if "e1_matrix.py" in job.argv[1])
    e5_index = next(i for i, job in enumerate(jobs) if "e5_simargl_public.py" in job.argv[1])
    assert e1_index < e5_index
    assert "--e1-results" in jobs[e5_index].argv
    assert jobs[e5_index].report == value.work / "e5/simargl2021-public-LABEL/summary.json"


def test_simargl_downstream_only_requires_all_existing_e1_receipts(tmp_path):
    value = args(tmp_path)
    value.stages = ["e5", "e6"]
    value.nsl_kdd = value.cicids_2017 = None
    value.simargl2021 = tmp_path / "simargl-prepared"
    jobs, inputs = run_study.study_plan(value)
    expected = {value.work / "e1/simargl2021/lgbm" / f"seed{seed}.json"
                for seed in (42, 43, 44, 45, 46)}
    assert expected.issubset(set(inputs))
    assert value.work / "e1/manifest.json" in inputs
    assert value.simargl2021 / "meta.json" in inputs
    assert sum("e5_simargl_public.py" in job.argv[1] for job in jobs) == 1
    assert sum("e6_stage1_real_neighbors.py" in job.argv[1] for job in jobs) == 1


def test_native_e5_plan_censuses_every_seed_and_requires_seed_bundle_root(tmp_path):
    value = args(tmp_path, tmp_path / "bundles")
    value.stages = ["e5"]
    value.nsl_bundle = value.core_bundles_root / "nsl-seed42"
    value.nsl_test = tmp_path / "KDDTest+.txt"
    value.cic_bundle = value.core_bundles_root / "cic-seed42"
    value.cic_raw = tmp_path / "cicids-raw"

    jobs, inputs = run_study.study_plan(value)
    native = [job for job in jobs if "e5_full_" in job.argv[1]]
    assert len(native) == 10
    for dataset, prefix in (("nsl-kdd", "nsl-seed"), ("cicids-2017", "cic-seed")):
        rows = [job for job in native if f"/e5/{dataset}/" in str(job.report)]
        assert len(rows) == 5
        for seed in range(42, 47):
            job = next(row for row in rows if f"seed{seed}" in str(row.report))
            assert str(value.core_bundles_root / f"{prefix}{seed}") in job.argv
            assert "--save-alerts" in job.argv
            assert job.report == value.work / "e5" / dataset / f"seed{seed}" / "full-summary.json"
            bundle_json = value.core_bundles_root / f"{prefix}{seed}" / "bundle.json"
            assert bundle_json in inputs

    value.core_bundles_root = None
    value.e5_bundles_root = None
    value.nsl_bundle = value.cic_bundle = None
    try:
        run_study.study_plan(value)
    except ValueError as exc:
        assert "Five-seed NSL/CICIDS E5 requires" in str(exc)
    else:
        raise AssertionError("Native E5 must not silently plan only one seed")


def test_runner_reuses_only_receipted_reports_and_preserves_stale_artifacts(tmp_path, monkeypatch, capsys):
    script = tmp_path / "job.py"
    script.write_text("# stable job source\n", encoding="utf-8")
    source = tmp_path / "input.csv"
    source.write_text("source-v1\n", encoding="utf-8")
    report = tmp_path / "report.json"
    work = tmp_path / "study"
    job = run_study.Job((sys.executable, str(script), "--out", str(report)), report, (source,))
    calls = []

    def fake_run(argv, env, check):
        calls.append(tuple(argv))
        Path(argv[argv.index("--out") + 1]).write_text('{"run": %d}\n' % len(calls), encoding="utf-8")

    monkeypatch.setattr(run_study.subprocess, "run", fake_run)
    run_study.run_study([job], [], work, 1)
    first_report = report.read_text(encoding="utf-8")
    run_study.run_study([job], [], work, 1)
    assert len(calls) == 1
    assert "Reused verified report" in capsys.readouterr().out

    source.write_text("source-v2\n", encoding="utf-8")
    run_study.run_study([job], [], work, 1)
    assert len(calls) == 2
    recovered = list((tmp_path / ".recovery").glob("report.json.*.bak"))
    assert any(path.read_text(encoding="utf-8") == first_report for path in recovered)

    report.write_text("tampered\n", encoding="utf-8")
    run_study.run_study([job], [], work, 1)
    assert len(calls) == 3
    recovered = list((tmp_path / ".recovery").glob("report.json.*.bak"))
    assert any(path.read_text(encoding="utf-8") == "tampered\n" for path in recovered)
    assert run_study.report_receipt_path(report).is_file()


def test_runner_invalidates_report_when_runtime_identity_changes(tmp_path, monkeypatch):
    script = tmp_path / "job.py"
    script.write_text("# stable job source\n", encoding="utf-8")
    source = tmp_path / "input.csv"
    source.write_text("source-v1\n", encoding="utf-8")
    report = tmp_path / "report.json"
    job = run_study.Job((sys.executable, str(script), "--out", str(report)), report, (source,))
    calls = []
    runtime = {"python": "3.12", "platform": "linux-test", "distributions": []}

    def fake_run(argv, env, check):
        calls.append(tuple(argv))
        Path(argv[argv.index("--out") + 1]).write_text('{"run": %d}\n' % len(calls), encoding="utf-8")

    monkeypatch.setattr(run_study.subprocess, "run", fake_run)
    monkeypatch.setattr(run_study, "_runtime_environment", lambda: dict(runtime))
    run_study.run_study([job], [], tmp_path / "study", 1)
    run_study.run_study([job], [], tmp_path / "study", 1)
    assert len(calls) == 1

    runtime["platform"] = "different-linux-test"
    run_study.run_study([job], [], tmp_path / "study", 1)
    assert len(calls) == 2
    recovered = list((tmp_path / ".recovery").glob("report.json.*.bak"))
    assert any(path.read_text(encoding="utf-8") == '{"run": 1}\n' for path in recovered)


def test_e2_plan_has_no_tuned_flags_by_default(tmp_path):
    value = args(tmp_path)
    value.stages = ["e2"]
    jobs, _ = run_study.study_plan(value)
    e2 = [job for job in jobs if "e2_budget_matrix.py" in job.argv[1]]
    assert len(e2) == 1
    assert not any(flag.startswith("--") and "config" in flag for flag in e2[0].argv)


def test_e2_plan_passes_tuned_configs_when_given(tmp_path):
    value = args(tmp_path)
    value.stages = ["e2"]
    value.nsl_tabnet_config = tmp_path / "nsl-tabnet.json"
    value.cicids_tabnet_config = tmp_path / "cic-tabnet.json"
    value.nsl_kmeans_config = tmp_path / "nsl-kmeans.json"
    value.cicids_kmeans_config = tmp_path / "cic-kmeans.json"
    jobs, _ = run_study.study_plan(value)
    argv = [job for job in jobs if "e2_budget_matrix.py" in job.argv[1]][0].argv
    assert argv[argv.index("--nsl-tabnet-config") + 1] == str(tmp_path / "nsl-tabnet.json")
    assert argv[argv.index("--cicids-tabnet-config") + 1] == str(tmp_path / "cic-tabnet.json")
    assert argv[argv.index("--nsl-kmeans-config") + 1] == str(tmp_path / "nsl-kmeans.json")
    assert argv[argv.index("--cicids-kmeans-config") + 1] == str(tmp_path / "cic-kmeans.json")


def test_e6_with_core_bundles_declares_every_bundle_and_uses_the_core_gate(tmp_path):
    root = tmp_path / "core"
    jobs, inputs = run_study.study_plan(args(tmp_path, root))
    for dataset, prefix in (("nsl-kdd", "nsl-seed"), ("cicids-2017", "cic-seed")):
        bundles = {root / f"{prefix}{seed}" for seed in range(42, 47)}
        for job in (job for job in jobs if dataset in job.argv):
            assert bundles <= set(job.input_roots)
            gate = root / f"{prefix}42/experiment" / dataset / "stage1/seed42"
            assert job.argv[job.argv.index("--stage1-dir") + 1] == str(gate)
    assert not any(tmp_path / "e3" in path.parents for path in inputs)


def test_e6_without_core_bundles_still_uses_and_requires_the_e3_gate(tmp_path):
    jobs, inputs = run_study.study_plan(args(tmp_path))
    gate = tmp_path / "e3/nsl-kdd/stage1/seed42"
    job = next(job for job in jobs if "nsl-kdd" in job.argv)
    assert job.argv[job.argv.index("--stage1-dir") + 1] == str(gate) and gate in job.input_roots
    assert gate / "score_manifest.json" in inputs


def test_report_runs_last_and_covers_the_selected_experiments(tmp_path):
    value = args(tmp_path, tmp_path / "core")
    value.stages = ["e3", "e6", "report"]
    jobs, _ = run_study.study_plan(value)
    job = jobs[-1]
    assert "study_report.py" in job.argv[1] and job.report == value.work / "report/manifest.json"
    start = job.argv.index("--stages") + 1
    assert job.argv[start:job.argv.index("--expect")] == ("e3", "e6")
    names = [job.argv[i + 1] for i, item in enumerate(job.argv) if item == "--expect"]
    assert names == ["e3=nsl-kdd,cicids-2017", "e6-stage1=nsl-kdd,cicids-2017", "e6-stage2=nsl-kdd,cicids-2017"]
    assert set(job.input_roots) == {value.work / "reports" / name for name in ("e3", "e6", "e6-stage1")}
    assert "report" in run_study.PHASES


def test_report_alone_needs_no_dataset_and_covers_all_experiments(tmp_path):
    value = args(tmp_path)
    value.stages, value.nsl_kdd, value.cicids_2017 = ["report"], None, None
    jobs, inputs = run_study.study_plan(value)
    assert len(jobs) == 1 and inputs == []
    assert all(phase in jobs[0].argv for phase in ("e1", "e2", "e3", "e4", "e5", "e6"))


def test_report_alone_declares_existing_stage1_e6_reports(tmp_path):
    value = args(tmp_path)
    value.stages, value.nsl_kdd, value.cicids_2017 = ["report"], None, None
    folder = value.work / "reports/e6-stage1"
    folder.mkdir(parents=True)
    jobs, _ = run_study.study_plan(value)
    assert folder in jobs[0].input_roots


def test_e5_refuses_a_prepared_dataset_without_its_original_source(tmp_path):
    value = args(tmp_path, tmp_path / "core")
    value.stages = ["e1", "e5", "report"]
    value.simargl2021 = tmp_path / "simargl"
    value.nsl_test = tmp_path / "KDDTest+.txt"
    with pytest.raises(ValueError, match="E5 cicids-2017 requires"):
        run_study.study_plan(value)
    value.cic_raw = tmp_path / "raw"
    report = run_study.study_plan(value)[0][-1]
    assert "e5=nsl-kdd,cicids-2017,simargl2021" in report.argv


def test_runner_refuses_linked_inputs_before_the_first_job(tmp_path, monkeypatch):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "a").write_text("x")
    (bundle / "b").hardlink_to(bundle / "a")
    started = []
    monkeypatch.setattr(run_study.subprocess, "run", lambda *a, **k: started.append(a))
    jobs = [run_study.command("first.py"),
            run_study.command("later.py", report=tmp_path / "work/r.json", input_roots=(bundle,))]
    with pytest.raises(ValueError, match="Linked study input"):
        run_study.run_study(jobs, [], tmp_path / "work", 1)
    assert not started
