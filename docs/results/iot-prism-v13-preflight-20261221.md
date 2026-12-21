# IoT-PRISM v1.3 feature-compatibility preflight

- Date: 2026-12-21.
- Source record: [Zenodo DOI 10.5281/zenodo.24382005](https://doi.org/10.5281/zenodo.24382005), release 1.3; data paper: [arXiv:2612.10484](https://arxiv.org/abs/2612.10484).
- The Zenodo API record lists an open CC BY 4.0 release and a 250,451,878-byte `ciciomt2024_v13.zip`, with source SHA-256 `28709108a2fe463e982534207d1435b0ca2b227cc8d949c5ae0490f12aee0d23`. The archive was not downloaded; only the small release metadata, README, checksum file and feature schema were read. The release says original CIC terms still apply.
- The release README describes 2,177,296 CICIoMT2024 records from 51 PCAP pieces, represented as one-second bidirectional-flow slices. It documents 209 behavioural model features, time-block splits with gaps, and rule-derived labels that are not adjudicated record by record.
- The frozen CICIDS E1 Stage 1 model uses 15 fixed CICFlowMeter features. IoT-PRISM excludes destination port from model inputs (`dport` is an evaluation key), and its one-second slice unit does not match the full-flow unit used by that checkpoint. The preflight therefore rejects frozen 15-feature scoring; no alias mapping or score was produced.
- This source is outside the original E1 denominator. Even its built-in temporal splits do not by themselves establish independently adjudicated ground truth or capture-independent validation. Any future use needs a separate preregistered supplementary protocol and cannot replace SIMARGL2021 public v1 `LABEL`.
- Hashes, record counts and the stop decision are in the [JSON receipt](iot-prism-v13-preflight-20261221.json).
