from __future__ import annotations

import struct

import pytest

from scripts.convert_iomt_pcap_ip_to_raw import ConversionError, convert_one


IPV4 = b"\x45" + b"\x00" * 19


def _classic(path, linktype: int, packet: bytes) -> None:
    with path.open("wb") as stream:
        stream.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, linktype))
        stream.write(struct.pack("<IIII", 7, 123456, len(packet), len(packet)))
        stream.write(packet)


def _block(block_type: int, body: bytes) -> bytes:
    padding = b"\x00" * ((-len(body)) % 4)
    body += padding
    length = 12 + len(body)
    return struct.pack("<II", block_type, length) + body + struct.pack("<I", length)


def _pcapng_sll2(path, packet: bytes) -> None:
    shb = (b"\x0a\x0d\x0d\x0a" + struct.pack("<I", 28) + b"\x4d\x3c\x2b\x1a"
           + struct.pack("<HHqI", 1, 0, -1, 28))
    idb = _block(1, struct.pack("<HHI", 276, 0, 65535))
    padded_packet = packet + b"\x00" * ((-len(packet)) % 4)
    epb_body = struct.pack("<IIIII", 0, 0, 1500000, len(packet), len(packet)) + padded_packet
    epb = _block(6, epb_body)
    path.write_bytes(shb + idb + epb)


def _read_classic(path):
    data = path.read_bytes()
    assert data[:4] == b"\x4d\x3c\xb2\xa1"
    global_fields = struct.unpack("<IHHIIII", data[:24])
    record = struct.unpack("<IIII", data[24:40])
    return global_fields, record, data[40:]


def test_sll2_to_raw_preserves_ip_bytes_timestamp_and_drops_only_header(tmp_path):
    source = tmp_path / "sll2.pcap"
    destination = tmp_path / "raw.pcap"
    sll2 = struct.pack(">HHI HBB8s", 0x0800, 0, 2, 1, 0, 6, b"abcdef\0\0") + IPV4
    _classic(source, 276, sll2)

    receipt = convert_one(source, destination)
    header, record, payload = _read_classic(destination)

    assert header[-1] == 101
    assert record == (7, 123456000, len(IPV4), len(IPV4))
    assert payload == IPV4
    assert receipt["counts"]["included_records"] == 1


def test_ethernet_vlan_to_raw_preserves_ip_payload(tmp_path):
    source = tmp_path / "vlan.pcap"
    destination = tmp_path / "raw.pcap"
    ethernet_vlan = (b"\x00" * 12 + b"\x81\x00" + b"\x00\x01"
                     + b"\x08\x00" + IPV4)
    _classic(source, 1, ethernet_vlan)

    convert_one(source, destination)
    _, record, payload = _read_classic(destination)

    assert payload == IPV4
    assert record[2:] == (len(IPV4), len(IPV4))


def test_pcapng_sll2_timestamp_is_converted_to_nanosecond_pcap(tmp_path):
    source = tmp_path / "sll2.pcapng"
    destination = tmp_path / "raw.pcap"
    sll2 = struct.pack(">HHI HBB8s", 0x0800, 0, 2, 1, 0, 6, b"abcdef\0\0") + IPV4
    _pcapng_sll2(source, sll2)

    receipt = convert_one(source, destination)
    header, record, payload = _read_classic(destination)

    assert header[-1] == 101
    assert record == (1, 500000000, len(IPV4), len(IPV4))
    assert payload == IPV4
    assert receipt["capture_container"]["container"] == "pcapng"


def test_non_ip_sll2_records_are_counted_and_not_written(tmp_path):
    source = tmp_path / "arp.pcap"
    destination = tmp_path / "raw.pcap"
    sll2 = struct.pack(">HHI HBB8s", 0x0806, 0, 2, 1, 0, 6, b"abcdef\0\0") + b"arp"
    _classic(source, 276, sll2)

    with pytest.raises(ConversionError, match="No IPv4/IPv6 packets"):
        convert_one(source, destination)


def test_unsupported_linktype_fails_closed(tmp_path):
    source = tmp_path / "unknown.pcap"
    destination = tmp_path / "raw.pcap"
    _classic(source, 147, IPV4)

    with pytest.raises(ConversionError, match="Unsupported PCAP linktype"):
        convert_one(source, destination)


def test_pcapng_simple_packet_without_timestamp_is_rejected(tmp_path):
    source = tmp_path / "simple.pcapng"
    destination = tmp_path / "raw.pcap"
    shb = (b"\x0a\x0d\x0d\x0a" + struct.pack("<I", 28) + b"\x4d\x3c\x2b\x1a"
           + struct.pack("<HHqI", 1, 0, -1, 28))
    idb = _block(1, struct.pack("<HHI", 276, 0, 65535))
    spb = _block(3, struct.pack("<I", 20) + b"\x00" * 20)
    source.write_bytes(shb + idb + spb)

    with pytest.raises(ConversionError, match="have no timestamps"):
        convert_one(source, destination)
