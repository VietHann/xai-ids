# Full suite after SIMARGL scenario-holdout integration

- Result: **362 passed, 0 skipped, 4 warnings, 66.94 seconds**.
- Commit under test: `8a77ceb` (`Update handoff suite receipt selection`).
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: local Docker `xai-ids:packet`, Python 3.12.16, 2 vCPU, 7 GiB container memory; host is Intel macOS, 4 physical cores/8 logical CPUs, 16 GiB RAM.
- Warnings: SciPy `spmatrix` deprecation, TabNet best-weights notice, and two CPU-device notices.
- The suite covers the full repository software tests. The package README is tied to this receipt. Research metrics and dataset provenance are verified separately by the SIMARGL scenario-holdout receipt verifier; a passing software suite is not scientific acceptance.
