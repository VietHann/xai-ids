# Full software test suite after KernelSHAP census runner changes

- Date: 2026-12-15 (Asia/Ho_Chi_Minh)
- Command: `scripts/local.sh run pytest -q -p no:cacheprovider`
- Result: **252 passed, 4 warnings** in **51.21 s**
- Warnings: one SciPy `spmatrix` deprecation; one TabNet best-weights notice; two CPU-device notices.
- Scope: complete repository suite after adding full-routed-census selection, fixed 256-mask KernelSHAP ranking mode, per-seed receipt reuse checks, census aggregation, and verified report-table generation.

This checks software regressions only. It does not validate model quality, network-flow realism, or research acceptance.
