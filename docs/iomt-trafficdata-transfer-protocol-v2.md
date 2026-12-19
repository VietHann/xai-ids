# IoMT-TrafficData external Stage 1 transfer protocol v2

Protocol frozen 2026-12-19 after v1's score-blind extraction failure and
before v2 conversion, feature audit, model loading, or target scoring. This is
a post-hoc exploratory re-extraction of the same ten predeclared captures; it
does not replace v1's failed disposition or enter the primary E1 denominator.
The target data and source models are unchanged from
[`iomt-trafficdata-transfer-protocol.md`](iomt-trafficdata-transfer-protocol.md).

## Why a new version is needed

The public archive contains nine LINKTYPE_LINUX_SLL2 captures and one Ethernet
capture. CICFlowMeter 4.0's pinned jNetPcap path produced zero-valued features
for SLL2 in v1. SLL2 is a 20-octet cooked-capture pseudo-header followed by the
network packet; it is not an Ethernet frame. v2 therefore removes a recognized
link-layer header and writes a standard raw-IP PCAP before running the same
pinned CICFlowMeter 4.0. This is a new extraction method after inspecting the
v1 gate, so any downstream result is exploratory and cannot be presented as a
confirmatory holdout.

The SLL2 header layout and `LINKTYPE_RAW` savefile value follow the
[tcpdump SLL2 specification](https://github.com/the-tcpdump-group/tcpdump-htdocs/blob/master/linktypes/LINKTYPE_LINUX_SLL2.html),
[Scapy 2.8.0 SLL2 field definition](https://scapy.readthedocs.io/en/latest/api/scapy.layers.l2.html),
and [tcpdump's PCAP linktype registry](https://github.com/the-tcpdump-group/tcpdump-htdocs/blob/master/linktypes.html).

## Frozen conversion

- Keep the exact ten source PCAP members and verify each source size/SHA-256
  against `iomt-trafficdata-source-manifest.json` before conversion.
- Convert every capture to one classic PCAP with `LINKTYPE_RAW` (101), using
  the same rules for every capture. For SLL2, parse the 20-octet header in
  network byte order and remove it only when its protocol type is IPv4 (`0x0800`)
  or IPv6 (`0x86dd`). For Ethernet, remove the 14-octet header and any
  recognized 802.1Q/802.1ad/0x9100 VLAN tags only when the final EtherType is
  IPv4 or IPv6. Already-raw IP packets may be retained. All non-IP records are
  excluded before flow extraction and counted by reason. Unsupported link
  types, malformed/truncated headers, and PCAPNG packet blocks without a
  timestamp stop the conversion; timestamps are never fabricated.
- Copy retained IPv4/IPv6 packet bytes unchanged. Preserve packet timestamps to
  nanosecond PCAP resolution and subtract only removed encapsulation bytes from
  captured/wire lengths. Record per-capture included, excluded, malformed,
  input/output byte and packet counts plus source/output hashes.
- Run the exact pinned CICFlowMeter 4.0 JAR/native library, Java 8, flow and
  activity timeouts (120s/5s), and feature mapping used in v1. No target-derived
  fitting or feature changes are allowed.

## Score-blind gate and scoring

Before loading any model, the v2 auditor must verify all source hashes, all ten
conversion receipts and output hashes, raw-IP linktype 101, PCAP record
integrity, extraction exit status and per-capture completion markers, exact
feature header/order, finite values, supported IP protocol values, and a
non-degenerate Stage 1 feature vector in every capture. It must also record
the converter, protocol, source manifest, JAR, native library, log and output
hashes. Any mismatch blocks all scoring.

If and only if that gate passes, score all valid CFM rows once using the same
CICIDS2017 Stage 1 LightGBM bundles, train-only max-absolute transforms, and
per-seed validation thresholds (seeds 42–46) as v1. Do not infer row labels
from capture names. The publisher IP-flow table has no unique capture/time
join, so report only per-capture support, alert fraction, and score
distributions, with model-seed mean/sample SD. Do not report FPR/FNR/recall,
pooled classification metrics, or treat flows/seeds as independent target
replicates.

Even a passing v2 run remains exploratory: the extraction method was selected
after the first audit, one capture is benign, attack captures can include
background traffic, labels are scenario-level rather than independently
adjudicated per flow, and CICFlowMeter extraction differs from the source CSV
pipeline. It cannot satisfy independent capture/session confirmation, E6
structural faithfulness, SOC review, live IDS, or SLA acceptance.
