# Full repository test suite — 2026-12-19 IoMT protocol-source audit

- Result: **428 passed, 0 skipped, 5 warnings, 58.47 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source commit: `9d10c30` (`Audit IoMT protocol-zero source mismatch`); suite includes the current worktree changes for the score-blind IoMT protocol-source audit and package inventory regression.
