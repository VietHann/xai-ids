# Stage 1 external transfer: CICIDS2017 improved → TRUST Lab

**Pre-score protocol, 16/12/2026.** This supplementary test uses a separate,
session-labeled flow collection. It does not alter the 105-run E1 denominator,
the SIMARGL2021 `LABEL` decision, or any previously reported score.

## Reproduce

Use the existing core Docker image and keep downloaded/model files under
`.local/` (ignored by Git). Check out the source repository at the pinned
commit and obtain the CICIDS2017 improved archive; the audit and calibration
commands verify the expected identities before scoring:

```bash
RUN=.local/runs/trustlab-transfer-20261216
mkdir -p "$RUN"
scripts/local.sh run python scripts/audit_trustlab_dataset.py \
  --repo /data/trustlab-2026/repo \
  --out /work/trustlab-transfer-20261216/preflight.json
scripts/local.sh run python Framework/cic_improved_transfer.py calibrate \
  --archive /data/CICIDS2017_improved.zip \
  --bundle /work/trustlab-transfer-20261216/frozen
# Save the printed freeze SHA-256 before starting the score command.
scripts/local.sh run python Framework/trustlab_transfer.py score \
  --bundle /work/trustlab-transfer-20261216/frozen \
  --freeze-sha256 <printed-freeze-sha256> \
  --preflight /workspace/docs/results/trustlab-dataset-preflight-20261216.json \
  --data-root /data/trustlab-2026/repo \
  --out /work/trustlab-transfer-20261216/score.json
```

The paths under `/data` and `/work` refer to the default local launcher mounts;
if overriding `XAI_DATA_DIR` or `XAI_WORK_DIR`, adjust them consistently.
The preflight manifest shipped in the report package lists each input hash.

## Frozen source model

- Source: the authors' `CICIDS2017_improved.zip`, SHA-256 pinned in
  `Framework/cic_improved_manifest.json`.
- Train Monday–Thursday and select early stopping/cutoff on Friday, as defined
  in [the existing improved-transfer protocol](cicids-improved-transfer-run.md).
- LightGBM binary Stage 1, seed 42, balanced class weights, at most 1,000
  trees, two CPU threads. No resampling or feature scaling.
- Use the already registered seven-feature order and threshold rule. Select
  the lowest observed validation score satisfying empirical FPR ≤1%; classify
  Attack when `p >= threshold`. Do not use TRUST Lab labels, rows or scores to
  train, tune, select a threshold, or change the feature list.
- Persist the source model as a new immutable bundle and record its lock hash
  before loading any TRUST Lab target rows into the scorer.

## Target and label policy

- Pin `trustlabupct/trustlab_dataset` at commit
  `c207488ba85804d74ff82413122e9762b7a4c529`. The author article describes 16
  single-class session files, CICFlowMeter 4.0, 120-second flow timeout and
  5-second activity timeout ([method](https://www.frontiersin.org/journals/computer-science/articles/10.3389/fcomp.2026.1803271/full)).
- Use the complete 16-category release: 4,501,678 rows in the audited source.
  Treat the `Benign` file as Normal and the other 15 single-class files as
  Attack. The CSV label strings vary in case and two categories use Spanish
  internal spellings; the pinned file category is the target truth source and
  the in-file label is checked against that category before scoring.
- Use the author's `PortScan_recovered.csv.zip` member. The canonical
  `PortScan.csv.gz` at the same pinned commit is truncated; the recovered ZIP
  passes CRC and contains 107,566 complete PortScan rows. No row from the
  truncated artifact is used.
- Map the seven source measurements to target headers as recorded in the
  input audit. All seven are present and finite in every target file. Other
  columns differ in spelling/count and are excluded. This is a seven-feature
  transfer, not proof that the full schemas or extractor versions are
  equivalent. The target article reports CICFlowMeter v4.0; source features
  come from the authors' CICIDS2017 improved release.
- Do not remove duplicate rows, minority classes, or hard cases from the
  primary score. Report all-row micro metrics and per-category support/FNR.
  Rows within a captured session are correlated; row-level rates are not
  confidence intervals over independent sessions.

## Metrics, sensitivity and stop rules

- Primary: integer TN/FP/FN/TP, FPR, FNR, precision, recall, F1, ROC-AUC,
  average precision and support on the full target population. Report per
  category counts and attack FNR; a single-class category has undefined
  binary AUC/FPR as appropriate.
- Report scorer wall time, rows/second, and model-only inference time
  separately. These are offline CPU measurements, not an IDS or SOC SLA.
- Sensitivity: score target rows whose exact seven-dimensional float64 vector
  is absent from source train and validation. Also report exact feature-vector
  collisions with an opposite source label. This slice is descriptive and
  never replaces the all-row primary result.
- Verify input blob hashes, decompression/ZIP CRC, row widths, labels, finite
  feature values and exact manifest counts before inference. Abort on any
  mismatch; do not silently skip or impute rows.
- The result is one frozen source model evaluated once on an external
  session-labeled collection. Do not retune from its metrics. It is
  supplementary Stage 1 evidence, not a new E1 seed/model cell, multiclass
  evaluation, packet-level faithfulness result, or production validation.
