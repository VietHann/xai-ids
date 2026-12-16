# CICIDS-2017: feature-table audit and E1 sensitivity

**Rerun date: 17/12/2026.** This exploratory audit checks the local CICIDS-2017 `MachineLearningCVE` CSVs for known flow-extractor/capture artifacts and tests whether the E1 LightGBM result changes when packet-size/byte features are removed. It supplements the primary E1 table and does not replace it.

## Input and protocol

- Input: the eight CSVs in `.local/data/cicids-2017/`, acquired from the pinned Hugging Face mirror commit. The local acquisition manifest is outside Git; its archive SHA-256 and per-file hashes are preserved in the machine-readable receipt. The source archive SHA-256 is `c3f26274b36c837ccf28ffd2dbf4582941c30b3ee70a635c6e5b2f87c4727928`.
- FlowLint: v4.0, source commit [`f8b63fc`](https://github.com/ouspg/flowlint/tree/f8b63fc762405c0a0502fc229f29dcf7102a410d), DuckDB 2.0.0. FlowLint's paper presents checks for capture/extractor/file artifacts from flow tables and treats CICIDS-2017 as development data; this local rerun is exploratory. The [paper](https://arxiv.org/abs/2612.12931) and [reproduction repository](https://github.com/ouspg/flowlint-repro/tree/paper-v1.1) are under review/archived as the authors describe.
- The eight local CSV SHA-256 values do **not** match the files in the FlowLint paper corpus. The row count and label supports match its CICIDS-2017 report, but all findings below are bound to the local file hashes in [the machine-readable receipt](results/cicids-flowlint-audit-20261217.json).
- FlowLint's Level 2 report tests whether detected flags track labels. The local `MachineLearningCVE` feature table lacks Flow ID, timestamp, addresses and protocol fields; checks needing those columns are `n/a`. This is not a PCAP reconstruction.
- E1 sensitivity uses the exact prepared train/validation/test rows and labels from the registered primary CICIDS-2017 split, LightGBM, seeds 42–46 and the 1% FPR validation threshold. It does not reselect rows, labels or threshold on test. The runner and hashed per-seed outputs are in `Framework/e1_cicids_flowlint_sensitivity.py` and `.local/runs/e1-cicids-flowlint-sensitivity-20261217/`.

## Local table findings

The local input contained **2,830,743 rows**. FlowLint marked **463,336 rows (16.37%)** with maximum packet length above 1,514 bytes, a proxy for packets merged by capture offload or jumbo frames. The flag rate differed by label: **67.01% DoS Hulk**, **63.54% DDoS**, **9.64% BENIGN**, and **0.05% PortScan**. The label mutual information was 0.1537 bits. FlowLint also counted **308,381 exact duplicate rows (10.89%)** and **2,867 rows** with zero duration and NaN/infinite rates. The primary preprocessor drops duplicate selected-feature/label rows before its row split; these raw-table counts are not the post-cleaning E1 denominator.

These associations show that the feature table contains a strong capture-related proxy. They do not establish the cause of every oversized record, nor do they prove that the E1 model relied on it.

## E1 sensitivity results

| Input feature set | Test FPR, mean ± SD | Test FNR, mean ± SD | Test F1 | Test ROC-AUC |
|---|---:|---:|---:|---:|
| Primary E1, 15 features | 1.0281% ± 0.0192% | 0.0078% ± 0.0036% | 0.94654 | 0.999983 |
| Drop `Max Packet Length` | 1.0119% ± 0.0218% | 0.0078% ± 0.0036% | 0.94734 | 0.999983 |
| Keep only destination port and two initial-window features | 0.9485% ± 0.0569% | 0.0448% ± 0.0089% | 0.95029 | 0.999868 |

Removing the one flagged feature barely changed these metrics. Removing the full packet-size/byte family while retaining only three features also kept high scores on this same row split, with a modest increase in FNR and a small AUC decrease. This suggests the measured E1 score is not explained by those packet-size/byte columns alone. The remaining port/window features and the row split can still reflect dataset-specific patterns; this does not prove capture-independent generalization or make the table artifact-free.

Artifacts: [per-variant aggregate CSV](results/cicids-flowlint-sensitivity-20261217.csv), [run receipt with split/code hashes](results/cicids-flowlint-sensitivity-20261217.json), [FlowLint check JSON](results/cicids-flowlint-v4-20261217.json), [label-association output](results/cicids-flowlint-labels-v4-20261217.txt), and [combined provenance receipt](results/cicids-flowlint-audit-20261217.json).

The finding reinforces the existing limitation: CICIDS E1 is a row-split benchmark result, not evidence of performance on a new network capture. A genuine capture/session holdout with validated labels is still needed.
