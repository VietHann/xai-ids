# Full software suite after grouped-vector E5/E6 integration

- Date: 2026-12-18
- Base revision: `200f823` plus the grouped-vector E5/E6 handoff changes; source tree contents tested are the contents committed for this handoff.
- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Runtime: Docker `xai-ids:core`, Python 3.12, CPU, 2 vCPU.
- Result: **354 passed, 1 skipped, 4 warnings, 53.72 seconds**.

This rerun includes the read-only-safe SIMARGL grouped E1 verifier, grouped-vector E5/E6 receipts, report source fingerprint registration, and package inventory changes. The skipped module requires Scapy; warnings are dependency/test warnings. The test suite does not establish capture holdout validity, SOC usefulness, explanation faithfulness, or production performance.
