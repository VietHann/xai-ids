# Full repository test suite — 2026-12-19 final verification

- Result: **423 passed, 0 skipped, 5 warnings, 65.39 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source commit: `8263808` (`Add audited IoMT TrafficData v3 extraction`); working tree was clean before the run.
- The suite includes raw-IP PCAP/PCAPNG conversion and receipt checks, CFM v3 line-count semantics, score-audit/protocol binding, and package assertions for the failed IoMT gate. It verifies software behavior; the IoMT extraction remains ineligible for scoring and this does not establish independent capture/session holdout, SOC ratings, live IDS, or SLA acceptance.
