# E6 external packetization protocol: IoT-23 v2 Capture 48

**Protocol locked before reading the local capture labels, extracting features, or scoring the frozen CICIDS models.** This is a supplementary exploratory study. It does not alter E1/E6 acceptance denominators.

## Source and scope

Use only `CTU-IoT-Malware-Capture-48-1` from the official IoT-23 v2 release. The publisher describes this as a 9.77-hour Mirai capture with 13,565,553 packets, a 1.2 GB PCAP, and expert-labeled Zeek flows. The publisher reports several flow-label values, including `Benign`, `Attack`, `C&C-Heartbeat-Attack`, `C&C-Heartbeat-FileDownload`, `C&C-PartOfAHorizontalPortScan`, and `PartOfAHorizontalPortScan`. Sources: [official v2 capture directory](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset-v2/CTU-IoT-Malware-Capture-48-1/) and [publisher's IoT-23 documentation](https://www.stratosphereips.org/datasets-iot23).

Use the v2 capture's original PCAP and corresponding `zeek-conn.log.labeled` records. The log has a coarse `label` field and a `detailed-label` field; retain both. The capture's benign rows use `label == Benign` with `detailed-label == -`, while malicious rows use `label == Malicious` and a detailed attack label. For binary scoring, coarse `label == Benign` maps to Normal and `label == Malicious` maps to Attack. No model score or decision may be read during candidate selection, flow extraction, join checks, or manifest freezing.

## Frozen selection rule

Build a score-blind candidate pool of the **first 100 SHA-256-ordered flows per binary class**, then select **20 Normal and 20 Attack TCP flows** by the following deterministic rule:

1. A candidate must have coarse publisher `label` equal to `Benign` or `Malicious`, a valid TCP five-tuple, positive total Zeek `orig_bytes + resp_bytes`, and duration in `(0, 120]` seconds.
2. Flow identity is the canonical bidirectional five-tuple, start timestamp at microsecond precision, duration at microsecond precision, and both coarse and detailed publisher labels. Hash `protocol_id || identity` with SHA-256; sort ascending within binary class and take the first 100 as the candidate pool.
3. Exclude candidates whose PCAP extraction time windows overlap another row with the same canonical five-tuple; a later reuse with a non-overlapping time range is eligible. This exclusion is applied inside the frozen first-100 pool and is not backfilled. If fewer than 20 candidates per binary class remain, stop and report failed support. During packet preparation, reject an empty extraction, ambiguous tuple/time match, missing TCP application payload after IPv4/TCP length parsing, or non-unique CICFlowMeter 4.0 row; use the next hash-ordered candidate still in the frozen pool and record the exclusion. Do not use candidates beyond that pool.
4. Freeze and hash the complete label-only selection manifest before loading or scoring the five frozen CICIDS Stage 1 models. Any label/mapping change after score access invalidates the study as confirmatory.

For each frozen original flow, generate one packetization variant by splitting each nonempty TCP payload packet into two contiguous sequence ranges with a 1 μs intersegment delay, preserving application bytes and recomputing lengths/checksums. Match original and variant feature rows to the same publisher-labeled flow using strict tuple and time bounds. Reject ambiguous joins; do not resolve them by model score. Run the same pinned CICFlowMeter 4.0 build on originals and variants.

## Planned outputs

Report candidate/sample counts by detailed and binary label; packet and payload counts; strict-join coverage; changed features; paired frozen-model scores and threshold decisions; and paired TreeSHAP stability with additivity checks. Preserve per-seed metrics and support. Variants are perturbations only, never operational alerts. Keep PCAPs and full per-flow feature CSVs under `.local/`; publish hashes and the necessary case-level aggregate receipts only.

## Stop conditions and limits

Do not tune or refit on this capture, change E1 thresholds, or add it to the primary denominator. If packet parsing, extractor parity, label matching, or sample support fails, publish the failed preflight rather than relaxing the rule after viewing scores. Even a successful result is one external capture, one Mirai scenario, and a post-hoc supplementary E6 diagnostic; it does not establish cross-capture faithfulness, analyst utility, or production validity. The publisher's expert labels provide provenance, but this project does not independently re-adjudicate each flow.

## Pre-score schema correction

The first local candidate-parser attempt incorrectly required a nonempty `detailed-label` and treated that field as the binary label. It returned zero Normal candidates because benign rows are encoded as coarse `label=Benign` and `detailed-label=-`. This was a parser/schema error, not evidence that the capture lacks benign TCP flows. That attempt produced no valid manifest, and no model or score was loaded. The corrected rule above uses the documented coarse `label` for binary mapping and retains `detailed-label` as provenance; this correction was made before any model scoring.
