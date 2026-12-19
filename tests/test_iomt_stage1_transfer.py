import csv
import json
from pathlib import Path
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import score_iomt_stage1_transfer as transfer
import audit_iomt_cfm_output as audit
import audit_iomt_cfm_output_v3 as audit_v3


FEATURE_COLUMNS = list(transfer.E1_15_CFM_COLUMNS.get(name, name)
                       for name in transfer.E1_15_TARGET_FEATURES)


def _write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _row(**overrides):
    row = {name: "1.25" for name in FEATURE_COLUMNS}
    row["Protocol"] = "6"
    row.update(overrides)
    return row


def test_finite_reader_preserves_frozen_feature_order_and_rejects_bad_rows(tmp_path):
    path = tmp_path / "flows.csv"
    _write_csv(path, [*FEATURE_COLUMNS, "Protocol", "Label"], [
        {**_row(), "Label": "unread publisher field"},
        {**_row(**{FEATURE_COLUMNS[0]: "nan"}), "Label": "unread publisher field"},
        {**_row(**{FEATURE_COLUMNS[1]: "invalid"}), "Label": "unread publisher field"},
        {**_row(**{FEATURE_COLUMNS[2]: ""}), "Label": "unread publisher field"},
        {**_row(Protocol="0"), "Label": "unread publisher field"},
    ])

    values, counts, header = transfer._finite_rows(path, FEATURE_COLUMNS)

    assert values.shape == (1, 15)
    assert np.all(values == 1.25)
    assert header == [*FEATURE_COLUMNS, "Protocol", "Label"]
    assert counts == {
        "rows": 5, "scored_rows": 1, "rejected_rows": 4,
        "rejected_non_numeric": 1, "rejected_nonfinite": 1,
        "rejected_missing": 1, "rejected_unsupported_protocol": 1,
    }


def test_finite_reader_rejects_duplicate_or_missing_columns(tmp_path):
    duplicate = tmp_path / "duplicate.csv"
    duplicate.write_text(",".join([*FEATURE_COLUMNS, FEATURE_COLUMNS[0]]) + "\n" +
                         ",".join(["1"] * 16) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        transfer._finite_rows(duplicate, FEATURE_COLUMNS)

    missing = tmp_path / "missing.csv"
    _write_csv(missing, FEATURE_COLUMNS[:-1], [{name: "1" for name in FEATURE_COLUMNS[:-1]}])
    with pytest.raises(ValueError, match="lacks required"):
        transfer._finite_rows(missing, FEATURE_COLUMNS)


def test_distribution_reports_only_finite_score_summary():
    result = transfer._distribution(np.asarray([0.0, 0.5, 1.0]))
    assert result["mean"] == pytest.approx(0.5)
    assert result["median"] == pytest.approx(0.5)
    assert result["minimum"] == 0.0
    assert result["maximum"] == 1.0
    with pytest.raises(ValueError, match="empty or non-finite"):
        transfer._distribution(np.asarray([np.nan]))


def test_pcap_linktype_reader_handles_classic_pcap_and_pcapng(tmp_path):
    classic = tmp_path / "ethernet.pcap"
    classic.write_bytes(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
    assert audit.pcap_linktypes(classic) == [1]
    raw = tmp_path / "raw-ip.pcap"
    raw.write_bytes(struct.pack("<IHHIIII", 0xA1B23C4D, 2, 4, 0, 0, 65535, 101))
    assert audit.pcap_linktypes(raw) == [101]

    pcapng = tmp_path / "linux-cooked-v2.pcapng"
    section_header = struct.pack("<IIIHHqI", 0x0A0D0D0A, 28, 0x1A2B3C4D,
                                 1, 0, -1, 28)
    interface_description = struct.pack("<IIHHII", 1, 20, 276, 0, 65535, 20)
    pcapng.write_bytes(section_header + interface_description)
    assert audit.pcap_linktypes(pcapng) == [276]


def test_pcap_linktype_reader_rejects_unknown_container(tmp_path):
    path = tmp_path / "unknown.pcap"
    path.write_bytes(b"not-a-pcap".ljust(24, b"\0"))
    with pytest.raises(ValueError, match="Unsupported PCAP"):
        audit.pcap_linktypes(path)


def test_v3_cfm_log_count_includes_csv_header():
    assert audit_v3._cfm_log_count_matches_csv(187, 188)
    assert not audit_v3._cfm_log_count_matches_csv(187, 187)


def test_failed_score_blind_audit_blocks_before_loading_models(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"dataset": "IoMT", "members": []}), encoding="utf-8")
    extraction_audit = tmp_path / "audit.json"
    extraction_audit.write_text(json.dumps({
        "status": "preflight_failed_semantic_mismatch",
        "scoring_permitted": False,
    }), encoding="utf-8")

    def unexpected_model_load():
        raise AssertionError("source models must not load before a passing target audit")

    monkeypatch.setattr(transfer, "load_source_models", unexpected_model_load)
    with pytest.raises(ValueError, match="Score-blind CICFlowMeter extraction audit"):
        transfer.score_all(
            source_manifest_path=manifest,
            input_dir=tmp_path,
            output_dir=tmp_path,
            extraction_log_path=tmp_path / "unused.log",
            transform_path=tmp_path / "unused-transform.json",
            transform_bundle_path=tmp_path / "unused-bundle.json",
            cfm_dir=tmp_path,
            extraction_audit_path=extraction_audit,
        )


def test_score_rejects_audit_bound_to_a_different_protocol_before_loading_models(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"dataset": "IoMT", "members": []}), encoding="utf-8")
    protocol = tmp_path / "protocol.md"
    protocol.write_text("selected v3 protocol", encoding="utf-8")
    extraction_audit = tmp_path / "audit.json"
    extraction_audit.write_text(json.dumps({
        "schema_version": 2,
        "status": "preflight_passed",
        "scoring_permitted": True,
        "protocol_sha256": "wrong-protocol-digest",
    }), encoding="utf-8")

    def unexpected_model_load():
        raise AssertionError("source models must not load before audit/protocol binding checks")

    monkeypatch.setattr(transfer, "load_source_models", unexpected_model_load)
    with pytest.raises(ValueError, match="not bound to the selected transfer protocol"):
        transfer.score_all(
            source_manifest_path=manifest,
            input_dir=tmp_path,
            output_dir=tmp_path,
            extraction_log_path=tmp_path / "unused.log",
            transform_path=tmp_path / "unused-transform.json",
            transform_bundle_path=tmp_path / "unused-bundle.json",
            cfm_dir=tmp_path,
            extraction_audit_path=extraction_audit,
            protocol_path=protocol,
        )
