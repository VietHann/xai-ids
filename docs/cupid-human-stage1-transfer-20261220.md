# CICIDS-2017 → CUPID human-flow transfer (exploratory)

**Result:** frozen CICIDS Stage 1 LightGBM models detected only **10.15%** of
the 55,569 publisher-labelled Attack rows on the CUPID Human CSV at the
unchanged source thresholds (mean FNR **89.85% ± 7.00 percentage points**).
Mean FPR on 191,813 publisher-labelled Normal rows was **7.79% ± 0.45 pp**;
mean ROC-AUC was **0.6716 ± 0.0496** and mean F1 was **0.1442 ± 0.0925**.
These are exploratory transfer results and do not change E1 or SIMARGL's
primary denominator.

## Frozen method and data

The score-blind protocol was committed before downloading target rows. CUPID's
official human-labelled CSV was downloaded from the project page. It contains
247,382 rows and 85 columns; the downloaded file is 142,357,216 bytes with
SHA-256 `9edbad91725f7be307008fc7cb4c8cb95d682f259120173e6b315b17a8e1392a`.
All 15 frozen CICIDS Stage 1 features had numeric finite values. CUPID columns
were mapped by documented CICFlowMeter names and the source CICIDS max-absolute
transform was applied unchanged. The five frozen E1 LightGBM models (seeds
42–46) and their validation thresholds were used unchanged; no target fitting,
resampling, calibration or threshold selection occurred.

The publisher notebook labels benign surfing rows Normal and DVWA rows Attack
using the documented tester IPs. A first preflight mistakenly required every
row from those IPs to be Attack and stopped on 16,104 Normal rows. No model was
loaded or scored in that initial stop. The notebook shows that the benign and
attack captures are labelled separately before concatenation, so Normal rows
from tester IPs are valid under the publisher's stated procedure. Before
scoring, the gate was corrected to retain publisher labels and require all
Attack-labelled rows to come from the two listed tester IPs. The corrected
gate found both classes, no other label values, no attack-source mismatches,
and zero invalid values in the 15 model features. See the [preflight
receipt](results/cupid-human-preflight-20261220.json) and [protocol
amendment](cupid-human-transfer-protocol-20261220.md).

## Per-seed results

| Seed | FPR | FNR | Recall | F1 | ROC-AUC |
|---:|---:|---:|---:|---:|---:|
| 42 | 7.42% | 98.10% | 1.90% | 0.0298 | 0.6629 |
| 43 | 7.96% | 90.07% | 9.93% | 0.1445 | 0.6591 |
| 44 | 8.48% | 90.18% | 9.82% | 0.1412 | 0.6898 |
| 45 | 7.70% | 78.78% | 21.22% | 0.2871 | 0.7412 |
| 46 | 7.39% | 92.10% | 7.90% | 0.1185 | 0.6051 |

The full per-seed confusion counts, thresholds, model/bundle hashes and
aggregate metrics are in the [transfer receipt](results/cupid-human-stage1-transfer-20261220.json).
Scoring ran in the `xai-ids:benchmark` Docker image, CPU only. Each source
bundle was hash-verified and replayed against its saved CICIDS validation/test
scores and E1 receipt before target prediction.

## Limits

- CUPID's released human CSV does not retain a usable capture/session key, so
  these row-level results cannot establish capture-independent performance.
- Project documentation says CICFlowMeter was used but does not pin the exact
  version for this CSV; feature/extractor compatibility is therefore not
  fully verified.
- Labels are publisher-provided and have not been independently adjudicated.
- This is binary Stage 1 only. It does not evaluate Stage 2, XAI faithfulness,
  SOC usefulness, live-sensor behavior or production readiness.
- The study's primary SIMARGL denominator remains public SIMARGL2021 v1
  `LABEL`. SIMARGL2022 `ALERT` and CUPID are reported separately.

## Reproduction

From the repository root, with the target CSV stored under `.local/data/cupid/`:

```sh
XAI_IMAGE=xai-ids:packet scripts/local.sh run \
  env PYTHONPATH=/workspace:/workspace/Framework:/workspace/scripts \
  python scripts/score_cupid_human_stage1_transfer.py \
  --input /data/cupid/CUPID-Human-Labeled.csv \
  --out /work/cupid-human-stage1-transfer-20261220.json
```

The source dataset is not included in Git or the result package. See the
[frozen protocol](cupid-human-transfer-protocol-20261220.md),
[preflight script](../scripts/audit_cupid_human_preflight.py), and
[scorer](../scripts/score_cupid_human_stage1_transfer.py).

Sources: [CUPID project page](https://www.cupid.directory/), [paper](https://doi.org/10.1016/j.sysarc.2022.102621), and [publisher processing notebook](https://cupid.directory/CUPID-Data-Processing.html).
