# Regression receipt: SIMARGL2022 ALERT Core

- Source tree: working tree based on commit `14b8a46`.
- Container image: `xai-ids:packet`, `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **384 passed, 0 skipped, 4 warnings in 86.64 seconds**.
- Warnings: upstream SciPy `spmatrix` deprecation, TabNet best-weights notice, and two CPU device notices.
- Focused Core + package checks: **10 passed**; they cover locked SIMARGL2022 support, unlabeled inference schema, label rejection, sparse-holdout report guard, relocated bundle parity receipt, and inclusion of source/report files in the aggregate ZIP.
- Actual-source training: 18 audited SIMARGL2022 capture CSVs; strict capture-day supports and full SHA checks passed. LightGBM seed 42 trained in 32.46 seconds.
- Detect/XAI smoke: 2 unlabeled feature rows, 1 alert, 1 TreeSHAP result, maximum additivity error `1.24e-14`; row-level FNR Wilson upper bounds are 20.39% validation and 21.53% test.
- E1 parity: seed-42 threshold, confusion counts, FPR/FNR, precision, ROC-AUC, average precision and best iteration match the existing SIMARGL2022 E1 receipt exactly; a regression test compares both reports.
- Bundle portability: copied to a new directory; decisions, scores, and TreeSHAP values were identical, with maximum additivity error `1.24e-14` ([receipt](simargl2022-core-portability-20261218.json)).

This receipt records software and execution checks. It does not make the 14-row
Port Scanning test a broad or independent operational validation; the test has
no DoS support and measured FPR was 1.385%.
