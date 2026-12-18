# Full suite after the GeNIS packetization no-op control audit

- Result: **371 passed, 0 skipped, 4 warnings, 109.11 seconds**.
- Source snapshot: working tree based on commit `345acde` (`Add supplementary IoT-23 v2 transfer evidence`); includes the PCAP/CFM no-op audit scripts, receipt/report packaging, and regression tests.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: local Docker `xai-ids:packet`, 2 vCPU, 7 GiB container memory.
- Warnings: SciPy `spmatrix` deprecation, TabNet best-weights notice, and two CPU-device notices.
- Focused no-op audit and package tests passed **7/7 in 3.11 seconds**.
- This is software verification, not a research metric or scientific acceptance. The no-op receipt is an extractor/serialization control on previously examined GeNIS flows, not an independent holdout.
