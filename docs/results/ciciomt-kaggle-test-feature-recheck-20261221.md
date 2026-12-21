# CICIoMT2024 Kaggle test-feature recheck — 2026-12-21

## Decision

**Do not score the frozen E1 checkpoint.** A public Kaggle file-specific route
now returns the publisher-split test feature CSV, but it is not a raw PCAP
archive and the observed CSV header has zero exact-name overlap with the
project's frozen 15 CICFlowMeter E1 inputs. No target labels or rows were
inspected beyond the header; no model was loaded, fitted, thresholded, or
scored.

## Retrieval and integrity

- Source: Kaggle dataset `limamateus/cic-iomt-2024-wifi-mqtt`, version 1;
  file-specific public download route for
  `CIC_IoMT_2024_WiFi_MQTT_test.csv`.
- Retrieval returned HTTP 200, `application/zip`; downloaded archive size:
  25,947,645 bytes; SHA-256:
  `0cae9ea6a1b193c6b55cbd1961dbf2190dfc5b9878ad25946010aa11cf55c86a`.
- ZIP CRC passed. It contains one member,
  `CIC_IoMT_2024_WiFi_MQTT_test.csv`, uncompressed size 377,665,848 bytes.
- Local copy: `.local/data/ciciomt2024-kaggle/CIC_IoMT_2024_WiFi_MQTT_test.csv.zip`.
  It is outside Git and the handoff archive.

## Score-blind schema gate

The CSV header has 46 columns including `label`. Header-only comparison against
`E1_15_TARGET_FEATURES` from `Framework/genis_cfm_join.py` found **0/15 exact
feature-name matches**. The names include IoMT-specific counters/protocol flags
and statistical features such as `Header_Length`, `Protocol Type`, `Rate`,
`Tot size`, `IAT`, and `Weight`; they do not expose the frozen E1 fields such as
`Destination Port` and directional CICFlowMeter byte/packet statistics.
Name similarity is not evidence of equivalent units, grouping, directionality,
or extraction semantics. A separate IoMT feature protocol/model would be
required; that would not be a transfer of the frozen CICIDS E1 model.

## Scope

This is a feature-file availability/schema preflight only. It does not supply
official test PCAPs or establish an independent PCAP-based holdout for XAI-IDS.
The primary E1 denominator and SIMARGL2021 public v1 `LABEL` remain unchanged.
