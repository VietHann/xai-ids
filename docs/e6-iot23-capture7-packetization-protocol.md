# Supplementary E6 packetization preflight: IoT-23 v2 Capture 7

**Locked before downloading or reading the local flow labels, extracting features, or scoring any model.** This is an exploratory supplementary capture; it does not change the SIMARGL2021 E1 denominator or any E6 acceptance denominator.

## Source and scope

Use only `CTU-IoT-Malware-Capture-7-1` from the official IoT-23 v2 dataset. The publisher describes it as a 24-hour Linux Mirai capture with 11,508,430 packets, original raw PCAP and expert-labeled Zeek flows. The publisher says experts manually labeled the dataset using NetflowLabeler and supplies the labeling rules. Source: [official Capture 7 directory](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset-v2/CTU-IoT-Malware-Capture-7-1/).

The local inputs will be the official original PCAP, the corresponding `zeek-conn.log.labeled`, `labels.config`, and `README.md`. Preserve coarse and detailed publisher labels. Binary mapping is `label=Benign` → Normal and `label=Malicious` → Attack. Do not access project model predictions, scores, explanations, or feature importance during sample selection, PCAP extraction, joins, or manifest freezing.

## Frozen score-blind selection rule

1. A row is initially eligible when its coarse publisher label is exactly `Benign` or `Malicious`, protocol is TCP, the five-tuple and timestamps parse, total `orig_bytes + resp_bytes` is positive, and duration is in `(0, 120]` seconds.
2. Its selection identity is protocol ID, canonical bidirectional five-tuple, start timestamp and duration at microsecond precision, coarse label, and detailed label. Compute SHA-256 over the identity and order ascending within binary class. Take the first 100 per class as the candidate pool.
3. In that pool, reject all flows whose packet-extraction time windows overlap another row with the same canonical five-tuple; do not backfill from beyond the first 100. If fewer than 20 remain in either class, record failed support and stop without changing the rule.
4. Extract each candidate from the original classic PCAP using its bidirectional tuple and `[Zeek ts − 1.01 s, Zeek ts + duration + 1.51 s]`. Reject and record any empty extraction, ambiguous tuple/time match, flow with no TCP application payload, or non-unique CICFlowMeter 4.0 row. Require the single original CFM row's directional tuple to match Zeek's initiator tuple and its interval to fit inside the widened Zeek interval. Do not backfill beyond the frozen pool. Freeze and hash a label-only manifest before loading or scoring the five frozen CICIDS Stage 1 models.

If the score-blind pool supports at least 20 per class, select the first 20 remaining SHA-ordered candidates from each class. For each source flow, create one packetization variant by splitting every nonempty TCP payload packet into two contiguous sequence ranges with a 1 μs intersegment delay, preserving application bytes and recomputing lengths/checksums. Run the same pinned CICFlowMeter 4.0 build for source and variant; require strict tuple/time joins to the same publisher-labeled flow.

## Outputs and stop conditions

If the method proceeds, report support by binary and detailed label, input hashes, packet and payload counts, strict-join coverage, changed features, paired frozen-model scores and threshold decisions, and paired TreeSHAP stability with additivity checks. Preserve per-seed metrics and support. Store PCAPs and full per-flow feature CSVs under `.local/`; publish hashes and aggregate receipts only. Variants are perturbations, never operational alerts.

Do not tune or refit on this capture, alter E1 thresholds, include it in the primary denominator, or relax selection after seeing labels or scores. If source verification, parser parity, class support, packet parsing, feature extraction, or joins fail, record the exact failure and stop. Even success would be one additional Mirai capture and a post-hoc diagnostic; expert-label provenance does not amount to independent project adjudication and does not establish cross-capture faithfulness, analyst utility, or production validity.

## Source caveat

The official directory identifies the flows as expert-labeled and documents the rules. These are publisher-provided labels, not independent per-flow adjudications by this project. Capture 7 belongs to IoT-23 v2 and is supplementary; it cannot be substituted for SIMARGL2021 in the handoff denominator.

## Pre-score schema correction

The first local parser invocation expected `detailed-label` and stopped on the official v2 header, which names the field `detailedlabel`. No label rows were parsed and no scores or models were accessed. The parser now aliases that source field to the protocol's canonical detailed-label name while keeping the raw values unchanged. This is a schema compatibility fix made before any model scoring.
