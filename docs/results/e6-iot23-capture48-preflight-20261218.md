# IoT-23 v2 Capture 48 E6 preflight

The frozen score-blind protocol required at least 20 Normal and 20 Attack TCP flows with positive Zeek byte counts and duration at most 120 seconds. The candidate selector read the label log only; it did not load model predictions, scores, explanations, or feature importance.

The log contains 3,394,338 rows. After the frozen filters, 123 Attack flows remain and no Normal flow remains. The first-100 candidate pools are therefore Normal **0** and Attack **100**. The preflight stops before PCAP extraction, CICFlowMeter, or model scoring. No selection criteria were relaxed.

Input, selector, and candidate-manifest hashes and the exact filter counts are in [the machine-readable receipt](e6-iot23-capture48-preflight-20261218.json). The PCAP and Zeek log remain under `.local/data/iot23-v2-capture48-20261218/`; the candidate manifest remains under `.local/runs/e6-iot23-capture48-packetization-20261218/` and is not a valid sample manifest.

This single Mirai capture is an exploratory supplementary source. Its publisher-provided labels are not independently adjudicated by this project. The failure does not alter SIMARGL2021 public v1 `LABEL` results or any acceptance denominator. Capture 7 has a separately frozen protocol in [the Capture 7 preflight plan](../e6-iot23-capture7-packetization-protocol.md); it is not a replacement for Capture 48 after seeing model scores because no scores were accessed.
