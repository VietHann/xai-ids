import struct
from pathlib import Path

from scripts.e6_packet_testbed_generate import build_flows, write_capture


def test_generated_packet_testbed_runner_does_not_run_xai_on_synthetic_flows():
    runner = Path(__file__).resolve().parents[1] / "scripts" / "e6_packet_testbed_run.py"
    source = runner.read_text(encoding="utf-8")
    assert "import shap" not in source
    assert "TreeExplainer" not in source
    assert "shap_values" not in source


def test_generator_emits_deterministic_splits_and_one_to_one_labels(tmp_path):
    splits_a, labels_a = build_flows(42, (6, 3, 4))
    splits_b, labels_b = build_flows(42, (6, 3, 4))

    assert splits_a == splits_b
    assert labels_a == labels_b
    assert {name: len(flows) for name, flows in splits_a.items()} == {
        "train": 12, "validation": 6, "test": 8, "perturbed": 12,
    }
    assert len({row["sport"] for row in labels_a}) == len(labels_a)
    assert sum(row["label"] == "BENIGN" for row in labels_a) == 13
    assert sum(row["label"] == "DNS_BURST" and row["split"] != "perturbed"
               for row in labels_a) == 13
    assert sum(row["split"] == "perturbed" for row in labels_a) == 12


def test_attack_scenario_has_at_least_fifty_queries_in_320ms():
    splits, _ = build_flows(42, (4, 2, 2))
    attacks = [flow for split in ("train", "validation", "test")
               for flow in splits[split] if flow["label"] == "DNS_BURST"]
    assert attacks
    assert all(flow["n_queries"] == 64 for flow in attacks)
    assert all(49 * flow["interval"] <= 0.32 for flow in attacks)


def test_generated_pcap_has_ethernet_header_and_reproducible_packet_records(tmp_path):
    splits, _ = build_flows(42, (2, 1, 1))
    flows = splits["test"]
    first, second = tmp_path / "first.pcap", tmp_path / "second.pcap"
    write_capture(first, flows)
    write_capture(second, flows)

    data = first.read_bytes()
    assert data == second.read_bytes()
    assert struct.unpack("<IHHIIII", data[:24]) == (0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    offset, packet_count = 24, 0
    while offset < len(data):
        seconds, micros, captured, original = struct.unpack("<IIII", data[offset:offset + 16])
        assert original == captured
        assert 0 <= micros < 1_000_000
        offset += 16 + captured
        packet_count += 1
    assert offset == len(data)
    assert packet_count == 2 * sum(flow["n_queries"] for flow in flows)
