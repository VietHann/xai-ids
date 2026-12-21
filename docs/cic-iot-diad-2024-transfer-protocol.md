# CIC IoT-DIAD 2024 frozen Stage 1 transfer protocol

**Status: candidate protocol; not run.** This is a new-dataset transfer study
outside the primary E1 denominator. No target scores or labels have been read
by the project. Do not describe this as an independent confirmatory holdout or
as independently adjudicated ground truth.

## Why this is the next candidate

The CIC/UNB dataset page describes a physical IoT testbed with 105 devices and
33 attacks, and publishes an anomaly-detection flow directory extracted with
CICFlowMeter. The target feature family therefore appears compatible with the
frozen CICIDS Stage 1 model, subject to exact schema/version/units checks.
The current source model is trained on CICIDS-2017 and the target is a
different, later IoT corpus; no target data may be used to refit, select
features, choose the threshold, or choose among seeds.

The dataset must be audited before scoring. Independent reports describe the
flow release as 129 CSV files with roughly 19.5 million records; one maps them
to 16 capture/sub-attack groups, while another evaluates capture-aware
partitioning over the source filenames. These counts are not interchangeable:
preserve every original relative filename and record a source-backed map to
any higher-level capture group before computing group summaries. The
independent protocol audit also reports that the shipped `Label` field is the
placeholder `NeedManualLabel`; labels are derived from class folders, so
background traffic in an attack capture inherits the attack label. This makes
the release unsuitable as independently adjudicated ground truth. Keep any
result exploratory and disclose the label limitation. See the [official
dataset description](https://www.unb.ca/cic/datasets/iot-diad-2024.html),
[protocol audit](https://www.iieta.org/journals/ijsse/paper/10.18280/ijsse.161002)
and [capture/label audit](https://doi.org/10.22266/ijies2027.0131.21).

## Data acquisition gate

Use the original CIC/UNB `AD_Flow-based-features` files and their included
README/source metadata. Record the archive URL, bytes, SHA-256, archive member
inventory, README, acquisition date, and any license/citation text. Keep raw
files under `.local/data/cic-iot-diad-2024/`; do not commit them or derived
row-level outputs.

The official page routes dataset download through a request form. A third-party
GitHub/Drive Parquet mirror was found, but it merges the source CSVs and does
not provide authoritative per-file provenance in the repository README. Do
not use that mirror for the transfer result. The official download form also
requests personal/organizational information, so it must not be submitted
without the account holder supplying or explicitly authorizing those values.

## Score-blind preflight

Use the entire official flow-based release: every source CSV and every source
class/capture folder, with no file or attack-family substitution. Run preflight
without loading a model, threshold, target score, or target metric.

1. Verify archive/member integrity and enumerate all files, rows, byte sizes,
   and hashes. Retain source relative paths as capture/file IDs.
2. Read only headers, schema, and label values needed for inventory. Verify
   benign and attack support per source file/group, missing/non-finite values,
   duplicate records, duplicate feature vectors across files, and suspicious
   identifier/time columns. Do not choose or drop groups based on model output.
3. Match the registered CICIDS E1 features in the exact order below. The
   aliases are the documented CICFlowMeter names used by the repository's
   other frozen-transfer protocols; do not infer a match from column position.

   | E1 model feature | CICFlowMeter field |
   |---|---|
   | `Packet Length Std` | `Packet Length Std` |
   | `Total Length of Bwd Packets` | `Total Length of Bwd Packet` |
   | `Subflow Bwd Bytes` | `Subflow Bwd Bytes` |
   | `Destination Port` | `Dst Port` |
   | `Packet Length Variance` | `Packet Length Variance` |
   | `Bwd Packet Length Mean` | `Bwd Packet Length Mean` |
   | `Avg Bwd Segment Size` | `Bwd Segment Size Avg` |
   | `Bwd Packet Length Max` | `Bwd Packet Length Max` |
   | `Init_Win_bytes_backward` | `Bwd Init Win Bytes` |
   | `Total Length of Fwd Packets` | `Total Length of Fwd Packet` |
   | `Subflow Fwd Bytes` | `Subflow Fwd Bytes` |
   | `Init_Win_bytes_forward` | `FWD Init Win Bytes` |
   | `Average Packet Size` | `Average Packet Size` |
   | `Packet Length Mean` | `Packet Length Mean` |
   | `Max Packet Length` | `Packet Length Max` |

   Verify units, directionality, finite values, and formulas against the
   target README and extraction metadata. Reject missing, duplicate, or
   semantically approximate fields. If the exact source extractor version is
   undocumented, retain the version-shift limitation and restrict any result
   to exploratory transfer; do not imply exact extractor parity.
4. Preserve raw publisher labels. Report folder/capture-level label provenance
   and any label-noise warnings. No row relabeling or background removal may be
   selected after seeing frozen-model scores.
5. Require at least 20 finite, eligible rows in each binary class across the
   complete release before scoring. Retain every file and capture group. Groups
   below 20 rows stay in the data inventory and aggregate scoring, but their
   per-group rates are marked insufficient-support. This gate is a minimum for
   describing the transfer; it does not validate folder-derived labels. If the
   complete release fails either binary support gate or the exact feature
   contract, stop before any model is loaded.
6. Hash and freeze the completed preflight receipt. Only after it passes may
   a separate score command load the five existing CICIDS seed 42–46 bundles.

## Frozen scoring and reporting

Use each existing seed's fitted preprocessing, LightGBM binary model, score
direction, and E1 source-validation threshold without modification. Do not fit
on target data and do not use target labels to make any choice.

Report target FPR/FNR, recall, F1, ROC-AUC and average precision with raw
confusion counts/support per source file and the predeclared capture group.
Report both row-weighted aggregate metrics and equally weighted capture-group
summaries so dominant DoS files cannot hide small families. Keep every class
and group in the report, including failures and insufficient-support cases.
Add no per-flow predictions, model artifacts, or raw traffic to Git.
The expected release has four Benign CSV files and only a small number of
independent benign capture groups; do not use a seed SD or row bootstrap as a
replacement for capture-level uncertainty. If the authoritative archive has a
different inventory, document it before target scoring and do not adapt the
plan after looking at scores.

Any passing score is an exploratory cross-dataset transfer diagnostic only:
the published labels are not independently adjudicated by this project, and
same-capture benign contamination or flow duplication may remain. It cannot
replace the SIMARGL2021 `LABEL` E1 denominator, prove capture-independent
generalization, validate XAI faithfulness, or establish production readiness.

## Current blocker

No official CIC IoT-DIAD 2024 archive or source-file inventory is present in
the workspace. The official request form needs user-provided requester
details. Until the original archive is available with its metadata, this
protocol must remain unexecuted and no score should be produced.

A separate, newly indexed derivative release, IoT-PRISM v1.3, was checked on
2026-12-21. Its public schema and README were available from the Zenodo record,
but its one-second slice features do not satisfy the frozen CICIDS E1 15-column
feature contract (destination port is an evaluation key, not a model input).
Its rule-derived labels are not adjudicated record by record. The source was
rejected before data download or scoring; see the [feature-compatibility
preflight and receipt](results/iot-prism-v13-preflight-20261221.md).
