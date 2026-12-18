# IoT-23 v2 Capture 7 E6 preflight

Capture 7 was selected as a supplementary, score-blind IoT-23 v2 Mirai source. The protocol was frozen before reading its local label rows. The official publisher describes the 24-hour capture as expert-labeled and supplies `labels.config` for its NetflowLabeler rules.

The corrected parser read 11,454,714 Zeek rows. With the frozen criteria (TCP, positive `orig_bytes + resp_bytes`, duration in `(0,120]` seconds), only 22 candidates remain: **3 Normal and 19 Attack**. The required minimum is 20 in each class, so preflight failed. No packets were extracted, no CICFlowMeter feature rows were generated, and no model scores were accessed. The threshold was not relaxed.

The first parser attempt stopped before reading rows because the official header uses `detailedlabel`, rather than `detailed-label`; the parser alias was added before any model scoring. The machine-readable receipt records the correction, all source hashes and counts. Candidate manifest and raw files remain local under `.local/`.

Capture 48 separately failed with zero eligible Normal candidates ([protocol](../e6-iot23-capture48-packetization-protocol.md), [receipt](e6-iot23-capture48-preflight-20261218.json)). Both outcomes are exploratory support failures and do not alter the SIMARGL2021 public v1 `LABEL` denominator. Neither source supplies enough balanced payload-bearing flows for this packetization sample; no E6 acceptance claim is added.
