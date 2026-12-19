# Full packet suite after CyberFlow third-session result integration

- Result: **452 passed, 0 skipped, 20 warnings in 60.62s**
- Source commit: `9114c84545164068b6ad0a5753f8b1456f2b9a52`
- Runtime: Docker image `xai-ids:packet`; Python 3.12; 2 vCPU, 7 GiB RAM.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Scope: full packet suite including Core→E2 interrupted Stage 2 checkpoint retention, per-capture CyberFlow transfer metrics, TabNet interruption parity/identity rejection, CTU TreeSHAP receipts, transfer/report/package inventory, and existing E1/E6/core regressions.
- Warnings: dependency deprecations and expected TabNet CPU/best-weight notices; no test failures.

This verifies software and artifact checks. It does not establish independent capture/session generalization, explanation faithfulness, SOC utility, or production SLA.
