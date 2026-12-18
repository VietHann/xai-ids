# Full software suite after handoff package correction

- Date: 2026-12-18
- Commit under test: `a9aee79` (`Include current E1 and suite receipt in bundle`). The tested source tree matches that commit.
- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Runtime: Docker `xai-ids:core`, Python 3.12, CPU, 2 vCPU.
- Collection: **354 tests collected**; `tests/test_e6_packetization.py` skipped because Scapy is unavailable in the Docker image (`No module named 'scapy'`).
- Result: **354 passed, 1 skipped, 4 warnings, 57.91 seconds**.

The run includes the package inventory and README regression changes that ensure the delivered ZIP carries the current suite receipt and identifies the SIMARGL2021 grouped-vector experiment as part of the primary E1 denominator. After the full-suite run, the package script was updated to read this receipt and embed its tested commit dynamically. The targeted package tests were rerun on that final path and reported **4 passed in 2.32 seconds** (`scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`).
