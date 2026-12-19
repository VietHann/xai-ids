# Full packet suite after CTU post-hoc XAI addition

- Result: **449 passed, 0 skipped, 19 warnings in 56.49s**
- Source commit: `0ea2519c85d72000effef74cdad8c0e3cfbefef4`
- Runtime: Docker image `xai-ids:packet`; Python 3.12; 2 vCPU, 7 GiB RAM.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Scope: full packet suite including CTU post-hoc receipt/input validation, CTU transfer, report/package inventory and existing E1/E6/core regressions.
- Warnings: dependency deprecations and expected TabNet CPU/best-weight notices; no test failures.

This checks software behavior and artifact inventory. It does not establish explanation faithfulness, independently adjudicated labels, capture/session generalization, SOC utility, or production SLA.
