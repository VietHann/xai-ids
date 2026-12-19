# Full packet suite after CTU-IDSEVAL-6 and IoMT v4

- Source commit: `133aeaa4d88a76348f551351600b3d2e3974cffb`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, 2 vCPU, 7 GiB memory limit.
- Result: **448 passed, 0 skipped, 19 warnings in 61.43 seconds**.
- Warnings: 14 Matplotlib/pyparsing deprecations, one upstream SciPy sparse import deprecation, two TabNet best-weights notices, and two CPU-device notices; no test failed.
- Coverage includes the CTU-IDSEVAL-6 score-blind join, IoMT v4 report accounting and unsupported-row guard, hash-bound report generation, package integration for the E6 comparison and IoMT v4 receipts/scripts, and the existing research/CLI/report suite.
- This is software regression evidence. It does not establish model quality, capture independence, XAI faithfulness, SOC utility, or a live IDS SLA.
