from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Framework"))
import compare_rq5_reference as compare


def test_all_reference_classes_have_five_distinct_features():
    for table in compare.REFERENCE.values():
        for features in table["classes"].values():
            assert len(features) == 5
            assert len({compare.canonical_feature(feature) for feature in features}) == 5


def test_known_feature_aliases_are_explicit():
    assert compare.canonical_feature("FLOW_DURATION_MS") == "flowdurationmilliseconds"
    assert compare.canonical_feature("Init_Win_Bytes_Bwd") == "initwinbytesbackward"
    assert compare.canonical_feature("Packed Length Std") == "packetlengthstd"


def test_comparison_reconciles_all_reference_classes_and_caveats():
    rows, provenance = compare.compare(
        ROOT / "docs/handoff-original/XAI-IDS.pdf",
        ROOT / "docs/results/core-local-global-nsl-seed42.json",
        ROOT / "docs/results/core-local-global-cicids-seed42.json",
    )
    assert len(rows) == 15
    assert sum(row["dataset"] == "nsl-kdd" and row["class"] == "DoS"
               and row["overlap_count"] == 0 for row in rows) == 1
    sim_normal = next(row for row in rows if row["dataset"] == "simargl2021-public-LABEL"
                      and row["class"] == "Normal")
    assert "false positives" in sim_normal["local_subset"]
    assert sim_normal["overlap_count"] == 3
    assert provenance["simargl_protocol"] == "e5-simargl2021-grouped-vector-v1"
    sim_dos = next(row for row in rows if row["dataset"] == "simargl2021-public-LABEL"
                   and row["class"] == "Denial of Service")
    assert sim_dos["overlap_count"] == 2
    sim_portscan = next(row for row in rows if row["dataset"] == "simargl2021-public-LABEL"
                        and row["class"] == "Port Scanning")
    assert sim_portscan["overlap_count"] == 4
    assert "not a reproduction" in provenance["interpretation"]


def test_comparison_rejects_superseded_simargl_public_e5():
    with pytest.raises(ValueError, match="grouped-vector E1/E5 receipts"):
        compare.compare(
            ROOT / "docs/handoff-original/XAI-IDS.pdf",
            ROOT / "docs/results/core-local-global-nsl-seed42.json",
            ROOT / "docs/results/core-local-global-cicids-seed42.json",
            ROOT / "docs/results/e5-simargl-public.json",
        )


def test_comparison_fails_if_reference_pdf_hash_changes(tmp_path):
    bad_pdf = tmp_path / "other.pdf"
    bad_pdf.write_bytes(b"not the archived source")
    with pytest.raises(ValueError, match="does not match"):
        compare.compare(bad_pdf, Path("missing"), Path("missing"), Path("missing"))
