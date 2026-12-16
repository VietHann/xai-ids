# CICIDS-2017 → CIC-ToN-IoT v4 Stage 1 transfer

**Result date: 17 December 2026. Status: completed supplementary external transfer; excluded from E1 denominator.**

## Finding

The frozen CICIDS-2017 Stage 1 model transfers very poorly to the SHA-verified UQ CIC-ToN-IoT v4 artifact. Across five seeds, target **FNR is 99.8312% ± 0.0140%**, recall **0.1688% ± 0.0140%**, FPR **0.2355% ± 0.0803%**, ROC-AUC **0.2188 ± 0.0039**, and average precision **0.3904 ± 0.0033**. Each seed misses all 145 DoS and all 202 DDoS rows. No threshold or score direction was selected or changed using target results.

This is strong negative cross-dataset transfer evidence for this seven-feature Stage 1 recipe. It does not evaluate the 15-column E1 checkpoint, Stage 2, an independent session/capture holdout, or a production IDS.

## Protocol

- Source: existing CICIDS-2017 seed-42 train/validation arrays, with 555,550 train rows and 92,592 validation rows. The source test split was not loaded.
- Features: seven pre-registered matched CICFlowMeter fields, scaled only with source train-fitted MaxAbs scales. The feature mapping and scales are in the JSON receipt.
- Five LightGBM binary models (seeds 42–46), balanced class weights, deterministic CPU training, two threads, up to 1,000 estimators, early stopping on source validation binary log loss (patience 50).
- Per-seed threshold: lowest observed source-validation threshold with empirical FPR ≤ 1%, alert when score ≥ threshold. Target labels were used only for post-fit scoring and inventory verification.
- Target: all 5,351,760 rows of the pinned public UQ CICFlowMeter-v4 artifact, including all ten documented classes. No target sampling.
- The T4 Colab VM was used to keep the workload off the local machine. LightGBM ran on CPU; the GPU was not used. The session was stopped after result download.

## Per-seed results

| Seed | Best iteration | Source threshold | Source val FPR | Target FPR | Target FNR | Target ROC-AUC | Target AP |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 42 | 389 | 0.112103 | 0.3865% | 0.1737% | 99.8445% | 0.2178 | 0.3897 |
| 43 | 345 | 0.115520 | 0.3959% | 0.3542% | 99.8169% | 0.2228 | 0.3934 |
| 44 | 348 | 0.111091 | 0.4148% | 0.2721% | 99.8309% | 0.2134 | 0.3858 |
| 45 | 390 | 0.107732 | 0.3983% | 0.2220% | 99.8177% | 0.2224 | 0.3938 |
| 46 | 371 | 0.105739 | 0.4148% | 0.1558% | 99.8459% | 0.2176 | 0.3893 |

## Target attack-family recall

Mean ± sample SD across the five seeds; support is the full target inventory.

| Family | Support | Recall mean ± SD | FNR mean ± SD |
|---|---:|---:|---:|
| Backdoor | 27,145 | 0.3721% ± 0.0130% | 99.6279% ± 0.0130% |
| DoS | 145 | 0.0000% ± 0.0000% | 100.0000% ± 0.0000% |
| DDoS | 202 | 0.0000% ± 0.0000% | 100.0000% ± 0.0000% |
| Injection | 277,696 | 0.3137% ± 0.0130% | 99.6863% ± 0.0130% |
| MITM | 517 | 1.1605% ± 0.0000% | 98.8395% ± 0.0000% |
| Password | 340,208 | 0.1381% ± 0.0212% | 99.8619% ± 0.0212% |
| Ransomware | 5,098 | 3.2758% ± 3.6794% | 96.7242% ± 3.6794% |
| Scanning | 36,205 | 0.1177% ± 0.0277% | 99.8823% ± 0.0277% |
| XSS | 2,149,308 | 0.1457% ± 0.0106% | 99.8543% ± 0.0106% |

All 145 DoS and 202 DDoS rows were missed by every seed. Benign support is 2,515,236; its FPR is included in the overall metrics.

## Artifact and inventory reconciliation

The archive SHA-256 is `d3f6b20242d1dbcedeb740f357bf4b231391548f45eb74872b4d261acaaf7245`; the CSV SHA-256 is `545ce5ea0554c4dd7998df8bf2e84cd5a4139a4bff8af8b0f3b6a459d50610ba`. The archive and member hashes, CRC, row count, numeric/binary label consistency, finite features, and class counts were checked before scoring. The expected v4 counts match the current [UQ Cyber Research Centre inventory](https://www.cyber.uq.edu.au/project/machine-learning-based-nids-datasets) and its [research data record](https://researchdata.edu.au/cic-ton-iot/3370539).

A legacy [UQ staff inventory page](https://staff.itee.uq.edu.au/marius/NIDS_datasets/) lists different counts. The previous 16 December preflight compared this v4 archive with that legacy inventory and excluded the transfer. That decision is superseded for this separately version-locked v4 artifact; the old receipt is retained as historical evidence in [the original preflight](results/cic-ton-transfer-preflight-20261216.md). The sample still remains outside the E1 denominator.

## Limits

- This is an external labeled flow-file transfer. It is not a session-independent capture holdout and does not establish generalization to unseen capture conditions.
- Seven feature names are matched; semantic equivalence, extractor parity, and unit/implementation parity across datasets are not independently established.
- DoS/DDoS family supports are small, though both were completely missed in this run.
- Thresholds are source-validation-only. Target labels did not affect fitting, stopping, threshold choice, or score direction.
- AUC below 0.5 and near-zero recall indicate severe negative transfer under the frozen score direction; no inversion or target recalibration is reported.
- This does not satisfy a claim that the two-stage system, its explanations, or production performance have been validated.

## Reproduction and receipts

- Machine-readable result, per-seed metrics, per-family counts, code and input hashes: [JSON receipt](results/cic-ton-transfer-uq-v4-20261217.json).
- Runner: `scripts/colab_cic_ton_transfer.py`; model/evaluation code: `Framework/cic_ton_transfer.py`.
- Source-only training arrays are the prior receipt-bound source input; they are not copied into the public result bundle.
- Colab session used: `xaiids-cicton-transfer-v4-20261217` (T4; CPU LightGBM), stopped after download.
