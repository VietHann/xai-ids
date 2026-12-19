# CTU-IDSEVAL-6 cross-dataset Stage 1 transfer diagnostic

**Run date:** 19 December 2026. **Status:** completed as a supplementary
cross-dataset, cross-extractor diagnostic; not part of the E1 denominator.
The primary sensor decision remains public SIMARGL2021 v1 `LABEL`; the
SIMARGL2022 `ALERT` results remain separate.

## Frozen procedure

The target was CTU-IDSEVAL-6 v1 (Zenodo record 21027042), all six published
captures. Before scoring, the team locked the protocol, then amended it twice
before any target score was computed: amendment 1 records that CICIDS source
extractor provenance is unbound, so this is cross-extractor; amendment 2
accounts for second-resolution target timestamps, label-consistent Zeek
segmentation, and distinct `Average Packet Size` / `Packet Length Mean`
semantics. The five saved CICIDS-2017 E1 Stage 1 LightGBM models (seeds 42–46),
their source-only transform, and their original validation thresholds were
used without refit or recalibration.

Target flows were extracted with hash-pinned CICFlowMeter 4.0 and joined to the
publisher Zeek labels using the bidirectional 5-tuple and a 1.001-second
interval tolerance. Consistent multi-row publisher matches map once; label
conflicts and all rows affected by a reused Zeek row are dropped. Publisher
`Background` is excluded from binary metrics. The hash-bound, score-blind join
preflight passed its feature checks and minimum overall class support before
the frozen models were scored. See the [locked protocol](ctu-idseval6-transfer-protocol.md),
[amendment 1](ctu-idseval6-transfer-protocol-amendment.md),
[amendment 2](ctu-idseval6-transfer-protocol-amendment-2.md),
[preflight receipt](results/ctu-idseval6-join-preflight-20261219.json), and
[aggregate score receipt](results/ctu-idseval6-stage1-transfer-20261219.json).

## Results

The join retained **15,238 of 182,931 CFM rows (8.33%)** across all labels;
the publisher Zeek files contain 286,702 parsed flows. The retained binary
population is 762 Normal and 12,264 Attack; another 2,212 Background rows were
excluded. Retention varied sharply: benign 1,925/3,369 (57.1%), malware-1
3,740/10,014 (37.3%), malware-2 9,482/169,454 (5.6%), and the three port-scan
captures 5/6, 2/3 and 84/85. The small port-scan denominators are descriptive
only.

Across the five frozen model seeds, the mean and sample SD were:

| Metric | Mean | SD across model seeds |
| --- | ---: | ---: |
| FPR | 0.63% | 0.06 pp |
| FNR | 85.27% | 7.83 pp |
| Recall | 14.73% | 7.83 pp |
| Precision | 98.79% | 2.23 pp |
| F1 | 0.250 | 0.131 |
| ROC-AUC | 0.871 | 0.035 |
| Average precision | 0.990 | 0.002 |

Seed-level FNR ranged from 81.29% to 99.26%. The aggregate ROC-AUC conceals
strong capture differences: malware-1 ROC-AUC was approximately **0.008**
(mean across seeds), while malware-2 was 0.734; every attack-only port-scan
capture lacks a within-capture ROC-AUC because no benign rows were retained.
Thus, the fixed E1 operating point missed most joined attacks, and pooled
ranking quality must not be read as robust cross-capture generalization.

## Limits and interpretation

This diagnostic uses only the small subset of CFM rows that could be
conservatively aligned to publisher Zeek labels. The publisher labels are not
independently adjudicated here; source CICIDS extractor provenance is
unavailable; join coverage is low and capture-dependent; two scan captures
have only a few joined rows; and the result is post-hoc supplementary evidence,
not a preregistered benchmark. The result does not establish XAI faithfulness,
SOC utility, operational alert quality, a production threshold, or an IDS SLA.
It does provide another negative operating-point signal that the source E1
threshold does not transfer reliably across capture and feature-extractor
conditions.
