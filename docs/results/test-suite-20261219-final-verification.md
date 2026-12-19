# Full repository test suite — 2026-12-19 final verification

- Result: **415 passed, 0 skipped, 5 warnings, 64.79 seconds**.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Runtime: Docker image `xai-ids:packet`, Python 3.12.16, CPU, 2 threads.
- Source commit: `5429f6d` (`Add IoMT capture semantic gate and audit`); working tree was clean before the run.
- The six added IoMT regressions verify classic PCAP/PCAPNG link-type parsing, duplicate/missing columns, nonnumeric/nonfinite/protocol-zero row rejection, score-distribution validation, and refusal to load models before a passing score-blind extraction audit.
- The suite verifies software behavior. It does not turn the IoMT extraction into a valid transfer result or establish independent capture/session holdout, SOC ratings, live IDS, or SLA acceptance.
