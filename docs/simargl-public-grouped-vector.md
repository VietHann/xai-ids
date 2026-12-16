# SIMARGL2021 public v1: grouped-vector split sensitivity

## Scope

This is a supplemental E1 analysis of the checksum-audited RoEduNet-SIMARGL2021
public v1 archive using its `LABEL` field. It does not replace the project’s
primary SIMARGL2021 E1 denominator (35 model/seed runs), the separately reported
SIMARGL2022 `ALERT` experiment, or the historical P0 protocol. The purpose is to
measure E1 without using labels across the full archive to remove conflicting
feature vectors before splitting.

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
using the held-out test partition. This is a supplemental public-label result;
SIMARGL2022 `ALERT` and the acceptance denominator are unchanged.

The checked Colab T4 smoke run (DNN, seed 42 only; not part of the 35 runs)
confirmed the runner, data/source hashes, and TensorFlow GPU visibility. It
trained for 282.31 seconds and reported test FPR 1.0255% and FNR 9.2980%; its
class-specific test FNR was 8.43% for DoS and 83.61% for Port Scanning. This is
only a pipeline smoke result and is not included in the grouped-vector matrix.

The full 35-run matrix is running on the same Colab T4. Results and the signed-off
interpretation will be added after every per-run receipt and manifest has been
downloaded and verified. No result is claimed complete until then.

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
