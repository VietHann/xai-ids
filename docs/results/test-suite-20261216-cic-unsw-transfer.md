# Full regression suite after CIC-UNSW transfer runner

- Command: `XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **277 passed, 4 warnings, 60.02 seconds**.
- Environment: project benchmark Docker image, Python 3.12, CPU-limited container.
- Delta from the prior full suite: three unit tests cover source-validation threshold selection, binary/per-class metric accounting, and inventory/hash/timestamp preflight behavior in `tests/test_cic_unsw_transfer.py`.
- Warnings: one SciPy sparse import deprecation, one TabNet best-weights notice, and two CPU device notices from TabNet save/load tests.

This verifies software behavior covered by the suite. It is not model-quality evidence, a structural-flow validation, an independent capture holdout, or SOC acceptance.
