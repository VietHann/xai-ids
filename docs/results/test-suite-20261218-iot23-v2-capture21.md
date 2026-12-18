# Full suite after supplementary IoT-23 v2 Capture 21 transfer

- Result: **368 passed, 0 skipped, 4 warnings, 119.81 seconds**.
- Source snapshot: working tree based on commit `ce9eae8` (`Lock supplementary IoT-23 v2 transfer protocol`); includes the v2 join metadata, hash-bound frozen-checkpoint transfer, docs, package inventory, and tests.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: local Docker `xai-ids:packet`, Python 3.12, 2 vCPU, 7 GiB container memory.
- Warnings: SciPy `spmatrix` deprecation, TabNet best-weights notice, and two CPU-device notices.
- Focused IoT-23 join/transfer tests previously passed **7/7 in 4.39 seconds**. Focused packaging tests after this receipt was added passed **4/4 in 1.95 seconds**.
- This is software verification, not a research metric or scientific acceptance. IoT-23 v2 Capture 21 remains an exploratory transfer with only four mapped malicious flows.
