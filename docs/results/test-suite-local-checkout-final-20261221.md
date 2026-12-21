# Final full suite on the local checkout

- Source commit: `9481270` (`main` at the time of the run).
- Runtime: Docker image `xai-ids:packet`, digest `sha256:af12c4ce84f401effbf46f2aec1539ea20447aad239385afa0258970bdd23dbc`; Python 3.12.16, CPU, 2 vCPU/7 GiB job limits.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`.
- Result: **473 passed, 0 skipped, 19 warnings in 71.88 seconds**.
- The local-only SIMARGL strict-forward verifier passed because the prepared artifact exists in this checkout. The standalone verifier returned `status=verified`, checked 923,449 train pairs, 172,861 validation pairs, 173,489 test pairs, and confirmed 39/39 attack misses; this supplementary result did not change the primary E1 denominator.
- Warnings were dependency deprecations (Matplotlib/PyParsing and SciPy sparse) and expected TabNet best-weights/CPU-device notices. No test failed.
- Scope: current local software suite and prepared-data verifier. This does not establish model quality, capture/session independence, explanation faithfulness, SOC utility, or live SLA.
