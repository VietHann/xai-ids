# E6 packetization-preserving pilot on one real GeNIS flow

**Status: one-flow exploratory pilot, outside the E1 denominator and outside
E6 acceptance.** This tests whether a packet-capture segmentation change can
alter a frozen CICIDS Stage 1 model while preserving the observed TCP byte
streams. The original PCAP-derived flow is the only XAI anchor. The altered
trace is scored only as a perturbation; no explanation is generated for it and
it is not presented as an alert example.

The follow-up expands this to **20 flows across four GeNIS attack captures**
and records extractor byte-count changes and per-seed decisions in
[`e6-genis-packetization-multiflow.md`](e6-genis-packetization-multiflow.md).
Both analyses remain exploratory and outside the E6 acceptance denominator.

## Flow provenance and operation

The source is GeNIS `attack-bruteforce-smb`, license CC BY 4.0, with publisher
ground-truth label `bruteforce-smb`. The selected tuple is
`192.168.132.99:42534 → 192.168.130.10:445/TCP`. Its original seven packets
span **301.125 ms** and its complete CICFlowMeter interval is inside the one
publisher attack window. The input PCAPNG declares nanosecond interface
resolution. The extractor converts those timestamps to microsecond classic
PCAP while preserving their epoch values; tests verify the conversion. This
avoids a timestamp-resolution mismatch observed when the legacy CICFlowMeter
was given a tcpdump-filtered PCAPNG directly.

Each of the two nonempty TCP payload packets was split into two contiguous
sequence ranges. The payload bytes, tuple, window, packet order, TCP stream
bytes, and flow interval were preserved; only TCP packet boundaries, PSH
placement on the final segment, and one-microsecond inter-segment timing
changed. IP/TCP checksums were regenerated. The byte-stream SHA-256 matches
in both directions. CICFlowMeter 4.0 accepted **9/9** variant packets and
emitted the same bidirectional flow tuple, start second, duration, and total
forward/backward bytes. The original 15-feature vector re-extracted from the
isolated PCAP is exactly equal to that flow's vector in the full-capture CSV.
Both original and variant pass the strict tuple/window join as the same
`bruteforce-smb` label.

This establishes a packetization-preserving *candidate* label-preserving
perturbation for the publisher's window label. It does not establish analyst
adjudication of the individual flow or representativeness of one flow.

## Frozen model and paired result

The scorer loads the five saved CICIDS Core Stage 1 models, verifies their
bundle/model/score-manifest/source data, replays source validation/test scores,
and verifies each model's threshold, best iteration, and source metrics against
the E1 receipts. It applies the same CICIDS train-only max-absolute transform
and frozen E1 thresholds to both flow vectors. It does not fit or tune on
GeNIS. These are saved source models with E1 metric parity; the E1 receipt does
not contain a model hash that proves historical checkpoint identity.

| Seed | Frozen threshold | Original real flow | Segmented variant | Decision changed |
|---:|---:|---|---|:---:|
| 42 | 0.001724 | 0.000286 · Normal | 0.000029 · Normal | No |
| 43 | 0.001186 | 0.000191 · Normal | 0.000024 · Normal | No |
| 44 | 0.001883 | 0.006547 · Attack | 0.000157 · Normal | Yes |
| 45 | 0.001799 | 0.000090 · Normal | 0.000033 · Normal | No |
| 46 | 0.001377 | 0.000126 · Normal | 0.004023 · Attack | Yes |

The packetization changed eight E1 inputs: packet-length standard deviation,
variance, backward mean/maximum, average packet size, overall mean and maximum,
and aliased backward segment-size average. Total bytes, destination port, and
initial window values did not change. Two of five frozen seed decisions
changed in this one paired observation, in opposite directions.

TreeSHAP was computed on the **original real flow only**. For seed 44, whose
original decision was an alert, the largest absolute raw-margin contributions
were `Destination Port` (+5.190), `Total Length of Bwd Packets` (+1.663),
`Init_Win_bytes_backward` (+1.579), `Bwd Packet Length Mean` (−1.359), and
`Init_Win_bytes_forward` (−0.652). Its additivity error was below `2.4e-14`.
This does not attribute the score change to one feature; the packetization
operation changes several correlated length statistics at once.

## Interpretation and limits

The result indicates that packetization can affect the frozen model's score
and threshold decision even when TCP application bytes are unchanged. It is a
single-flow sensitivity observation, **not an estimate of explanation
faithfulness, not a validated operational false-negative rate, and not a
replacement for the existing E6 metrics**. The variant was constructed offline
and was not independently adjudicated by an IDS/SOC reviewer. The two decisions
that changed do not establish a systematic direction. CFM 4.0 versus the
CICIDS source extractor remains a domain-shift confound.

The E6 structural-perturbation requirement remains open: repeat across multiple
real flows, attack families, and captures with a preregistered packetization
protocol, confirm application-stream validity and label retention, and report
support and all seed-level outcomes. Do not explain variants or use them as
alert examples.

## Reproduction artifacts

The aggregate-only result and hashes are in
[`e6-genis-packetization-20261217.json`](results/e6-genis-packetization-20261217.json).
The packet extraction/segmentation implementation is
[`Framework/e6_packetization.py`](../Framework/e6_packetization.py); the
runner is [`scripts/e6_genis_packetization.py`](../scripts/e6_genis_packetization.py);
the frozen-model scorer is
[`scripts/score_e6_genis_packetization_pair.py`](../scripts/score_e6_genis_packetization_pair.py).
Optional dependency: `pip install -r requirements-e6-packet.txt`.
Unit fixtures verify nanosecond-to-microsecond conversion, byte-stream
preservation, segmentation, and refusal to reorder packets. They are code tests,
not research observations.

Rebuild the pair (the raw GeNIS capture and the CICFlowMeter 4.0 distribution
must already be present locally):

```sh
python scripts/e6_genis_packetization.py \
  --pcapng .local/data/genis-preflight-20261217/multicapture/attack-bruteforce-smb.pcap \
  --src-ip 192.168.132.99 --src-port 42534 \
  --dst-ip 192.168.130.10 --dst-port 445 \
  --original-pcap .local/runs/e6-genis-packet-preflight-20261217/reproduced-original.pcap \
  --variant-pcap .local/runs/e6-genis-packet-preflight-20261217/reproduced-segmented.pcap \
  --receipt .local/runs/e6-genis-packet-preflight-20261217/extraction-segmentation-receipt.json
```

Run CICFlowMeter 4.0 on each PCAP with its Java 8 runtime and Linux
`libpcap`-enabled `jnetpcap`; then score the resulting one-row CSVs with
`scripts/score_e6_genis_packetization_pair.py`. The machine-readable receipt
records exact input, source-model, threshold, transform, extractor, and code
hashes. Raw PCAPs, extracted rows, model bundles, and per-flow outputs remain
in ignored `.local/` and are not included in the delivery ZIP.
