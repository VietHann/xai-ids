# Verification receipt — 17 December 2026

- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **299 passed, 4 warnings, 32.50 seconds**.
- The four warnings are the existing SciPy sparse deprecation and PyTorch TabNet device/best-weights notices; no test failed.
- Includes the new CICIDS FlowLint sensitivity runner tests, which verify feature ablations, label preservation, tamper rejection, and the reduced feature family.
- Also covers the updated aggregate-only delivery ZIP manifest and README.
- This verifies software behavior and the recorded run procedure. It is not a model-quality or production-validity claim.
