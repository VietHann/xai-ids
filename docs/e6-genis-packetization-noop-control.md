# GeNIS packetization no-op control

> The no-op receipt remains a valid serialization control, but the later [corrected packetization audit](e6-genis-packetization-corrected.md) found and fixed a separate bug: Ethernet padding had been treated as TCP payload. This control did not identify that bug.

**Status: completed technical control; supplemental to E6 and outside its denominator.** This checks whether the read/write path used to prepare isolated GeNIS packet traces can itself explain the +3-byte CICFlowMeter deltas seen in 8/20 segmented-payload variants.

## Procedure and result

The same 20 selected per-flow PCAPs used by the packetization study were read and written through Scapy without changing packet objects. CICFlowMeter 4.0 then processed each no-op PCAP with the same pinned JAR/native library and runtime as the original isolated traces.

- PCAP records: **560/560** had identical timestamps, captured lengths, original lengths, and frame bytes after the no-op roundtrip.
- CICFlowMeter outputs: **20/20 CSV files were byte-identical** between original and no-op inputs.
- Runtime: image `xai-ids:cfm-e6` (`sha256:ac9b11da889cbbb2cfc508530639867749a9c8f1d4fcbaa4482f4e8393902b88`), Temurin OpenJDK `1.8.0_452`; CICFlowMeter JAR SHA-256 `dcdf25f5ad920fceecde780b7a241eef746add2abe5483ebf1b45e0219e4e1e2`; jnetpcap native SHA-256 `93d8c8c53a63e448f82e778791a0a725d1345a4c80c9d7334f7c9f8067688a49`.
- The global PCAP snaplen header changed from 262,144 to 65,535 bytes in the Scapy roundtrip. The largest captured frame was 1,194 bytes, and all packet record bytes/timestamps remained identical.

This rules out the no-op serialization/rewrite path as the cause of the +3-byte feature deltas. It does **not** establish whether the deltas arise from CICFlowMeter's handling of changed TCP segment boundaries or another interaction with the segmented traces. The finding narrows the diagnosis but does not make the packetization effect a pure model-only intervention.

## Scope and limits

These are the same four previously examined GeNIS captures and 20 sampled flows; no new holdout was created. Publisher-window membership is not independent flow-level label adjudication. This control verifies the PCAP and extractor pipeline only. It does not add a faithfulness score, establish operational validity, or close E6 structural faithfulness.

The per-file packet and CSV hashes, counts, runtime/tool hashes, and interpretation are in the [machine-readable receipt](results/e6-genis-packetization-noop-control-20261218.json).

## Reproduction

Create no-op PCAPs with Scapy, then extract both original and no-op directories with the pinned CICFlowMeter 4.0 build. The no-op directory should be under `.local/runs/` so it is writable and excluded from Git.

```sh
XAI_IMAGE=xai-ids:packet scripts/local.sh run python \
  scripts/create_e6_genis_packetization_noop_control.py \
  --input-dir /work/e6-genis-packetization-multiflow-20261217/final-packets/original \
  --output-dir /work/e6-genis-packetization-noop-20261218/roundtrip

XAI_IMAGE=xai-ids:cfm-e6 scripts/local.sh run bash -lc \
  'mkdir -p /work/e6-genis-packetization-noop-20261218/cfm-roundtrip && \
   cd /work/iot23-v2-capture21-20261218/cfm/CICFlowMeter-4.0/bin && \
   ./cfm /work/e6-genis-packetization-noop-20261218/roundtrip \
   /work/e6-genis-packetization-noop-20261218/cfm-roundtrip'

python3 scripts/audit_e6_genis_packetization_noop.py \
  --original-pcaps .local/runs/e6-genis-packetization-multiflow-20261217/final-packets/original \
  --roundtrip-pcaps .local/runs/e6-genis-packetization-noop-20261218/roundtrip \
  --original-cfm .local/runs/e6-genis-packetization-multiflow-20261217/final-packets/cfm-original \
  --roundtrip-cfm .local/runs/e6-genis-packetization-noop-20261218/cfm-roundtrip \
  --extractor-jar .local/runs/iot23-v2-capture21-20261218/cfm/CICFlowMeter-4.0/lib/CICFlowMeter-4.0.jar \
  --native-library .local/runs/iot23-v2-capture21-20261218/cfm/CICFlowMeter-4.0/lib/native/libjnetpcap.so \
  --container-image-id sha256:ac9b11da889cbbb2cfc508530639867749a9c8f1d4fcbaa4482f4e8393902b88 \
  --java-version 'Temurin OpenJDK 1.8.0_452' \
  --output docs/results/e6-genis-packetization-noop-control-20261218.json
```
