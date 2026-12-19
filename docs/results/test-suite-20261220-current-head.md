# Full packet suite after CyberFlow third-session result integration

- Result: **456 passed, 0 skipped, 19 warnings in 66.86s**
- Source commit: `315204c4c4a0c56e6a93f56d189c5a0ee141d63b`
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`); Python 3.12; 2 vCPU, 7 GiB RAM.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Scope: full packet suite including Core→E2 interrupted Stage 2 checkpoint retention, per-capture CyberFlow transfer metrics, TabNet interruption parity/identity rejection, CTU TreeSHAP receipts, MedBIoT CFM schema/finite-feature/duplicate/count preflight regressions, transfer/report/package inventory, and existing E1/E6/core regressions.
- Warnings: dependency deprecations and expected TabNet CPU/best-weight notices; no test failures.

This verifies software and artifact checks. It does not establish independent capture/session generalization, explanation faithfulness, SOC utility, or production SLA.
