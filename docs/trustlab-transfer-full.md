# External Stage 1 transfer: CICIDS2017 improved → TRUST Lab

**Result recorded 16/12/2026.** This is one supplementary binary Stage 1 transfer
score. It does not change the E1 denominator, which keeps SIMARGL2021 public v1
`LABEL`; SIMARGL2022 v1 `ALERT` remains separately reported.

## Locked run

- Source: author CICIDS2017 improved archive, SHA-256
  `97fdb91d339e2d8cf5627f981b831e5e7e400b981c58181c451a38fd03c48883`.
- Model: LightGBM seed 42, 71 trees, trained on 1,552,419 Monday–Thursday
  rows; Friday validation has 547,557 rows. The frozen threshold is
  `0.8671401323482899`, selected at empirical validation FPR 0.0161% under the
  ≤1% rule. Threshold and features were not adjusted using TRUST Lab scores.
- Freeze lock SHA-256:
  `6a2c6886dd64c4d112a45fb7b39dab98c7a4c9b0615b446aca6bbfc448d0093f`.
- Scorer source SHA-256:
  `ae65d4d192f66f846535f47797ae813778f96f2f9b55b26fd777fb987e94f6b1`.
- Execution note: an initial full scoring pass preceded addition of the scorer
  hash field. The same frozen configuration was then rerun solely to bind that
  hash; primary, per-category and exact-vector sensitivity metrics match
  exactly. The second pass is not an independent replication or another model
  cell. This report uses its timing and code-hash-bound JSON.
- Target: all 16 session files from author repository commit
  `c207488ba85804d74ff82413122e9762b7a4c529`; 4,501,678 rows (2,572,388
  Benign, 1,929,290 Attack), no row exclusions. The input inventory and every
  used file's Git blob SHA-1 and SHA-256 are in the
  [preflight JSON](results/trustlab-dataset-preflight-20261216.json).
- PortScan uses the author's recovered ZIP, 107,566 rows. The canonical gzip
  at the same commit is truncated and was not used. The target supplies
  CICFlowMeter 4.0 features; only seven mapped measurements are scored. Full
  extractor/schema equivalence is not established.
- Scoring used the repository's pinned core Docker image, Python 3.12.16,
  LightGBM 4.7.0, NumPy 1.26.4, pandas 2.2.3 and scikit-learn 1.5.2.
  [Pre-score protocol](cicids-trustlab-transfer-protocol.md) and complete
  machine-readable [metrics](results/trustlab-transfer-20261216.json) are
  included. Read the metrics JSON for every category's counts and undefined
  single-class metrics.

## Primary result

| Population | Rows | TN | FP | FN | TP | FPR | FNR | ROC-AUC | Average precision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All target rows | 4,501,678 | 2,566,812 | 5,576 | 1,922,377 | 6,913 | 0.2168% | **99.6417%** | 0.5951 | 0.4963 |

Attack recall is 0.3583%, precision 55.35%, and F1 0.00712. This transfer test
shows that the frozen model misses nearly all target attacks at the fixed
source cutoff. The low false-positive rate does not make the model useful for
this target: it is a strongly negative transfer result. PortScan has the
lowest attack FNR (95.8872%, 4,424/107,566 detected); the other 14 attack
categories range from 98.5190% to 100% FNR. Most categories have no detected
rows. Each category is single-class, so its ROC-AUC and category-specific FPR
are undefined.

| Attack category | Support | FN | TP | FNR |
|---|---:|---:|---:|---:|
| API | 158,575 | 158,575 | 0 | 100.0000% |
| Bruteforce | 105,712 | 105,712 | 0 | 100.0000% |
| BufferOverflow | 92,326 | 92,261 | 65 | 99.9296% |
| C2Beaconing | 118,651 | 118,651 | 0 | 100.0000% |
| DDoS | 188,820 | 188,820 | 0 | 100.0000% |
| DNS | 168,866 | 168,866 | 0 | 100.0000% |
| DoS | 149,999 | 149,999 | 0 | 100.0000% |
| Evasion | 85,422 | 85,420 | 2 | 99.9977% |
| Exfiltration | 111,752 | 111,615 | 137 | 99.8774% |
| Exploitation | 150,576 | 150,572 | 4 | 99.9973% |
| MITM | 106,148 | 106,147 | 1 | 99.9991% |
| PortScan | 107,566 | 103,142 | 4,424 | 95.8872% |
| Slowloris | 108,785 | 108,785 | 0 | 100.0000% |
| TLSSSL | 122,145 | 122,145 | 0 | 100.0000% |
| WebBased | 153,947 | 151,667 | 2,280 | 98.5190% |

An exact seven-feature-vector sensitivity slice contains 4,226,318 rows.
Its FNR is 99.6334% and FPR is 0.2382%, close to the all-row primary result.
This exact-vector absence check is not proof of flow/session independence.
The target sessions are the split units; individual rows within each session
are correlated. The final code-hash-bound rerun took 53.71 seconds (83,817
rows/second), including file reads, hash verification and scoring; model-only
inference took 4.70 seconds (958,452 rows/second). Neither is a live IDS/SOC
latency SLA.

## Interpretation

This result answers one narrow question: how the frozen CICIDS2017 improved
binary Stage 1 model transfers to the pinned TRUST Lab release using seven
mapped flow features and the release's single-class session labels. It is not
an E1 seed/model cell, Stage 2 attack-family evaluation, packet-faithfulness
result, sensor adapter, or production validation. The testbed and its flow
extractor differ from the source. The full [TRUST Lab article](https://www.frontiersin.org/journals/computer-science/articles/10.3389/fcomp.2026.1803271/full),
[author dataset repository at the pinned commit](https://github.com/trustlabupct/trustlab_dataset/tree/c207488ba85804d74ff82413122e9762b7a4c529/Datasets)
and [dataset DOI metadata](https://portalinvestigacion.upct.es/documentos/69821f20df011a1efbe63b28?lang=en_US)
describe the release and collection method.

The post-score [feature/score/TreeSHAP shift diagnostic](trustlab-shift-diagnostic.md)
reproduces these counts exactly, also confirms the already high **62.6854%**
FNR on source Friday validation, and finds large descriptive shifts in mapped
packet-length features. It does not tune the model or threshold and does not
establish causal explanations; see its [hash-bound JSON](results/trustlab-shift-diagnostic-20261217.json).
