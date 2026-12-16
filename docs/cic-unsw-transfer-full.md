# CICIDS-2017 → CIC-UNSW-NB15: transfer supplement

**Completed: 16 December 2026.** This is a five-seed Stage 1 transfer diagnostic outside the primary E1 denominator. SIMARGL2021 public v1 `LABEL` remains the primary SIMARGL source; SIMARGL2022 v1 `ALERT` is reported separately.

## Source, target, and protocol

The source was the existing seed-42 CICIDS-2017 prepared bundle. Only source train (555,550 rows) and validation (92,592 rows) were used; source test rows were not loaded. The model used seven common CICFlowMeter measurements with source train-only MaxAbs scales. For each seed 42–46, a class-balanced LightGBM binary classifier used up to 1,000 estimators, early stopping after 50 rounds on source validation `binary_logloss`, and a cutoff selected on that validation split for empirical FPR ≤ 1%. Target labels were not used for model fit, feature selection, early stopping, or threshold selection.

The target was `CICFlowMeter_out.csv` from the pinned public mirror [`bencorn/CIC-UNSW-NB15`](https://huggingface.co/datasets/bencorn/CIC-UNSW-NB15/tree/8b5e371bf1cfb32683a958f62acacc6be19b5c58), commit `8b5e371bf1cfb32683a958f62acacc6be19b5c58`. The file was 1,914,305,081 bytes; SHA-256 `025a94239f29521e154be3a65d65268404d4c58600b66b94a4235eae87dbd8b5`. A full inventory-only scan before training/scoring found **3,540,241 rows** and exact per-class counts matching the [UNB CIC-UNSW-NB15 inventory](https://www.unb.ca/cic/datasets/cic-unsw-nb15.html): 3,450,658 benign and 89,583 attack across nine categories. The CSV had 84 unique columns, the seven registered features were present and finite, and every label matched the publisher's inventory. The mirror is third-party; its pinned commit and file hash are recorded in the receipt.

| CICIDS-2017 feature | CIC-UNSW-NB15 CICFlowMeter column |
|---|---|
| Packet Length Std | Packet Length Std |
| Total Length of Bwd Packets | Total Length of Bwd Packet |
| Bwd Packet Length Mean | Bwd Packet Length Mean |
| Bwd Packet Length Max | Bwd Packet Length Max |
| Total Length of Fwd Packets | Total Length of Fwd Packet |
| Packet Length Mean | Packet Length Mean |
| Max Packet Length | Packet Length Max |

## Aggregate results

Mean ± sample SD across five seeds on all 3,540,241 target rows:

| Metric | Mean ± SD |
|---|---:|
| Test FPR | **0.1348% ± 0.0067%** |
| Test FNR | **95.7820% ± 0.6259%** |
| Attack recall | **4.2180% ± 0.6259%** |
| Precision | **44.6248% ± 2.8154%** |
| F1 | **0.0770 ± 0.0109** |
| ROC-AUC | **0.5733 ± 0.0077** |
| Average precision | **0.0735 ± 0.0057** |
| Model-only inference time | 48.38 ± 6.40 s |
| Model-only throughput | 74,188 ± 9,590 rows/s |

The validation FPRs were 0.3865%–0.4148%, within the 1% selection budget. Per-class attack recall (mean ± sample SD) was: Analysis (385) 0.00% ± 0.00%; Backdoor (452) 7.70% ± 1.47%; DoS (4,467) 3.66% ± 0.50%; Exploits (30,951) 7.36% ± 1.38%; Fuzzers (29,613) 1.92% ± 0.35%; Generic (4,632) 1.18% ± 0.19%; Reconnaissance (16,735) 3.32% ± 0.30%; Shellcode (2,102) 4.90% ± 0.95%; Worms (246) 7.15% ± 1.96%.

## Timestamp calendar-date groups

The UNB page describes the capture collection as two days, while the CSV `Timestamp` field contains **three calendar dates**. These are timestamp groups only; the available CSV does not establish that each date is a distinct capture/session partition. Full row and class counts are in the [inventory receipt](results/cic-unsw-transfer-preflight-20261216.json). Metrics below are mean ± sample SD across seeds, computed within each calendar-date group.

| Timestamp date | Rows (benign / attack) | FPR | FNR | ROC-AUC |
|---|---:|---:|---:|---:|
| 2015-01-22 | 1,765,922 (1,751,442 / 14,480) | 0.0399% ± 0.0027% | 95.7514% ± 0.6552% | 0.5871 ± 0.0081 |
| 2015-02-17 | 498,890 (478,524 / 20,366) | 0.2918% ± 0.0151% | 95.7252% ± 0.6468% | 0.5646 ± 0.0084 |
| 2015-02-18 | 1,275,429 (1,220,692 / 54,737) | 0.2094% ± 0.0107% | 95.8112% ± 0.6158% | 0.5664 ± 0.0074 |

## Interpretation and limits

The source-validation threshold kept aggregate target FPR low but missed **more than 95% of target attacks**. ROC-AUC was only modestly above chance. This is negative evidence for transfer of this seven-feature CICIDS-2017 model to this CIC-UNSW-NB15 artifact; it does not characterize another model, the full two-stage system, or a live IDS.

This is an external labeled flow-file transfer between datasets, not evidence of a verified capture/session holdout: the calendar-date groups are not confirmed capture partitions, and flow rows are dependent. Extractor version/build differences remain a domain-shift limitation. The source CICIDS split is row-random and already studied; its test split was not loaded. LightGBM ran on Colab CPU threads; the allocated T4 GPU was not used by the model. Inference timing is model-only on that VM and is not end-to-end IDS/SLA evidence.

The full per-seed confusion counts, cutoffs, class counts, runtime and provenance are in the [machine-readable result](results/cic-unsw-transfer-20261216.json). A local consistency audit verified that per-date confusion counts sum to the aggregate for every seed, class supports match the inventory, metrics recompute from counts, and non-timing aggregate metrics match a separate complete run. No per-flow prediction file was retained.
