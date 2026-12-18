# Full software suite for the final handoff

- Date: 2026-12-18
- Commit under test: `8bbb7ec` (`Refresh final handoff verification receipt`)
- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Runtime: Docker `xai-ids:core`, Python 3.12, CPU, 2 vCPU.
- Collection check: `scripts/local.sh run python -m pytest --collect-only -q -rA` → 354 collected; one module is skipped because Scapy is unavailable.
- Result: **354 passed, 1 skipped, 4 warnings, 79.78 seconds**.
- Dependency check: prior same-day `scripts/local.sh run python -m pip check` reported no broken requirements.

This full suite ran after the grouped SIMARGL P0 correction and handoff packaging
changes. It checks software behavior; it does not establish independent
capture validity, model transfer utility, XAI faithfulness, analyst usefulness,
or production performance.
