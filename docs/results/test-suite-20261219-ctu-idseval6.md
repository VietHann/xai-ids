# Full packet suite after CTU-IDSEVAL-6 transfer

- Source commit: `3b2b38a8042ef0748a4e7ca71fd4ba46f7af0eba`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, 2 vCPU, 7 GiB memory limit.
- Result: **445 passed, 0 skipped, 19 warnings in 57.07 seconds**.
- Warnings: 14 Matplotlib/pyparsing deprecations, one upstream SciPy sparse import deprecation, two TabNet best-weights notices, and two CPU-device notices; no test failed.
- Coverage includes the CTU-IDSEVAL-6 score-blind join, feature mapping/metrics, hash-bound report generation with per-seed/per-capture CSVs and figure, package manifest integration for the E6 cross-stage comparison, and the existing research/CLI/report suite.
- This is software regression evidence. It does not establish model quality, capture independence, XAI faithfulness, SOC utility, or a live IDS SLA.
