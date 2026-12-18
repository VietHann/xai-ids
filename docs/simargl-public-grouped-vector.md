# E1 chính · SIMARGL2021 public v1, grouped-vector

## Scope

This is the current primary SIMARGL2021 E1 result: 35 runs (seven models × five
seeds) on the checksum-audited RoEduNet-SIMARGL2021 public v1 archive using
`LABEL`. It replaces the earlier 35-run SIMARGL2021 result in the project’s
105-run primary E1 denominator because the earlier preparation used archive-wide
labels to remove conflicting feature vectors before splitting. SIMARGL2022
`ALERT`, strict-forward SIMARGL2021, and the historical E1 result remain separate.

## Split and preparation

The preparation reads the four checksum-verified member caches from the audited
archive. It retains every unique feature-vector/label pair and assigns each
feature-vector hash wholly to one train, validation, or test split. If one vector
hash has conflicting labels, all of its label-pair rows remain together in the
same split. This avoids cross-split feature-vector overlap without using labels
from other splits to curate the archive. Preprocessing/scaling is fitted on the
training partition only.

The split is random at the feature-vector level, not capture, session, or time
level. Duplicate source-row frequency is not the estimand: results describe
unique feature-vector/label pairs. The protocol is therefore a split-design
sensitivity, not a capture-independent operational holdout.

| Partition | Pairs | Normal | Denial of Service | Port Scanning |
| --- | ---: | ---: | ---: | ---: |
| Train | 761,896 | 689,328 | 71,730 | 838 |
| Validation | 126,985 | 115,099 | 11,766 | 120 |
| Test | 380,959 | 345,102 | 35,442 | 415 |
| **Total** | **1,269,840** | **1,149,529** | **118,938** | **1,373** |

There are 1,267,018 distinct feature vectors represented by 1,269,840
feature-vector/label pairs; 2,773 feature vectors have conflicting labels.
Conflicting-label groups are retained and never split across partitions. The
preparation checks zero feature-hash overlap across partitions, class support,
cache/archive checksums, source hashes, and training-only scaler provenance.

## E1 run

The 35-run matrix uses LightGBM, Random Forest, AdaBoost, KNN, MLP, DNN, and SVM
with seeds 42–46. A threshold is selected on validation under a 1% maximum FPR
budget. MLP/DNN use at most 30 epochs with patience 5. All rows are scored once
using the held-out test partition. This is the SIMARGL component of primary E1
105/105 (35 NSL, 35 CICIDS-2017, 35 grouped-vector SIMARGL2021); SIMARGL2022
`ALERT` remains separate.

### Test results

Values are mean ± sample SD across five seeds. FPR/FNR are percentages; F1,
ROC-AUC, and average precision are unit-scale. Test support is 345,102 Normal,
35,442 DoS, and 415 Port Scanning vector/label pairs.

