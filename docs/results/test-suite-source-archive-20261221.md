# Receipt: full suite from unpacked source archive

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Source snapshot: commit `5b2cd73` (`docs: record source archive smoke verification`).
- Source archive SHA-256: `254db33976ebf3426c03ad73e19e23a075da9098ef0b2f4f7175a3e43dd4bb1d`.
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`), Python 3.12.16, CPU, two threads.
- Full suite command from the extracted source directory: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Full suite result: **469 passed, 1 skipped, 19 warnings in 64.35 seconds**.
- The sole skip is `test_supplemental_exact_knn_receipt_matches_prepared_data`: its SIMARGL prepared artifact is local-only and intentionally excluded from the source archive. On the full local checkout, the same test ran and passed; the full suite there was **470 passed, 0 skipped, 19 warnings in 63.93 seconds** ([receipt](test-suite-20261221-current-head.md)). The verifier remains strict when run directly with a prepared directory.
- Targeted package suite from the extracted source: **4 passed in 4.96 seconds** (`tests/test_research_package.py`).
- Scope: verifies the source-only pytest surface and package builder after extraction. The package archive does not include raw datasets, run outputs, or the local prepared SIMARGL artifact. This receipt does not establish independent holdout validity, model quality, XAI faithfulness, SOC utility, or live SLA.
