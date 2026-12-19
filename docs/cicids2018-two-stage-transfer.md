# CICIDS2017 E1/E2 → CICIDS2018 two-stage transfer

## Result and scope

The five locked CICIDS2017 source model pairs were evaluated on all ten members
of the author-published `CSECICIDS2018_improved.zip`: **63,195,145 flows**, with
complete coverage and matching per-member row/label support. This is a
**post-hoc exploratory external transfer**: the same archive was examined
previously in a different seven-feature binary transfer. It does not change the
primary E1 denominator, and it is not a new confirmatory test or operational
performance claim. The primary SIMARGL2021 public v1 `LABEL` decision remains
unchanged.

The target labels contain 59,353,486 BENIGN and 3,841,659 attack rows,
including 306,237 `Attempted` rows treated as attacks. The target publisher has
no standalone PortScan label, so the seven-class source task has zero PortScan
support here. `Infiltration - NMAP Portscan` remains Infiltration per the frozen
mapping. Class supports: DoS/DDoS 3,215,276; Brute Force 393,071; Bot 143,183;
Infiltration 89,691; Web Attack 438.

| Stage / metric (mean ± sample SD over five seeds) | Result |
|---|---:|
| Stage 1 FNR | 80.24 ± 8.95% |
| Stage 1 FPR | 8.01 ± 2.03% |
| Stage 1 ROC AUC | 0.6552 ± 0.0629 |
| Stage 2 accuracy among correctly routed target attacks | 29.32 ± 12.57% |
| Stage 2 macro-F1 among correctly routed target attacks | 27.45 ± 16.92% |
| End-to-end accuracy | 86.75 ± 1.92% |
| End-to-end macro-F1 over supported classes | 27.78 ± 7.97% |
| End-to-end macro-F1 over all seven source classes (zero-fill absent PortScan) | 23.81 ± 6.83% |

The high end-to-end accuracy reflects the 93.9% BENIGN prevalence and must not
be read without the attack miss rate and macro-F1. The gate misses about four
out of five target attacks on average. End-to-end mean recall/F1 by target class
show the main failures:

| Source class | Target support | Recall (mean ± SD) | F1 (mean ± SD) |
|---|---:|---:|---:|
| BENIGN | 59,353,486 | 91.99 ± 2.03% | 93.30 ± 1.13% |
| DoS/DDoS | 3,215,276 | 0.06 ± 0.08% | 0.12 ± 0.15% |
| Brute Force | 393,071 | 39.17 ± 34.00% | 30.57 ± 13.25% |
| Bot | 143,183 | 40.13 ± 54.10% | 40.16 ± 53.38% |
| Infiltration | 89,691 | 9.98 ± 5.44% | 0.57 ± 0.31% |
| Web Attack | 438 | 17.67 ± 24.71% | 1.99 ± 3.98% |
| PortScan | 0 | undefined | undefined |

Per-seed metrics make the variability visible; in this order the Stage 1 FNR,
FPR, and AUC are shown alongside conditional Stage 2 macro-F1 and end-to-end
macro-F1:

| Seed | Stage 1 FNR | Stage 1 FPR | Stage 1 AUC | Stage 2 conditional macro-F1 | End-to-end macro-F1 |
|---:|---:|---:|---:|---:|---:|
| 42 | 64.23% | 8.09% | 0.7289 | 23.27% | 24.17% |
| 43 | 84.05% | 5.26% | 0.6515 | 12.56% | 22.41% |
| 44 | 84.12% | 10.97% | 0.5571 | 10.93% | 19.66% |
| 45 | 84.43% | 7.73% | 0.6562 | 44.56% | 36.15% |
| 46 | 84.37% | 7.99% | 0.6822 | 45.91% | 36.51% |

The Stage 2 metric is conditional on the Stage 1 gate correctly routing a true
target attack. The JSON receipt contains exact confusion matrices, all per-seed
class metrics, and per-day metrics. The ten target members and support checks
are:

