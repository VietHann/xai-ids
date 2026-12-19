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

The five model-only scoring passes each took 0.048–0.099 seconds for 15,238
joined rows (approximately 131,642–271,026 rows/second, mean 211,847). Feature
scaling and join time are outside this timer, so this measures batch model
inference only; it is not end-to-end latency or a live IDS throughput claim.

The reproducible [report generator](../scripts/report_ctu_idseval6_transfer.py)
exports [per-seed metrics and confusion counts](results/ctu-idseval6-seed-metrics-20261219.csv),
[per-capture/per-seed metrics](results/ctu-idseval6-per-capture-seed-20261219.csv),
[join coverage and exclusions](results/ctu-idseval6-capture-coverage-20261219.csv),
and this [FNR-by-capture figure](results/ctu-idseval6-per-capture-fnr-20261219.png).
The error bars are SD across five model seeds on the same capture rows, not
independent capture-level uncertainty.

Rebuild the aggregate artifacts from the included receipts with:

```sh
XAI_IMAGE=xai-ids:packet scripts/local.sh run python scripts/report_ctu_idseval6_transfer.py \
  --score /workspace/docs/results/ctu-idseval6-stage1-transfer-20261219.json \
  --preflight /workspace/docs/results/ctu-idseval6-join-preflight-20261219.json \
  --out-dir /work/ctu-idseval6-report
```

The report runner verifies the exact preflight bytes against the score receipt,
as well as the protocol/amendment/runner hashes and target support, before it
writes these tables and the figure.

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

## Post-hoc TreeSHAP follow-up

After the transfer score had been produced, a separate protocol was locked for
descriptive post-hoc explanations. The runner verified the score receipt,
score-blind preflight, mapped CSV, source transform and five source model
identities, then explained all **13,026 binary-scored rows** (762 Normal,
12,264 Attack) for each seed. The 2,212 publisher `Background` rows were
excluded consistently with the original scoring policy. This produced 65,130
row-seed explanations over all six captures. Maximum raw-margin additivity
error was **5.33e-14**, below the `1e-8` tolerance.

Across attack false-negative row-seed pairs, the five most frequent features
in the local top five were Destination Port, Packet Length Mean,
Init_Win_bytes_backward, Bwd Packet Length Mean, and Total Length of Bwd
Packets. Weighted mean absolute SHAP magnitude ranked
Init_Win_bytes_forward highest, followed by Destination Port and
Init_Win_bytes_backward. These describe which input dimensions the frozen
models used on this joined sample; they do not explain why the underlying
traffic was malicious, establish causal effects, or validate explanation
faithfulness. The transfer diagnostic's join and label limitations continue to
apply, and this follow-up is outside the E1/E6 acceptance denominators.

See the [post-hoc TreeSHAP report](results/ctu-idseval6-posthoc-xai-20261220.md),
[aggregate receipt](results/ctu-idseval6-posthoc-xai-20261220.json), and
[locked explanation protocol](ctu-idseval6-posthoc-xai-protocol.md). Reproduce
the summaries with:

```sh
XAI_IMAGE=xai-ids:packet scripts/local.sh run python scripts/explain_ctu_idseval6_posthoc.py \
  --score /workspace/docs/results/ctu-idseval6-stage1-transfer-20261219.json \
  --preflight /workspace/docs/results/ctu-idseval6-join-preflight-20261219.json \
  --mapped-csv /work/ctu-idseval6-stage1-transfer/mapped-joined-amendment2.csv \
  --source-transform /workspace/.local/runs/cic-seed42/cic-transform.json \
  --protocol /workspace/docs/ctu-idseval6-posthoc-xai-protocol.md \
  --out-dir /work/ctu-idseval6-posthoc-xai
```
