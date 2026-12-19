# IoMT-TrafficData external Stage 1 transfer protocol v4

Protocol frozen 2026-12-19 after the v3 score-blind gate failed. No target
model had been loaded and no scores had been computed when this amendment was
written. The source archive, all ten predeclared captures, PCAP conversion,
five CICIDS Stage 1 models, source-only transform, validation-selected
thresholds, and capture-level reporting scope remain unchanged.

## Score-blind parser finding and fixed exclusion

The v3 gate found five Net Scan CSV rows with `Protocol=0`, ports 0 and zero
packet-byte features. A source audit of the exact CICFlowMeter JAR used for
v3 (`dcdf25f5…e4e1e2`) and its source revision (`98a5ebad0df579cc8b43eedd3421b3ae87699901`)
found that its IPv4 parser assigns protocol/ports/payload only in TCP and UDP
branches. `BasicPacketInfo.protocol` otherwise has Java's default value 0.
The pinned raw-IP Net Scan receipt records 600 IPv4 ICMP packets (protocol 1)
for the same unordered endpoint pair as the five rows, no protocol-0 packets,
and no malformed/non-IP records. This explains the zero protocol field as an
extractor limitation; it does not establish an exact packet-to-row join for
those five flows.

Before scoring, v4 therefore declares every row with CFM `Protocol=0`
unscorable and excludes it. The audit must prove that exactly five such rows
exist, all in Net Scan; that their selected features are finite and all zero;
that all other rows pass the existing schema/hash/completion checks; and that
the extractor JAR/source identity matches the score-blind evidence. The
scorer records excluded rows and must score every other eligible row from all
ten captures. No row may be excluded based on model score or publisher
scenario. If any additional unsupported/nonfinite/missing row is found, stop
without scoring.

## Scoring and reporting

Use the existing frozen scorer with the v4 protocol and v4 audit receipt. Do
not fit, calibrate, rank, or tune anything on target data. Report only
per-capture eligible/excluded row counts, alert count/fraction, score
distributions, and model-seed mean/sample SD. Do not infer per-flow labels
from the scenario names; do not report FPR, FNR, recall, precision, AUC, or
pooled flow-level classification metrics. Excluded ICMP rows remain part of
the source capture inventory and are explicitly reported as unscorable.

This post-hoc exploratory transfer does not change the SIMARGL2021 `LABEL`
primary denominator. It cannot establish independently adjudicated
capture/session holdout, operational feature validity for ICMP, XAI
faithfulness, SOC utility, live IDS performance, or an SLA.
