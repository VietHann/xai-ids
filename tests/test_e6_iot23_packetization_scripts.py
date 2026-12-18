import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import prepare_e6_iot23_packetization_variants as variants  # noqa: E402
import score_e6_iot23_packetization as scorer  # noqa: E402


def test_variant_builder_requires_a_frozen_score_blind_sample(tmp_path):
    sample = tmp_path / "sample.json"
    sample.write_text(json.dumps({
        "status": "selected_after_model_scoring",
        "no_model_scores_accessed": False,
        "cases": [],
    }), encoding="utf-8")

    with pytest.raises(ValueError, match="frozen before model scoring"):
        variants.prepare_variants(sample_manifest=sample,
                                  output_dir=tmp_path / "variants")


def test_variant_builder_requires_registered_20_per_class_support(tmp_path):
    sample = tmp_path / "sample.json"
    sample.write_text(json.dumps({
        "status": "selected_before_model_scoring",
        "no_model_scores_accessed": True,
        "cases": [],
    }), encoding="utf-8")

    with pytest.raises(ValueError, match="20 Normal and 20 Attack"):
        variants.prepare_variants(sample_manifest=sample,
                                  output_dir=tmp_path / "variants")


def test_scorer_rejects_sample_without_score_blind_receipt(tmp_path):
    sample = tmp_path / "sample.json"
    packet = tmp_path / "packet.json"
    sample.write_text(json.dumps({
        "status": "selected_after_model_scoring",
        "no_model_scores_accessed": False,
        "cases": [],
    }), encoding="utf-8")
    packet.write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError, match="sample is not frozen"):
        scorer.score_sample(
            sample_manifest=sample,
            packetization_receipt=packet,
            original_cfm_dir=tmp_path / "original",
            variant_cfm_dir=tmp_path / "variant",
            source_transform=tmp_path / "transform.json",
        )


def test_variant_builder_refuses_nonempty_output_directory(tmp_path):
    sample = tmp_path / "sample.json"
    sample.write_text("{}", encoding="utf-8")
    output = tmp_path / "variants"
    output.mkdir()
    (output / "keep.txt").write_text("keep", encoding="utf-8")

    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        variants.prepare_variants(sample_manifest=sample, output_dir=output)

    assert (output / "keep.txt").read_text(encoding="utf-8") == "keep"
