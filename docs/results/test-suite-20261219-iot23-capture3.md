# Full regression receipt: IoT-23 Capture 3 packetization analysis

- Source base: `87f69e1` plus the Capture 3 packetization changes recorded in this receipt.
- Container image: `xai-ids:packet`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **403 passed, 0 skipped, 5 warnings in 55.72 seconds**.
- The suite includes four new guard tests for score-blind IoT-23 packetization preparation/scoring inputs, output overwrite protection, and package inventory of the aggregate Capture 3 report.
- Focused package, candidate-selector, and E6 packetization-script run: **12 passed in 3.94 seconds**.
- Warnings: upstream SciPy sparse import deprecation, two TabNet best-weight notices, and two CPU device notices.

The software suite verifies code behavior. The research metrics are bound separately to the publisher PCAP/log, frozen sample, packetization receipt, CICFlowMeter 4.0 build, CICIDS E1 models and source transform in the Capture 3 report and receipts. This suite is not a new E1/E6 metric.
