from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/summarize_iomt_transfer_v4.py"
spec = importlib.util.spec_from_file_location("summarize_iomt_transfer_v4", SCRIPT)
summary = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(summary)


def _payload() -> dict:
    captures = []
    row_counts = {
        "ARP Spoofing 01": 187, "ARP Spoofing 02": 208,
        "Apache Killer": 143302, "CAM Table Overflow": 101,
        "IP-Based Normal Capture": 18472, "MQTT Malaria": 4980,
        "Net Scan": 1637265, "RUDY": 119864,
        "Slow Loris": 41113, "Slow Read": 19482,
    }
    for name, rows in row_counts.items():
        excluded = 5 if name == "Net Scan" else 0
        scored = rows - excluded
        per_seed = [
            {"seed": seed, "alert_count": 0, "alert_fraction": 0.0}
            for seed in summary.SEEDS
        ]
        captures.append({
            "capture_id": name,
            "publisher_scenario": name,
            "row_counts": {
                "rows": rows, "scored_rows": scored,
                "rejected_rows": excluded,
                "rejected_unsupported_protocol": excluded,
                "rejected_non_numeric": 0, "rejected_nonfinite": 0,
                "rejected_missing": 0,
            },
            "per_seed": per_seed,
            "alert_fraction_across_model_seeds": {"mean": 0.0, "sd_sample": 0.0},
        })
    return {
        "status": "completed_exploratory_capture_level_external_transfer",
        "protocol_version": "v4-posthoc-declared-unsupported-icmp-exclusion",
        "protocol_sha256": "protocol", "extraction_audit_sha256": "audit",
        "source_manifest_sha256": "manifest", "primary_denominator_changed": False,
        "label_join": {"classification_metrics_emitted": False},
        "source_models": [{"seed": seed} for seed in summary.SEEDS],
        "captures": captures, "limits": ["aggregate only"],
    }


def test_v4_summary_validates_exact_capture_seed_and_exclusion_accounting():
    result, report = summary.summarize(
        _payload(), result_sha256="result", scorer_source_sha256="source"
    )
    assert result["row_accounting"] == {
        "raw_cfm_rows": summary.EXPECTED_ROWS,
        "scored_rows": summary.EXPECTED_SCORED_ROWS,
        "excluded_unsupported_icmp_rows": 5,
    }
    assert result["classification_metrics_emitted"] is False
    assert "FPR" in report
    assert "Normal capture's alert fraction" in report


def test_v4_summary_rejects_exclusions_outside_predeclared_icmp_rows():
    payload = _payload()
    payload["captures"][0]["row_counts"]["scored_rows"] -= 1
    payload["captures"][0]["row_counts"]["rejected_rows"] = 1
    payload["captures"][0]["row_counts"]["rejected_unsupported_protocol"] = 1
    with pytest.raises(ValueError, match="Unsupported-protocol exclusions differ"):
        summary.summarize(payload, result_sha256="result", scorer_source_sha256="source")


def test_v4_summary_rejects_flow_level_classification_claims():
    payload = _payload()
    payload["label_join"]["classification_metrics_emitted"] = True
    with pytest.raises(ValueError, match="no approved flow-level classification metrics"):
        summary.summarize(payload, result_sha256="result", scorer_source_sha256="source")
