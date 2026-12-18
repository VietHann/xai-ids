# Full test suite after grouped SIMARGL P0 correction

- Date: 2026-12-18
- Command: `scripts/local.sh run python -m pytest -q`
- Runtime: Docker `xai-ids:core`, Python 3.12
- Result: **696 passed, 2 skipped, 8 warnings, 123.44 seconds**
- Scope: full repository suite after adding the P0 Colab package dependency and grouped-E1 verifier/package checks.
- Warnings: PyTorch TabNet/SciPy deprecations/device notices and read-only pytest cache warning from the container.

The direct `pytest -q` launcher does not put the repository root on `sys.path` in this container; `python -m pytest -q` is the successful full-suite invocation. No test failures remain.

## Reconciliation with the final handoff run

A fresh collection and full run on 18 December found 354 test items and
reported **354 passed, 1 skipped, 4 warnings** in 45.04 seconds; see
[`test-suite-20261218-final-delivery.md`](test-suite-20261218-final-delivery.md).
The 696-passed / 2-skipped / 8-warning count above cannot be reconciled with
that fresh collection from the retained evidence. Preserve it as a historical
run record; use the final-delivery receipt as the current repeatable suite
result.
