# Corrected GeNIS packetization analysis

**Current result; supersedes the earlier 20-flow packetization and paired-XAI values cited in the historical reports. Exploratory only, outside E1 and E6 acceptance denominators.** The previous packetizer treated Ethernet padding as TCP application payload for some packets. Reprocessing the frozen 20-flow sample after fixing that bug changes the extracted feature deltas and explanation-stability aggregates. Do not use the superseded `+3 byte` claim or the old paired TreeSHAP aggregate as current results.

## Bug and correction

For IPv4/TCP packets whose IPv4 total length ended at the TCP header, Scapy could expose six Ethernet-padding bytes through `TCP.payload`. The earlier packetizer split those bytes into two three-byte TCP payload segments. The affected sample was eight flows (five SMB, two FTP, one Slowloris), matching the apparent `Total Length of Bwd Packets +3` discrepancy in the old report.

`Framework/e6_packetization.py` now derives TCP payload length from the IPv4 total length minus the IPv4 and TCP header lengths, excluding bytes outside the IPv4 datagram. If Scapy identifies Ethernet padding but the IPv4 length is unavailable, packetization fails closed. The frozen sample manifest, model bundles, source-only transform, thresholds, labels, and selection were not changed. The corrected run used the same isolated original traces and CICFlowMeter 4.0 build.

The no-op Scapy roundtrip remains a valid serialization control: 560/560 packet records and 20/20 original CICFlowMeter CSVs remained identical. It did not identify the payload-accounting bug; that came from inspecting packets and fixing the payload-length calculation.

## Corrected results

- Packetized traces contain **835 packets**, down from 851 in the superseded run. All 20 original CICFlowMeter CSVs are byte-identical to the earlier original outputs.
- No corrected pair has a transport-byte/window feature delta. The former eight `+3` backward-byte deltas are invalid and superseded.
- The corrected variants change extracted feature values on all 20 flows. The changed features are packet size mean/max/standard deviation/variance and average packet size on all 20, plus backward segment mean/max on 13 flows.
- Frozen-model decisions still change in **15/100** paired flow/seed comparisons: 10 SMB Attack→Normal and 5 SSH Normal→Attack. Mean score delta (variant minus original) is −0.02025; median is −0.000323, with interquartile range −0.001655 to +0.001076.
- Corrected paired TreeSHAP mean top-five Jaccard is **0.769** (median 0.667), mean absolute-rank Spearman is **0.927**, signed-contribution cosine is **0.987**, and normalized L1 change is **0.199**. Maximum raw-margin additivity error is 3.84×10⁻¹⁴. SSH has the lowest top-five Jaccard at 0.543; corrected SMB Jaccard is 0.867.
- On the original real-flow anchors, maximum raw-margin TreeSHAP additivity error remains 3.44×10⁻¹⁴. Changed-feature overlap with the original top five is now 80/100 pairs (SMB 5/25, SSH/FTP/Slowloris 25/25); the old 100/100 total relied on features from the faulty extraction.

Machine-readable corrected receipts: [packetization scores](results/e6-genis-packetization-multiflow-corrected-20261218.json), [original-anchor TreeSHAP](results/e6-genis-packetization-tree-shap-anchors-corrected-20261218.json), and [paired TreeSHAP stability](results/e6-genis-packetization-paired-tree-shap-stability-corrected-20261218.json). The receipt code hash binds the fixed packetizer. Raw PCAPs and per-flow feature CSVs remain local.

## Scope and limits

This post-hoc correction uses the same 20 flows from four GeNIS captures already examined for transfer; it is not a new holdout. Publisher-window membership is candidate flow truth, not independent flow-level adjudication. The variants are perturbations only. Results describe sensitivity of the packetization→CICFlowMeter→frozen-model chain; they are not a causal or operational faithfulness result, a SOC-utility result, or evidence closing structural E6. The 20 flows are clustered in four captures and do not provide 20 independent capture replicates.

## Reproduction

The corrected run directory was `.local/runs/e6-genis-packetization-padding-fixed-20261218/`. The final packet preparation was rerun with the fixed source inside the packet image:

```sh
XAI_IMAGE=xai-ids:packet scripts/local.sh run bash -lc \
  'PYTHONPATH=Framework:.local/tools/scapy-2.8.0 python scripts/prepare_e6_genis_packetization_sample.py \
    --sample-manifest docs/results/e6-genis-packetization-sample-20261217.json \
    --output-dir /work/e6-genis-packetization-padding-fixed-20261218/final-packets \
    --segments-per-payload 2 --intersegment-microseconds 1 --time-tolerance-seconds 0.51'
```

CICFlowMeter 4.0 was run over the prepared `original/` and `variant/` folders using the pinned extractor and native library. Score and explanation receipts were then regenerated from those corrected CSVs with the frozen source bundles, selection manifest, and transform. The case-level receipts record source hashes, changed-feature deltas, and paired score summaries. Raw PCAPs and full per-flow CICFlowMeter CSVs remain local and are not included in the handoff archive.
