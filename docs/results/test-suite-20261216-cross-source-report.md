# Historical test receipt: full suite after transfer-report integration

- Date: 2026-12-16
- Container image: `xai-ids:benchmark` (Python 3.12)
- Command: `XAI_IMAGE=xai-ids:benchmark scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **269 passed, 4 warnings, 58.84 seconds**.

The full suite includes the new CICIDS2017-improved → CICIDS2018-improved receipt reconciler, its fail-closed CRC check, and all existing tests. The four warnings are from the existing SciPy sparse import deprecation and PyTorch TabNet best-weight/device notices. `-p no:cacheprovider` avoids pytest's cache warning in the read-only source mount.

This receipt validates software behavior. It does not change the research results or establish capture-independent performance, SOC utility, flow-valid perturbations, or an operational SLA.

Superseded as the latest suite receipt by [the packaging-run receipt](test-suite-20261216-package-rebuild.md).
