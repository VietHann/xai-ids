# Full packet suite after thesis result tables

- Date: 2026-12-20.
- Repository code base: `4d0d455` (`docs: audit local capture holdout inventory`).
- Tested working tree also contained the thesis result tables, the E1 aggregate CSV/figure, and the P8 acceptance wording. No executable source or test files changed after the preceding full-suite run.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **462 passed, 0 skipped, 19 warnings in 50.01 seconds**.
- Environment: local Docker `xai-ids:packet`, Python 3.12, 2 vCPU and 7 GiB.
- This verifies the repository's software contracts, CLI/package, provenance/manifest checks, resume/parity, report generation, packetization and transfer-receipt checks. It does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility or live SLA.
- Warnings are upstream Matplotlib/PyParsing, SciPy and TabNet deprecations/device notices.
- Supersedes the 78.31-second [final-handoff suite receipt](test-suite-20261220-final-handoff.md) as the latest run; earlier receipts remain as history.
