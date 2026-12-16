# Verification receipt — 17 December 2026

- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **304 passed, 4 warnings, 34.51 seconds**.
- The four warnings are the existing SciPy sparse deprecation and PyTorch TabNet device/best-weights notices; no test failed.
- Includes unit checks for the TRUST Lab PSI/score/TreeSHAP diagnostic and package coverage for its report/JSON.
- This verifies software behavior and the package manifest. The research shift findings are separately bound to the frozen source model, source archive, target preflight and target file hashes in [the diagnostic receipt](trustlab-shift-diagnostic-20261217.json).
