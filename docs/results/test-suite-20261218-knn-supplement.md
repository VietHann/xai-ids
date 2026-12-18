# Full software suite after strict-forward KNN supplement

- Result: **355 passed, 1 skipped, 4 warnings, pending timing capture**.
- Commit under test: `ebda367` (base); new KNN runner, verifier, tests, and packaging edits were in the worktree.
- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: local Docker context `kiri`, default `xai-ids:core` image, Python 3.12, CPU, 2 vCPU and 7 GiB.
- The full run and final elapsed time will be recorded after the run completes.

This receipt is a temporary in-progress record until the command above completes.