| Capture-day CSV | Rows | BENIGN | Attack rows |
|---|---:|---:|---:|
| Friday-02-03-2018.csv | 6,311,371 | 6,168,188 | 143,183 |
| Friday-16-02-2018.csv | 7,390,266 | 5,481,500 | 1,908,766 |
| Friday-23-02-2018.csv | 5,976,481 | 5,976,251 | 230 |
| Thursday-01-03-2018.csv | 6,551,401 | 6,511,554 | 39,847 |
| Thursday-15-02-2018.csv | 5,410,102 | 5,372,471 | 37,631 |
| Thursday-22-02-2018.csv | 6,071,153 | 6,070,945 | 208 |
| Tuesday-20-02-2018.csv | 6,054,702 | 5,764,497 | 290,205 |
| Wednesday-14-02-2018.csv | 5,898,350 | 5,610,799 | 287,551 |
| Wednesday-21-02-2018.csv | 6,962,593 | 5,878,399 | 1,084,194 |
| Wednesday-28-02-2018.csv | 6,568,726 | 6,518,882 | 49,844 |
| **Total** | **63,195,145** | **59,353,486** | **3,841,659** |

## Locked protocol and verification

The feature mapping, label policy, thresholds, seeds, archive member manifest,
and source artifact identities were frozen before scoring. Target data were not
used for fitting, threshold selection, feature selection, or model choice. Stage
2 was run on every Stage 1 alert, including false positives. Five-seed spread
is model-seed variability; the flow rows are correlated within their ten days
and do not provide independent capture uncertainty.

- Archive SHA-256: `7f7b6f8065a88527bcb6e1579f088e1d0480a49903c5fd7e4e907ab238344f6e`
- Freeze receipt SHA-256: `93ea7312929465bfa7cb2bb0ff57a0e1e197c45a864aba96523a842ea6a8ff8f`
- Source model replay receipt: `cf7a9c241431d096dbf513ed3091ea92bb0b548a9f9e12412892bc029c186d89`
- Scored all 10 members, 63,195,145 rows; no target row was excluded.
- Runtime: Python 3.12.16, NumPy 1.26.4, pandas 2.2.3, scikit-learn 1.5.2; CPU; 45m40s.
- Source E1 test probabilities replayed bitwise for all five seeds. E2 TabNet source probabilities replayed within `rtol=1e-5`, `atol=1e-7`.

Reproduce from the repository root after placing the pinned source run bundle in
`.local/runs/cic-seed42` … `cic-seed46` and the archive at
`.local/data/CSECICIDS2018_improved.zip`:

```bash
scripts/local.sh run python Framework/cicids2018_two_stage_transfer.py freeze \
  --run-root /work --archive /data/CSECICIDS2018_improved.zip \
  --manifest /workspace/Framework/cic_improved_manifest.json \
  --out /work/cicids2018-two-stage-freeze-20261219.json

scripts/local.sh run python Framework/cicids2018_two_stage_transfer.py score \
  --run-root /work --archive /data/CSECICIDS2018_improved.zip \
  --manifest /workspace/Framework/cic_improved_manifest.json \
  --freeze /work/cicids2018-two-stage-freeze-20261219.json \
  --freeze-sha256 93ea7312929465bfa7cb2bb0ff57a0e1e197c45a864aba96523a842ea6a8ff8f \
  --out /work/cicids2018-two-stage-transfer-20261219.json \
  --device cpu --chunksize 100000
```

## Interpretation limits

This is external transfer evidence on a dataset already examined post-hoc, not
a prospectively held-out capture, independent label adjudication, SOC reviewer
study, structural XAI faithfulness test, or live IDS SLA. The publisher's
PortScan support is zero. CICIDS2018's improved processed features share the
CICFlowMeter family with the source release, but exact extractor parity and
label adjudication are unavailable. Results should be read as a negative
generalization signal for this frozen 15-feature two-stage recipe, not as a
universal detector comparison. The separate historical seven-feature binary
transfer uses a different source model and maps Attempted differently; its
results are not pooled here.
