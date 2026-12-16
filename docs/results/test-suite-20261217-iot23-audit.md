# Verification receipt — 17 December 2026 (IoT-23 audit)

- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **309 passed, 4 warnings, 35.20 seconds**.
- The four warnings are the existing SciPy sparse deprecation and PyTorch TabNet device/best-weights notices; no test failed.
- Includes the IoT-23 PCAP interval-join and transfer diagnostic tests, as well as the full existing software suite.
