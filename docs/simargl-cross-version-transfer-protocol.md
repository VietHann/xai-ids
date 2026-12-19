# SIMARGL2021 → SIMARGL2022 cross-version transfer

**Status: post-hoc exploratory protocol, kept outside the E1 denominator.**
The SIMARGL2022 v1 archive and its `ALERT` labels have already been used in
SIMARGL2022 E1/Core work in this repository. This transfer is therefore not a
confirmatory holdout. It does not change the user's decision to retain
SIMARGL2021 public v1 `LABEL` as the primary E1 source and report SIMARGL2022
separately.

## Frozen source and target

- **Source model:** the existing Core Stage 1 LightGBM bundle trained on
  SIMARGL2021 public v1 `LABEL`; bundle at
  `.local/runs/simargl-portability-reaudit-20261217/bundle/`.
- **Source model SHA-256:**
  `8b4c690b30bd99fa369b4e0f534a45fd5e2b13014eb43b6e93c48596879128e6`.
- **Source archive SHA-256:**
  `489dae3e6cae1851aa44fd56621d2e65e5742d22c9d32abbd52c7dc1e81d5d40`.
- **Threshold:** `0.003195979440720362`, selected on source part 3 validation
  under the 1% FPR budget. No target labels select a threshold.
- **Target:** all 20 members of the audited SIMARGL2022 sensor v1 archive,
  including its 571-row Malware member, verified against
  [`simargl2022-sensor-inventory.json`](results/simargl2022-sensor-inventory.json).
- **Features:** the same 12 raw inputs and fitted 16-column transformed model
  schema recorded in the 2021 bundle. Numeric scaling and protocol encoding
  are loaded from that bundle; target data is never used to fit preprocessing.

## Scoring and reporting rules

1. Verify the target ZIP SHA-256, every member size/CRC/SHA-256, row count,
   field schema, and publisher `ALERT` value before accepting a receipt.
2. Verify the 2021 bundle/model hashes, label order, input feature names, and
   frozen validation threshold. Stop on any mismatch.
3. Stream every publisher row. Map only `ALERT=None` to Normal; all other
   audited publisher labels, including Malware, map to binary Attack.
4. Apply the source scaler, encoder, model, and threshold unchanged. Unknown
   target protocol values are accepted only through the source encoder's
   recorded `handle_unknown=ignore` behavior and their count is reported.
5. Report source-row-weighted confusion counts, FPR/FNR/recall/AUC, support by
   publisher alert, capture file, and capture day. Repeated rows are not
   independent samples; do not calculate confidence intervals as though each
   row were an independent capture. Per-file one-class AUC is omitted.
6. Preserve only aggregate metrics, provenance hashes, and runtime metadata in
   the repository/package. Do not add raw CSV/ZIP members or row-level scores.

This is a binary Stage 1 cross-version sensor transfer only. It does not test
attack-family classification, XAI quality, live traffic, or a production SLA.
The runner is [`Framework/simargl_cross_version_transfer.py`](../Framework/simargl_cross_version_transfer.py).
