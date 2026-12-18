# SIMARGL2021 public v1: strict forward E1 sensitivity

## Scope

This is a supplemental temporal sensitivity on the checksum-audited SIMARGL2021
public v1 archive (`LABEL`, SHA-256
`489dae3e6cae1851aa44fd56621d2e65e5742d22c9d32abbd52c7dc1e81d5d40`). It does
not replace the primary SIMARGL2021 E1 result or its 35/35 contribution to the
105-run denominator. SIMARGL2022 sensor `ALERT` remains a separate dataset and
result.

## Split and preparation

The protocol trains on parts 1–2, chooses early stopping and the alert threshold
on strict-new vectors in part 3, then scores strict-new vectors in part 4. Novelty
is determined by the 12 input-feature hash without using labels; part 4 also
excludes hashes present in part 3. Conflicting feature-vector/label pairs remain
in their respective temporal partitions. No archive-wide label curation is
applied. MaxAbs scaling and protocol one-hot encoding are fit on train only.
Each distinct feature-vector/label pair has equal weight; repeated source-row
frequency is not the estimand. The operating threshold is selected on validation
at a maximum observed FPR of 1% and then frozen for test.

| Partition | Distinct pairs | Normal | Denial of Service | Port Scanning |
| --- | ---: | ---: | ---: | ---: |
| Train, parts 1–2 | 923,449 | 803,287 | 118,938 | 1,224 |
| Validation, part 3 strict-new | 172,861 | 172,786 | 0 | 75 |
| Test, part 4 strict-new | 173,489 | 173,450 | 0 | 39 |

The strict validation and test contain no DoS. The only novel attack family is
Port Scanning, with support 75 on validation and 39 on test. These counts do not
support a general estimate of unseen attacks or captures.

## Results

Six stochastic models were run with seeds 42–46 (30 completed runs). Their
entries are mean ± sample SD across seeds; rates are percentages. A seventh,
deterministic KNN result was later scored once with the exact scikit-learn
implementation; it is shown separately and has no seed SD. All thresholds were
selected on validation under the 1% FPR budget. Test was not used to select a
model or threshold.

| Model | Test FPR (%) | Test FNR (%) | Test F1 | ROC-AUC | Average precision | Port Scanning recall (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LightGBM | 1.175 ± 0.023 | 76.923 ± 0.000 | 0.0086 ± 0.0002 | 0.9726 ± 0.0041 | 0.0080 ± 0.0006 | 23.08 ± 0.00 |
| Random Forest | 0.658 ± 0.083 | 100.000 ± 0.000 | 0.0000 ± 0.0000 | 0.9643 ± 0.0040 | 0.0041 ± 0.0004 | 0.00 ± 0.00 |
| AdaBoost | 0.718 ± 0.000 | 100.000 ± 0.000 | 0.0000 ± 0.0000 | 0.9497 ± 0.0000 | 0.0029 ± 0.0000 | 0.00 ± 0.00 |
| MLP | 1.242 ± 0.083 | 100.000 ± 0.000 | 0.0000 ± 0.0000 | 0.9420 ± 0.0279 | 0.0027 ± 0.0021 | 0.00 ± 0.00 |
| DNN | 1.285 ± 0.135 | 100.000 ± 0.000 | 0.0000 ± 0.0000 | 0.9596 ± 0.0112 | 0.0030 ± 0.0009 | 0.00 ± 0.00 |
| Linear SVM | 0.972 ± 0.000 | 100.000 ± 0.000 | 0.0000 ± 0.0000 | 0.4257 ± 0.0000 | 0.0002 ± 0.0000 | 0.00 ± 0.00 |
| KNN (exact sklearn; one deterministic run) | 0.366 | 100.000 | 0.0000 | 0.4982 | 0.000225 | 0.00 |

LightGBM detected 9/39 novel Port Scanning vectors and missed 30/39 in every
seed. Each of the other five models missed all 39. AUC values do not alter this
operating-point result: the holdout is extremely imbalanced and has only 39
attacks. The evidence is negative for reliable forward detection on this archive
split, even though most models stay near the selected FPR budget.

Exact KNN used `KNeighborsClassifier(n_neighbors=5, weights="distance")` on
all 923,449 train vectors, with validation-only threshold selection. It detected
1/75 validation attacks (FNR 98.67%, FPR 0.355%) and 0/39 test attacks (FNR
100%, FPR 0.366%, ROC-AUC 0.4982). KNN has no random-state parameter, so this is
one deterministic run rather than five duplicated seed rows. The full exact
validation and test scoring took 1,531.86 seconds on two Colab CPU workers. A
separate chunked CUDA top-k preflight was excluded after a full-candidate sample
showed tie-dependent score differences and six threshold-decision mismatches
per split against scikit-learn. See the [exact result](results/e1-simargl2021-strict-forward/knn-exact.json),
[hash-bound receipt](results/e1-simargl2021-strict-forward/knn-exact-receipt.json),
and [GPU preflight audit](results/e1-simargl2021-strict-forward/knn-gpu-preflight.json).
The separate [grouped-vector E1 result](simargl-public-grouped-vector.md) is
not the strict temporal score.

## Runtime and reproducibility

The six-model seeded matrix ran on a Colab Tesla T4 with Python 3.13.18, TensorFlow 2.21.0,
scikit-learn 1.6.1, and LightGBM 4.6.0. Neural-network runs used the GPU; the
tree and SVM runs used CPU. The exact KNN supplemental run used the same
scikit-learn version on two CPU workers; the provisioned T4 was not used for
scoring. The Colab session was stopped after results were downloaded.

The six-model verifier checks the 30 per-seed JSON/log artifacts, common input hashes,
split support, frozen validation thresholds, manifest, summary, class table,
runtime and preparation receipt:

```sh
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run \
  python scripts/verify_simargl_strict_e1.py \
  --results-dir /work/e1-simargl2021-strict-forward \
  --prepared-dir /work/simargl2021-public-e1-strict-prepared
```

The separate KNN supplement is verified against the local prepared input and
its code/result hashes with `scripts/local.sh run python
scripts/verify_simargl_strict_knn.py`.

Preparation code: [`public_forward_e1_prepare.py`](../RoEduNet-SIMARGL2021/public_forward_e1_prepare.py).
The data preparation receipt, 30 JSON/log pairs, [manifest](results/e1-simargl2021-strict-forward/manifest.json),
[summary](results/e1-simargl2021-strict-forward/summary.csv),
[class metrics](results/e1-simargl2021-strict-forward/classes.csv),
[runtime](results/e1-simargl2021-strict-forward/runtime.json), and
[run receipt](results/e1-simargl2021-strict-forward/run-receipt.json) are
included in the research handoff. Prepared vectors and checkpoints remain local.
