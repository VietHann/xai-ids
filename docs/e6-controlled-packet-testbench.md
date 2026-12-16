# E6 supplement: controlled packet PCAP testbench

**Status: completed, exploratory, and separate from the main E1–E6 denominator.**
This small bench verifies that known packet sequences can be captured, passed
through the pinned CICFlowMeter, assigned generator labels by an explicit
one-to-one key, and evaluated after label-preserving packet changes. It does
not replace CICIDS-2017 or SIMARGL results, and it does not close the remaining
real-source E6 requirement.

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
  rule used in Stage 1. TreeSHAP uses 100 training flows as its fixed
  background (50 per class); test rows are not used to fit models or select
  the threshold.

## Results

Across all five seeds, test ROC-AUC and average precision are **1.000**. Each
model has **0/20 false positives and 0/20 false negatives** on the held-out
test flows. The same validation-selected threshold classifies **60/60**
label-preserving variants as Attack. This is a result on two simple generated
scenarios and a single endpoint pair; it is not evidence of generalization to
public network datasets.

TreeSHAP ranks `Flow Duration` first on attack test rows, with mean absolute
contribution 0.4853; the share of absolute attribution in the predefined
temporal/rate feature group is 97.21%. The maximum probability-space additivity
error is `4.37e-10`. Yet the model assigns every test attack and every packet
variant the exact same probability, `0.9991807908`: mean absolute score change
is **0.000000** for each of the three interventions. The model is saturated
for these cases, so the experiment does **not** demonstrate that feature
ranking predicts score change or establish explanation faithfulness. It
documents that the controlled packet operations preserve the label and that
the current small model is insensitive to them.

The training/validation/test/perturbation CSVs, labels, and per-row predictions
remain under ignored `.local/runs/e6-packet-testbed-20261216/`. The committed
aggregate-only receipt is
[`e6-packet-testbed-20261216.json`](results/e6-packet-testbed-20261216.json);
PCAP and flow CSV hashes are recorded there. No generated PCAP, raw row table,
or model bundle is included in Git or the delivery ZIP.

## Reproduction and limits

Generate the PCAPs and label manifest with:

```sh
python3 scripts/e6_packet_testbed_generate.py \
  --out-dir .local/runs/e6-packet-testbed-20261216 \
  --seed 42 --per-class 60 20 20
```

Run the pinned CICFlowMeter build against the four PCAPs, then package its
flow CSVs and the label manifest for the Colab runner in
`scripts/e6_packet_testbed_run.py`. The exact hashes, extractor revision,
runner hash, parameters, environment, support and metric receipts are in the
JSON artifact.

The experiment uses generated DNS-like flows, one endpoint pair, 20 held-out
flows per class, and generator-defined labels. Its perfect classification is
expected from the deliberately separated traffic scenarios and must not be
compared with CICIDS/SIMARGL performance. The packet changes are limited to
small cadence and volume variations. A broader, less separable scenario set
and interventions that produce informative score variation are needed before
this protocol can support an E6 faithfulness claim. SOC review remains
optional under the handoff.
