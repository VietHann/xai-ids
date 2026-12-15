# Full software suite receipt, SIMARGL Core addition

- Command: `scripts/local.sh run python -m pytest -q`
- Environment: Docker Core image, Python 3.12
- Result: **256 passed, 5 warnings in 43.37 seconds**
- New SIMARGL Core/forward-stage targeted coverage within that suite: **8 passed**
- Warning categories: SciPy sparse import deprecation from pytorch-tabnet, TabNet best-weight/device notices, and pytest cache cannot write because the repository mount is read-only in the runner.

This is software-pipeline evidence. It does not add independent-capture, SOC
review, flow-validity, or production-SLA evidence. A prior receipt before the
SIMARGL Core adapter remains at
[`test-suite-20261215-kernelshap.md`](test-suite-20261215-kernelshap.md).
