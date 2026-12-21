# Receipt: full suite from unpacked source archive

- Date: 2026-12-21 (Asia/Ho_Chi_Minh).
- Source snapshot tested: commit `544b61f` (`docs: record latest full suite verification`).
- Source archive SHA-256 at test time: `2b4158c8fc0f1ad6b86dab61749f9504344e2905d48ba0a5de157f4df1f74b6d`.
- Runtime: Docker image `xai-ids:packet` (`sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`), Python 3.12.16, CPU, two threads.
- Full suite command from the extracted source directory: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Full suite result: **469 passed, 1 skipped, 19 warnings in 68.21 seconds**.
- The sole skip is `test_supplemental_exact_knn_receipt_matches_prepared_data`: its SIMARGL prepared artifact is local-only and intentionally excluded from this source archive. A prior full local checkout run passed that test; the later and current full-suite result is **473 passed, 0 skipped, 19 warnings in 78.18 seconds** ([current receipt](test-suite-20261221-current-head.md)). The verifier remains strict when run directly with a prepared directory.
- Targeted package suite from the same extracted source: **4 passed in 4.98 seconds** (`tests/test_research_package.py`).
- Scope: verifies the source-only pytest surface and package builder after extraction. The package archive does not include raw datasets, run outputs, or the local prepared SIMARGL artifact. This receipt does not establish independent holdout validity, model quality, XAI faithfulness, SOC utility, or live SLA.
