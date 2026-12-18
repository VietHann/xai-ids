# Full repository test suite after final repository audit

- Result: **409 passed, 0 skipped, 5 warnings, 67.64 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source commit: `346173c` (`Report CyberFlow second-session transfer`); the working tree was clean before execution.
- This rerun verifies the code, package list, and reports present in that commit. It verifies software behavior, not research validity, independent capture/session support, SOC ratings, live IDS, or SLA acceptance.
- After updating the delivery manifest and package regression assertions, the focused package suite passed **4/4 in 2.60 seconds** on the working tree based on `346173c` (`tests/test_research_package.py`).
