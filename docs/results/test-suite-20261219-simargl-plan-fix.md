# Full repository test suite — 2026-12-19 SIMARGL E6 plan fix

- Result: **423 passed, 0 skipped, 5 warnings, 51.61 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source commit: `2f9ba61` (`Follow latest suite receipt in package regression`).
- The run verifies the repository after removing the unrelated E2 manifest prerequisite from SIMARGL-only E6 Stage 1 planning. The audit command itself was plan-only; it did not refit or score models.
