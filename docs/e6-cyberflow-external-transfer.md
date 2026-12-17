# CyberFlowIoT-GICAP exploratory transfer

**Run date:** 2026-12-17. **Status:** exploratory external Stage 1 transfer, outside the E1 denominator and E6 acceptance denominator.

## Question and scope

This follow-up checks whether five frozen CICIDS-2017 Stage 1 LightGBM checkpoints can rank and classify flows from a second IoT dataset after a documented cross-extractor join. It uses one benign capture and one Nmap Recon capture selected after a feasibility preflight. It is not a new E1 dataset, a capture-independent benchmark, a test of Stage 2 or XAI faithfulness, or evidence of a live sensor.

The publisher's CyberFlowIoT-GICAP v1 files are generated using NFStream. We extracted selected PCAP/PCAPNG captures again using CICFlowMeter 4.0, then matched CICFlowMeter rows to the publisher's labeled NFStream flow rows. The join uses the IP protocol and canonical bidirectional IP/port tuple, inclusive interval overlap, and 0.51 seconds of tolerance for CICFlowMeter's second-resolution timestamps. It rejects rows with conflicting publisher labels and all CICFlowMeter rows that reuse a publisher flow row across multiple matches. Multiple publisher rows may support one CICFlowMeter row only when binary and detailed labels agree. This procedure yields a strict subset, not a one-to-one reproduction of the publisher's flow table.

## Dataset and provenance

