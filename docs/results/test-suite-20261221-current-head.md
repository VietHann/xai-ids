# Full packet suite on current handoff source

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Commit under test: `bbe4b34` (`test: make local SIMARGL receipt check optional`). The full tracked suite was rerun after making the supplemental SIMARGL verifier integration check conditional on its local-only prepared artifact.
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`); Python 3.12; CPU, default 2 threads.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **470 passed, 0 skipped, 19 warnings in 63.93 seconds**.
- Warning sources: Matplotlib/PyParsing and pytorch-tabnet/SciPy deprecations, plus expected TabNet CPU and best-weights notices. No test failed.
- Scope: complete tracked pytest suite on the full local checkout (where the optional prepared SIMARGL artifact is present), including the E3 manifest/marker checks, incomplete-output preservation and TabNet checkpoint-dir wiring, plus CLI/package, provenance, report generation, checkpoint resume/parity, transfer receipts, packetization, and package selection of the newest full-suite receipt and inclusion of the official data-access and Kaggle test-feature preflight receipts. This verifies software behavior; it does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility or live SLA.
