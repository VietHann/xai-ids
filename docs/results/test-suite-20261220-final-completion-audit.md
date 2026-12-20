# Full packet suite at the completed local handoff tree

- Date: 2026-12-20.
- Tested repository commit: `8f2c37c` (`docs: clarify complete E3 replay counts`).
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **462 passed, 0 skipped, 19 warnings in 52.54 seconds**.
- Environment: local Docker `xai-ids:packet`, Python 3.12, 2 vCPU and 7 GiB.
- The repository was clean at test start. Tests cover current unit/integration/CLI/package, provenance/manifest, resume/parity, report generation, packetization and transfer receipt behavior.
- This verifies software behavior only; it does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility or live SLA.
- Warnings are upstream Matplotlib/PyParsing and SciPy deprecations plus TabNet device/best-epoch notices.
- Supersedes earlier 20/12 suite receipts as the latest full packet suite; prior receipts remain as historical runs.
