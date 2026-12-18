# Full suite after frozen 15-feature IoT-23 Capture 8 transfer

- Result: **367 passed, 0 skipped, 4 warnings, 144.38 seconds**.
- Source snapshot: working tree based on commit `5398d19` (`Add IoT-23 Capture 34 transfer results`); this run includes the generic Capture 8/34 frozen-checkpoint runner, both transfer receipts, and their package-membership assertions.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: local Docker `xai-ids:packet`, Python 3.12.16, 2 vCPU, 7 GiB container memory; host is Intel macOS, 4 physical cores/8 logical CPUs, 16 GiB RAM.
- Warnings: SciPy `spmatrix` deprecation, TabNet best-weights notice, and two CPU-device notices.
- Focused packaging and IoT-23 join/transfer checks also passed: **10 passed in 8.56 seconds**.
- After this full run, the package test was updated to select this new suite receipt; its focused rerun passed **4/4 in 2.77 seconds**.
- The suite is software verification; research metrics and dataset provenance are verified separately, and passing tests do not constitute scientific acceptance.
