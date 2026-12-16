# Verification receipt — 17 December 2026

- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **306 passed, 4 warnings, 34.48 seconds**.
- The four warnings are the existing SciPy sparse deprecation and PyTorch TabNet device/best-weights notices; no test failed.
- Includes PSI/score/TreeSHAP checks, retrospective ROC-frontier tie/cap checks, and package coverage for the latest TRUST Lab diagnostic JSON.
- The diagnostic score receipt is hash-bound to the frozen source model/archive and target preflight. Its target ROC operating points are retrospective only and were not used to fit or select the frozen model/cutoff.
