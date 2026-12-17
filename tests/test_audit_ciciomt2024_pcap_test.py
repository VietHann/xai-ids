import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_ciciomt2024_pcap_test as audit  # noqa: E402


def _test_root(tmp_path):
    root = tmp_path / "WiFi_and_MQTT" / "attacks" / "pcap" / "test"
    root.mkdir(parents=True)
    names = (
        "Benign_test.pcap",
        "TCP_IP-DDoS-SYN_test.pcap",
        "TCP_IP-DoS-UDP_test.pcap",
        "Recon-Port_Scan_test.pcap",
        "MQTT-DoS-Connect_Flood_test.pcap",
        "ARP_Spoofing_test.pcap",
    )
    for name in names:
        (root / name).write_bytes(bytes.fromhex("d4c3b2a1") + b"fixture")
    return root


def test_inventory_hashes_only_test_capture_files_and_maps_capture_families(tmp_path):
    root = _test_root(tmp_path)

    receipt = audit.inventory(root)

    assert receipt["status"] == "preflighted_official_ciciomt2024_test_pcap_inventory"
    assert receipt["capture_count"] == 6
    assert receipt["capture_counts_by_family"] == {
        "Benign": 1, "DDoS": 1, "DoS": 1, "Recon": 1, "MQTT": 1, "Spoofing": 1,
    }
    assert all("sha256" in capture for capture in receipt["captures"])
    assert sum(capture["label"] == "Malicious" for capture in receipt["captures"]) == 5


def test_inventory_rejects_symlinked_test_root(tmp_path):
    root = _test_root(tmp_path)
    link = tmp_path / "test-root-link"
    link.symlink_to(root, target_is_directory=True)
    with pytest.raises(ValueError, match="real directory"):
        audit.inventory(link)


def test_inventory_requires_official_test_partition(tmp_path):
    root = tmp_path / "attacks" / "pcap"
    root.mkdir(parents=True)
    with pytest.raises(ValueError, match="official test partition"):
        audit.inventory(root)


def test_inventory_rejects_unknown_capture_name(tmp_path):
    root = _test_root(tmp_path)
    (root / "mystery_test.pcap").write_bytes(bytes.fromhex("d4c3b2a1") + b"fixture")
    with pytest.raises(ValueError, match="Unrecognized CICIoMT2024 test capture name"):
        audit.inventory(root)


def test_inventory_rejects_missing_attack_family(tmp_path):
    root = _test_root(tmp_path)
    (root / "MQTT-DoS-Connect_Flood_test.pcap").unlink()
    with pytest.raises(ValueError, match="missing required classes: MQTT"):
        audit.inventory(root)


def test_inventory_rejects_symlinked_capture(tmp_path):
    root = _test_root(tmp_path)
    outside = tmp_path / "outside_test.pcap"
    outside.write_bytes(bytes.fromhex("d4c3b2a1") + b"fixture")
    (root / "extra_test.pcap").symlink_to(outside)
    with pytest.raises(ValueError, match="Symlink"):
        audit.inventory(root)


def test_inventory_rejects_capture_with_non_pcap_magic(tmp_path):
    root = _test_root(tmp_path)
    (root / "Benign_test.pcap").write_bytes(b"bad!")
    with pytest.raises(ValueError, match="truncated|magic"):
        audit.inventory(root)
