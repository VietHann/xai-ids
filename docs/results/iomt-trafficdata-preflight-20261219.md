# IoMT-TrafficData external transfer preflight — 2026-12-19

## Result

**Preflight only; no model was scored.** Raw target files were retrieved and
verified, but full CICFlowMeter extraction did not complete within the local
runtime limits. The frozen transfer protocol requires all declared IP captures
to be extracted before any target score is read, so this attempt produces no
alert fractions, FPR/FNR, or transfer metrics.

## Source and raw-file verification

- Source: [IoMT-TrafficData v1.0.0 on Zenodo](https://zenodo.org/records/8116338),
  licensed CC BY 4.0; the record provides an archive of packet captures and
  publisher flow/packet tables. The dataset paper describes normal traffic
  collected separately from controlled malicious scenarios ([IEEE Access
  article](https://doi.org/10.1109/ACCESS.2024.3437214)).
- The published archive is 2,703,517,380 bytes with MD5
  `f074d72ee924c3307d188deb7c663661`. To avoid downloading unrelated packet and
  processed-table data, only the 10 IP-based PCAP members were fetched by HTTP
  range from the Zenodo archive. Each ZIP member passed its central-directory
  CRC-32 check and its extracted SHA-256 is recorded in
  [the source manifest](iomt-trafficdata-source-manifest.json). Total extracted
  IP PCAP size is 3,577,219,849 bytes. The archive-level MD5 was not recomputed
  because the full ZIP was intentionally not downloaded.
- The ten captures are the single Normal PCAP and all nine publisher-named
  malicious PCAPs: Apache Killer, Net Scan, RUDY, Slow Loris, Slow Read, two
  ARP Spoofing captures, CAM Table Overflow, and MQTT Malaria. No capture was
  chosen using model scores.

## Extraction preflight and stop

- CICFlowMeter 4.0 ran in the repository’s Java 8 `xai-ids:cfm-e6` container.
  The first all-captures invocation stopped at CAM Table Overflow with
  `OutOfMemoryError: GC overhead limit exceeded` under the container’s default
  Java heap.
- A per-capture retry used `JAVA_TOOL_OPTIONS=-Xmx5g` while retaining the
  publisher/CICFlowMeter 120-second flow timeout. After more than 12 minutes it
  had read only about 64.8 MB of the 168.0 MB CAM capture, held about 4.85 GiB
  container memory, and emitted no complete flow CSV. It was stopped before
  any model scoring. The partial CSV is not a result and must not be consumed.
- The publisher IP-flow table header has no timestamp or capture-ID column.
  The frozen protocol therefore permits only capture-level alert fractions
  unless a unique row-level join can be independently established; no such join
  was attempted, and no per-flow ground truth was inferred from attack capture
  names.

## Interpretation

This does not change the primary E1 denominator, add a successful external
transfer, or satisfy independent holdout, E6 structural-faithfulness, SOC,
live-IDS, or SLA requirements. The full protocol is preserved in
[`iomt-trafficdata-transfer-protocol.md`](../iomt-trafficdata-transfer-protocol.md).
The raw PCAPs and local extraction logs remain under `.local/`; neither is
committed or included in the delivery ZIP.
