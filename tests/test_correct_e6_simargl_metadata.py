import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import correct_e6_simargl_metadata as correction


def test_metadata_correction_preserves_source_and_all_non_text_content(tmp_path, monkeypatch):
    repo = Path(__file__).resolve().parents[1]
    source = repo / "docs/results/e6-stage1-simargl-grouped-vector/result.json"
    original_bytes = source.read_bytes()
    monkeypatch.setattr(correction, "REPO", repo)
    corrected = tmp_path / "result-metadata-corrected.json"
    receipt = tmp_path / "metadata-correction-receipt.json"

    audit = correction.build(source, corrected, receipt)

    original = json.loads(original_bytes)
    result = json.loads(corrected.read_text(encoding="utf-8"))
    recorded = json.loads(receipt.read_text(encoding="utf-8"))
    assert source.read_bytes() == original_bytes
    assert result["test_scope"] == correction.NEW_SCOPE
    assert result["limitations"][-1] == correction.NEW_LIMITATION
    assert result["models"] == original["models"]
    assert result["prepared_input_sha256"] == original["prepared_input_sha256"]
    assert recorded["source_sha256"] == audit["source_sha256"]
    assert recorded["corrected_sha256"] == audit["corrected_sha256"]
    assert recorded["result_metrics_or_provenance_modified"] is False


def test_metadata_correction_rejects_unrecognized_source_description(tmp_path):
    source = tmp_path / "source.json"
    source.write_text(json.dumps({"dataset": "simargl2021-public-LABEL"}), encoding="utf-8")
    with pytest.raises(ValueError, match="known stale metadata"):
        correction.build(source, tmp_path / "corrected.json", tmp_path / "receipt.json")
