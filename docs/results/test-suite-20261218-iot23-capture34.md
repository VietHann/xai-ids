# Full suite after IoT-23 Capture 34 transfer integration

- Result: **362 passed, 0 skipped, 4 warnings, 67.15 seconds**.
- Source snapshot: working tree based on commit `12dcc12` (`Record latest suite and refreshed handoff status`); this run includes the IoT-23 Capture 34 receipts, report updates, and result-packager entries.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: local Docker `xai-ids:packet`, Python 3.12.16, 2 vCPU, 7 GiB container memory; host is Intel macOS, 4 physical cores/8 logical CPUs, 16 GiB RAM.
- Warnings: SciPy `spmatrix` deprecation, TabNet best-weights notice, and two CPU-device notices.
- The focused package suite also passed: **4 passed in 1.64 seconds**. This is software verification; research metrics and dataset provenance are verified separately, and passing tests do not constitute scientific acceptance.
