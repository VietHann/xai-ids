# Current report generator replay

- Source commit: `57e592b` (`docs: refresh final handoff paths and archive receipt`); no executable code was changed for this run.
- Command: `XAI_IMAGE=xai-ids:packet XAI_WORK_DIR="$PWD/.local/runs" scripts/local.sh run python Framework/report_research.py --out /work/research-report-rebuild-20261221-full --e6-stage1-nsl /workspace/docs/results/e6-stage1-real-neighbors-nsl.json --e6-stage1-cicids /workspace/docs/results/e6-stage1-real-neighbors-cicids.json --e6-stage1-simargl /workspace/docs/results/e6-stage1-simargl-grouped-vector/result-metadata-corrected.json`.
- Runtime: local Docker CPU image `xai-ids:packet`, 2 CPU threads, 7 GiB limit; no models were retrained.
- Output inventory: **21 CSV, 11 PNG, 1 SVG**. E1 contains 105 runs across three primary datasets. E6 Stage 1 includes NSL-KDD, CICIDS-2017, and SIMARGL2021 public v1 `LABEL`, five seeds each.
- Compared with the aggregate source tree used for the final ZIP, all **32 CSV/PNG files** matched byte-for-byte. The SVG differed only in generated timestamp and internal ID strings; after normalizing those fields, the SVG content matched exactly. There were no missing or extra artifact names.
- Output: `.local/runs/research-report-rebuild-20261221-full/`; SHA-256 manifest: `MANIFEST.sha256`, manifest hash `4afa1d699c42f5c2c1c48d2e1cecb96f4c5955b0e89ae4263e188f7fd4d7b07e`.
- Scope: reproducibility of report tables/plots from existing receipts. This rerun did not refit models and does not add scientific evidence beyond the source receipts.
