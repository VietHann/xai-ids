# Full packet suite after MedBIoT PSI audit guards

- Result: **460 passed, 0 skipped, 19 warnings in 53.22s**.
- Source commit: `ed8d7d5a99f4c6206644c895e6f8c8fe56b616a5`.
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`); Python 3.12; 2 vCPU; 7 GiB RAM.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Scope: complete packet suite including Core/E2 checkpoint resume, data and model provenance guards, XAI parity, performance, orchestration, transfer receipts, MedBIoT preflight, source-train-only PSI calculation, MedBIoT receipt binding, and package inventory.
- Warnings: dependency deprecations and expected TabNet CPU/best-weight notices; no test failures.

This verifies software and artifact checks. It does not establish independent capture/session generalization, explanation faithfulness, SOC utility, or production SLA.
