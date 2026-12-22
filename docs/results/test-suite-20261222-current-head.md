# Full packet suite, 2026-12-22

- Commit under test: `933dee9`. The only uncommitted change to a tracked file was one line in `.gitignore`.
- Runtime: Docker image `xai-ids:packet`; Python 3.12; CPU, default 2 threads.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **538 passed, 0 skipped, 21 warnings in 69.67 seconds**.

Checks on real artifacts in the same session, before the commit:

- `e2_budget_matrix.py` accepted all 40 runs on a copy of the 2026-12-20 Colab replay without retraining, and the 40 receipts stayed byte-identical.
- `run_study.py --stages report` verified 100 files from that replay and wrote the tables and charts; a second run reused the verified report.
- `detect-and-explain` with the seed-42 bundles explained 9 of 9 NSL-KDD alerts and 8 of 8 CICIDS-2017 alerts.

The full E1-E6 chain was not retrained after these changes.
