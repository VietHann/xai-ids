# E5 Stage 1 LIME aggregate-table reconciliation

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Scope: regenerate the published E5 Stage 1 LIME CSV tables from the verified per-dataset manifests, aggregate JSON, and five seed receipts. No model was retrained and no explanation was regenerated.
- Verified canonical SIMARGL source: `e5-stage1-lime/simargl2021-grouped-vector/summary.json`, SHA-256 `f7bc5ae1001994c05e47e4e70f5fe04745fb9a5258189bcad5cabef48d10638b`.
- The prior generic CSV row was stale: it referenced 379,274 prepared rows and 190,953 alerts from the superseded SIMARGL E1. Current grouped-vector receipts bind input rows **380,959** and **196,207** alerts across five seeds.
- Current SIMARGL grouped-vector per-seed alert counts: 39,224; 39,254; 39,151; 39,312; 39,266. LIME mean R² across seed means is **0.185411 ± 0.094216**; mean per-alert latency is **20.1685 ± 0.7323 ms**.
- Regenerated outputs: `e5-stage1-lime-summary.csv` (SHA-256 `b01c1e1818347279b56babbb2d947f585939a69e9e1b7368f38efcb4f9a7a380`), `e5-stage1-lime-per-seed.csv` (`97926c316e3cd7fa8b26ad37fa504df44ab3f7e7b9653fd0de28f727dd31539a`), `e5-stage1-lime-by-class.csv` (`ca1030344e22dca599e4c67500c0d4c898da40222c75cbad3236ac13149ce34e`), and `e5-stage1-lime-by-class-per-seed.csv` (`999ea027d19af8a6f605b38427f010cb51e056e820401a506befec06a48cce1d`).
- Reproduction: `docker run --rm --network none --cpus 2 --memory 2g --user 501:20 -e MPLCONFIGDIR=/tmp/mpl --mount type=bind,source=<repo>,target=/workspace,readonly --mount type=bind,source=<repo>/docs/results/e5-stage1-lime,target=/out --workdir /workspace xai-ids:benchmark python scripts/plot_e5_stage1_lime.py --results-dir /workspace/docs/results --output-dir /out`.
- Regression coverage: `test_stage1_lime_published_tables_match_current_grouped_receipts` compares all four checked-in CSVs with tables rebuilt by `e5_stage1_lime_tables()` and pins the SIMARGL row count/alert total; `test_report_research.py` passed **14 tests** after the reconciliation.
- Scope limit: this corrects stale aggregate files and verifies E5 receipt reconciliation. It does not change model metrics, thresholds, source data, E1 denominator, or holdout status.
