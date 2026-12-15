# Full software test suite after E6 dependency-block work

- Date: 2026-12-15 (Asia/Ho_Chi_Minh)
- Command: `scripts/local.sh run pytest -q -p no:cacheprovider`
- Result: **246 passed, 4 warnings** in **75.68 s**
- Warnings: one SciPy `spmatrix` deprecation; one TabNet best-weights notice; two CPU-device notices.
- Scope: full repository test suite after adding the dependency-block donor diagnostic and report verifier.

This is a software regression check. It does not establish model quality, flow validity, or research acceptance.
