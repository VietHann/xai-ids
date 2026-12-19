# IoMT-TrafficData external transfer preflight — 2026-12-19

## Disposition

**Full packet extraction completed, but the semantic gate failed. No valid
model score or transfer metric is retained.** All ten declared IP captures
were processed by CICFlowMeter 4.0 with exit code 0. A score-blind check then
found that nine inputs use Linux cooked capture v2 (LINKTYPE 276), while the
pinned `jnetpcap` path emitted rows with `Protocol=0` and all 15 Stage 1 input
features equal to zero. The only Ethernet capture, CAM Table Overflow, decoded
features but also included one protocol-zero row. These outputs do not satisfy
the frozen feature-semantics gate.

The detailed, hash-bound receipt is
[`iomt-trafficdata-cfm-extraction-audit-20261219.json`](iomt-trafficdata-cfm-extraction-audit-20261219.json).
It records all input/output hashes, PCAP link types, CFM row counts, packet
counts, protocol values, feature activity, the remote process exit receipt and
the invalidated score hash.

## Source and extraction

- Source: [IoMT-TrafficData v1.0.0 on Zenodo](https://zenodo.org/records/8116338),
  CC BY 4.0. Only the ten declared IP PCAP members were fetched by HTTP range;
  each archive member passed its ZIP CRC and extracted SHA-256 checks. The
  publisher archive itself was not fully downloaded, so its published MD5 was
  not recomputed. See the [source manifest](iomt-trafficdata-source-manifest.json).
- Extractor: CICFlowMeter 4.0 JAR SHA-256
  `dcdf25f5ad920fceecde780b7a241eef746add2abe5483ebf1b45e0219e4e1e2`, native
  library SHA-256 `93d8c8c53a63e448f82e778791a0a725d1345a4c80c9d7334f7c9f8067688a49`,
  Temurin OpenJDK 8u452. The high-RAM Colab CPU runtime had 54,750,392,320 bytes
  of RAM and used a 36 GiB maximum Java heap. The command processed the full
  directory with the CFM defaults: 120-second flow timeout, 5-second activity
  timeout, IPv4 enabled, IPv6 disabled.
- CFM returned exit code 0, logged completion for 10/10 captures, and read
  18,423,771 packets (18,423,724 valid, 47 discarded). It wrote 381,888 CSV
  flow rows. The ten original PCAPs and output CSVs remain local under `.local/`.

| Capture | PCAP link type | CFM CSV rows | Protocol 0 rows | Rows with at least one nonzero Stage 1 feature |
|---|---:|---:|---:|---:|
| ARP Spoofing 01 | 276 (Linux SLL2) | 9,505 | 9,505 | 0 |
| ARP Spoofing 02 | 276 (Linux SLL2) | 10,154 | 10,154 | 0 |
| Apache Killer | 276 (Linux SLL2) | 11,321 | 11,321 | 0 |
| CAM Table Overflow | 1 (Ethernet) | 102 | 1 | 101 |
| IP-Based Normal Capture | 276 (Linux SLL2) | 137,206 | 137,206 | 0 |
| MQTT Malaria | 276 (Linux SLL2) | 160,742 | 160,742 | 0 |
| Net Scan | 276 (Linux SLL2) | 6,735 | 6,735 | 0 |
| RUDY | 276 (Linux SLL2) | 22,338 | 22,338 | 0 |
| Slow Loris | 276 (Linux SLL2) | 18,151 | 18,151 | 0 |
| Slow Read | 276 (Linux SLL2) | 5,634 | 5,634 | 0 |

## Score invalidation and limits

An initial scoring attempt ran before the PCAP link-type gate was added. Once
the malformed feature output was identified, its local JSON was moved to an
`invalidated` filename and excluded from all reports and delivery aggregates.
Its SHA-256 is preserved in the audit receipt only; none of its predictions or
alert fractions are reported as findings. The scoring runner now requires a
passing score-blind extraction audit before loading source models.

The publisher IP-flow table has no capture ID or timestamp suitable for a
unique row-level join. Even with valid extracted features, the locked protocol
would permit only per-capture alert fractions and score distributions, not
flow-level FPR/FNR or pooled classification metrics. No such valid scores were
produced here. The SIMARGL2021 `LABEL` primary denominator is unchanged.

The next technically admissible step would require a score-blind extractor
path that correctly handles every declared link type while preserving the
frozen feature semantics, followed by a new versioned preflight. Converting
SLL2 packets or selecting only the Ethernet capture after inspecting outputs
would change the frozen run and is not treated as completion of this attempt.