| Model | FPR (%) | FNR (%) | F1 | ROC-AUC | Average precision | DoS recall (%) | Port Scanning recall (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LightGBM | 0.982 ± 0.017 | 0.014 ± 0.006 | 0.9548 ± 0.0008 | 0.9998 ± 0.0000 | 0.9980 ± 0.0000 | 100.00 ± 0.00 | 98.99 ± 0.31 |
| Random Forest | 0.991 ± 0.016 | 0.022 ± 0.000 | 0.9544 ± 0.0007 | 0.9998 ± 0.0000 | 0.9978 ± 0.0001 | 100.00 ± 0.00 | 98.07 ± 0.00 |
| KNN | 0.460 ± 0.000 | 0.195 ± 0.000 | 0.9774 ± 0.0000 | 0.9981 ± 0.0000 | 0.9815 ± 0.0000 | 99.94 ± 0.00 | 87.95 ± 0.00 |
| AdaBoost | 0.908 ± 0.000 | 0.332 ± 0.000 | 0.9565 ± 0.0000 | 0.9994 ± 0.0000 | 0.9923 ± 0.0000 | 99.99 ± 0.00 | 71.81 ± 0.00 |
| MLP | 0.976 ± 0.009 | 0.745 ± 0.225 | 0.9514 ± 0.0013 | 0.9989 ± 0.0002 | 0.9896 ± 0.0025 | 99.87 ± 0.23 | 47.13 ± 9.61 |
| DNN | 0.983 ± 0.018 | 2.160 ± 3.773 | 0.9436 ± 0.0204 | 0.9984 ± 0.0009 | 0.9823 ± 0.0091 | 98.35 ± 3.63 | 54.27 ± 16.40 |
| SVM | 0.994 ± 0.000 | 68.617 ± 0.000 | 0.4453 ± 0.0000 | 0.9519 ± 0.0000 | 0.6450 ± 0.0000 | 31.75 ± 0.00 | 0.00 ± 0.00 |

Every validation-selected threshold met the 1% validation FPR budget; the
largest observed validation FPR was 0.9991%. Test FPR is descriptive and was not
used for threshold selection. The best aggregate scores do not remove the
minority-class concern: SVM misses most DoS and all Port Scanning pairs, while
MLP/DNN have substantially lower Port Scanning recall than the tree models.
Port Scanning support is only 415 on test, so its estimates are less stable.

The matrix ran on Colab G4 / NVIDIA RTX PRO 6000, Python 3.13.18, TensorFlow
2.21.0, scikit-learn 1.6.1, and LightGBM 4.6.0, with an eight-thread limit.
Elapsed matrix time was 1,708.64 seconds. Input and output manifest hashes are
recorded in [`run-receipt.json`](results/e1-simargl2021-grouped-vector/run-receipt.json);
all 35 per-seed JSON/log files, the run manifest, `summary.csv`, and `classes.csv`
are under [`results/e1-simargl2021-grouped-vector/`](results/e1-simargl2021-grouped-vector/).

The checked Colab T4 smoke run (DNN, seed 42 only; not part of the 35 runs)
confirmed the runner, data/source hashes, and TensorFlow GPU visibility. It
trained for 282.31 seconds and reported test FPR 1.0255% and FNR 9.2980%; its
class-specific test FNR was 8.43% for DoS and 83.61% for Port Scanning. A second
DNN seed-42 run on G4 / RTX PRO 6000 with the final eight-thread runtime exactly
reproduced that matrix's seed-42 metrics and training info. T4 and G4 used the
same data/code hashes but produced different seed-42 scores (G4 FPR 0.9838%,
FNR 0.5689%); the T4 smoke used the earlier two-thread runner. This indicates
runtime/thread configuration sensitivity across those two runs, so the T4
smoke is retained only as a separate execution diagnostic and is not pooled
into the grouped-vector matrix. These comparisons are preserved under
[`results/e1-simargl2021-grouped-vector/runtimes/`](results/e1-simargl2021-grouped-vector/runtimes/).

The full 35-run matrix is complete. Verification confirmed 5 receipts for each
of seven models, identical input-data hashes in every run, expected train/val/test
pair counts, attack support, validation FPR selection, all 7 aggregate rows and
28 class/split rows, plus the result-manifest hash in the run receipt. The full
software suite after adding this preparation code is **316 passed, 4 warnings**
([receipt](results/test-suite-20261217-grouped-vector.md)).

## Independent artifact re-audit

The 35 run JSON/log pairs, shared input fingerprints, thresholds, per-class
support, and mean/sample-SD summary tables were rechecked after the original
matrix. The verifier also bound the prepared source archive and training-only
preprocessing code hashes. All 35 runs, seven models, five seeds, seven summary
rows, and 28 class rows passed; the largest validation FPR was 0.99914%. The
per-file SHA-256 values are stored in the [verification receipt](results/e1-simargl2021-grouped-vector/verification-receipt.json). Reproduce with:

```sh
scripts/local.sh run python scripts/verify_simargl_grouped_e1.py \
  --results-dir /workspace/docs/results/e1-simargl2021-grouped-vector \
  --prepared-dir /work/simargl2021-public-grouped-vector-v2
```

This verifies the archived grouped-vector result; it does not make the random
vector split capture-independent or replace the primary denominator.

## Reproducibility artifacts

- Preparation: [`public_grouped_prepare.py`](../RoEduNet-SIMARGL2021/public_grouped_prepare.py)
- Tests: [`test_simargl_grouped_prepare.py`](../tests/test_simargl_grouped_prepare.py)
- Colab input packager: [`package_colab_simargl_grouped_e1.py`](../scripts/package_colab_simargl_grouped_e1.py)
- Colab runner: [`colab_simargl_grouped_e1_run.py`](../scripts/colab_simargl_grouped_e1_run.py)
- Prepared data outputs and raw run receipts are kept in ignored `.local/runs/`
  and are not treated as tracked source files.

## Limitations

The dataset’s original labels and capture composition remain the source of
ground truth; feature-vector grouping does not make the split capture-independent.
Conflicting labels are preserved rather than resolved. The Port Scanning class
is sparse relative to Normal and DoS. Metrics and row-level confidence intervals
must therefore be read with their support and grouping limits. This experiment
does not validate sensor `ALERT` semantics, streaming behavior, live latency,
SOC utility, or XAI faithfulness.
