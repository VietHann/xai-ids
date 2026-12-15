# Full software suite receipt, SIMARGL Core addition

- Command: `scripts/local.sh run python -m pytest -q`
- Environment: Docker Core image, Python 3.12
- Result: **261 passed, 5 warnings in 49.14 seconds**
- SIMARGL Core, forward-stage and benchmark summary targeted coverage within that suite: **13 passed**
- Warning categories: SciPy sparse import deprecation from pytorch-tabnet, TabNet best-weight/device notices, and pytest cache cannot write because the repository mount is read-only in the runner.

This is software-pipeline evidence. It does not add independent-capture, SOC
review, flow-validity, or production-SLA evidence. The prior receipt before the
benchmark tests (256 passed) is retained in Git history with the Core adapter
change. The earlier pre-adapter receipt remains at
[`test-suite-20261215-kernelshap.md`](test-suite-20261215-kernelshap.md).
