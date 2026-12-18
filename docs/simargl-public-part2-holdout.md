# SIMARGL2021 public v1: part 2 file/date holdout

## Scope

This is a supplemental Stage 1 LightGBM result on the approved public v1
`LABEL` archive. It does **not** add runs to or replace the primary 105-run E1
denominator. It asks whether a model trained and thresholded using the March
part can detect unseen feature vectors in the later April part, where the only
attack family is DoS.

The published archive has Normal and SYN Scan in part 1 (25 March 2021), and
Normal plus the two DoS scenarios in part 2 (11–12 April 2021). The audit found
no Port Scanning in part 2. The [dataset paper](https://doi.org/10.3390/s21134319)
describes NetFlow v9 features collected by nProbe and attack labels assigned
from manually controlled start/end intervals. The public CSV does not provide
a validated session ID or raw PCAP provenance. Therefore this is a source
file/date holdout, **not** a claim of independent capture or session
validation. See the [archive audit](simargl-public-archive.md).

## Locked split and processing

- Source: SIMARGL2021 public v1 `LABEL`, archive SHA-256
  `489dae3e6cae1851aa44fd56621d2e65e5742d22c9d32abbd52c7dc1e81d5d40`.
- Train and validation use only `dataset-part1.csv`. Unique feature hashes are
  assigned to an 80/20 split using `GroupShuffleSplit`, seed 42; all pairs with
  the same input hash stay together. The fit split has Normal and Port Scanning;
  validation has 45,416 Normal and 256 Port Scanning pairs.
- Test uses `dataset-part2.csv`. Every feature hash seen in either development
  partition is removed, irrespective of label. This leaves 576,076 Normal and
  118,718 DoS feature/label pairs (692,400 distinct feature hashes), represented
  by 1,491,402 Normal and 3,135,004 DoS source rows. There is no Port Scanning
  support in this test. The 2,394 feature hashes with conflicting binary labels
  inside test are retained and counted in the receipt.
- The model receives the 12 audited inputs only. Hashing is performed before
  scaling/encoding and excludes labels. `MaxAbsScaler` and protocol one-hot
  encoding are fitted on train only; Stage 1 uses no resampling.
- Five LightGBM fits use seeds 42–46. For each fit, the threshold is selected
  only on validation unique pairs under the maximum observed FPR 1% rule, then
  frozen for test. No test result was used to change the protocol or cutoff.

## Results

All five seeds selected threshold **0.007115** at validation unique-pair FPR
**0.9842%** and had best iteration 152. The measured test metrics were identical
across the five model seeds (sample SD 0); this is repeatability on the same
fixed population, not five independent holdouts or a confidence interval.

| Estimand | Test FPR | Test FNR | Recall | Precision | F1 | ROC-AUC | Average precision |
|---|---:|---:|---:|---:|---:|---:|---:|
| Source-row weighted | 3.7593% ± 0.0000 pp | 46.6280% ± 0.0000 pp | 53.3720% ± 0.0000 pp | 96.7578% ± 0.0000 pp | 0.6880 ± 0.0000 | 0.6442 ± 0.0000 | 0.8597 ± 0.0000 |
| Unique feature/label pairs | 1.9904% ± 0.0000 pp | 23.8700% ± 0.0000 pp | 76.1300% ± 0.0000 pp | 88.7418% ± 0.0000 pp | 0.8195 ± 0.0000 | 0.8542 ± 0.0000 | 0.7836 ± 0.0000 |

The row-weighted and distinct-pair rates differ because source rows repeat
feature vectors at different frequencies. Neither estimand turns repeated
rows into independent captures. At the frozen source operating point, the
model misses **1,461,789 of 3,135,004 DoS source rows** and triggers on
**56,066 of 1,491,402 Normal rows**. The result is a negative generalization
signal for the row-weighted operational question; AUC does not remove the
thresholded miss rate. All counts, per-seed metrics, input/code hashes,
thresholds, runtime, and model hashes are in the
[JSON receipt](results/e1-simargl2021-part2-holdout-20261218.json).

## Reproduction and limits

The recipe was committed before training as `dfb6593`. Focused split tests
passed 3/3. The five CPU fits took about 11 seconds of model-training time in
the pinned benchmark container; this LightGBM run does not benefit from a GPU.
The local model text files remain under
`.local/runs/simargl2021-part2-holdout-run/results/models/`; the committed
receipt records their SHA-256 digests.

```sh
XAI_IMAGE=xai-ids:benchmark \
XAI_DATA_DIR=/path/to/local-data/xai-ids \
XAI_WORK_DIR=/path/to/xai-ids/.local/runs/simargl2021-part2-holdout-run \
scripts/local.sh run python RoEduNet-SIMARGL2021/public_part2_holdout.py \
  --archive /data/simargl2021-v1/simargl2021-v1.zip \
  --audit /workspace/docs/results/simargl-public-archive.json \
  --cache /workspace/.local/runs/simargl2021-public-e1-cache \
  --out /work/results --seeds 42 43 44 45 46
```

This supplement scores Stage 1 only. It does not validate Stage 2, XAI
faithfulness, independent packet captures, live traffic, or SOC utility. Its
Normal/DoS support and date separation make it more informative than the
strict-forward SIMARGL test with only 39 novel Port Scanning vectors, but it
still cannot establish capture/session independence from the public CSV
metadata.
