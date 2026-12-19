# Full packet suite after CICIDS2018 two-stage transfer

- Source commit: `42c1d96a03183975ea8bc7c762f02a8cb03c55cd`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, 2 vCPU, 7 GiB memory limit.
- Result: **434 passed, 0 skipped, 5 warnings in 51.19 seconds**.
- The six transfer-specific tests also passed independently: **6 passed in 2.13 seconds**.
- The warnings are upstream SciPy sparse import deprecation, two TabNet best-weights notices, and two CPU-device notices; no test failed.
- This is software regression evidence. It does not establish model quality, capture independence, XAI faithfulness, SOC utility, or a live IDS SLA.
