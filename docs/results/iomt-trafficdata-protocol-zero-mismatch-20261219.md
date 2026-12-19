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

## Follow-up source-level finding

A later score-blind audit matched the exact v3 JAR hash to CICFlowMeter source
revision `98a5ebad0df579cc8b43eedd3421b3ae87699901`. In its IPv4 parser, the
TCP and UDP branches explicitly set protocol, ports, and payload fields; the
fallback does not. `BasicPacketInfo.protocol` is an uninitialized Java `int`,
so the fallback keeps value 0. The five CSV rows share one endpoint pair, and
the pinned raw-IP PCAP has 600 ICMP packets for that pair. This explains why
the CFM value 0 is an extractor default for unsupported ICMP, not an IP-header
protocol-0 packet. The five rows have finite but all-zero values for the 15
frozen CICIDS features, so they are not valid model inputs. The v3 result
remains a genuine gate failure under its original rule; [protocol v4](../iomt-trafficdata-transfer-protocol-v4.md)
predeclares exclusion of exactly these five unscorable rows before target
scoring. The follow-up still cannot recover a per-flow packet join or labels.

The source-level audit is reproducible from the pinned [CICFlowMeter
revision](https://github.com/ahlashkari/CICFlowMeter/tree/98a5ebad0df579cc8b43eedd3421b3ae87699901)
and the exact JAR hash retained in the v3 receipt. See the v4 audit receipt
once generated; no target score is used to decide this exclusion.

## Reproduction

```sh
python3 scripts/audit_iomt_protocol_zero_mismatch.py \
  --out .local/runs/iomt-net-scan-protocol-zero-audit-20261219.json
```

The aggregate-only [receipt](iomt-trafficdata-protocol-zero-mismatch-20261219.json)
binds the PCAP, CSV, extraction receipt and audit script hashes. It contains
counts and ranges, not the five row records or raw traffic. The source PCAP and
flow CSV remain under `.local/data/`.
