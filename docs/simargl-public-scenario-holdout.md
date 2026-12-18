# SIMARGL2021 public v1: supplemental R-U-Dead-Yet → Slowloris scenario holdout

## Scope and protocol

This five-seed LightGBM Stage 1 experiment is a supplemental within-archive
scenario test on the public SIMARGL2021 v1 `LABEL` archive. It is reported
separately and does not add runs to the primary 105-run E1 denominator. It does
not replace the existing strict-forward sensitivity or establish performance on
an independent capture.

The split was locked as follows:

| Split | Source | Role |
| --- | --- | --- |
| Train | All of `dataset-part1.csv` plus Normal and R-U-Dead-Yet rows in the part 2 window, 2021-04-12 10:30:04–13:14:45 UTC | Fit LightGBM; training uses unique feature-vector/label pairs |
| Validation | `dataset-part3.csv`, with vectors already seen in train removed | Early stopping and 1% empirical FPR threshold selection |
| Test | Normal and Slowloris rows in the part 2 window, 2021-04-12 14:15:01–17:14:59 UTC, with vectors seen in train or any validation row removed | Final frozen-threshold score |

The novelty key is the same 12 input fields used by the primary SIMARGL
protocol; labels are not used to decide whether a vector is new. The final split
has zero feature-hash overlap across train, validation, and test. Conflicting
binary labels within train and validation remain in their original split.
Preprocessing fits MaxAbs scaling and protocol one-hot encoding on train only.
Threshold selection uses unweighted unique feature/label pairs; reported
primary rates below weight test representatives by their original row
multiplicity, with unique-pair metrics retained in each seed JSON.

| Split | Unique feature/label pairs | Normal vectors / rows | DoS vectors / rows | Port-scan vectors / rows |
| --- | ---: | ---: | ---: | ---: |
| Train | 457,103 | 356,737 / 2,053,089 | 99,142 / 2,276,947 | 1,224 / 2,496,814 |
| Validation, after novelty filter | 193,693 | 193,601 / 332,578 | 0 / 0 | 92 / 182 |
| Test, after novelty filter | 120,323 | 100,538 / 123,595 | 19,785 / 443,422 | 0 / 0 |

The test DoS vectors are Slowloris; the DoS vectors used for training are
R-U-Dead-Yet. Validation contains no DoS and only 92 unique Port Scanning
vectors. The test is from the same archive and the same part 2 file as some
training rows, with a gap between windows. Validation comes from part 3 dated
later than this test window. Therefore this is an attack-scenario holdout with
hash-disjoint feature vectors, not a chronological-forward or capture/session
holdout. The extraordinarily high separation should be read within this
specific feature and label construction.

## Results

Five LightGBM seeds (42–46) trained with the repository's Stage 1 model recipe.
For the 567,017 source rows represented in test, weighted mean ± sample SD was:

| Metric | Mean ± SD |
| --- | ---: |
| Test FPR | 1.3805% ± 0.0632 pp |
| Test FNR | 0.0000% ± 0.0000 pp |
| Recall | 100.0000% ± 0.0000 pp |
| Precision | 99.6167% ± 0.0175 pp |
| F1 | 0.99808 ± 0.00009 |
| ROC-AUC | 1.00000 ± 0.00000 |
| Average precision | 1.00000 ± 0.00000 |

Each seed detected all 443,422 represented Slowloris source rows and missed
none. Weighted false-positive rates ranged from 1.2719% to 1.4264%, above the
1% validation budget. Validation FNR was 23.63–23.63% when weighted by the
source-row multiplicities, reflecting that this small validation attack group
is not representative of DoS. These results do not show that the chosen FPR
budget generalizes to new captures.

## Reproduction and evidence

The source archive SHA-256 is
`489dae3e6cae1851aa44fd56621d2e65e5742d22c9d32abbd52c7dc1e81d5d40`. Run the
preparation, split, training, and metric generation with:

```sh
XAI_IMAGE=xai-ids:benchmark \
XAI_DATA_DIR=/path/to/simargl2021-v1 \
XAI_WORK_DIR=/path/to/xai-ids/.local/runs \
scripts/local.sh run python RoEduNet-SIMARGL2021/public_scenario_holdout.py \
  --archive /data/simargl2021-v1.zip \
  --audit /workspace/docs/results/simargl-public-archive.json \
  --out /work/simargl-capture-scenario-e1
```

The run used Docker Linux, Python 3.12.16, LightGBM 4.7.0, scikit-learn
1.5.2, and two CPU threads. It did not use Colab: allocation of a new G4 was
refused while an unnamed G4 assignment was active, and the existing assignment
could not be attached by session name. No active assignment was stopped.

The [manifest](results/e1-simargl2021-scenario-holdout/manifest.json) binds
the archive, audit, preparation/model code, runtime, split support, and overlap
counts. The [five-seed result](results/e1-simargl2021-scenario-holdout/result.json),
[per-seed receipts](results/e1-simargl2021-scenario-holdout/), and
[verification receipt](results/e1-simargl2021-scenario-holdout/verification-receipt.json)
are checked by [`verify_simargl_scenario_holdout.py`](../scripts/verify_simargl_scenario_holdout.py).
The source-row weighting and unique-pair results are included in each seed
receipt. No Stage 2, XAI, or SOC claim is made from this supplemental run.
