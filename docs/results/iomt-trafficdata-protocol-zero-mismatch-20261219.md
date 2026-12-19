# IoMT Net Scan protocol-zero source audit

## Purpose

The frozen v3 score-blind gate stopped the ten-capture IoMT transfer because
the CICFlowMeter `Net Scan` CSV contains five `Protocol=0` rows. This follow-up
compares those rows with the exact pinned raw-IP PCAP already bound to the
extraction receipt. It runs before loading any model and emits no target scores.

## Result

The five CSV rows all have source/destination port 0, 40–50 packets in each
direction, zero total packet bytes in both directions, and durations from
87,377,911 to 109,865,620 microseconds. The raw-IP PCAP contains 3,287,764
packets: 3,286,272 IPv4/TCP, 892 IPv4/UDP and 600 IPv4/ICMP; it contains no
packet with IP protocol field 0 and no malformed/non-IP records. The target
endpoint pair carries only protocols 1, 6 and 17 in the packet headers.

The extraction audit, prepared-PCAP and CFM-CSV hashes all match the original
v3 receipts. Therefore the five CFM `Protocol=0` rows have no corresponding
protocol-zero packet in that pinned capture. This does **not** identify which
source packets CICFlowMeter grouped into those rows, and it does not establish
per-flow label alignment. Keep the frozen v3 gate closed: no model was loaded,
no target rows were scored, and no metrics were emitted.

## Reproduction

```sh
python3 scripts/audit_iomt_protocol_zero_mismatch.py \
  --out .local/runs/iomt-net-scan-protocol-zero-audit-20261219.json
```

The aggregate-only [receipt](iomt-trafficdata-protocol-zero-mismatch-20261219.json)
binds the PCAP, CSV, extraction receipt and audit script hashes. It contains
counts and ranges, not the five row records or raw traffic. The source PCAP and
flow CSV remain under `.local/data/`.
