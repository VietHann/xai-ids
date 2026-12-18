# Local software suite: IoT-23 v2 packetization preflight

- Source snapshot: working tree based on commit `b29cb08` (`Record IoT-23 Capture 60 support preflight`), with the handoff receipt and package regression expectation refreshed.
- Runtime: local Docker image `xai-ids:packet`, Python 3.12, network disabled inside the container.
- Full command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **377 passed, 0 skipped, 4 warnings in 46.77 seconds**.
- This rerun verifies the full suite after the Capture 60 protocol v2 report and package updates. The earlier focused selector and classic-PCAP run passed 5 tests in 0.12 seconds, including the official v2 `detailedlabel` header alias.
- Warnings: one SciPy deprecation, one TabNet best-weights notice, and two CPU-device notices. No test failure or skip.

This is software verification only. It does not change the failed Capture 48/Capture 7 support preflights and is not research performance or explanation-quality evidence.
