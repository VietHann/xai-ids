# Full software suite after grouped-vector E5/E6 integration

- Date: 2026-12-18
- Commit under test: `58b12f7` (`Finalize grouped SIMARGL E5 E6 handoff`). The tested source tree matches that commit.
- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Runtime: Docker `xai-ids:core`, Python 3.12, CPU, 2 vCPU.
- Result: **354 passed, 1 skipped, 4 warnings, 53.72 seconds**.

This rerun includes the read-only-safe SIMARGL grouped E1 verifier, grouped-vector E5/E6 receipts, report source fingerprint registration, and package inventory changes. The skipped module requires Scapy; warnings are dependency/test warnings. The test suite does not establish capture holdout validity, SOC usefulness, explanation faithfulness, or production performance.
