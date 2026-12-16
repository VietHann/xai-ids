# Verification receipt — 17 December 2026

- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **295 passed, 4 warnings, 32.11 seconds**.
- The four warnings are the existing SciPy sparse deprecation and PyTorch TabNet device/best-weights notices; no test failed.
- Includes the two CIC-ToN-IoT transfer preflight unit tests.
- Separate research result: CICIDS→CIC-ToN-IoT UQ CICFlowMeter-v4 completed five seeds on Colab T4 (LightGBM CPU); result and input/code hashes are in [the transfer receipt](cic-ton-transfer-uq-v4-20261217.json).
- This verifies the software suite and recorded run procedure. It is not a model-quality or production-validity claim.
