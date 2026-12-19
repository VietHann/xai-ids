# Full packet suite after CTU-IDSEVAL-6 transfer

- Source commit: `fab29f40ae7c5a4d36bb46e91fc523d416acd175`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, 2 vCPU, 7 GiB memory limit.
- Result: **443 passed, 0 skipped, 5 warnings in 113.78 seconds**.
- Warnings: upstream SciPy sparse import deprecation, two TabNet best-weights notices, and two CPU-device notices; no test failed.
- Coverage includes the CTU-IDSEVAL-6 score-blind join, feature mapping and metric tests, package manifest integration, and the existing research/CLI/report suite.
- This is software regression evidence. It does not establish model quality, capture independence, XAI faithfulness, SOC utility, or a live IDS SLA.
