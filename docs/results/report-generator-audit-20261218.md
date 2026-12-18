# Report generator audit after grouped-vector split binding

- Source commit: `5fc489a` (`Bind SIMARGL E6 reports to grouped E1 split`).
- Output directory: `.local/runs/published-e6-simargl-grouped-20261218-v8/`.
- Command used `scripts/local.sh run python Framework/report_research.py` with:
  - `--e6-stage1-nsl /workspace/docs/results/e6-stage1-real-neighbors-nsl.json`
  - `--e6-stage1-cicids /workspace/docs/results/e6-stage1-real-neighbors-cicids.json`
  - `--e6-stage1-simargl /workspace/docs/results/e6-stage1-simargl-grouped-vector/result.json`
- Result: 105 E1 rows across NSL, CICIDS, and SIMARGL2021 grouped-vector; 21 CSV, 11 PNG, and 1 SVG exported.
- E6 Stage 1 coverage: NSL, CICIDS, SIMARGL2021 public-LABEL grouped-vector, each with five model seeds.
- SIMARGL E1 manifest verified as `11dc427dde3d32dcb334f34bc9d7d746d28e0da8cafa9358c998f80b731824a1`; LIME MAE **0.6402 ± 0.0262**, constant-at-anchor MAE **0.07523 ± 0.00321**.
- The earlier `e6-stage1-real-neighbors-simargl-public.json` uses manifest `fb9f45a05c70aad179ed09960cf796adcc348a9d9acc8bdf1a089590a0f90ec1` and is from the superseded pre-grouped split. The report verifier now rejects it.
- Compared with aggregate v6, all 16 non-E6 CSV files have identical hashes; E6 Stage 2 tables have the same rows, while E6 Stage 1 now includes the NSL/CICIDS receipts and canonical grouped-vector SIMARGL result. Plot metadata can differ across report-generation times.

The output was packaged in the aggregate-only ZIP after CRC and SHA-256
verification. This is a report audit, not a new model-training run.
