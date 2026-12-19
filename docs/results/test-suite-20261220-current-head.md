# Full packet suite after Core TabNet epoch-resume integration

- Result: **451 passed, 0 skipped, 19 warnings in 57.32s**
- Source commit: `c34b2d75e32c72ad43d7165ce565072dbd41af75`
- Runtime: Docker image `xai-ids:packet`; Python 3.12; 2 vCPU, 7 GiB RAM.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Scope: full packet suite including Core→E2 interrupted Stage 2 checkpoint retention, TabNet interruption parity/identity rejection, CTU TreeSHAP receipts, transfer/report/package inventory, and existing E1/E6/core regressions.
- Warnings: dependency deprecations and expected TabNet CPU/best-weight notices; no test failures.

This verifies software and artifact checks. It does not establish independent capture/session generalization, explanation faithfulness, SOC utility, or production SLA.
