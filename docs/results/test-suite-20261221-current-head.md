# Full packet suite on current handoff source

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Commit under test: `0ed5c1d` (`docs: record CICIoMT test feature preflight`). The full tracked suite was rerun at this source revision after adding the verified Kaggle test-feature receipt to the source and package inventory.
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`); Python 3.12; CPU, default 2 threads.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **465 passed, 0 skipped, 19 warnings in 84.50 seconds**.
- Warning sources: Matplotlib/PyParsing and pytorch-tabnet/SciPy deprecations, plus expected TabNet CPU and best-weights notices. No test failed.
- Scope: complete tracked pytest suite, including CLI/package, provenance, report generation, checkpoint resume/parity, transfer receipts, packetization, and package selection of the newest full-suite receipt and inclusion of the official data-access and Kaggle test-feature preflight receipts. This verifies software behavior; it does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility or live SLA.
