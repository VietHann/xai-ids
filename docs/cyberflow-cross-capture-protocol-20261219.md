# CyberFlowIoT-GICAP second-session transfer protocol

**Status:** protocol locked before reading target flow rows or target model scores.
This is a supplementary external Stage 1 transfer study. It does not add to the
three-dataset E1 denominator or the E6 faithfulness denominator.

## Fixed target sessions

Use the next session IDs after the previously explored pair, selected by file
order from the already audited publisher archive catalog:

- benign: `Benign_IoT_Traffic_00002_20251203163615`
- attack: `29.NMAP_RECATK__00001_20251217232337`

The prior CyberFlowIoT run used benign session `00001` and Nmap session `28`;
neither target session above has been scored in this project. The new run is
prospective with respect to these two sessions but remains a follow-up within a
dataset already explored, not a preregistered study of a previously unknown
dataset.

Use only the corresponding publisher PCAPs, labeled flow CSVs and attack
metadata from the versioned CyberFlowIoT-GICAP v1 2026 archive. Keep the full
capture files under ignored `.local/data/`; publish archive member names, byte
counts, CRCs and SHA-256 hashes, not raw rows or endpoints.

## Locked processing and scoring

1. Extract both full PCAPs with the same CICFlowMeter 4.0 JAR, native library,
   settings and container image used in the prior CyberFlowIoT transfer.
2. Join each CICFlowMeter row to publisher labeled-flow rows with the existing
   canonical bidirectional IP/port tuple and protocol, inclusive time overlap,
   and 0.51-second timestamp tolerance. Exclude invalid features, conflicting
   labels, and every CICFlowMeter row that reuses a publisher source row.
   Do not backfill a failed capture from another session.
3. The score-blind go/no-go gate is at least 20 uniquely joined BENIGN rows
   from the benign session and 20 uniquely joined malicious rows from the Nmap
   session, all with the exact frozen 15-feature schema and finite numeric
   values. Record all input, unmatched and exclusion counts. If either class
   fails, stop without loading a model or reading scores.
4. If the gate passes, score every eligible uniquely joined row using the five
   saved CICIDS E1 LightGBM models, source-fitted MaxAbs transform, source
   validation threshold and alert direction for seeds 42–46. Verify model,
   transform and threshold hashes against E1 receipts before loading them.
   Target labels are used only for post-score metrics. No target fitting,
   threshold adjustment, feature selection, model selection or calibration.
5. Report each capture separately and each seed separately: support, TP/FP/TN/FN,
   FPR/FNR/recall/precision, ROC-AUC and average precision. Do not pool flow
   rows into a claim about independent capture replication; this is one benign
   and one Nmap session. Do not add explanations for synthetic examples or
   interpret transfer metrics as E6 faithfulness.

## Provenance and limits

The publisher describes raw packet captures, session-specific labeled flow
files, and attack-window metadata; the attack labels are assigned using
documented execution windows and, for non-MITM campaigns, the fixed attacker
IP. This improves traceability over a flow-only transfer, but it is publisher
ground truth, not independent project adjudication. CICFlowMeter-to-NFStream
feature and extractor shift remains part of the transfer being measured.
Report the strict join coverage and do not represent unmatched rows as scored.

The frozen target sessions, selection rule, thresholds, schemas and stop gate
are recorded here before target rows or scores are inspected. If the preflight
passes, the supplementary output will be labeled post-hoc cross-capture
evidence within an already explored external dataset; it will not replace
SIMARGL2021 public v1 `LABEL` in the primary denominator or change any E1–E6
claim.
