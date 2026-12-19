# CyberFlowIoT third-session Stage 1 follow-up

**Status:** completed exploratory transfer. The score-blind protocol was
committed before target flows or scores were inspected. The protocol, strict
join and source-model score receipts are linked below. This is outside the E1
and E6 denominators.

## Design and gate

This follow-up used benign capture
`Benign_IoT_Traffic_00003_20251203170328` and Nmap capture
`30.NMAP_RECATK__00001_20251217232547` from the audited CyberFlowIoT-GICAP v1
2026 archive. The publisher labeled-flow files were joined to CICFlowMeter 4.0
rows by canonical bidirectional tuple and inclusive time overlap, with the
locked 0.51-second timestamp tolerance. Conflicting labels, invalid feature
rows, and CICFlowMeter rows reusing a publisher row were excluded.

The strict join retained **7,837 rows**: **4,835 Benign** and **3,002 Nmap
Recon**. Both class supports exceeded the locked minimum of 20, and all rows
used the frozen 15-feature schema with finite numeric values. Only after this
gate passed were the five hash-verified CICIDS E1 LightGBM models loaded. The
source MaxAbs transform, seed-specific source validation thresholds and alert
direction remained frozen. No target fitting, threshold tuning, calibration
or feature selection was performed.

## Results

Across seeds 42–46, the mean Stage 1 **FNR was 52.23% (sample SD 28.47 pp)**,
**FPR 0.534% (SD 1.000 pp)**, **recall 47.77% (SD 28.47 pp)**, **ROC-AUC
0.9956 (SD 0.0064)**, and average precision **0.9894 (SD 0.0142)**. The high
ranking metrics coexist with materially unstable thresholded recall across
seeds.

| Seed | Capture | Support (Benign / Attack) | TN | FP | FN | TP | FPR | FNR | ROC-AUC |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 42 | Benign 00003 | 4,638 / 0 | 4,636 | 2 | 0 | 0 | 0.043% | n/a | n/a |
| 42 | Nmap 30 | 197 / 3,002 | 197 | 0 | 2,020 | 982 | 0.000% | 67.288% | 0.9826 |
| 43 | Benign 00003 | 4,638 / 0 | 4,636 | 2 | 0 | 0 | 0.043% | n/a | n/a |
| 43 | Nmap 30 | 197 / 3,002 | 197 | 0 | 50 | 2,952 | 0.000% | 1.666% | 0.9996 |
| 44 | Benign 00003 | 4,638 / 0 | 4,636 | 2 | 0 | 0 | 0.043% | n/a | n/a |
| 44 | Nmap 30 | 197 / 3,002 | 197 | 0 | 1,773 | 1,229 | 0.000% | 59.061% | 0.9847 |
| 45 | Benign 00003 | 4,638 / 0 | 4,632 | 6 | 0 | 0 | 0.129% | n/a | n/a |
| 45 | Nmap 30 | 197 / 3,002 | 192 | 5 | 2,020 | 982 | 2.538% | 67.288% | 0.9826 |
| 46 | Benign 00003 | 4,638 / 0 | 4,538 | 100 | 0 | 0 | 2.156% | n/a | n/a |
| 46 | Nmap 30 | 197 / 3,002 | 185 | 12 | 1,976 | 1,026 | 6.091% | 65.823% | 0.9593 |

The benign capture contains no malicious examples, so its FNR, recall and
ROC-AUC are undefined. The Nmap capture also contains 197 publisher-labeled
Benign rows; they are included in that capture's FPR calculation. Reported
rates are descriptive of mapped flows and do not imply independent samples.

## Reproduction and limits

- Locked protocol: [third-session transfer protocol](cyberflow-third-session-transfer-protocol-20261220.md)
- Archive members, input hashes, extraction provenance and score-blind join: [join receipt](results/e6-cyberflow-third-session-join-20261220.json)
- Per-seed source hashes, thresholds and per-capture metrics: [transfer receipt](results/e6-cyberflow-third-session-transfer-20261220.json)
- Fetch utility for selected archive members: [range-fetch script](../scripts/fetch_cyberflow_archive_members.py)
- Strict join and scorer: [join](../scripts/audit_cyberflow_cfm_join.py), [scorer](../scripts/score_cyberflow_stage1_transfer.py)

This is a third-session pair from a dataset already explored, so the result is
post-hoc within-dataset evidence, not a new-dataset holdout. Publisher labels
are not independently adjudicated by this project. NFStream publisher features
were re-extracted with CICFlowMeter 4.0, so extractor shift remains confounded
with domain shift. The benign capture has no malicious support; the attack
capture has only 197 mapped benign rows. Seed-to-seed recall variation is
large. This Stage 1 experiment does not validate Stage 2, explainability
faithfulness, a live sensor, or production operation. It does not replace
SIMARGL2021 public v1 `LABEL` in the primary denominator.
