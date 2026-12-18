# Full regression receipt: IoT-23 Capture 3 TreeSHAP sensitivity

- Source base: `f47a1f6` plus the paired TreeSHAP runner and tests recorded in this receipt.
- Container image: `xai-ids:packet`.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **409 passed, 0 skipped, 5 warnings in 53.00 seconds**.
- The suite adds five checks for paired attribution metrics and invalid-vector guards.
- Focused TreeSHAP/package regression: **10 passed in 3.71 seconds**.
- Warnings: upstream SciPy sparse import deprecation, two TabNet best-weight notices, and two CPU device notices.

The software suite verifies implementation behavior. The TreeSHAP research receipt separately binds the frozen score receipt, source-only CICIDS transform, model bundles, and script hash. Its 190 paired model/flow explanations use the same 38 exploratory flows and do not create independent holdout observations or change E1/E6 denominators.
