# IoT-23 v2 Capture 60 E6 preflight

The score-blind protocol v2 was committed before any labeled flow rows were parsed. The first v1 source choice was the publisher's v2 `zeek-labeled/conn.log`; a header-only schema check found no `label` or detailed-label columns and stopped with zero rows parsed. Protocol v2 then selected the publisher-labeled root file explicitly listed on the official [Capture 60 page](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset-v2/CTU-IoT-Malware-Capture-60-1/).

The v2 labeled log has 3,581,028 rows. Under the frozen criteria (TCP, `orig_bytes + resp_bytes > 0`, duration in `(0,120]` seconds), 53 rows have positive bytes and 51 are duration-eligible: **0 Normal and 51 Attack**. The required minimum is 20 candidates per class, so preflight failed. No PCAP was downloaded, no packet was extracted, no CICFlowMeter features were generated, and no model scores or explanations were accessed. The threshold and selection rules were not relaxed.

The publisher reports this Gafgyt capture contains 271,150,516 packets over 23.99 hours and describes its flows as expert-labeled. This demonstrates that packet volume alone does not ensure balanced payload-bearing TCP support. The publisher's labels are not independent per-flow adjudications by this project.

- Protocol v1: [source/schema choice and stop](../e6-iot23-capture60-packetization-protocol.md).
- Locked protocol v2: [labeled-source correction and frozen selection](../e6-iot23-capture60-packetization-protocol-v2.md).
- Machine-readable counts, hashes and runtime: [receipt](e6-iot23-capture60-preflight-20261218.json).

This is an exploratory support failure outside the E1/E6 acceptance denominators. It does not change the SIMARGL2021 public v1 `LABEL` sample denominator. The candidate manifest and downloaded public flow log are retained only in local/Colab working storage, not in Git or the result package.
