# Full repository test suite — 2026-12-19 SIMARGL E6 metadata correction

- Result: **425 passed, 0 skipped, 5 warnings, 49.51 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source commit: `4ae5a67` (`Bundle corrected E6 receipt and latest suite`).
- The suite includes the new text-only correction receipt test and package inventory checks. The original E6 JSON remains unchanged.
