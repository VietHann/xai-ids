# IoT-23 Capture 3 packetization sensitivity

**Status: completed supplemental, exploratory analysis. It does not change the primary E1 or E6 denominator.** The 40 original flows were selected from publisher-labeled Zeek rows and checked against CICFlowMeter 4.0 before any CICIDS target-model score was read. The selected sample and packetization recipe were frozen before scoring.

## Provenance and protocol

The source is the publisher's IoT-23 v1 `CTU-IoT-Malware-Capture-3-1`: the original PCAP and `bro/conn.log.labeled` were downloaded directly from the [Stratosphere IoT-23 dataset page](https://www.stratosphereips.org/datasets-iot23) and its individual capture directory. The publisher describes analyst-assigned flow labels; the dataset citation and license are recorded through its [Zenodo record](https://zenodo.org/records/4743746). Raw files and candidate rows remain under ignored `.local/` and are not in the handoff ZIP.

A score-blind SHA-256 order chose 100 candidate rows per class after filtering to TCP, positive Zeek byte totals, and duration `(0,120]` seconds. Of these, 178 Normal and 5,912 Attack flows met the base criteria; 100 per class entered the candidate pool. After one-pass tuple/time packet extraction and CICFlowMeter validation, 42 Normal and 88 Attack candidates had one valid original flow row. The first 20 per class were frozen as the sample before scoring. One Normal and one Attack packetization later failed the fixed 1-microsecond ordering guard; no replacements were selected. The scored paired support is therefore 19 Normal and 19 Attack flows.

Each selected application payload was split into two contiguous TCP segments with a 1-microsecond gap. The packetizer checks directional application-byte-stream hashes, five-tuple, and packet order, and recomputes checksums; variants were re-extracted with the same CICFlowMeter 4.0 JAR/native build. Both original and variant CFM rows had to resolve to exactly one row within the selected publisher Zeek flow window. The CFM `Label` field was ignored. Publisher labels are carried through that interval rule; no new analyst adjudication was performed.

Five saved CICIDS Stage 1 LightGBM models (seeds 42–46), their E1 thresholds, and the CICIDS-only transform were hash-verified and frozen. No target threshold, model, or transform was fitted or tuned. Post-score paired raw-margin TreeSHAP was also computed on all 38 original/variant feature pairs for each frozen model seed. This follow-up was not used to select the sample or packetization recipe.

## Results

All 38 retained variants changed at least five of the 15 CICFlowMeter features (mean 8; range 5–10). Packet-size means, maxima, standard deviations, variances, and average packet size changed in every retained flow. Some feature totals also changed because segmenting a payload adds packet headers; the payload byte streams themselves passed the packetizer's hash equality check.

Across 38 paired flows and five frozen model seeds, **24 of 190** flow/seed decisions changed (12.63% mean per-seed rate; SD 9.00 percentage points). Per-seed changes were 3/38, 10/38, 1/38, 6/38, and 4/38. Mean probability delta (variant minus original) was −0.0309 ± 0.0207 across seeds; the median per-seed delta was −0.00105 ± 0.00070.

Across the five model seeds, per-seed mean TreeSHAP Top-5 Jaccard was **0.797 ± 0.027 SD**, mean absolute-rank Spearman **0.939 ± 0.010**, signed-contribution cosine **0.990 ± 0.004**, and normalized L1 attribution change **0.170 ± 0.015**; maximum raw-margin additivity error was 4.47×10⁻¹⁴. These summaries average 38 paired flows within each seed before reporting mean ± SD across seeds. Attribution ranking/direction stayed relatively stable in this sample even though 24/190 flow/seed decisions changed; attribution magnitudes still shifted. This is a post-score sensitivity diagnostic on the same selected sample, not an independent 190-flow experiment or proof of operational faithfulness. Among the 24 decision changes, the nearest original/variant probability to the locked threshold had median distance **0.000222** and maximum **0.000629**. The transitions were 9 Attack alert→Normal and 2 Attack Normal→alert; for publisher-labeled Normal flows, 8 alert→Normal and 5 Normal→alert. Pooled TreeSHAP Top-5 Jaccard was 0.778 on the 24 changed pairs versus 0.800 on the 166 unchanged pairs; normalized L1 attribution change was 0.209 versus 0.165. These pooled pairs reuse the same 38 flows and five models, so they are descriptive and correlated, not independent samples. See the [aggregate TreeSHAP receipt](results/e6-iot23-capture3-tree-shap-stability-20261219.json).

| Metric on the hash-selected balanced sample | Original packetization | Two-segment variant |
|---|---:|---:|
| FPR, mean ± SD across seeds | 66.3% ± 14.2 pp | 63.2% ± 9.8 pp |
| FNR, mean ± SD across seeds | 28.4% ± 15.6 pp | 35.8% ± 14.6 pp |
| ROC-AUC, mean ± SD across seeds | 0.596 ± 0.054 | 0.580 ± 0.022 |

These FPR/FNR values describe only the deliberately balanced 19+19 flow sample. They are not capture-wide performance estimates. The high false-positive rate and modest AUC also show the frozen CICIDS model is poorly transferred to this IoT-23 sample. The packetization comparison indicates sensitivity in the extractor→model pipeline; it does not establish causality, production validity, or analyst usefulness.

## Reproduction artifacts and limits

- [Aggregate model sensitivity metrics and hashes](results/e6-iot23-capture3-packetization-20261219.json)
- [Aggregate paired TreeSHAP sensitivity](results/e6-iot23-capture3-tree-shap-stability-20261219.json)
- [Score-blind source and sample preflight](results/e6-iot23-capture3-packetization-preflight-20261219.json)
- Full per-flow receipts, candidate manifests, PCAPs, and CFM CSVs remain local under `.local/runs/e6-iot23-capture3-preflight-20261219/` and `.local/data/iot23-ctu3-20261219/`.
- The operation was selected after earlier IoT-23 exploration and this capture is not a preregistered confirmatory holdout. Publisher Zeek labels are interval-aligned, not independently adjudicated.
- This supplement stays outside E1/E6 acceptance denominators. It does not replace the existing E6 faithfulness, agreement, stability, or runtime measurements.
