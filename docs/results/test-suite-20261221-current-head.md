# Full packet suite on current handoff source

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Commit under test: `59e9dc5` (`fix: select newest full-suite receipt in package`). The full tracked suite was rerun at this source revision after package receipt selection and reproducible PDF inclusion changes.
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`); Python 3.12; CPU, default 2 threads.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **465 passed, 0 skipped, 19 warnings in 54.17 seconds**.
- Warning sources: Matplotlib/PyParsing and pytorch-tabnet/SciPy deprecations, plus expected TabNet CPU and best-weights notices. No test failed.
- Scope: complete tracked pytest suite, including CLI/package, provenance, report generation, checkpoint resume/parity, transfer receipts, packetization, and package selection of the newest full-suite receipt. This verifies software behavior; it does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility or live SLA.
