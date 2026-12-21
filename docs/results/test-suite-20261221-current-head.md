# Full packet suite on current handoff source

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Commit under test: `4abaa0c` (`test: require current handoff receipts in aggregate`). This rerun includes the new assertions that the aggregate package contains the current runtime, IoT-PRISM, Markdown-link, and source-archive suite receipts.
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`); Python 3.12; CPU, default 2 threads.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **470 passed, 0 skipped, 19 warnings in 69.00 seconds**.
- Warning sources: Matplotlib/PyParsing and pytorch-tabnet/SciPy deprecations, plus expected TabNet CPU and best-weights notices. No test failed.
- Scope: complete tracked pytest suite on the full local checkout (where the optional prepared SIMARGL artifact is present), including the E3 manifest/marker checks, incomplete-output preservation and TabNet checkpoint-dir wiring, plus CLI/package, provenance, report generation, checkpoint resume/parity, transfer receipts, packetization, and package inclusion of the current handoff receipts. This verifies software behavior; it does not establish model quality, independent holdout validity, explanation faithfulness, SOC utility or live SLA.
