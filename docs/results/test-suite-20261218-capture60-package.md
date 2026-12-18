# Focused package regression after Capture 60 preflight

- Checkout: commit `9049756` plus the Capture 60 result/package working-tree changes.
- Runtime: local Docker image `xai-ids:packet`, Python 3.12.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider tests/test_research_package.py`
- Result: **4 passed in 2.10 seconds** in the final focused run (an earlier focused run after the Capture 60 additions passed 4 tests in 1.63 seconds).
- Scope: bundle inventory, README claims, included Capture 60 protocols/receipts, and deterministic aggregate packaging behavior. This focused check is not a rerun of the full 377-test suite and is not research-performance evidence.
