# Full suite on the handoff source archive

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Source snapshot tested: commit `858a432` (`docs: align handoff status and thesis receipts`).
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`); Python 3.12; CPU, default 2 threads.
- Full-suite command from the extracted source directory: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Full-suite result: **472 passed, 1 skipped, 19 warnings in 70.32 seconds**.
- The sole skip is `test_supplemental_exact_knn_receipt_matches_prepared_data`: its prepared SIMARGL artifact is local-only and intentionally excluded from the source archive. The full local checkout passed that verifier; its full suite on code commit `04fb483` was **473 passed, 0 skipped, 19 warnings in 78.18 seconds** ([receipt](test-suite-20261221-current-head.md)). The verifier remains strict when run directly with a prepared directory.
- Targeted package suite from the same extracted source: **4 passed in 4.24 seconds** (`tests/test_research_package.py`).
- Scope: verifies the source-only pytest surface and package builder after extraction. The archive does not include raw datasets, run outputs, or the local prepared SIMARGL artifact. These tests do not establish independent holdout validity, model quality, XAI faithfulness, SOC utility, or live SLA.
