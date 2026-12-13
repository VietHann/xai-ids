from argparse import Namespace
from pathlib import Path
import sys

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
