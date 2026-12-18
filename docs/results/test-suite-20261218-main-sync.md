# Full software suite on synchronized main

- Date: 2026-12-18
- Commit under test: `7892fae` (`Align research reports with current E1 protocol`). The tested source tree matches that commit; changes since the prior suite were documentation-only.
- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Runtime: Docker `xai-ids:core`, Python 3.12, CPU, 2 vCPU.
- Collection: **354 tests collected**; `tests/test_e6_packetization.py` skipped because Scapy is unavailable in the Docker image (`No module named 'scapy'`).
- Result: **354 passed, 1 skipped, 4 warnings, 51.90 seconds**.

This rerun confirms that the synchronized main branch still passes the recorded unit, integration, orchestration, package, XAI, and data-audit coverage. The one skipped module and four warnings are unchanged from the prior run; the skip is due to Scapy being unavailable. Software tests do not establish capture independence, external model validity, explanation faithfulness, SOC usefulness, or production performance.
