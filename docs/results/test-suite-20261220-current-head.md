# Full packet suite before E5 five-seed planner fix

- Result: **460 passed, 0 skipped, 19 warnings in 58.33s**.
- Source commit: `397480494a419a78ae9aa9e31930ca5a49c55afd`.
- Runtime: Docker image `xai-ids:packet`; Python 3.12; 2 vCPU; 7 GiB RAM.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Scope: complete packet suite including Core/E2 checkpoint resume, data and model provenance guards, XAI parity, performance, orchestration, transfer receipts, MedBIoT preflight, source-train-only PSI calculation, MedBIoT receipt binding, and package inventory.
- Resume coverage includes TabNet interruption/recovery parity and changed-data/recipe rejection; Core retains a safe incomplete checkpoint through the Core-to-E2 retry path under the launcher lock.
- Warnings: dependency deprecations and expected TabNet CPU/best-weight notices; no test failures.

This verifies software and artifact checks. It does not establish independent capture/session generalization, explanation faithfulness, SOC utility, or production SLA.
