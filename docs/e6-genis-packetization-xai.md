# TreeSHAP stability under GeNIS packetization perturbations

> **Superseded result:** The earlier packetizer counted Ethernet padding as TCP payload. The original-anchor feature-overlap total (100/100) and paired stability values below are historical. Use the [corrected report](e6-genis-packetization-corrected.md), [corrected anchor receipt](results/e6-genis-packetization-tree-shap-anchors-corrected-20261218.json), and [corrected paired receipt](results/e6-genis-packetization-paired-tree-shap-stability-corrected-20261218.json).

**Exploratory diagnostic; outside E1 and E6 acceptance denominators.** This report first records TreeSHAP values for 20 original GeNIS TCP flows, then reports paired TreeSHAP stability on each original and its packetized variant. Variants are perturbation cases only, never operational alert examples. Every original 15-feature vector matches its full-capture CICFlowMeter row exactly.

## TreeSHAP on original real anchors

TreeSHAP was computed for all five frozen CICIDS source models on all 20 real original anchors (100 model-anchor explanations). The frozen source model hashes, E1 receipt hashes, thresholds and best iterations match the existing packetization score receipt. The source-only transform was reused and not fit on GeNIS. Maximum absolute TreeSHAP additivity error against the LightGBM raw margin was **3.45×10⁻¹⁴**.

Among the 100 original anchor/seed pairs, **60 were classified Attack and 40 Normal** at the frozen E1 thresholds; the Normal decisions are missed attack candidates under the publisher-window labels. In the packetization score analysis, generated variants changed 15/100 threshold decisions. Changed packetization feature names overlapped the original anchor's top-five absolute TreeSHAP features in **100/100** anchor/seed pairs. Mean changed-feature overlap count in the original top five was 1.20 for SMB, 2.12 for SSH, 1.72 for FTP and 1.84 for Slowloris.

| Attack capture | Original anchors | Original model decisions Attack | Changed feature names present in original top five |
|---|---:|---:|---:|
| Brute Force SMB | 5 | 10/25 | 25/25 |
| Brute Force SSH | 5 | 0/25 | 25/25 |
| Brute Force FTP | 5 | 25/25 | 25/25 |
| DoS Slowloris | 5 | 25/25 | 25/25 |

The per-case and per-seed original-anchor contributions are in the [original TreeSHAP receipt](results/e6-genis-packetization-tree-shap-anchors-20261217.json).

## Paired explanation stability on packetized variants

Using the same 20 frozen cases and five source LightGBM models, I computed TreeSHAP on each original/packetized feature-vector pair (100 paired model-flow comparisons). The runner checked the packet, score, source-model, transform and feature-join receipts. Original vectors retain exact full-capture parity; original and variant vectors both map to the same publisher attack window. Probabilities replay the prior score receipt to absolute tolerance `1e-12`. Additivity is checked for both members of every pair.

Mean top-five Jaccard was **0.785** across pairs (median **0.667**), mean Spearman rank correlation on absolute attribution was **0.928**, signed contribution cosine similarity was **0.987**, and mean normalized L1 contribution change was **0.199**. Maximum absolute raw-margin additivity error was **3.84×10⁻¹⁴**. The 15/100 classifier decision flips are unchanged from the packetization sensitivity run. Results varied by capture:

| Attack capture | Flows | Paired explanations | Mean top-5 Jaccard | Decision flips |
|---|---:|---:|---:|---:|
| Brute Force SMB | 5 | 25 | 0.933 | 10 |
| Brute Force SSH | 5 | 25 | 0.543 | 5 |
| Brute Force FTP | 5 | 25 | 0.834 | 0 |
| DoS Slowloris | 5 | 25 | 0.830 | 0 |

All 20 extracted feature vectors changed under packetization (five to nine features per flow), so the sample has no unchanged-vector negative-control group. Eight of 20 also show the `Total Length of Bwd Packets` +3 byte extractor discrepancy noted in the packetization report. High average rank and cosine similarity coexist with lower top-five overlap for SSH and 15 threshold flips; these aggregates do not imply uniform stability. The full paired values, input hashes and source lineage are in the [paired stability receipt](results/e6-genis-packetization-paired-tree-shap-stability-20261218.json).

## Interpretation and limits

The overlap on original anchors shows that some fields changed by packetization's interaction with CICFlowMeter already ranked among influential fields on those flows. The paired analysis adds a direct explanation-stability measurement for this specific packetization transformation. Neither analysis establishes TreeSHAP faithfulness to packet semantics, a causal role for changed fields, or analyst utility.

The four captures had previously been examined for transfer; this is not a new holdout. Publisher-window membership is candidate flow-level truth, not independent adjudication. CICFlowMeter 4.0 differs from the CICIDS source extractor. Packetization changes five to nine extracted features per flow; 8/20 variants also change the backward-byte aggregate by three bytes despite matching TCP payload fingerprints. The result is exploratory and remains outside the formal E6 denominator.

## Reproduction

The original and variant CFM CSVs, packet receipt, score receipt, source bundles and transform must be present locally. To run the paired analysis:

```sh
XAI_IMAGE=xai-ids:benchmark XAI_THREADS=2 scripts/local.sh run python \
  scripts/explain_e6_genis_packetization_anchors.py \
  --packet-receipt .local/runs/e6-genis-packetization-multiflow-20261217/final-packets-v3/packet-preparation.json \
  --original-cfm-dir .local/runs/e6-genis-packetization-multiflow-20261217/final-packets/cfm-original \
  --output /work/e6-genis-packetization-multiflow-20261217/real-anchor-tree-shap-receipt.json

XAI_IMAGE=xai-ids:benchmark XAI_THREADS=2 scripts/local.sh run python \
  scripts/audit_e6_genis_packetization_explanation_stability.py \
  --packet-receipt .local/runs/e6-genis-packetization-multiflow-20261217/final-packets-v3/packet-preparation.json \
  --original-cfm-dir .local/runs/e6-genis-packetization-multiflow-20261217/final-packets/cfm-original \
  --variant-cfm-dir .local/runs/e6-genis-packetization-multiflow-20261217/final-packets/cfm-variant \
  --output /work/e6-genis-packetization-multiflow-20261217/paired-tree-shap-stability.json
```

The runner verifies exact frozen scores, labels, packet hashes and source model lineage for both members of every pair. Variant explanations measure perturbation stability; they are not reported as alert explanations. Raw PCAPs and row-level feature CSVs stay local and are not included in the research-results ZIP.
