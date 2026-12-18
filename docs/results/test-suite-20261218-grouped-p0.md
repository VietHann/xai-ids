# Full test suite after grouped SIMARGL P0 correction

- Date: 2026-12-18
- Command: `scripts/local.sh run python -m pytest -q`
- Runtime: Docker `xai-ids:core`, Python 3.12
- Result: **696 passed, 2 skipped, 8 warnings, 123.44 seconds**
- Scope: full repository suite after adding the P0 Colab package dependency and grouped-E1 verifier/package checks.
- Warnings: PyTorch TabNet/SciPy deprecations/device notices and read-only pytest cache warning from the container.

The direct `pytest -q` launcher does not put the repository root on `sys.path` in this container; `python -m pytest -q` is the successful full-suite invocation. No test failures remain.
