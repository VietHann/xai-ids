import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
import nsl_core
from threshold_audit import file_sha256


def test_cic_requires_eight_distinct_source_files(tmp_path):
    for i in range(8):
        p = tmp_path / f"capture-{i}.pcap_ISCX.csv"
        p.write_text(f"dummy-{i}")
    assert len(nsl_core.cic_sources(tmp_path)) == 8
    (tmp_path / "capture-0.pcap_ISCX.csv").write_text("dummy-1")
    with pytest.raises(ValueError, match="distinct"):
        nsl_core.cic_sources(tmp_path)
    (tmp_path / "capture-1.pcap_ISCX.csv").unlink()
    with pytest.raises(ValueError, match="eight"):
        nsl_core.cic_sources(tmp_path)


def test_cic_bundle_is_data_specific_and_routes_with_raw_flag(tmp_path, monkeypatch):
    root = tmp_path / "bundle"
    ds = nsl_core.CIC_DATASET
    files = {}
    for p in nsl_core.bundle_files(root, 42, ds):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(p.name)
        files[p.relative_to(root).as_posix()] = file_sha256(p)
    (root / "bundle.json").write_text(json.dumps({"schema_version":1, "recipe":nsl_core.RECIPES[ds],
                                                 "seed":42, "files":files}))
    assert nsl_core.verify_bundle(root, ds) == 42
    with pytest.raises(ValueError, match="requested dataset"):
        nsl_core.verify_bundle(root)
    a = SimpleNamespace(bundle=root, input_csv=tmp_path/"features.csv", out_json=tmp_path/"report.json",
                        out_html=tmp_path/"report.html", max_explained=2, use_alert_id=True)
    calls = []
    monkeypatch.setattr(nsl_core, "run", lambda *args: calls.append(args))
    nsl_core.detect(a, ds)
    (arg,) = calls
    assert arg[arg.index("--dataset") + 1] == ds
    assert arg[arg.index("--cic-transform-spec") + 1].name == "cic-transform.json"
    assert "--nsl-transform-spec" not in arg
