# Full suite after SIMARGL scenario-holdout integration

- Result: **362 passed, 0 skipped, 4 warnings, 63.48 seconds**.
- Commit under test: `d4a274d` plus the subsequent package-manifest change to include this receipt.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: local Docker `xai-ids:packet`, Python 3.12.16, 2 vCPU, 7 GiB container memory; host is Intel macOS, 4 physical cores/8 logical CPUs, 16 GiB RAM.
- Warnings: SciPy `spmatrix` deprecation, TabNet best-weights notice, and two CPU-device notices.
- The suite covers the full repository software tests. Research metrics and dataset provenance are verified separately by the SIMARGL scenario-holdout receipt verifier; a passing software suite is not scientific acceptance.
