# CTU-IDSEVAL-6 → CICIDS-2017 Stage 1 transfer protocol

**Status: locked before target archive download, extraction, flow-label inspection,
or model scoring.** This is a supplementary external-capture evaluation and
does not change the 105-run E1 denominator or the SIMARGL2021 `LABEL` primary
dataset decision.

## Source and target

- Source: the five saved CICIDS-2017 E1 LightGBM Stage 1 models for seeds
  42–46. Use their original fitted model, feature order, source-only MaxAbs
  scales, and E1 validation threshold without refit or recalibration.
- Target: [CTU-IDSEVAL-6, Zenodo record 21027042](https://zenodo.org/records/21027042), v1, CC BY 4.0. The record
  metadata declares these files and publisher MD5 values:
  - `pcap.zip`, 38,413,013 bytes, `bb4476af2b9d4b8ce875dda88a0cca7b`;
  - `labels.zip`, 17,486 bytes, `a017b6f47fe0603595cec7d643f7e4a2`;
  - `zeek.zip`, 7,291,205 bytes, `33b57c813053eed12ec3738b65f27ef0`;
  - `README.md`, 2,868 bytes, `3dad0e775de07f8854f7f5d01c795cfb`;
  - `CTU-IDSEVAL-6-summary.csv`, 519 bytes,
    `e408b8431e38428e8f9dfd0538986254`.
- The publisher describes six captures: one benign, two malware and three port
  scan captures. The exact archive members and their labels will be recorded
  from the hash-verified files before extraction. All six captures are in the
  predeclared scope; do not select captures after seeing model scores.

## Frozen feature and label policy

1. Extract bidirectional flow rows from the six target PCAPs with CICFlowMeter
   4.0, recording binary/version, command, source and output hashes, capture
   boundaries, row counts, and rejected-row reasons. Do not train on target
   rows or use target statistics to fit preprocessing.
2. Join extracted rows to the publisher's Zeek flow labels only when a unique
   bidirectional 5-tuple and time interval match is established. Preserve
   original orientation for the ordered CICIDS 15 features. Remove rows with
   ambiguous or reused matches, label conflicts, non-finite features, or
   unsupported feature semantics; report each exclusion count by capture.
3. Use the exact ordered 15 CICIDS E1 features and source CICIDS scaler. Keep
   publisher `Benign` rows as Normal and `Malicious` rows as Attack. Exclude
   publisher `Background` from the primary binary metrics because its meaning
   is not a verified benign/attack label; report its support and exclusion
   separately. Keep capture and detailed publisher label as metadata, never as
   model features.
4. Before scoring, verify that the target extractor uses the same CICFlowMeter
   version and feature definitions as the source rows and that the join has no
   label contradictions or row reuse. Require at least 20 joined Normal and
   20 joined Attack rows overall. If extraction provenance, feature meaning,
   join uniqueness, source model hashes, or class support fails, stop without
   loading the models and record the failure.
5. After the gate passes, score the complete eligible joined set once with all
   five frozen models and thresholds. Report per-seed and per-capture support,
   confusion counts, FPR, FNR, recall, precision, F1, ROC-AUC, average
   precision, coverage, and inference time. Aggregate metrics use the eligible
   joined rows; also report capture-level results so the large benign capture
   cannot hide attack-capture failures. Do not compute confidence intervals
   treating flows as independent captures.

## Interpretation boundary

This can provide an independent dataset/capture transfer diagnostic if the
publisher labels, matching, and feature bridge pass the gates above. It is not
a preregistered benchmark, a replacement for E1, proof of operational
faithfulness, an SOC utility study, or an IDS SLA. Report all capture and label
support, including failures and exclusions, and do not tune based on results.

## Record binding

The post-download inventory will bind Zenodo record metadata, archive SHA-256
and MD5, every archive member path/size/hash, extraction/runtime hashes, source
E1 receipt/model/scaler/threshold hashes, join receipt, runner hash, and
aggregate-only output hash. Raw PCAP, row-level extracted flow data, and
row-level scores remain outside Git and the handoff ZIP.
