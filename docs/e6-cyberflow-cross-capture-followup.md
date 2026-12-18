# CyberFlowIoT-GICAP second-session transfer follow-up

**Run date:** 2026-12-19. **Status:** exploratory cross-capture Stage 1 transfer, outside the E1 and E6 acceptance denominators.

## Scope and locked protocol

This is a score-blind follow-up to the earlier CyberFlowIoT transfer, using the next benign and Nmap Recon sessions selected by archive file order. It is prospective for these two sessions but remains within an already explored dataset, so it is post-hoc exploratory evidence rather than a preregistered external benchmark. The protocol and stop gate were committed before target flow rows and model scores were inspected ([protocol](cyberflow-cross-capture-protocol-20261219.md)).

The five saved CICIDS-2017 Stage 1 LightGBM models (seeds 42–46), source-fitted MaxAbs transform and source validation thresholds were reused. Model, transform, threshold, source receipt and score manifest hashes were verified before scoring; no target fitting, threshold change, feature selection or model selection was performed. The target labels were used only for post-score metrics.

## Inputs and strict join

The publisher archive catalog had 819 entries and an archived size of 18,126,534,532 bytes. Only the selected capture PCAPs, corresponding publisher flow CSVs, attack metadata and two manifest maps were fetched. Raw inputs and mapped rows remain local and are excluded from the handoff ZIP.

| Capture | Input | Publisher labeled rows | CICFlowMeter rows | Unique mapped rows |
|---|---|---:|---:|---:|
| Benign IoT session 00002 | `02_Pcap/01_BenignTraffic/Benign_IoT_Traffic_00002_20251203163615.pcap` (92,623,013 bytes; SHA-256 `4b5c2dea6abcdb18df21b829943b386ed9daa1d04fe1a178b126feeea15863fc`) | 22,320 | 27,620 | 4,685 |
| Nmap Recon session 29 | `02_Pcap/02_AttackTraffic/Nmap_Recon/29.NMAP_RECATK__00001_20251217232337.pcap` (4,987,689 bytes; SHA-256 `3768171524c0f7ab28057100fb4972732b9583727b3c34b4e7997db1b1a6f442`) | 4,148 | 4,393 | 3,271 |

The strict join uses canonical bidirectional IP/port tuples plus protocol, inclusive flow-interval overlap and 0.51 s tolerance for CICFlowMeter second-resolution timestamps. It rejects nonfinite/invalid rows, label conflicts and CFM rows that reuse any publisher source row. The benign session yielded 4,685 unique BENIGN rows. The Nmap session yielded 3,001 malicious and 270 publisher-labeled benign rows. The score-blind gate (at least 20 unique BENIGN and 20 malicious rows with the exact finite 15-feature schema) passed. Across both sessions, 7,956 rows were scored: 4,955 BENIGN and 3,001 Nmap malicious.

The join excluded 10,955 benign-session and 587 attack-session CFM rows without tuple/time matches, one attack-session conflicting-label candidate, and 11,980 benign-session plus 534 attack-session CFM rows due to publisher-row reuse. These exclusions and the many-to-many flow-table relationship are material selection limits. Full input hashes, row accounting, schemas and mapped file hash are in the [join receipt](results/e6-cyberflow-cfm-join-20261219.json).

## Frozen Stage 1 metrics

Per-seed results on the combined mapped sample:

| Seed | FPR | FNR | Recall | Precision | ROC-AUC | AP |
|---:|---:|---:|---:|---:|---:|---:|
| 42 | 0.081% | 67.278% | 32.722% | 99.594% | 0.9979 | 0.9938 |
| 43 | 0.081% | 1.633% | 98.367% | 99.865% | 0.9992 | 0.9959 |
| 44 | 0.081% | 59.047% | 40.953% | 99.676% | 0.9980 | 0.9934 |
| 45 | 0.262% | 67.278% | 32.722% | 98.693% | 0.9981 | 0.9946 |
| 46 | 3.411% | 65.811% | 34.189% | 85.858% | 0.9771 | 0.9473 |

| Across five seeds | Mean | Sample SD |
|---|---:|---:|
| FPR | 0.783% | 1.471 pp |
| FNR | 52.209% | 28.477 pp |
| Recall | 47.791% | 28.477 pp |
| Precision | 96.737% | 6.099 pp |
| ROC-AUC | 0.9941 | 0.0095 |
| Average precision | 0.9850 | 0.0211 |

At the frozen threshold, recall varied sharply across seeds (32.7%–98.4%) while AUC remained high (0.9771–0.9992). This shows the thresholded detector result is unstable across the five saved checkpoints on this selected sample; AUC alone would obscure misses.

## Limits

This uses one benign session and one Nmap Recon session in a controlled IoT testbed. Selection followed a score-blind feature and support preflight but came from a dataset already explored in an earlier run. Publisher labels are documented experimental labels, not independent human adjudication. Publisher flow features use NFStream; target features were re-extracted with CICFlowMeter 4.0, so extractor shift remains confounded with domain shift. Results do not establish performance on other sessions, attacks, devices or the complete archive, and do not validate Stage 2, E1, XAI faithfulness, live-sensor behavior or production operation. SIMARGL2021 v1 public `LABEL` remains the primary E1 denominator; SIMARGL2022 v1 `ALERT` remains separately reported.

## Reproduction and receipts

The per-run aggregate receipt is [here](results/e6-cyberflow-stage1-transfer-20261219.json); the source join and scoring scripts are [join](../scripts/audit_cyberflow_cfm_join.py) and [scorer](../scripts/score_cyberflow_stage1_transfer.py). Reproduction requires local publisher archive members, CICFlowMeter 4.0, and the CICIDS E1 bundles. The raw inputs and mapped flow rows are intentionally omitted from the result package.
