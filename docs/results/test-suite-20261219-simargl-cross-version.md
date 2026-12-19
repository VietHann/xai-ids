# Full packet suite after SIMARGL cross-version transfer

- Source commit: `d78e4f1217be18e91df807bea921d4e53d6a79d8`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, 2 vCPU, 7 GiB memory limit.
- Result: **437 passed, 0 skipped, 5 warnings in 48.33 seconds**.
- The warnings are upstream SciPy sparse import deprecation, two TabNet best-weights notices, and two CPU-device notices; no test failed.
- This is software regression evidence. It does not establish model quality, capture independence, XAI faithfulness, SOC utility, or a live IDS SLA.