The official [CyberFlowIoT-GICAP dataset record](https://doi.org/10.71486/DYXT-2R24) and its [2026 Data in Brief paper](https://doi.org/10.1016/j.dib.2026.112717) describe labeled IoT traffic from a controlled testbed, with labels tied to documented attack windows and attacker identity. The archive used here was `https://ss3.scayle.es/riubu-1/GICAP/UBUGICAP_AI4SECIOT_v1-2026.zip` (18,126,534,532 bytes at preflight). Its catalog contained 819 ZIP entries; selected captures were extracted by ranged reads rather than downloading the full archive.

| Capture | Publisher input | Publisher capture identity | CFM result |
|---|---|---|---:|
| Benign | `Benign_IoT_Traffic_00001_20251203160856.pcap`, 92,619,445 bytes, SHA-256 `a7c318b12555c821792c97b060edd12dd28a71c9a19df3b358b96f9018be880f` | 22,353 labeled benign flows; publisher CSV SHA-256 `0ea23f78fa2fe8bd2d7bd72137507012a02ab8a124436bfbbfbdadc102a78878` | 27,721 CFM rows; 4,533 mapped benign |
| `Nmap_Recon/28.NMAP_RECATK__00001_20251217232207` | PCAP, 2,186,902 bytes, SHA-256 `c3ca6585620cc3ed77ed12364919de72b40759c812ff606de69a88156b2a8d41` | Publisher CSV: 1,530 rows, 525 benign / 1,005 attack; SHA-256 `181dfaa8fc02dc3ca1b53eb1be393837704181e4443b223fe017f2efc56a2dfa`. Attack metadata: `NMAP_SYN_SCADA_TOP1000_T3`, argv `-sS --top-ports 1000 -T3`, fixed attacker endpoint `192.168.8.120`. | 1,624 CFM rows; 1,002 mapped Nmap Recon + 127 mapped benign |

The official raw PCAPNG hashes recorded in the dataset manifest were `8028e5a038058385acf1c83d15a6520514997972cc0c7bfe8e8b26772644aafe` (benign) and `f925d88cda48a56f9801abcfc59a94e19a1d7761318a4ca1fef19f6b656c4266` (Nmap). The publisher's Nmap marker window is 1766010146934–1766010147217 ms. CICFlowMeter 4.0 reported 418,764 total / 418,121 valid packets for benign and 11,029 total / 11,012 valid packets for Nmap. The selected raw inputs and per-row feature data remain local and are intentionally omitted from the handoff bundle.

## Strict join

The join started with 27,721 benign and 1,624 attack-capture CFM rows. It mapped 4,660 benign and 1,002 malicious rows (5,662 total). There were no invalid feature rows and no binary-label conflicts among candidate matches. The benign capture had 11,465 rows with no tuple/time match and 11,723 rows removed because a publisher source row was reused; the Nmap capture had 279 unmatched rows and 216 removed for source-row reuse. These large exclusions and the second-resolution timestamp tolerance are material selection effects.

The mapped 15-feature vector is identical in name/order to the frozen CICIDS E1 input: packet length standard deviation; backward bytes/subflow bytes; destination port; packet length variance; backward length mean/segment average/max; backward and forward initial window bytes; forward bytes/subflow bytes; average/mean/max packet length. CICFlowMeter-to-publisher label mapping and all file hashes are in [the join receipt](results/e6-cyberflow-cfm-join-20261217.json).

## Frozen Stage 1 transfer result

The five hash-verified saved CICIDS E1 LightGBM models were loaded with their original source max-absolute transform and validation-selected thresholds. No fitting, threshold selection, or feature selection used CyberFlow target labels. The target labels were used only for scoring.

| Metric across five seeds | Mean | Sample SD |
|---|---:|---:|
| FPR | 0.850% | 1.806 pp |
| FNR | 67.625% | 24.399 pp |
| Recall | 32.375% | 24.399 pp |
| Precision | 89.463% | 21.678 pp |
| ROC-AUC | 0.9845 | 0.0183 |
| Average precision | 0.9435 | 0.0861 |

| Seed | FPR | FNR | Recall | ROC-AUC | AP |
|---:|---:|---:|---:|---:|---:|
| 42 | 0.000% | 83.433% | 16.567% | 0.9628 | 0.9569 |
| 43 | 0.000% | 24.651% | 75.349% | 0.9986 | 0.9974 |
| 44 | 0.000% | 71.856% | 28.144% | 0.9964 | 0.9841 |
| 45 | 0.172% | 77.745% | 22.255% | 0.9985 | 0.9874 |
| 46 | 4.077% | 80.439% | 19.561% | 0.9661 | 0.7920 |

These results show ranking performance and thresholded operational performance diverging on this selected sample: AUC is high, while recall is low for four seeds and highly variable overall. The positive class is only the Nmap Recon family in one selected capture. Mean transfer metrics do not establish performance on other attacks, days, devices, or the complete CyberFlow dataset.

## Reproduction

The source scripts are [the strict join](../scripts/audit_cyberflow_cfm_join.py) and [the frozen source-model scorer](../scripts/score_cyberflow_stage1_transfer.py); six join tests and three scoring-loader tests cover the schema, hashes, reuse filter, and source transform binding. Reproduction requires the publisher archive inputs, local CICIDS E1 model bundles, and the CICFlowMeter 4.0 distribution. Locally retained inputs are under `.local/runs/cyberflow-nmap28-20261217/` and are not included in the results ZIP.

```sh
python3 scripts/audit_cyberflow_cfm_join.py \
  --benign-cfm .local/runs/cyberflow-nmap28-20261217/cfm-benign.csv \
  --benign-publisher .local/runs/cyberflow-nmap28-20261217/publisher-benign-flows.csv \
  --attack-cfm .local/runs/cyberflow-nmap28-20261217/cfm.csv \
  --attack-publisher .local/runs/cyberflow-nmap28-20261217/publisher-labeled-flows.csv \
  --attack-capture-id NMAP_28_20251217_232227_31178 \
  --out-csv .local/runs/cyberflow-nmap28-20261217/replay-mapped.csv \
  --out-json .local/runs/cyberflow-nmap28-20261217/replay-join.json

XAI_IMAGE=xai-ids:benchmark scripts/local.sh run \
  python scripts/score_cyberflow_stage1_transfer.py \
  --mapped-csv .local/runs/cyberflow-nmap28-20261217/mapped.csv \
  --join-receipt .local/runs/cyberflow-nmap28-20261217/join.json \
  --transform .local/runs/cic-seed42/cic-transform.json \
  --transform-bundle .local/runs/cic-seed42/bundle.json --out -
```

The aggregate score receipt is [here](results/e6-cyberflow-stage1-transfer-20261217.json). The project-level conclusion and denominator remain unchanged: SIMARGL2021 v1 public `LABEL` remains the primary source, and SIMARGL2022 v1 `ALERT` is reported separately.
