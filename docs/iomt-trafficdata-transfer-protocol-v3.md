# IoMT-TrafficData external Stage 1 transfer protocol v3

Protocol frozen 2026-12-19 after the v1 score-blind semantic failure and the
v2 execution failures, before v3 feature audit, model loading, or target
scoring. The source data, ten capture inventory, raw-IP conversion rules, five
CICIDS Stage 1 models, and capture-level-only reporting scope remain the same
as v2. This is a post-hoc exploratory extraction and does not change the
primary E1 denominator.

## Why a third protocol version is needed

The v1 CICFlowMeter 4.0 CLI emitted Protocol 0 and all-zero Stage 1 features
for nine Linux SLL2 sources. V2 normalized link-layer encapsulation to
timestamp-preserving `LINKTYPE_RAW` PCAP, and the pinned CICFlowMeter code
parsed sample packets, but its all-directory one-JVM run failed with native
memory exhaustion while processing 1.6 million Net Scan flows. Its CLI also
uses Apache Tika content detection as a file filter; it classified the 1.2 GB
Apache Killer PCAP as `text/html` and skipped it. V2 produced no complete
ten-capture result and no scores.

V3 uses a fresh JVM for each predeclared capture and calls the exact
hash-pinned CICFlowMeter 4.0 private per-file method
`cic.cs.unb.ca.ifm.Cmd.readPcapFile(String,String,long,long)` through a small
version-controlled Java reflection wrapper. This bypasses only MIME-based
file discovery; packet reading, flow generation, feature computation, and CSV
writing remain in the pinned JAR. The method receives the CLI's exact timeout
arguments: 120,000,000 ns flow timeout and 5,000,000 ns activity timeout.
The wrapper source/JAR/native-library/runtime hashes and each capture's
return code, output and log hashes must be recorded.

## Frozen inputs and conversion

- Use all ten IoMT-TrafficData v1.0.0 IP captures named in the frozen source
  manifest. Verify source size/SHA-256 before conversion; do not select a
  subset based on scores.
- Reuse the v2 deterministic conversion only if its receipt still matches the
  current protocol/source manifest and the ten converted-file hashes.
  Translate SLL2 by removing its 20-byte header only for IPv4/IPv6; translate
  Ethernet by removing its header and supported VLAN tags only for IPv4/IPv6;
  retain the inner IPv4/IPv6 bytes unchanged. Exclude and count non-IP records.
  Preserve capture timestamps at nanosecond PCAP resolution and subtract only
  removed encapsulation lengths. Unsupported or malformed input and
  timestamp-less PCAPNG blocks stop processing.
- Run one new CICFlowMeter JVM per capture, using the single-file reflection
  wrapper and identical timeouts. Do not split captures into time windows or
  carry partial flows across processes. Reuse only outputs whose per-capture
  receipt, source hash, wrapper/JAR/runtime hashes, completion marker, and
  output hash all verify.

## Score-blind gate

Before loading any model, audit all ten original and converted PCAP hashes,
raw-IP linktypes, per-capture process receipts, logs, JAR/native/wrapper/runtime
hashes, successful exit codes, completion markers, CFM output hashes and
counts, exact Stage 1 schema/order, finite feature values, valid nonzero IP
protocol values, and non-degenerate selected feature vectors. Any failed or
missing capture blocks the entire score.

## Scoring and reporting

After a passing audit, score every eligible CFM row once with the five frozen
CICIDS2017 Stage 1 LightGBM models (seeds 42–46), source-train-only
max-absolute transforms, and each seed's unchanged validation-selected
threshold. Do not fit, calibrate, select, or tune on target data. Do not infer
per-flow labels from capture names. The publisher flow table has no unique
capture/timestamp join, so report only per-capture row support, alert count and
fraction, score distributions, and model-seed mean/sample SD. Do not report
FPR/FNR/recall/AUC or pooled flow-level metrics, and do not treat rows or model
seeds as target-population replicates.

All v3 results remain exploratory because the extraction method was selected
after observing v1/v2 failures, capture labels are scenario-level, attack
captures can include background traffic, there is one benign capture, and the
target extraction differs from the CICIDS source CSV implementation. This
cannot satisfy confirmatory capture/session holdout, E6 structural
faithfulness, SOC review, live IDS, or SLA acceptance.
