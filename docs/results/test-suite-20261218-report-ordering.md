# Full software suite after deterministic E6 report ordering

- Source snapshot: working tree based on commit `effef31` (`Refresh final suite verification receipt`) with deterministic E6 report ordering and regression tests.
- Runtime: local Docker image `xai-ids:packet`, Python 3.12, network disabled inside the container.
- Full command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **378 passed, 0 skipped, 4 warnings in 43.99 seconds**.
- Focused report command: `python -m pytest -q -p no:cacheprovider tests/test_report_research.py`; **11 passed in 1.93 seconds**.
- Warnings: one SciPy deprecation, one TabNet best-weights notice, and two CPU-device notices.

This verifies software and report artifact ordering only. It does not add research samples or change E1–E6 metrics.
