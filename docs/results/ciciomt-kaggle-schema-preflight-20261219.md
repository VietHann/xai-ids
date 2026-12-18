# CICIoMT2024 Kaggle feature-split preflight — 2026-12-19

## Decision

**Stop before scoring.** The public Kaggle listing exposes a separate Wi-Fi/MQTT
test feature file, but the publisher-documented feature schema does not match the
frozen 15-feature CICFlowMeter checkpoint used by E1. This source cannot be
added as a valid transfer run without a justified, pre-specified feature
mapping. No fitting, threshold adjustment, label inspection, or model scoring
was performed.

## Source and access check

- Dataset: [CIC IoMT 2024 WiFi MQTT on Kaggle](https://www.kaggle.com/datasets/limamateus/cic-iomt-2024-wifi-mqtt), owner `limamateus`, current version 1.
- An unauthenticated Kaggle dataset metadata/list request returned HTTP 200 and
  listed `CIC_IoMT_2024_WiFi_MQTT_test.parquet` (22,104,752 bytes) and the CSV
  counterpart (377,665,848 bytes). These sizes describe the listing, not a
  downloaded or locally hashed artifact.
- File download was not completed: tested public API download routes returned
  HTTP 404. The installed `kaggle` CLI also could not start because its pipx
  environment is missing `six`; no credentials were available in the normal
  Kaggle config path or environment. No package or credential changes were
  made.
- The Kaggle feature files are not raw PCAPs and cannot replace the official
  PCAP test partition required for re-extraction with the project’s fixed
  CICFlowMeter 4.0 path. The [UNB dataset page](https://www.unb.ca/cic/datasets/iomt-dataset-2024.html)
  documents the test/train PCAP split and describes a distinct feature set.

## Compatibility check

The frozen E1 feature vector is defined in
`Framework/genis_cfm_join.py` and includes, among others, `Destination Port`,
`Total Length of Bwd Packets`, `Subflow Bwd Bytes`, directional packet-length
statistics, and initial TCP window bytes. UNB’s CICIoMT2024 feature table
instead documents features such as `Header-Length`, `Protocol Type`, `Rate`,
`Srate`, protocol indicators, `Tot sum`, `Min`, `Max`, `AVG`, `IAT`, `Number`,
and `Weight`. It does not document the E1 `Destination Port` field or the
directional CICFlowMeter fields as defined by the frozen checkpoint.

Some names suggest generic statistical similarity, but the public feature
description does not establish equivalent extraction units, directionality,
flow grouping, or time-window semantics. Positional matching or substituting
similarly named columns would alter the frozen model inputs. A recent
cross-domain paper likewise constructs a separate shared 44-feature space for
CICIoT2023/CICIoMT2024; that does not establish compatibility with this
project’s CICIDS2017 15-feature checkpoint ([paper](https://www.mdpi.com/1424-8220/26/19/6200)).

## Scope and next admissible step

This is a source/schema preflight only, not an E1 denominator change, external
transfer result, test-PCAP inventory, or holdout result. The primary E1 scope
remains SIMARGL2021 `LABEL`, with SIMARGL2022 reported separately as previously
decided. Reconsider CICIoMT2024 only if the official PCAP test archive becomes
available and can be re-extracted under the frozen CICFlowMeter protocol, or if
a separate transfer protocol is explicitly designed and validated for the
IoMT feature space without claiming equivalence to E1.
