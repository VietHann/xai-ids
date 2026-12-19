# MedBIoT Mirai lock capture transfer protocol

**Frozen before downloading either selected PCAP or accessing target model
scores.** This is a supplementary, post-hoc cross-dataset transfer diagnostic.
It does not change the primary E1 denominator (SIMARGL2021 public v1 `LABEL`)
or any E6 acceptance denominator.

## Source and fixed capture selection

Use the fine-grained raw PCAPs published on the Tallinn University of
Technology MedBIoT page:

- benign: `normal/mirai_leg_lock.pcap` (publisher inventory: 22,084,341 bytes)
- attack: `malware/mirai_mal_CC_lock.pcap` (publisher inventory: 41,959,188 bytes)

The two captures share the lock device type and Mirai scenario. No other
capture may replace either file if a gate fails. The files are source-level
benign/attack capture labels; this protocol does not claim independent
per-flow label adjudication. The publisher states that the fine-grained PCAPs
are separated by source and that each file is labeled benign or malicious.

## Frozen source model and feature contract

- Score all five CICIDS2017 Stage 1 LightGBM E1 seeds, 42–46, without refit.
- Reuse each seed's E1 validation-fitted threshold and the ordered 15-feature
  CICFlowMeter contract from the CICIDS Stage 1 bundle.
- Use the pinned CICFlowMeter 4.0 runtime already used by the project's PCAP
  extraction workflows. Do not fit preprocessing, tune thresholds, or inspect
  target scores before the score-blind extraction gate passes.
- Preserve the per-capture class assignment from the publisher source. Do not
  treat flow rows or model seeds as independent capture replicates.

## Score-blind extraction and go/no-go gate

1. Record exact source URLs, byte counts, SHA-256, extractor/runtime identity,
   and extraction logs for both PCAPs.
2. Run CICFlowMeter on each capture independently and retain its raw output
   outside Git. Do not combine rows across files before checking provenance.
3. Confirm both files produce at least 20 rows with all 15 required features
   present, finite, and convertible under the source model's existing input
   contract. Record total rows, excluded rows and reasons separately by file.
4. Check duplicate feature vectors and cross-capture feature overlap. Report
   these counts; do not remove rows based on model scores.
5. If either file fails a source/hash/schema/finite-feature/minimum-support
   gate, publish only the preflight failure and stop before loading target
   scores.

## Scoring and reporting

After the gate passes, score the full eligible rows for each file with each of
the five frozen bundles. Report raw per-file confusion counts, FPR/FNR/recall,
ROC-AUC where defined, and the five-seed mean and sample SD. Keep the benign
and attack files separate. Do not pool their rows into a single accuracy or
confidence interval, and do not interpret class-wise capture-level labels as
flow-by-flow ground truth. Include class support, exclusion counts, source
hashes, model/threshold hashes, runtime, and explicit label and extractor
limitations.

Even a passing result is a publisher-labeled capture-level diagnostic from a
dataset chosen after earlier transfer analyses. It is not an independently
adjudicated prospective holdout, not an E1/E6 run, and not proof of operational
faithfulness, SOC utility, or production performance. Do not use these target
captures for fitting, threshold selection, or explainer background data.
