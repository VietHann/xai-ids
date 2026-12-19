# CyberFlowIoT-GICAP third-session transfer protocol

**Status:** locked before fetching target flow rows or reading target model
scores. This is a supplementary, exploratory Stage 1 transfer, outside the
three-dataset E1 denominator and E6 faithfulness denominator.

## Fixed target sessions

Use the next eligible pair identified by the audited publisher capture map,
after the two CyberFlowIoT session pairs already explored in this project:

- benign PCAP: `02_Pcap/01_BenignTraffic/Benign_IoT_Traffic_00003_20251203170328.pcap`
- attack PCAP: `02_Pcap/02_AttackTraffic/Nmap_Recon/30.NMAP_RECATK__00001_20251217232547.pcap`
- corresponding labeled-flow CSVs: the same stems below
  `05_Labeled_Flows/01_BenignTraffic/` and
  `05_Labeled_Flows/02_AttackTraffic/Nmap_Recon/`.

Use the publisher's versioned CyberFlowIoT-GICAP v1 2026 archive and record
the exact member names, byte counts, CRCs and SHA-256 hashes. Keep the PCAPs
and raw flows in ignored `.local/data/`; publish aggregate receipts only.

## Locked processing and scoring

1. Extract both full PCAPs with the same CICFlowMeter 4.0 JAR, native library,
   settings and container image used in the earlier CyberFlowIoT transfers.
2. Join CICFlowMeter rows to publisher-labeled flow rows using the existing
   canonical bidirectional endpoint tuple and protocol, inclusive time
   overlap, and 0.51-second tolerance for second-resolution CICFlowMeter
   timestamps. Exclude invalid features, conflicting labels, and every
   CICFlowMeter row that reuses a publisher source row. Do not replace a
   failed capture with another session.
3. Before loading any model or inspecting any score, require at least 20
   uniquely joined BENIGN rows from the benign session and 20 uniquely joined
   malicious rows from the Nmap session, with the exact frozen 15-feature
   schema and finite numeric values. Record input, unmatched, reuse and
   exclusion counts. If either class fails, stop without scoring.
4. If the gate passes, score every eligible row with the five saved CICIDS E1
   LightGBM models, source-fitted MaxAbs transform, source validation
   threshold and alert direction for seeds 42–46. Verify model, transform and
   threshold hashes against E1 receipts before loading them. Use target labels
   only for post-score metrics. Do not fit, tune, select or calibrate anything
   on target data.
5. Report each capture and seed separately: support, TP/FP/TN/FN,
   FPR/FNR/recall/precision, ROC-AUC and average precision. Do not pool flow
   rows into a claim about independent capture replication.

## Provenance and limits

Publisher flow labels and attack-window metadata are traceable but are not
independently adjudicated by this project. CICFlowMeter-to-NFStream feature
and extractor shift is part of the transfer. This is a third session pair in
a dataset already explored, selected from its audited capture catalog; it is
exploratory post-hoc evidence, not a new-dataset holdout or preregistered
confirmatory evaluation. It cannot replace SIMARGL2021 public v1 `LABEL`,
change an E1–E6 denominator, establish explanation faithfulness, or support a
production claim. If the score-blind support gate fails, report the failure
and do not substitute another capture.

**Execution outcome (20/12/2026):** the join gate passed with 4,835 Benign and
3,002 Nmap Recon rows. The five frozen source models were then scored. See the
[per-capture report](e6-cyberflow-third-session-followup.md),
[join/extraction receipt](results/e6-cyberflow-third-session-join-20261220.json)
and [per-seed score receipt](results/e6-cyberflow-third-session-transfer-20261220.json).
