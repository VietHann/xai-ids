# Full software suite after TRUST Lab transfer runner

- Command: `scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Result: **280 passed, 4 warnings, 50.92 seconds**.
- Environment: pinned `xai-ids:core` Docker image, CPU, network disabled.
- Scope: full repository suite, including the new TRUST Lab preflight and
  single-class metric checks.
- Warnings: existing SciPy sparse import deprecation and TabNet CPU/best-weight
  notices. No test failed.

This is a software regression result. It does not establish model quality,
independent capture validity, SOC utility, or deployment readiness.
