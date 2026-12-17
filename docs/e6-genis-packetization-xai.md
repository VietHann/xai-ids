# TreeSHAP on real GeNIS packetization anchors

**Exploratory diagnostic; outside E1 and E6 acceptance denominators.** This
follow-up explains only the 20 original, real GeNIS TCP flows selected in the
packetization sensitivity analysis. Every original 15-feature vector is
strictly joined to the publisher-window label and matches its full-capture
CICFlowMeter row exactly. The packetized variants are never passed to an XAI
method; their prior score receipt is used only to identify which derived
feature names changed.

## Result

TreeSHAP was computed for all five frozen CICIDS source models on all 20 real
original anchors (100 model-anchor explanations). The frozen source model
hashes, E1 receipt hashes, thresholds and best iterations match the existing
packetization score receipt. The source-only transform was reused and not fit
on GeNIS. Maximum absolute TreeSHAP additivity error against the LightGBM raw
margin was **3.45×10⁻¹⁴**. The method therefore reproduces each model margin for
these anchors within floating-point tolerance.

Among the 100 original anchor/seed pairs, **60 were classified Attack and 40
Normal** at the frozen E1 thresholds; the Normal decisions are missed attack
candidates under the publisher-window labels. They remain real original
capture flows, so their TreeSHAP values describe the model's Normal score,
not an alert rationale. In the prior packetization score analysis, the
generated variants changed 15/100 threshold decisions. Changed packetization
feature names overlapped the original anchor's top-five absolute TreeSHAP
features in **100/100** anchor/seed pairs. The mean number of changed feature
names within the original top five was 1.20 for SMB, 2.12 for SSH, 1.72 for
FTP and 1.84 for Slowloris.

| Attack capture | Original anchors | Original model decisions Attack | Changed feature names present in original top five |
|---|---:|---:|---:|
| Brute Force SMB | 5 | 10/25 | 25/25 |
| Brute Force SSH | 5 | 0/25 | 25/25 |
| Brute Force FTP | 5 | 25/25 | 25/25 |
| DoS Slowloris | 5 | 25/25 | 25/25 |

Frequent top-five original-anchor features differed by capture. Destination
port and packet-length or initial-window fields often ranked highly. The full
per-case and per-seed contributions are in the aggregate-only [JSON receipt](results/e6-genis-packetization-tree-shap-anchors-20261217.json).

## Interpretation and limits

The overlap shows that some fields changed by packetization's interaction with
CICFlowMeter already ranked among the model's influential fields on the
corresponding real original flows. It does **not** show that TreeSHAP is
faithful to the packet-level behavior, that the changed feature caused the
decision flip, or that an analyst would find the explanation useful. No
attribution was computed for generated variants, in keeping with the study
rule not to use synthetic traffic as an alert explanation example. This
therefore does not estimate paired explanation stability.

The four captures had previously been examined for transfer; there is no new
holdout. Publisher-window membership is still candidate flow-level truth, not
independent adjudication. CICFlowMeter 4.0 differs from the CICIDS source
extractor, and 8/20 packetized variants changed the backward-byte aggregate by
three bytes despite matching TCP payload fingerprints. The result is a
descriptive explanation audit on real anchors and remains separate from the
formal E6 metrics.

## Reproduction

The original CFM CSVs, matching packet receipt, score receipt and source
bundles must be present locally. From the repository root:

```sh
XAI_IMAGE=xai-ids:benchmark XAI_THREADS=2 scripts/local.sh run python \
  scripts/explain_e6_genis_packetization_anchors.py \
  --packet-receipt .local/runs/e6-genis-packetization-multiflow-20261217/final-packets-v3/packet-preparation.json \
  --original-cfm-dir .local/runs/e6-genis-packetization-multiflow-20261217/final-packets/cfm-original \
  --output /work/e6-genis-packetization-multiflow-20261217/real-anchor-tree-shap-receipt.json
```

The runner verifies selection, packet and score receipt lineage, the five
source-model identities, strict original/full-capture feature parity, frozen
scores and TreeSHAP additivity. Python, SHAP and LightGBM versions plus runner,
join and input hashes are recorded in the receipt. Raw PCAPs and per-flow
feature CSVs stay local and are not included in the research-results ZIP.
