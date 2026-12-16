# E6 CICIDS packet capture reproduction pilot

**Status: input verified; flow reproduction and label-preserving perturbation not validated.**
This pilot checks whether the pinned CICFlowMeter can parse the CICIDS-2017
Tuesday capture and whether its output can be joined to the feature CSV used in
the study. It is an audit artifact, not a new model result or an E6 metric.

## Inputs and environment

- The flow CSV came from the pinned
  [`bencorn/CICIDS2017` snapshot](https://huggingface.co/datasets/bencorn/CICIDS2017/tree/811c007f08d693a8b4226c197c138391806ce6/csvs),
  commit `811c007f08d693a8b4226c197c138391806ce6`. Its local source manifest
  records `Tuesday-WorkingHours.pcap_ISCX.csv` as 135,078,995 bytes with
  SHA-256 `52b8692ae8c7d2ed04671fe2b98335693c0a92c7ab157d8c8b534d6523080851`.
- The paired packet capture was downloaded from the `pcaps/` directory in the
  same pinned dataset snapshot. It is 11,048,283,608 bytes with SHA-256
  `080c2250154c5a174c03660ed0f75a3858d41a27511ba716e780d7bcb1ec4c57`.
  `tcpdump` read it as PCAP-NG. The file remains under ignored `.local/` and is
  not included in Git.
- CICFlowMeter was built from
  [`ahlashkari/CICFlowMeter`](https://github.com/ahlashkari/CICFlowMeter/tree/98a5ebad0df579cc8b43eedd3421b3ae87699901)
  commit `98a5ebad0df579cc8b43eedd3421b3ae87699901` on a temporary standard
  Colab CPU runtime (Java 21, Maven 3.8.7). The build succeeded after
  installing the repository's bundled jnetpcap 1.4.1 JAR and Linux native
  library. The CLI sets a 120-second flow timeout and a 5-second activity
  timeout; its packet reader enables IPv4 and disables IPv6.
- The pilot input was the first 50,000 packets extracted from the full PCAP
  using `tcpdump -c 50000`. It is 23,501,984 bytes, SHA-256
  `16fa0264d5e26561f2efaec64bb8ec672ac8541a85df32aefba39392368c85c5`.
  The sample and its extracted flow CSV are retained under ignored `.local/`
  for inspection; neither is a project deliverable in Git.

## Observed result

CICFlowMeter processed 50,000 packets: 46,977 were accepted by its packet
reader and 3,023 were discarded. It emitted 3,807 flows. The first extracted
flow and the first row of the publisher CSV share destination port 88, seven
forward packets, and forward/backward byte totals of 440/358. They differ on
flow duration (703 vs. 640) and backward packet count (7 vs. 4). The publisher
CSV omits source/destination addresses, source port, and capture timestamp, so
this apparent candidate pair cannot be joined deterministically or declared
to be the same flow. No label was transferred and no model/XAI metric was
computed.

This does **not** establish that the PCAP or CSV is corrupt. It establishes
that this pinned extractor and partial packet sample have not reproduced a
verified row-level mapping to the publisher CSV. Therefore the existing
feature-space E6 diagnostics must not be described as packet- or flow-valid,
and this pilot cannot support label-invariant packet perturbations. The
temporary Colab CPU runtime was stopped after the pilot; the unrelated L4
session was left untouched.

## Evidence required to resume E6

Before computing a confirmatory structure-preserving faithfulness result,
pin the exact publisher extraction build/configuration; reproduce a documented
sample of the full capture into its CSV rows using a stable flow key; establish
label mapping and capture/session isolation; then pre-register packet-level
operations with explicit timeout, flow-splitting, label-change, and rejection
rules. Report all rejected/invalid perturbations and preserve untouched
held-out flows. A single Tuesday capture does not count as an independent
capture holdout.
