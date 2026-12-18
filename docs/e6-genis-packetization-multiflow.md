# GeNIS packetization sensitivity across 20 flows

> **Superseded result:** The original packetizer counted Ethernet padding as TCP payload in some cases. Its 8/20 `+3 byte` feature claim and all scores/XAI derived from those variants are historical and invalid as current results. Use the [corrected report](e6-genis-packetization-corrected.md) and [corrected receipts](results/e6-genis-packetization-multiflow-corrected-20261218.json). The unchanged 15/100 decision flips are reproduced after the fix.

**Status: exploratory score-sensitivity analysis, outside E1 and E6 acceptance denominators.** This extends the one-flow [GeNIS SMB pilot](e6-genis-packetization-pilot.md) to a deterministic sample of real TCP flows from four GeNIS attack captures. The sample was selected without looking at model scores. The captures had already appeared in exploratory transfer work, so this is not a new holdout or confirmatory study.

## Sample and checks

Five flows were selected from each publisher detail label: `bruteforce-smb`, `bruteforce-ssh`, `bruteforce-ftp`, and `dos-slowloris`. The candidate pool is sorted by a SHA-256 key over detail label, directional five-tuple, and CICFlowMeter start time. Candidates must have positive TCP payload bytes, one publisher-window match, and at least two seconds from both attack-window boundaries. Selection does not use model scores or decisions.

Before scoring, CICFlowMeter 4.0 was run on isolated original PCAPs. All 20 original 15-feature vectors matched exactly, after float32 conversion, to one strict tuple/window-joined row in their full-capture CSV. FTP candidates were drawn from the first 20 hash-ordered candidates because not every candidate could be reconstructed as a unique full-feature row; the first five that passed the original-vector parity check were retained. Two FTP variant CSVs had two strict-window candidate rows, so the variant corresponding to the selected original was resolved by the closest original flow duration. This tie-break is recorded in the JSON receipt.

The packetizer split each nonempty TCP payload packet into two contiguous sequence ranges, inserted a 1 μs gap, preserved TCP payload bytes and recomputed checksums. Sequence-aware stream fingerprints matched in both directions for every pair. CICFlowMeter accepted all 20 original and 20 variant traces: 560 original packets and 851 packetized packets. All variant rows passed the publisher attack-window label join.

The derived CICFlowMeter feature vector did not stay byte-identical in every pair: **8/20** variants reported `Total Length of Bwd Packets` **+3 bytes** despite matching sequence-aware TCP payload fingerprints. This unresolved extractor behavior means the intervention is best read as packetization→extractor→model sensitivity, not a perfectly isolated model response to packet boundaries.

## Frozen-model paired results

The scorer used the five saved CICIDS Core Stage 1 models, their existing source-only transform, and frozen E1 thresholds. The source-model loader verified bundle and score-manifest receipts and replayed source metrics; no model, scale, or threshold was fitted on GeNIS. Each original flow vector also passed exact full-capture feature parity. The variant was scored only as a perturbation and was never used as an alert explanation example.

| Publisher detail label | Real flows | Paired model-seed comparisons | Decision changes | Original Attack decisions | Variant Attack decisions |
|---|---:|---:|---:|---:|---:|
| Brute Force SMB | 5 | 25 | **10** | 10 | 0 |
| Brute Force SSH | 5 | 25 | **5** | 0 | 5 |
| Brute Force FTP | 5 | 25 | 0 | 25 | 25 |
| DoS Slowloris | 5 | 25 | 0 | 25 | 25 |
| **Total** | **20** | **100** | **15** | **60** | **55** |

All ten SMB changes were seed 44/45 Attack→Normal, two seeds for each of five flows. All five SSH changes were seed 42 Normal→Attack, one seed per flow. No decision changed for the selected FTP or Slowloris flows. These are model outputs on a small sample, not ground-truth detection rates. The score delta median across 100 paired comparisons was **−0.000304**; the interquartile range was **−0.001798 to +0.001104**. The mean (**−0.010587**) is strongly affected by large FTP score changes and should not be read as a general directional effect.

