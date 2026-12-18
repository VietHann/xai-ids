# Full regression receipt: SIMARGL2022 Core and SIMARGL2021 part 2 holdout

- Source tree: working tree based on commit `dfb6593`; includes the part 2 holdout report/package regression edits present during this run.
- Container image: `xai-ids:packet`, `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **387 passed, 0 skipped, 4 warnings in 63.48 seconds**.
- Warnings: upstream SciPy `spmatrix` deprecation, TabNet best-weights notice, and two CPU device notices.
- Focused new split + package checks: **7 passed**; they cover part 2 feature-hash partitioning, conflict retention, support validation, and inclusion of the new protocol, receipt, runner, and tests in the aggregate ZIP.
- This full run includes the new part 2 holdout runner tests and all prior Core, E1–E6, PCAP, and packaging regressions.
- Actual-source training: 18 audited SIMARGL2022 capture CSVs; strict capture-day supports and full SHA checks passed. LightGBM seed 42 trained in 32.46 seconds.
- Detect/XAI smoke: 2 unlabeled feature rows, 1 alert, 1 TreeSHAP result, maximum additivity error `1.24e-14`; row-level FNR Wilson upper bounds are 20.39% validation and 21.53% test.
- E1 parity: seed-42 threshold, confusion counts, FPR/FNR, precision, ROC-AUC, average precision and best iteration match the existing SIMARGL2022 E1 receipt exactly; a regression test compares both reports.
- Bundle portability: copied to a new directory; decisions, scores, and TreeSHAP values were identical, with maximum additivity error `1.24e-14` ([receipt](simargl2022-core-portability-20261218.json)).

This receipt records software and execution checks. It does not make the 14-row
Port Scanning test a broad or independent operational validation; the test has
no DoS support and measured FPR was 1.385%.
