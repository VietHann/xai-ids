# Full suite on the handoff source archive

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Latest full-suite source snapshot tested: commit `6aa95f1` (`docs: reconcile handoff and thesis with source suite`), SHA-256 `dae89a82871f0f159529f967776930d12e58c81eec00aa03ad7aa3c86c0a6bd8`.
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`); Python 3.12; CPU, default 2 threads.
- Full-suite command from the extracted source directory: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Full-suite result: **472 passed, 1 skipped, 19 warnings in 101.89 seconds**.
- The sole skip is `test_supplemental_exact_knn_receipt_matches_prepared_data`: its prepared SIMARGL artifact is local-only and intentionally excluded from the source archive. The full local checkout passed that verifier; its full suite on code commit `04fb483` was **473 passed, 0 skipped, 19 warnings in 78.18 seconds** ([receipt](test-suite-20261221-current-head.md)). The verifier remains strict when run directly with a prepared directory.
- The full suite includes `tests/test_research_package.py`; the separate package-focused checkout run passed **4 tests in 6.55 seconds**.
- Scope: verifies the source-only pytest surface and package builder after extraction. The archive does not include raw datasets, run outputs, or the local prepared SIMARGL artifact. These tests do not establish independent holdout validity, model quality, XAI faithfulness, SOC utility, or live SLA.

Earlier source snapshot `9f04a09` (SHA-256 `f5ce5b13135fb5781015f4221a2eb4a6a0cf11a9658ed0c901ce271b9f589e1b`) passed **472 passed, 1 skipped, 19 warnings in 100.18 seconds** and package **4/4 in 5.65 seconds**. The newer tested snapshot changes documentation only.

The `c8b5e1d`, `c59d2ad`, and `cea6e42` runs below are historical source-archive checks.

## Latest extracted source ZIP package suite

- Source archive commit: `c59d2ad` (`docs: promote latest full suite result`), SHA-256 `c338881e8196b8cd3e65ee92897d47da0cde9bb289b6533b9a731b37fb92b392`.
- The exact archive was extracted to a clean directory and `tests/test_research_package.py` ran with `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`.
- Result: **4 passed in 8.35 seconds**.
- Scope: checks the receipt and report inventory/aggregate packaging regression on the exact extracted source archive. It is not a model-quality evaluation.

## Full suite on the current source ZIP

- Source archive: `xai-ids-source-2026-12-21-cea6e42.zip`, commit `cea6e42`, SHA-256 `9e7654f757881cc718b9bca322afb4127447a8efb60a554e32f48f11b9ed3d00`.
- Command from its clean extraction: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **472 passed, 1 skipped, 19 warnings in 72.00 seconds**. The sole skip is the exact KNN receipt verifier that requires the local prepared SIMARGL artifact, which is excluded from source ZIP.
- The same archive's package suite passed **4/4 in 7.83 seconds** (see the previous subsection).
- Scope: full source-only software suite on the hash-bound extracted archive; it does not replace the full local checkout suite or establish model quality/holdout validity.