## Interpretation and limits

This sample shows that packetization and its interaction with CICFlowMeter can alter frozen source-model decisions. The direction differed by capture: SMB decisions moved below threshold while SSH produced new threshold crossings. The eight three-byte feature changes, two duration-based variant disambiguations, different CICFlowMeter implementation from the CICIDS source data, and the use of previously examined captures limit causal interpretation.

This score sensitivity is not an XAI faithfulness or explanation-stability score, and it does not establish analyst utility. A separate paired TreeSHAP stability diagnostic now evaluates original and packetized feature vectors; see [the report and receipt](e6-genis-packetization-xai.md). Publisher-window membership is a candidate flow label, not independent adjudication of each event. The 20 flows cluster within only four captures and must not be treated as 20 independent capture replicates. A preregistered multi-capture protocol with independently verified flow labels, broader attack families, exact extractor behavior, and independent review is still needed to make an operational faithfulness claim.

An earlier follow-up computes TreeSHAP on the 20 original real capture flows and reports changed-feature/top-five overlap. A newer paired diagnostic also computes TreeSHAP on packetized variants to measure stability under this perturbation; it does not treat variants as operational alert examples. Both analyses remain exploratory and outside E6 acceptance denominators; see [the report and receipts](e6-genis-packetization-xai.md).

The aggregate-only result and code/input/model hashes are in [the JSON receipt](results/e6-genis-packetization-multiflow-20261217.json). The frozen, feature-value-free case selection is published as [the sample manifest](results/e6-genis-packetization-sample-20261217.json), SHA-256 `4bf9508c113f60c72e08dfbfd41faf32cc03e85e67521aa16313f44db60ab12b`. Raw/re-extracted per-flow feature CSVs and PCAPs remain under `.local/` and are not placed in the delivery archive.

## Reproduction

The raw GeNIS capture/ground-truth archive, CICFlowMeter 4.0 distribution, source model bundles, and source transform must already be present in the local paths recorded in the receipt. The packaged frozen manifest avoids repeating the reconstruction preflight; verify its SHA-256 above, then prepare its PCAP pairs:

```sh
PYTHONPATH=Framework:.local/tools/scapy-2.8.0 python scripts/prepare_e6_genis_packetization_sample.py \
  --sample-manifest docs/results/e6-genis-packetization-sample-20261217.json \
  --output-dir .local/runs/e6-genis-packetization-multiflow-20261217/final-packets \
  --segments-per-payload 2 --intersegment-microseconds 1 --time-tolerance-seconds 0.51
```

Run CICFlowMeter 4.0 on the `original/` and `variant/` directories into the matching output folders, then replay the frozen models:

```sh
PYTHONPATH=.:Framework:scripts python scripts/score_e6_genis_packetization_sample.py \
  --selection-manifest docs/results/e6-genis-packetization-sample-20261217.json \
  --packet-receipt .local/runs/e6-genis-packetization-multiflow-20261217/final-packets/packet-preparation.json \
  --original-cfm-dir .local/runs/e6-genis-packetization-multiflow-20261217/final-packets/cfm-original \
  --variant-cfm-dir .local/runs/e6-genis-packetization-multiflow-20261217/final-packets/cfm-variant \
  --full-cfm-dir .local/runs/genis-multicapture-20261217/cfm-output \
  --ground-truth .local/data/genis-preflight-20261217/info/0-info/genis-ground-truth.csv \
  --source-transform .local/runs/cic-seed42/cic-transform.json \
  --extractor-jar .local/runs/e6-packet-testbed-20261216/cfm/CICFlowMeter-4.0/lib/CICFlowMeter-4.0.jar \
  --native-library .local/runs/e6-packet-testbed-20261216/cfm/CICFlowMeter-4.0/lib/native/libjnetpcap.so \
  --output .local/runs/e6-genis-packetization-multiflow-20261217/score-receipt.json
```
