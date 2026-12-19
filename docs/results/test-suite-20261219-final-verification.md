# Full repository test suite after IoMT-TrafficData preflight

- Result: **409 passed, 0 skipped, 5 warnings, 61.69 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source commit: `6bdd75d` (`Record IoMT external PCAP preflight`); the working tree was clean before execution.
- The full suite includes the package manifest entries for the IoMT-TrafficData protocol, preflight report, and sanitized source/member hashes. It verifies software behavior, not research validity, capture/session independence, SOC ratings, live IDS, or SLA acceptance.
