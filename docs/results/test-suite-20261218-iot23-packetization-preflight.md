# Local software suite: IoT-23 v2 packetization preflight

- Checkout was based on commit `da71a14` plus working-tree changes for the score-blind IoT-23 preflight.
- Runtime: local Docker image `xai-ids:packet`, Python 3.12, network disabled inside the container.
- Full command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **377 passed, 0 skipped, 4 warnings in 53.44 seconds**.
- Focused command: selector and classic-PCAP tests, **5 passed in 0.12 seconds**, including the official v2 `detailedlabel` header alias.
- Warnings: one SciPy deprecation, one TabNet best-weights notice, and two CPU-device notices. No test failure or skip.

This is software verification only. It does not change the failed Capture 48/Capture 7 support preflights and is not research performance or explanation-quality evidence.
