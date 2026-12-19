# Full repository test suite after CICIoMT schema preflight update

- Result: **409 passed, 0 skipped, 5 warnings, 57.84 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source commit: `5a4fe18` (`Document CICIoMT external schema preflight`); the working tree was clean before execution.
- This run includes the research package manifest change for the CICIoMT preflight report. It verifies software behavior, not research validity, independent capture/session support, SOC ratings, live IDS, or SLA acceptance.
