# Supplement: controlled packet pipeline test

**Status: completed as a pipeline check; excluded from XAI evidence and the main
E1–E6 denominator.** This small bench verifies that controlled packet
sequences can be captured, passed through pinned CICFlowMeter, assigned
generator labels by a one-to-one key, and scored after label-preserving packet
changes. It does not use generated flows as alert examples or calculate
explanations for them. Explanatory evidence comes from real dataset test
anchors. This check does not replace CICIDS-2017 or SIMARGL results and does
not close the remaining independent-capture limitation.

## Protocol

- `scripts/e6_packet_testbed_generate.py` writes Ethernet/IPv4/UDP DNS
  query-response PCAPs on documentation-only addresses `192.0.2.10` and
  `192.0.2.53`. No packet is transmitted to a network.
- Benign flows contain 4–8 valid DNS query/response pairs at 0.25–0.45 second
  intervals. The controlled attack label `DNS_BURST` requires at least 50
  queries in one five-tuple within 0.32 seconds.
- The fixed data split contains 60 flows per class for training, 20 per class
  for validation, and 20 per class for test. Each test attack flow has three
  generated variants: cadence scaled by 0.90, cadence scaled by 1.10, and
  volume reduced from 64 to 56 queries. The label rule remains satisfied for
  all variants.
- CICFlowMeter is pinned to commit
  `98a5ebad0df579cc8b43eedd3421b3ae87699901`. It accepted all **21,346**
  packets across the four PCAPs and emitted 260 data rows. Its `Label` field
  is ignored. The label manifest joins one-to-one by source port within each
  capture; no expected flow was missing or duplicated. The feature matrix has
  77 numeric features and excludes flow ID, source/destination IP, source
  port, timestamp and the extractor label.
- `scripts/e6_packet_testbed_run.py` trains fixed LightGBM binary models with
  seeds 42–46. It chooses a threshold from validation under the same 1% FPR
  rule used in Stage 1 and compares test scores with label-preserving variants.
  It does not import or call an XAI method; no generated flow is explained.

## Results

Across all five seeds, test ROC-AUC and average precision are **1.000**. Each
model has **0/20 false positives and 0/20 false negatives** on the held-out
test flows. The same validation-selected threshold classifies **60/60**
label-preserving variants as Attack. Test attack scores are saturated, so the
variants have zero score change for all three interventions. This describes the
deliberately separated generated scenarios only; it says nothing about feature
attribution, faithfulness, operational traffic, or model quality on the research
datasets.

The generated training/validation/test/perturbation CSVs, labels, and per-row
predictions remain under ignored `.local/runs/e6-packet-testbed-20261216/`.
The current aggregate receipt contains no feature-attribution fields. The
committed receipt is
[`e6-packet-testbed-20261216.json`](results/e6-packet-testbed-20261216.json);
PCAP and flow CSV hashes are recorded there. No generated PCAP, raw row table,
or model bundle is included in Git or the delivery ZIP. The previous v1
receipt included TreeSHAP results on generated flows; it is retained in Git
history but is excluded from the current evidence and bundle.

## Reproduction and limits

Generate the PCAPs and label manifest with:

```sh
python3 scripts/e6_packet_testbed_generate.py \
  --out-dir .local/runs/e6-packet-testbed-20261216 \
  --seed 42 --per-class 60 20 20
```

Run the pinned CICFlowMeter build against the four PCAPs, then score its flow
CSVs with the CPU benchmark image. This command writes only under the mounted
work directory and keeps generated rows out of XAI evaluation:

```sh
XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python \
  scripts/e6_packet_testbed_run.py \
  --root /work/e6-packet-testbed-20261216 \
  --out /work/e6-packet-testbed-20261216/result-v2.json
cp .local/runs/e6-packet-testbed-20261216/result-v2.json \
  docs/results/e6-packet-testbed-20261216.json
```

The exact hashes, extractor revision, runner hash, parameters, environment,
support and metric receipts are in the JSON artifact.

The check uses generated DNS-like flows, one endpoint pair, 20 held-out flows
per class, and generator-defined labels. Its classification result is expected
from the deliberately separated scenarios and must not be compared with
CICIDS/SIMARGL performance. The packet changes are limited to cadence and
volume variations. The protocol is deliberately not used to evaluate XAI;
real-source faithfulness still relies on the real-anchor E6 diagnostics and
their stated limits. SOC review remains optional under the handoff.
