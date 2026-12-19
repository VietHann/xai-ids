# Full packet suite rerun: 20/12/2026

- Result: **448 passed, 0 skipped, 19 warnings in 56.23s**
- Source commit: `320dc6be80fa88d98d2047b1cfaf8befb2ea2d1e`
- Runtime: Docker image `xai-ids:packet`; Python 3.12; 2 vCPU, 7 GiB RAM.
- Command: `XAI_IMAGE=xai-ids:packet scripts/local.sh run python -m pytest -q -p no:cacheprovider`
- Scope: full packet test suite, including project CLI/package, model resume, data/provenance guards, reporting/orchestration, packetization, CTU transfer, IoMT v4 scoring guard, and package inventory tests.
- Warnings: dependency deprecations from Matplotlib/PyParsing/SciPy and expected TabNet CPU/best-weight notices; no test failures.

This verifies the software tree at the source commit above. It does not establish research validity, independent capture/session generalization, XAI faithfulness, SOC utility, or production SLA.
