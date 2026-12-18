# Supplementary E6 packetization preflight: IoT-23 v2 Capture 60

**Status: score-blind protocol, frozen before downloading or parsing the flow labels.** This is an exploratory source outside the E1/E6 acceptance denominators. It does not change the user's decision to retain SIMARGL2021 public v1 `LABEL` as the primary E1 source or to report SIMARGL2022 separately.

**Protocol v1 stopped at schema precheck:** the v2 `zeek-labeled/conn.log` header has no `label` or detailed-label columns. No flow rows were parsed. The publisher's explicitly labeled root file is handled under the separately frozen [protocol v2](e6-iot23-capture60-packetization-protocol-v2.md); this document remains the record of the first source choice and stop.

## Source selection and provenance

Select `CTU-IoT-Malware-Capture-60-1` because the official IoT-23 v2 inventory identifies it as the largest malware capture by packet count: Gafgyt on a Raspberry Pi, 271,150,516 packets over 23.99 hours. The publisher provides original PCAP and expert-labeled Zeek flows; the v2 `zeek-labeled/conn.log` is the flow source for this preflight. The directory lists this file at 381 MB. Sources: [official Capture 60 page](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset-v2/CTU-IoT-Malware-Capture-60-1/) and [v2 labeled-flow directory](https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset-v2/CTU-IoT-Malware-Capture-60-1/zeek-labeled/).

Download only `zeek-labeled/conn.log` for the support preflight. Do not download or parse the PCAP unless the label-only candidate pool passes. Record the exact URL, byte count, SHA-256, parser/script hashes and runtime in the machine-readable receipt. Preserve original coarse and detailed publisher labels. Map coarse `Benign` to Normal and `Malicious` to Attack; do not use project scores, model predictions, explanations or feature importance during selection.

The source was chosen from the public inventory after the frozen IoT-23 Capture 48 and Capture 7 support preflights failed. The inventory-based choice is supplementary and post hoc with respect to the overall research plan; it is not a confirmatory holdout.

## Frozen score-blind rule

1. A Zeek row is initially eligible only when its coarse label is exactly `Benign` or `Malicious`, protocol is TCP, tuple and timestamps parse, `orig_bytes + resp_bytes` is positive, and duration is in `(0,120]` seconds.
2. Compute the candidate identity and SHA-256 ordering defined by `scripts/select_e6_iot23_packetization_candidates.py`, using protocol ID `e6-iot23-capture60-packetization-v1`, capture name `CTU-IoT-Malware-Capture-60-1`, and pool size 100 per binary class.
3. Reject overlapping widened packet-extraction windows for the same canonical bidirectional tuple within the two frozen class pools. Do not backfill candidates from outside the first 100 in either class.
4. If fewer than 20 candidates remain in either class, record the exact counts and hashes and stop. Do not read model scores, extract packets, change duration/byte filters, or lower the class minimum.

If support passes, take the first 20 SHA-ordered candidates per class. Extract their packets from the original classic PCAP using the repository's versioned selector and extractor. Require nonempty TCP application payload, one unique CICFlowMeter 4.0 source row per candidate, a strict directional tuple/time match to the publisher-labeled flow, and a frozen label-only manifest before loading any model.

For each accepted flow, construct one packetization variant by splitting every nonempty TCP payload packet into two contiguous sequence ranges with a 1 μs intersegment delay, preserving application bytes and recomputing lengths/checksums. Run the same pinned CICFlowMeter 4.0 build on source and variant, require strict joins to the same publisher-labeled flow, and only then score the five frozen CICIDS Stage 1 models. Report paired per-seed score/decision deltas, changed features, class/detailed-label support, packet/payload statistics and TreeSHAP additivity/stability. Store raw PCAP subsets and row-level CSV only under `.local/`; publish aggregate receipts and hashes.

## Stop conditions and limits

Stop on source-hash mismatch, parser/schema failure, insufficient class support, no-payload candidates, ambiguous tuple/time matches, nonunique CICFlowMeter rows, label disagreement or failed strict join. Do not substitute another capture after seeing labels or scores under this protocol. A successful result would still be a post-hoc diagnostic on one Gafgyt capture with publisher-provided labels; it cannot establish independent adjudication, broad operational faithfulness, analyst utility, or production validity. No result from this protocol changes E1 or any E6 acceptance denominator.
